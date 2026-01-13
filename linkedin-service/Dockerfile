# Builder stage: install dependencies with build tools
FROM mirror.gcr.io/library/python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt

# Install dependencies into a separate prefix we can copy into the runtime image
RUN pip install --no-cache-dir --prefix=/install -r /app/requirements.txt


# Runtime stage: minimal image, non-root user, only runtime deps
FROM mirror.gcr.io/library/python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Copy python dependencies from builder stage
COPY --from=builder /install /usr/local

# Copy application source
COPY . /app

# Create non-root user, logs directory, and set permissions
RUN useradd -u 10001 -m appuser \
    && mkdir -p /app/logs \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

# HTTP healthcheck to /healthz using Python stdlib
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys;\n\
    resp=None\n\
    try:\n    resp=urllib.request.urlopen('http://localhost:8000/healthz',timeout=3)\n    sys.exit(0 if getattr(resp,'status',200)==200 else 1)\nexcept Exception:\n    sys.exit(1)" 

# Use Uvicorn for production (native async ASGI server)
ENTRYPOINT ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${WORKERS:-2}"]
CMD []
