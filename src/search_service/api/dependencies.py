"""FastAPI dependencies for Search Service."""

import logging
from collections.abc import AsyncGenerator
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def validate_internal_token(
    x_internal_token: Annotated[
        str | None,
        Header(alias="X-Internal-Token", description="Internal API token for BFF authentication"),
    ] = None,
) -> None:
    """Validar que el request provenga del BFF (internal token)."""
    from search_service.config import get_settings
    settings = get_settings()
    if not settings.internal_api_secret:
        return  # Dev mode: sin validación
    if x_internal_token != settings.internal_api_secret:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid internal token")


async def get_tenant_id(
    x_tenant_id: Annotated[
        str | None,
        Header(alias="X-Tenant-ID", description="Tenant UUID for multi-tenancy"),
    ] = None,
    _internal: None = Depends(validate_internal_token),
) -> UUID:
    """
    Get tenant_id from request header.

    For Stage 1 MVP, we use a default tenant if not provided.
    In production, this would validate the tenant exists.
    """
    from search_service.config import get_settings

    settings = get_settings()

    if x_tenant_id is None:
        # Use default tenant for MVP
        try:
            return UUID(settings.default_tenant_id)
        except ValueError:
            # Derive deterministic UUID from non-UUID tenant ID string
            import uuid as uuid_module
            return uuid_module.uuid5(
                uuid_module.NAMESPACE_DNS,
                f"{settings.default_tenant_id}.tenant.mtcg.local"
            )

    try:
        return UUID(x_tenant_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid X-Tenant-ID header. Must be a valid UUID.",
        ) from None


async def get_user_id(
    x_user_id: Annotated[
        str,
        Header(alias="X-User-ID", description="User ID for ownership tracking"),
    ],
) -> str:
    """Get user_id from request header."""
    if not x_user_id or not x_user_id.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-User-ID header is required",
        )
    return x_user_id


async def get_correlation_id(
    x_correlation_id: Annotated[
        str | None,
        Header(alias="X-Correlation-ID", description="Correlation ID for tracing"),
    ] = None,
) -> str:
    """
    Get correlation_id from request header.

    If not provided, generates a new UUID for tracing.
    """
    if x_correlation_id:
        return x_correlation_id

    # Generate new correlation ID if not provided
    from uuid import uuid4
    return str(uuid4())


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Get database session for this request."""
    from search_service.database import get_session

    async with get_session() as session:
        yield session


# Type aliases for dependency injection
TenantIdDep = Annotated[UUID, Depends(get_tenant_id)]
UserIdDep = Annotated[str, Depends(get_user_id)]
CorrelationIdDep = Annotated[str, Depends(get_correlation_id)]
DbSessionDep = Annotated[AsyncSession, Depends(get_db_session)]
