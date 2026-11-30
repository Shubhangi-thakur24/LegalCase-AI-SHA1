# LegalCase AI — Backend Containerfile
# Hardened, non-root production container with OCR and healthcheck
FROM python:3.11-slim

LABEL org.opencontainers.image.title="LegalCase AI Backend"
LABEL org.opencontainers.image.description="Explainable Bilingual Multi-Agent Legal Intelligence Platform"
LABEL maintainer="LegalCase AI Team"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PATH="/app/.local/bin:$PATH"

WORKDIR /app

# Install system dependencies for OCR, C extensions, and health probes
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    tesseract-ocr \
    tesseract-ocr-hin \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root system user and group
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -s /sbin/nologin -d /app appuser

# Install Python dependencies first for optimal Docker layer caching
COPY requirements.txt pyproject.toml ./
RUN pip install --upgrade pip setuptools wheel && \
    pip install -r requirements.txt

# Copy application source, alembic migration scripts, and entrypoint
COPY alembic.ini ./
COPY backend/ ./backend/
COPY backend/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# Create runtime storage directories with non-root ownership
RUN mkdir -p /app/storage /app/private_storage /app/data && \
    chown -R appuser:appgroup /app

# Switch to non-root user
USER appuser

EXPOSE 8000

# Container health probe
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health/live || exit 1

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
