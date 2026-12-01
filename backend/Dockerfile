# DokanEye backend (FastAPI). Built from the backend/ folder: docker compose --profile prod build
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 BACKEND_SNAPSHOT_DIR=/data/snapshots
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY dokaneye_api ./dokaneye_api
RUN useradd --create-home --uid 10001 app && mkdir -p /data/snapshots && chown app /data/snapshots
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/healthz', timeout=2)"
# --proxy-headers: the login limiter keys on the client IP, which only Nginx knows
CMD ["uvicorn", "--factory", "dokaneye_api.main:build", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
