"""Configuration for Search Service."""

import os
from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import SettingsConfigDict

from mtcg_common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    """Search Service settings."""

    model_config = SettingsConfigDict(
        env_prefix="SEARCH_",
        env_file=".env",
        extra="ignore",
    )

    # Database - reads from DATABASE_URL env var
    database_url: str = Field(
        default_factory=lambda: os.environ.get(
            "DATABASE_URL",
            "postgresql+asyncpg://__REDACTADO_URL_CON_CREDENCIAL_DE_MICROSERVICES_SEAR__@localhost:5432/mtcg"
        ),
        description="PostgreSQL connection URL with async driver",
    )

    # HTTP API override - reads from SEARCH_API_PORT env var
    api_port: int = Field(
        default_factory=lambda: int(os.environ.get("SEARCH_API_PORT", "8004")),
        description="Search service API port",
    )

    # API workers - reads from SEARCH_API_WORKERS env var
    api_workers: int = Field(
        default_factory=lambda: int(os.environ.get("SEARCH_API_WORKERS", "1")),
        description="Number of API workers",
    )

    # Search limits - reads from SEARCH_* env vars
    max_results_per_page: int = Field(
        default_factory=lambda: int(os.environ.get("SEARCH_MAX_RESULTS_PER_PAGE", "100")),
        description="Maximum results per page",
    )
    default_results_per_page: int = Field(
        default_factory=lambda: int(os.environ.get("SEARCH_DEFAULT_RESULTS_PER_PAGE", "50")),
        description="Default results per page",
    )
    max_search_length: int = Field(
        default_factory=lambda: int(os.environ.get("SEARCH_MAX_SEARCH_LENGTH", "200")),
        description="Maximum search query length",
    )

    # Service-specific
    service_name: str = "search-service"

    # Default tenant for MVP - reads from SEARCH_DEFAULT_TENANT_ID env var
    default_tenant_id: str = Field(
        default_factory=lambda: os.environ.get(
            "SEARCH_DEFAULT_TENANT_ID",
            "default"
        ),
        description="Default tenant ID (when X-Tenant-ID header is not provided)",
    )

    # Logging format - reads from SEARCH_LOG_FORMAT env var
    log_format: Literal["json", "text"] = Field(
        default_factory=lambda: os.environ.get("SEARCH_LOG_FORMAT", "json"),
        description="Log format (json or text)",
    )

    # Observability - reads from ENVIRONMENT env var
    environment: str = Field(
        default_factory=lambda: os.environ.get("ENVIRONMENT", "development"),
        description="Environment (development, staging, production)",
    )

    # HTTP Client - reads from SEARCH_HTTP_TIMEOUT env var
    http_timeout: int = Field(
        default_factory=lambda: int(os.environ.get("SEARCH_HTTP_TIMEOUT", "5")),
        description="HTTP request timeout in seconds",
    )

    def get_nats_client_id(self) -> str:
        """Get NATS client ID, generating if not set."""
        return super().get_nats_client_id(service_name="search")


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
