# E-Commerce Data API Gateway

## Project Overview

Demo link: https://www.dropbox.com/scl/fi/53j3ueq57z47bownrabn5/data430-project-demo.mp4?rlkey=35hbw6508jl3at41ba3mijwjq&st=9guht6ea&dl=0

This project is an example of an API Gateway that front-ends an Apache Spark backend. It acts as a middle layer processing concerns such as authentication, rate limiting, and logging using Envoy Proxy, before forwarding RESTful requests to a FastAPI backend. FastAPI interacts with a Spark cluster to query distributed `.parquet` data files.

## Architecture Description

The architecture is built with the following components orchestrated via Docker Compose:

- Envoy Proxy (API Gateway): The entry point for all requests. Handles TLS termination, rate limiting, authorization checks, and structured JSON logging.
- FastAPI Backend (REST API): The service that processes RESTful requests. Handles validation, custom exception formatting, and executes distributed queries against Parquet files via Apache Spark.
- Apache Spark: Processes the large-scale data quickly and efficiently.

## Setup Instructions

1. Ensure Docker and Docker Compose are installed on your machine.
2. From the root of the project, create a virtual environment, install requirements.txt, and run the data generation pipeline (optional as data is already generated):

```bash
python spark/jobs/generate_data.py
python spark/jobs/batch_pipeline.py
```

3. Start the entire stack using Docker Compose:

```bash
docker-compose up --build
```

4. The API will be available at https://localhost:8080. The Spark UI will be available at http://localhost:8081 (Master) and http://localhost:4040 (App).

## API Usage Examples

1. Get a Token

```bash
curl -k -i -X POST https://localhost:8080/api/v1/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "password"}'
```

2. Fetch Customers

```bash
curl -k -i -X GET "https://localhost:8080/api/v1/customers?limit=5" \
  -H "Authorization: Bearer <YOUR_ACCESS_TOKEN>"
```

3. Fetch Top Spenders Report

```bash
curl -k -i -X GET "https://localhost:8080/api/v1/reports/customer-spend?limit=10" \
  -H "Authorization: Bearer <YOUR_ACCESS_TOKEN>"
```
