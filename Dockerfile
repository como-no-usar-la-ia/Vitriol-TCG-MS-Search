# Multi-stage build for Search Service
FROM python:3.11-slim

WORKDIR /app

# Install runtime dependencies and build tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy shared packages source
COPY packages/mtcg-common/src/mtcg_common /app/mtcg_common/
COPY packages/events/src/mtcg_events /app/mtcg_events/

# Copy service source
COPY microservices/search/src/search_service /app/search_service/

# Copy pyproject.toml for dependencies
COPY microservices/search/pyproject.toml /tmp/pyproject.toml

# Install external dependencies only
RUN pip install --no-cache-dir fastapi uvicorn sqlalchemy asyncpg pydantic pydantic-settings click httpx prometheus-client structlog

# Set PYTHONPATH
ENV PYTHONPATH=/app

# Create non-root user
RUN useradd -m -u 1000 search && \
    chown -R search:search /app

USER search

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8005/health')"

# Default command
CMD ["python", "-m", "search_service.main", "serve"]
