FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY ingest/ ingest/
COPY tests/ tests/

# data/ and experiments/ are mounted by compose.yaml.
ENTRYPOINT ["python", "-m", "ingest.main"]
