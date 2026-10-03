# Search Service — deps instaladas desde pyproject.toml (única fuente de verdad).
# Lección VIT-63 (bff): la lista manual de pip divergía del pyproject y
# sqlalchemy sin [asyncio] crasheaba en prod con el CI-test verde.
FROM python:3.11-slim

# Defaults: docker-compose (context: project root). CI: --build-arg SVC=. --build-arg PKGS=vendor
ARG SVC=microservices/search
ARG PKGS=packages

WORKDIR /app

# Build tools (algunas wheels caen a sdist en slim)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Paquete compartido: lo mínimo para pip (pyproject + README + src)
COPY ${PKGS}/mtcg-common/pyproject.toml ${PKGS}/mtcg-common/README.md /tmp/vendor/mtcg-common/
COPY ${PKGS}/mtcg-common/src/ /tmp/vendor/mtcg-common/src/

# Servicio: pyproject + README + src
COPY ${SVC}/pyproject.toml ${SVC}/README.md /tmp/build/
COPY ${SVC}/src/ /tmp/build/src/

# mtcg-common primero: el requirement 'mtcg-common' del pyproject del servicio
# se resuelve contra la copia local, no contra el índice público.
RUN pip install --no-cache-dir /tmp/vendor/mtcg-common \
    && pip install --no-cache-dir /tmp/build \
    && rm -rf /tmp/vendor /tmp/build

# PYTHONPATH=/app: en dev, el compose monta los sources en /app (hot-reload)
ENV PYTHONPATH=/app

# Non-root user
RUN useradd -m -u 1000 search \
    && chown -R search:search /app

USER search

# Health check — liveness puro: no toca DB ni NATS
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8004/health')"

CMD ["python", "-m", "search_service.main", "serve"]
