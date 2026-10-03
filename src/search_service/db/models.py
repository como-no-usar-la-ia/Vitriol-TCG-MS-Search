"""SQLAlchemy read-only models for Search Service.

This service imports shared models from mtcg_common for catalog data.
Only Search-specific models are defined here.
"""


# Import shared catalog models from mtcg_common
# These are re-exported for convenience and backward compatibility
from mtcg_common.db.catalog import (
    CatalogItem,
    Game,
    GameFormat,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for Search-specific models."""

    pass


# Re-export shared models for backward compatibility
# Services importing from search_service.db.models will still work
__all__ = [
    "Base",
    "CatalogItem",
    "Game",
    "GameFormat",
]
