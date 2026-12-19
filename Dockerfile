# PayFlow Distributed Systems Lab — zero-dependency Python, stdlib only.
# No secrets are baked into this image (standing rule): configuration
# arrives via environment variables at run time, and the database
# (which contains API-key hashes) lives on a volume, never in a layer.
FROM python:3.12-slim

# Non-root runtime user; /data holds the SQLite file on a volume.
RUN useradd --system --create-home --uid 10001 payflow \
    && mkdir -p /data && chown payflow:payflow /data

WORKDIR /app
COPY app/ ./app/
COPY README.md LICENSE ./

USER payflow
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PAYFLOW_HOST=0.0.0.0 \
    PAYFLOW_PORT=8000 \
    PAYFLOW_DB_PATH=/data/payflow.db

EXPOSE 8000
VOLUME ["/data"]

# Liveness only (leak-free by design); readiness is /ready.
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1

CMD ["python3", "-m", "app"]
