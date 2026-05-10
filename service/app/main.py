from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import os
from pyspark.sql import SparkSession
import pyspark.sql.functions as F
import jwt
from datetime import datetime, timedelta

app = FastAPI(
    title="E-Commerce Data API",
    description="API Gateway Backend for Capstone Project",
    version="1.0.0"
)

@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    correlation_id = request.headers.get("x-request-id", "unknown")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "correlation_id": correlation_id,
            "code": exc.status_code,
            "message": exc.detail
        }
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    correlation_id = request.headers.get("x-request-id", "unknown")
    return JSONResponse(
        status_code=500,
        content={
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "correlation_id": correlation_id,
            "code": 500,
            "message": str(exc)
        }
    )

# Initialize Spark Session
spark = None
BASE_DIR = "/app/data/processed"

@app.on_event("startup")
def startup_event():
    global spark
    master_url = os.environ.get("SPARK_MASTER_URL", "local[*]")
    spark = SparkSession.builder \
        .appName("FastAPI_Backend") \
        .master(master_url) \
        .getOrCreate()
    print("Spark Session initialized.")

@app.on_event("shutdown")
def shutdown_event():
    if spark:
        spark.stop()

@app.get("/api/v1/health")
def health_check():
    return {"status": "healthy", "spark_active": spark is not None}

# --- AUTHENTICATION ---
SECRET_KEY = "super_secret_capstone_key"

class LoginRequest(BaseModel):
    username: str
    password: str

@app.post("/api/v1/auth/token")
def login(req: LoginRequest):
    if req.username == "admin" and req.password == "password":
        token = jwt.encode({
            "sub": req.username,
            "exp": datetime.utcnow() + timedelta(hours=1)
        }, SECRET_KEY, algorithm="HS256")
        return {"access_token": token, "token_type": "bearer"}
    raise HTTPException(status_code=401, detail="Invalid credentials")

@app.api_route("/auth/validate", methods=["GET", "POST", "PUT", "DELETE", "PATCH"], include_in_schema=False)
@app.api_route("/auth/validate/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"], include_in_schema=False)
def validate_token(request: Request, full_path: str = ""):
    """Endpoint called by Envoy ext_authz to validate requests"""
    auth_header = request.headers.get("authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return Response(status_code=401)
    
    token = auth_header.split(" ")[1]
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return Response(status_code=200) # OK - Envoy allows request
    except jwt.ExpiredSignatureError:
        return Response(status_code=403) # Forbidden - Token expired
    except jwt.InvalidTokenError:
        return Response(status_code=401) # Unauthorized - Bad token

# --- CUSTOMERS CRUD ---

@app.get("/api/v1/customers")
def get_customers(response: Response, limit: int = 10, offset: int = 0):
    try:
        path = f"{BASE_DIR}/customers.parquet"
        if not os.path.exists(path):
            return {"data": [], "message": "Parquet data not found. Run batch pipeline."}
            
        df = spark.read.parquet(path)
        records = df.limit(offset + limit).collect()[offset:]
        results = [row.asDict() for row in records]
        
        # Add Caching Headers
        response.headers["Cache-Control"] = "public, max-age=60"
        
        # Add HATEOAS Links
        return {
            "data": results,
            "meta": {"limit": limit, "offset": offset, "total_returned": len(results)},
            "links": {
                "self": f"/api/v1/customers?limit={limit}&offset={offset}",
                "next": f"/api/v1/customers?limit={limit}&offset={offset + limit}"
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class Customer(BaseModel):
    first_name: str
    last_name: str
    email: str

@app.post("/api/v1/customers", status_code=201)
def create_customer(customer: Customer):
    # Big Data APIs often accept writes to a queue rather than updating Parquet directly
    return {"message": "Customer accepted for processing", "data": customer.dict()}

@app.put("/api/v1/customers/{customer_id}", status_code=200)
def update_customer(customer_id: str, customer: Customer):
    return {"message": f"Customer {customer_id} update accepted", "data": customer.dict()}

@app.delete("/api/v1/customers/{customer_id}", status_code=204)
def delete_customer(customer_id: str):
    return # 204 No Content

# --- ORDERS CRUD ---

@app.get("/api/v1/orders")
def get_orders(response: Response, limit: int = 10, offset: int = 0):
    try:
        path = f"{BASE_DIR}/orders.parquet"
        if not os.path.exists(path):
            return {"data": [], "message": "Parquet data not found."}
            
        df = spark.read.parquet(path)
        records = df.limit(offset + limit).collect()[offset:]
        results = [row.asDict() for row in records]
        
        response.headers["Cache-Control"] = "public, max-age=60"
        return {
            "data": results,
            "meta": {"limit": limit, "offset": offset, "total_returned": len(results)},
            "links": {"self": f"/api/v1/orders?limit={limit}&offset={offset}"}
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class Order(BaseModel):
    customer_id: str
    product_id: str
    quantity: int

@app.post("/api/v1/orders", status_code=201)
def create_order(order: Order):
    return {"message": "Order accepted for processing", "data": order.dict()}

@app.put("/api/v1/orders/{order_id}", status_code=200)
def update_order(order_id: str, order: Order):
    return {"message": f"Order {order_id} update accepted", "data": order.dict()}

@app.delete("/api/v1/orders/{order_id}", status_code=204)
def delete_order(order_id: str):
    return

# --- COMPLEX QUERY (Joins & Aggregations Requirement) ---

@app.get("/api/v1/reports/customer-spend")
def get_customer_spend(limit: int = 10):
    """
    Complex Query: Joins Orders and Customers to find the top spending customers.
    """
    try:
        customers_path = f"{BASE_DIR}/customers.parquet"
        orders_path = f"{BASE_DIR}/orders.parquet"
        
        if not os.path.exists(customers_path) or not os.path.exists(orders_path):
            return {"data": [], "message": "Parquet data not found."}
            
        customers_df = spark.read.parquet(customers_path)
        orders_df = spark.read.parquet(orders_path)
        
        # Join and Aggregate Requirement
        top_spenders = orders_df.join(customers_df, "customer_id", "inner") \
            .groupBy("customer_id", "first_name", "last_name", "email") \
            .agg(F.sum("total_amount").alias("lifetime_spend"), F.count("order_id").alias("order_count")) \
            .orderBy(F.desc("lifetime_spend")) \
            .limit(limit)
            
        records = top_spenders.collect()
        results = [row.asDict() for row in records]
        
        return {"data": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
