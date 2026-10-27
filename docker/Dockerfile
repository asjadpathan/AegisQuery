# Multi-stage Dockerfile for AegisQuery
# Stage 1: Dependency Builder
FROM python:3.11-slim AS builder

WORKDIR /build

# Install system build dependencies for compiling psycopg2 and C-extensions
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Install CPU-optimized PyTorch and pip wheels
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir --prefix=/install -r requirements.txt

# Download spaCy small English model in builder
RUN python -m pip install --prefix=/install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.7.1/en_core_web_sm-3.7.1-py3-none-any.whl || true

# ---------------------------------------------------------------------
# Stage 2: Minimal Production Runtime
FROM python:3.11-slim AS runtime

# Install libpq for PostgreSQL connectivity and curl for container health check
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Security: Create non-root system user and group (UID/GID 10001)
RUN groupadd -g 10001 aegisgroup && \
    useradd -u 10001 -g aegisgroup -s /bin/bash -m aegisuser

WORKDIR /app

# Copy installed Python packages from builder stage
COPY --from=builder /install /usr/local

# Copy application source code and configuration
COPY app/ app/
COPY config/ config/
COPY data/ data/
COPY models/ models/
COPY pyproject.toml .

# Create writable directory for local data caching if fallback is engaged
RUN mkdir -p /app/data /app/models /app/reports && \
    chown -R aegisuser:aegisgroup /app

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000 \
    APP_ENV=prod

# Run as unprivileged user
USER aegisuser

# Expose HTTP API port
EXPOSE 8000

# Container Healthcheck probe
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Production server start command
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
