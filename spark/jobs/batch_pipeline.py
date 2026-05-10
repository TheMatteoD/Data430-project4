"""
Batch processing pipeline to convert raw JSON data to Parquet format
and perform a nightly aggregation.
"""
from pyspark.sql import SparkSession
from pyspark.sql.functions import sum, count
import os

def run_pipeline():
    spark = SparkSession.builder \
        .appName("BatchDataPipeline") \
        .master("local[*]") \
        .getOrCreate()
        
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    raw_dir = os.path.join(base_dir, "data", "raw")
    processed_dir = os.path.join(base_dir, "data", "processed")
    
    print("Reading raw data...")
    try:
        customers_df = spark.read.option("multiline", "true").json(os.path.join(raw_dir, "customers.json"))
        products_df = spark.read.option("multiline", "true").json(os.path.join(raw_dir, "products.json"))
        orders_df = spark.read.option("multiline", "true").json(os.path.join(raw_dir, "orders.json"))
    except Exception as e:
        print(f"Error reading raw data. Did you run generate_data.py first? {e}")
        return
    
    print("Writing Parquet files with partitioning...")
    customers_df.write.mode("overwrite").partitionBy("customer_type") \
        .parquet(os.path.join(processed_dir, "customers.parquet"))
        
    products_df.write.mode("overwrite").partitionBy("brand") \
        .parquet(os.path.join(processed_dir, "products.parquet"))
        
    orders_df.write.mode("overwrite").partitionBy("order_status") \
        .parquet(os.path.join(processed_dir, "orders.parquet"))
        
    print("Running nightly aggregation pipeline...")
    daily_summary = orders_df.groupBy("order_date").agg(
        sum("total_amount").alias("total_revenue"),
        count("order_id").alias("total_orders")
    )
        
    daily_summary.write.mode("overwrite") \
        .parquet(os.path.join(processed_dir, "daily_sales_summary.parquet"))
        
    print(f"Batch pipeline completed! Parquet files written to {processed_dir}")
    spark.stop()

if __name__ == "__main__":
    run_pipeline()
