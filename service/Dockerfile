FROM python:3.10-slim
WORKDIR /app

# Install java for PySpark
RUN apt-get update && \
    apt-get install -y default-jre && \
    apt-get clean

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ./service/app ./app

# Expose FastAPI port
EXPOSE 5000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "5000"]
