"""Pydantic schemas for Search API.

Updated to match the actual database schema as of 2026-02-05.
"""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

# === Request Schemas ===


class SearchRequest(BaseModel):
    """Request to search catalog cards."""

    query: str = Field(..., min_length=1, max_length=200, description="Search query for card name")

    # Pagination
    page: int = Field(1, ge=1, description="Page number (1-indexed)")
    limit: int = Field(50, ge=1, le=100, description="Results per page")

    # Filters
    game_id: UUID | None = Field(None, description="Filter by game ID")
    set_code: str | None = Field(None, max_length=50, description="Filter by set code")
    rarity: str | None = Field(None, max_length=50, description="Filter by rarity")
    colors: list[str] | None = Field(
        None,
        description="Color filter: W,U,B,R,G,C (comma-separated)",
    )
    color_mode: str = Field(
        "include",
        pattern="^(exact|include|any)$",
        description="Color matching mode: exact, include, or any",
    )
    min_cmc: float | None = Field(None, ge=0, le=20, description="Minimum converted mana cost")
    max_cmc: float | None = Field(None, ge=0, le=20, description="Maximum converted mana cost")
    card_type: str | None = Field(None, max_length=100, description="Filter by card type")
    legal_in: list[str] | None = Field(None, description="Filter by format legality (e.g. ['standard', 'commander'])")

    @field_validator("colors", mode="before")
    @classmethod
    def parse_colors(cls, v: str | list[str] | None) -> list[str] | None:
        """Parse colors from comma-separated string."""
        if v is None:
            return None
        if isinstance(v, list):
            # Already parsed (e.g., from JSON)
            return v
        # Parse from comma-separated string
        colors = [c.strip().upper() for c in v.split(",")]
        valid_colors = {"W", "U", "B", "R", "G", "C"}
        for color in colors:
            if color not in valid_colors:
                raise ValueError(f"Invalid color: {color}. Valid colors: W,U,B,R,G,C")
        return colors if colors else None


class SuggestRequest(BaseModel):
    """Request for autocomplete suggestions."""

    query: str = Field(..., min_length=1, max_length=200, description="Search query")
    limit: int = Field(10, ge=1, le=50, description="Number of suggestions")
    game_id: UUID | None = Field(None, description="Filter by game ID")


# === Response Schemas ===


class CatalogItemResponse(BaseModel):
    """Single catalog item in search results.

    Matches the actual database schema:
    - canonical_name instead of name
    - oracle_text instead of oracle_name
    - colors, color_identity, power, toughness, loyalty come from attributes JSON
    - image_uri instead of image_uris
    """

    id: UUID
    game_id: UUID
    set_code: str
    set_name: str | None
    collector_number: str
    name: str  # This is canonical_name from the model
    rarity: str | None
    type_line: str | None
    oracle_text: str | None
    mana_cost: str | None
    cmc: float | None
    power: str | None
    toughness: str | None
    loyalty: str | None
    colors: list[str]
    color_identity: list[str]
    image_uri: str | None
    image_uri_small: str | None
    released_at: str | None
    is_reprint: bool
    is_digital: bool
    attributes: dict[str, Any]


class SearchResponse(BaseModel):
    """Response from catalog search."""

    items: list[dict]  # Direct dict from repository
    total: int = Field(..., description="Total matching items")
    page: int = Field(..., description="Current page number")
    limit: int = Field(..., description="Items per page")
    has_next: bool = Field(..., description="Whether there is a next page")
    query: str = Field(..., description="Original search query")


class SuggestionItem(BaseModel):
    """Single autocomplete suggestion."""

    id: UUID
    name: str
    set_code: str
    set_name: str | None = None
    image_uri: str | None


class SuggestResponse(BaseModel):
    """Response from autocomplete suggestion."""

    items: list[SuggestionItem]
    query: str


class SetInfo(BaseModel):
    """Information about a card set."""

    code: str
    card_count: int


class SetsResponse(BaseModel):
    """Response listing all available sets."""

    sets: list[dict]  # Updated to match test expectations


class RaritiesResponse(BaseModel):
    """Response listing all available rarities."""

    rarities: list[str]  # Updated to match test expectations


class CardTypesResponse(BaseModel):
    """Response listing all available card types."""

    types: list[str]  # Updated to match test expectations


# === Unique Names Search (for autocomplete without duplicates) ===


class UniqueNameItem(BaseModel):
    """A unique card name with print count."""

    name: str = Field(..., description="Canonical card name")
    print_count: int = Field(..., description="Number of different prints/sets")
    representative_id: str = Field(..., description="ID of a representative card (for preview)")
    representative_set: str | None = Field(None, description="Set code of representative card")
    image_uri: str | None = Field(None, description="Image URL of representative card")


class UniqueNamesResponse(BaseModel):
    """Response from unique names search."""

    items: list[UniqueNameItem]
    query: str
    total: int


# === Card Versions (all prints of a card) ===


class CardVersionItem(BaseModel):
    """A specific version/print of a card."""

    id: str = Field(..., description="Card UUID")
    set_code: str = Field(..., description="Set code (e.g., 'LEA', '2ED')")
    set_name: str | None = Field(None, description="Full set name")
    collector_number: str = Field(..., description="Card number in set")
    rarity: str | None = Field(None, description="Card rarity")
    released_at: str | None = Field(None, description="Release date (ISO format)")
    image_uri: str | None = Field(None, description="Card image URL")


class CardVersionsResponse(BaseModel):
    """Response with all versions of a card."""

    name: str = Field(..., description="Card name that was searched")
    total: int = Field(..., description="Total number of versions")
    versions: list[CardVersionItem]


# === Translated Name Search ===


class TranslatedNameResponse(BaseModel):
    """Response from translated name lookup.

    Returns catalog items whose printed name in the requested language
    matches the query. The 'name' field in each item is the English
    canonical name, which can be used for downstream catalog lookups.
    """

    items: list[dict]
    name: str = Field(..., description="Query name that was searched")
    lang: str = Field(..., description="Language code that was searched (es/fr/it/pt/de)")
    total: int = Field(..., description="Number of matches found")


# === Health Response ===


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    service: str
    version: str
    timestamp: str
