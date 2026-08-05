# syntax=docker/dockerfile:1.7
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    BROKER_CATALOG_FILE=/app/catalog.yaml

WORKDIR /app

# Install deps first for layer caching.
COPY pyproject.toml /app/pyproject.toml
RUN pip install --no-cache-dir \
        "fastapi>=0.136" \
        "uvicorn[standard]>=0.34" \
        "pydantic>=2.11" \
        "redis>=5.2" \
        "pyyaml>=6.0"

COPY app /app/app
COPY worker /app/worker
COPY catalog.yaml /app/catalog.yaml
COPY scripts /app/scripts

RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 8000

# Single image; ROLE env selects entrypoint.
ENV ROLE=api
COPY <<'EOF' /usr/local/bin/broker-entrypoint
#!/bin/sh
set -eu
if [ "${ROLE:-api}" = "worker" ]; then
    exec python -m worker.main
else
    exec uvicorn app.main:app --host 0.0.0.0 --port 8000
fi
EOF
RUN chmod +x /usr/local/bin/broker-entrypoint

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD sh -c '[ "${ROLE:-api}" = "worker" ] || wget -qO- http://127.0.0.1:8000/healthz >/dev/null'

ENTRYPOINT ["/usr/local/bin/broker-entrypoint"]
