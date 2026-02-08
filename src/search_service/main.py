"""CLI entry point and FastAPI app for Search Service."""

import click
import uvicorn
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from search_service.config import get_settings
from mtcg_common.logging import configure_logging, get_logger
from mtcg_common.metrics import (
    PrometheusASGIMiddleware,
    init_metrics,
    metrics_endpoint,
)

settings = get_settings()

# Configure structured logging
configure_logging(
    service_name="search-service",
    environment=settings.environment if hasattr(settings, "environment") else "development",
    log_level=settings.log_level,
    json_format=settings.log_format == "json",
)

logger = get_logger(__name__)


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """Search Service - Card catalog search with fuzzy matching."""
    pass


@cli.command()
@click.option("--host", default="0.0.0.0", help="Host to bind to")
@click.option("--port", default=8004, type=int, help="Port to bind to")
@click.option("--reload", is_flag=True, help="Enable auto-reload")
def serve(host: str, port: int, reload: bool):
    """Start HTTP API server."""
    logger.info(
        "Starting Search Service HTTP server",
        host=host or settings.api_host,
        port=port or settings.api_port,
    )
    uvicorn.run(
        "search_service.main:app",
        host=host or settings.api_host,
        port=port or settings.api_port,
        reload=reload,
    )


@cli.command()
@click.argument("query")
@click.option("--limit", default=10, help="Number of results")
@click.option("--set", "set_id", help="Filter by set code")
@click.option("--rarity", help="Filter by rarity")
@click.option("--colors", help="Filter by colors (W,U,B,R,G,C)")
def search(query: str, limit: int, set_id: str | None, rarity: str | None, colors: str | None):
    """Search catalog cards from CLI."""
    import asyncio
    from search_service.database import get_session
    from search_service.db.repository import CatalogSearchRepository, SearchFilter

    async def do_search():
        colors_list = None
        if colors:
            colors_list = [c.strip().upper() for c in colors.split(",")]

        filters = SearchFilter(
            set_code=set_id,  # CLI uses set_id, model uses set_code
            rarity=rarity,
            colors=colors_list,
        )

        async with get_session() as session:
            repo = CatalogSearchRepository()
            result = await repo.search(
                session=session,
                query=query,
                filters=filters,
                page=1,
                limit=limit,
            )

            click.echo(f"Found {result.total} results:")
            for item in result.items:
                set_display = item.get('set_name') or item['set_code']
                click.echo(f"  - {item['name']} ({set_display}) - {item['rarity']}")

    asyncio.run(do_search())


@cli.command()
def health():
    """Check service health."""
    import httpx

    url = f"http://{settings.api_host}:{settings.api_port}/health"

    try:
        response = httpx.get(url, timeout=settings.http_timeout)
        click.echo(response.json())
    except Exception as e:
        click.echo(f"Health check failed: {e}", err=True)
        raise click.Abort()


# FastAPI app
@asynccontextmanager
async def lifespan(app):
    """Manage application lifespan."""
    # Startup
    from search_service.database import init_db
    logger.info("Starting Search Service...")
    init_db()

    # Initialize metrics
    init_metrics(
        service_name="search-service",
        service_version="0.1.0",
        environment=settings.environment if hasattr(settings, "environment") else "development",
    )
    logger.info("Database initialized")

    yield

    # Shutdown
    from search_service.database import close_db
    logger.info("Shutting down Search Service...")
    await close_db()


def create_app():
    """Create FastAPI application."""
    from fastapi import FastAPI
    from search_service.api.routes import router, health_router

    app = FastAPI(
        title="Search Service",
        description="Card catalog search with fuzzy matching and filters",
        version="0.1.0",
        lifespan=lifespan,
    )

    # Prometheus metrics middleware (must be first)
    app.add_middleware(PrometheusASGIMiddleware, app_name="search-service")

    # Include health router without prefix (for /health endpoint)
    app.include_router(health_router)
    # Include search router with /search prefix
    app.include_router(router)

    @app.get("/metrics")
    async def metrics():
        """Metrics endpoint for observability."""
        return await metrics_endpoint()

    @app.get("/")
    async def root():
        """Root endpoint."""
        return {
            "service": "search-service",
            "version": "0.1.0",
            "status": "running",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    return app


app = create_app()


if __name__ == "__main__":
    cli()
