FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . frontend/

# Streamlit reads .streamlit/config.toml from the working directory; the imports are rooted at /app.
WORKDIR /app/frontend
ENV PYTHONPATH=/app
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address", "0.0.0.0", "--server.port", "8501"]
