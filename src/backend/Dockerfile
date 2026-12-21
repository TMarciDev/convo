FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . backend/

# data/, experiments/, shared/ (src/shared) and tests/ are mounted by compose.yaml.

EXPOSE 8000 8001
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
