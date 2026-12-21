FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . ingest/

# data/, experiments/, shared/ (src/shared) and tests/ are mounted by compose.yaml.
ENTRYPOINT ["python", "-m", "ingest.main"]
