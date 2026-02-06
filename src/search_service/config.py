"""Configuration for Search Service."""

from pydantic_settings import SettingsConfigDict

from mtcg_common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    """Search Service settings."""

    model_config = SettingsConfigDict(
        env_prefix="SEARCH_",
        env_file=".env",
        extra="ignore",
    )

    # Database - override with async driver
    database_url: str = "postgresql+asyncpg://__REDACTADO_URL_CON_CREDENCIAL_DE_MICROSERVICES_SEAR__@localhost:5432/mtcg"

    # Search limits
    max_results_per_page: int = 100
    default_results_per_page: int = 50
    max_search_length: int = 200

    # Service-specific
    service_name: str = "search-service"

    # Default tenant for MVP (when X-Tenant-ID header is not provided)
    default_tenant_id: str = "692d4aea-ccbd-4228-90f9-00b258e6e1af"  # "default" tenant

    # Observability
    environment: str = "development"


_settings: Settings | None = None


def get_settings() -> Settings:
    """Get settings singleton (initialized on first call)."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
