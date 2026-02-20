"""SQLAlchemy read-only models for Search Service.

This model reflects the actual database schema of catalog_item table.
"""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import BigInteger, Boolean, Date, Index, Integer, String, Text, Numeric
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


class CatalogItem(Base):
    """Catalog item table - owned by Catalog Service (read-only for Search).

    This model matches the actual database schema as of 2026-02-05.
    """

    __tablename__ = "catalog_item"

    # Primary key
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)

    # Game and set
    game_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    set_code: Mapped[str] = mapped_column(String(20), nullable=False)
    set_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    collector_number: Mapped[str] = mapped_column(String(20), nullable=False)

    # Card identity
    canonical_name: Mapped[str] = mapped_column(String(300), nullable=False)

    # Card details
    rarity: Mapped[str | None] = mapped_column(String(20), nullable=True)
    type_line: Mapped[str | None] = mapped_column(String(300), nullable=True)
    oracle_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Mana
    mana_cost: Mapped[str | None] = mapped_column(String(100), nullable=True)
    cmc: Mapped[float] = mapped_column(Numeric(10, 2), nullable=True)

    # Attributes (JSONB with power, toughness, loyalty, etc.)
    attributes: Mapped[dict] = mapped_column(JSONB, nullable=False, default=lambda: {})

    # Images
    image_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_uri_small: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Release info
    released_at: Mapped[datetime | None] = mapped_column(Date, nullable=True)

    # Prices (stored as integers in cents/eurocents)
    price_usd: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    price_usd_foil: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    price_eur: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    # Flags
    is_reprint: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_digital: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        nullable=False, default=utc_now
    )

    # Explicit indexes matching DB schema
    __table_args__ = (
        Index("idx_catalog_item_game", "game_id"),
        Index("idx_catalog_item_name", "canonical_name"),
        Index("idx_catalog_item_set", "set_code"),
    )

    # Helper methods to extract values from attributes JSON
    def get_power(self) -> str | None:
        """Get power from attributes."""
        return self.attributes.get("power")

    def get_toughness(self) -> str | None:
        """Get toughness from attributes."""
        return self.attributes.get("toughness")

    def get_loyalty(self) -> str | None:
        """Get loyalty from attributes."""
        return self.attributes.get("loyalty")

    def get_colors(self) -> list[str]:
        """Get colors from attributes."""
        colors = self.attributes.get("colors")
        if isinstance(colors, list):
            return colors
        return []

    def get_color_identity(self) -> list[str]:
        """Get color_identity from attributes."""
        color_identity = self.attributes.get("color_identity")
        if isinstance(color_identity, list):
            return color_identity
        return []

    def to_dict(self) -> dict:
        """Convert to dictionary for API responses."""
        return {
            "id": str(self.id),
            "game_id": str(self.game_id),
            "set_code": self.set_code,
            "set_name": self.set_name,
            "collector_number": self.collector_number,
            "name": self.canonical_name,
            "rarity": self.rarity,
            "type_line": self.type_line,
            "oracle_text": self.oracle_text,
            "mana_cost": self.mana_cost,
            "cmc": float(self.cmc) if self.cmc is not None else None,
            "power": self.get_power(),
            "toughness": self.get_toughness(),
            "loyalty": self.get_loyalty(),
            "colors": self.get_colors(),
            "color_identity": self.get_color_identity(),
            "image_uri": self.image_uri,
            "image_uri_small": self.image_uri_small,
            "released_at": self.released_at.isoformat() if self.released_at else None,
            "price_usd": self.price_usd,
            "price_usd_foil": self.price_usd_foil,
            "price_eur": self.price_eur,
            "is_reprint": self.is_reprint,
            "is_digital": self.is_digital,
            "attributes": self.attributes,
        }
