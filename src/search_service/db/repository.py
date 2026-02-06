"""Repository for catalog search operations."""

import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import and_, func, or_, select, cast, JSON, literal_column, text
from sqlalchemy.ext.asyncio import AsyncSession

from search_service.db.models import CatalogItem


logger = logging.getLogger(__name__)


@dataclass
class SearchFilter:
    """Search filter parameters."""
    game_id: UUID | None = None
    set_code: str | None = None
    rarity: str | None = None
    colors: list[str] | None = None
    color_identity: str | None = None  # "exact", "include", "any"
    min_cmc: float | None = None
    max_cmc: float | None = None
    min_price: float | None = None  # Minimum price in USD (dollars, not cents)
    max_price: float | None = None  # Maximum price in USD (dollars, not cents)
    card_type: str | None = None  # "Creature", "Instant", etc.


@dataclass
class SearchResult:
    """Search result with pagination."""
    items: list[dict]
    total: int
    page: int
    limit: int
    has_next: bool


@dataclass
class SearchSuggestion:
    """Autocomplete suggestion."""
    id: UUID
    name: str
    set_code: str
    set_name: str | None
    image_uri: str | None


class CatalogSearchRepository:
    """Repository for catalog search queries.

    This repository works with the updated CatalogItem model that matches
    the actual database schema as of 2026-02-05.
    """

    async def search(
        self,
        session: AsyncSession,
        query: str,
        filters: SearchFilter | None = None,
        page: int = 1,
        limit: int = 50,
    ) -> SearchResult:
        """
        Search catalog items with fuzzy matching and filters.

        Uses ILIKE for text search on canonical_name, oracle_text, and type_line.
        """
        if filters is None:
            filters = SearchFilter()

        # Build base query
        stmt = select(CatalogItem)

        # Apply text search (ILIKE matching)
        if query:
            search_pattern = f"%{query}%"
            search_conditions = [
                CatalogItem.canonical_name.ilike(search_pattern),
                CatalogItem.oracle_text.ilike(search_pattern),
                CatalogItem.type_line.ilike(search_pattern),
            ]
            stmt = stmt.where(or_(*search_conditions))

        # Apply filters
        conditions = []

        if filters.game_id:
            conditions.append(CatalogItem.game_id == filters.game_id)

        if filters.set_code:
            conditions.append(CatalogItem.set_code == filters.set_code)

        if filters.rarity:
            conditions.append(CatalogItem.rarity == filters.rarity)

        if filters.card_type:
            conditions.append(CatalogItem.type_line.ilike(f"%{filters.card_type}%"))

        if filters.min_cmc is not None:
            conditions.append(CatalogItem.cmc >= filters.min_cmc)

        if filters.max_cmc is not None:
            conditions.append(CatalogItem.cmc <= filters.max_cmc)

        if filters.min_price is not None:
            # Price is stored in cents, filter is in dollars
            conditions.append(CatalogItem.price_usd >= int(filters.min_price * 100))

        if filters.max_price is not None:
            # Price is stored in cents, filter is in dollars
            conditions.append(CatalogItem.price_usd <= int(filters.max_price * 100))

        if conditions:
            stmt = stmt.where(and_(*conditions))

        # Apply color filter using JSONB attributes
        if filters.colors:
            stmt = self._apply_color_filter(stmt, filters.colors, filters.color_identity or "include")

        # Get total count - use a simpler approach that works with complex queries
        count_stmt = select(func.count()).select_from(CatalogItem)
        # Apply the same filters to the count query
        if query:
            search_pattern = f"%{query}%"
            search_conditions = [
                CatalogItem.canonical_name.ilike(search_pattern),
                CatalogItem.oracle_text.ilike(search_pattern),
                CatalogItem.type_line.ilike(search_pattern),
            ]
            count_stmt = count_stmt.where(or_(*search_conditions))

        count_conditions = []
        if filters.game_id:
            count_conditions.append(CatalogItem.game_id == filters.game_id)
        if filters.set_code:
            count_conditions.append(CatalogItem.set_code == filters.set_code)
        if filters.rarity:
            count_conditions.append(CatalogItem.rarity == filters.rarity)
        if filters.card_type:
            count_conditions.append(CatalogItem.type_line.ilike(f"%{filters.card_type}%"))
        if filters.min_cmc is not None:
            count_conditions.append(CatalogItem.cmc >= filters.min_cmc)
        if filters.max_cmc is not None:
            count_conditions.append(CatalogItem.cmc <= filters.max_cmc)

        if filters.min_price is not None:
            # Price is stored in cents, filter is in dollars
            count_conditions.append(CatalogItem.price_usd >= int(filters.min_price * 100))

        if filters.max_price is not None:
            # Price is stored in cents, filter is in dollars
            count_conditions.append(CatalogItem.price_usd <= int(filters.max_price * 100))

        if count_conditions:
            count_stmt = count_stmt.where(and_(*count_conditions))

        # Apply color filter to count query as well
        if filters.colors:
            count_stmt = self._apply_color_filter(count_stmt, filters.colors, filters.color_identity or "include")

        total_result = await session.execute(count_stmt)
        total = total_result.scalar() or 0

        # Apply pagination
        offset = (page - 1) * limit
        stmt = stmt.order_by(CatalogItem.canonical_name).offset(offset).limit(limit)

        # Execute query
        result = await session.execute(stmt)
        items = [row.to_dict() for row in result.scalars().all()]

        return SearchResult(
            items=items,
            total=total,
            page=page,
            limit=limit,
            has_next=offset + limit < total,
        )

    def _apply_color_filter(self, stmt, colors: list[str], mode: str):
        """Apply color filter using attributes JSONB column.

        Colors are stored in attributes["colors"] as a list like ["U", "B"].
        Uses PostgreSQL's ? operator to check if element exists in JSONB array.
        """
        # Build color conditions based on mode
        if mode == "any":
            # For "any" mode, use OR - card must have AT LEAST ONE of these colors
            color_conditions = []
            for color in colors:
                # Use text() with PostgreSQL's ? operator
                # attributes->'colors' ? 'R' checks if 'R' exists in the array
                color_conditions.append(
                    text("catalog_item.attributes->'colors' ? :color").bindparams(color=color.upper())
                )
            if color_conditions:
                # Use OR for any mode
                stmt = stmt.where(or_(*color_conditions))
        else:  # "exact" or "include"
            # For "exact" and "include", use AND - card must have ALL these colors
            for color in colors:
                stmt = stmt.where(
                    text("catalog_item.attributes->'colors' ? :color").bindparams(color=color.upper())
                )

            # For exact mode, also ensure the colors array has exactly the same length
            if mode == "exact":
                # Use jsonb_array_length to check exact match
                stmt = stmt.where(
                    func.jsonb_array_length(CatalogItem.attributes["colors"]) == len(colors)
                )

        return stmt

    async def get_by_id(self, session: AsyncSession, item_id: UUID) -> dict | None:
        """Get catalog item by ID."""
        stmt = select(CatalogItem).where(CatalogItem.id == item_id)
        result = await session.execute(stmt)
        item = result.scalar_one_or_none()
        return item.to_dict() if item else None

    async def suggest(
        self,
        session: AsyncSession,
        query: str,
        limit: int = 10,
        game_id: UUID | None = None,
    ) -> list[SearchSuggestion]:
        """
        Get autocomplete suggestions based on query.

        Returns top matching cards with basic info for dropdowns.
        """
        search_pattern = f"%{query}%"

        stmt = select(CatalogItem).where(
            or_(
                CatalogItem.canonical_name.ilike(search_pattern),
                CatalogItem.oracle_text.ilike(search_pattern),
            )
        )

        if game_id:
            stmt = stmt.where(CatalogItem.game_id == game_id)

        stmt = stmt.order_by(CatalogItem.canonical_name).limit(limit)

        result = await session.execute(stmt)
        suggestions = []

        for item in result.scalars().all():
            suggestions.append(SearchSuggestion(
                id=item.id,
                name=item.canonical_name,
                set_code=item.set_code,
                set_name=item.set_name,
                image_uri=item.image_uri_small or item.image_uri,
            ))

        return suggestions

    async def get_sets(self, session: AsyncSession, game_id: UUID | None = None) -> list[dict]:
        """Get all unique sets with card counts."""
        stmt = select(
            CatalogItem.set_code,
            func.count().label("card_count"),
        ).group_by(
            CatalogItem.set_code,
        )

        if game_id:
            stmt = stmt.where(CatalogItem.game_id == game_id)

        stmt = stmt.order_by(CatalogItem.set_code)

        result = await session.execute(stmt)
        return [
            {
                "set_id": row.set_code,
                "card_count": row.card_count,
            }
            for row in result.all()
        ]

    async def get_rarities(self, session: AsyncSession, game_id: UUID | None = None) -> list[str]:
        """Get all unique rarity values."""
        stmt = select(CatalogItem.rarity).distinct().where(
            CatalogItem.rarity.isnot(None)
        ).order_by(CatalogItem.rarity)

        if game_id:
            stmt = stmt.where(CatalogItem.game_id == game_id)

        result = await session.execute(stmt)
        # scalars() returns the values directly, not Row objects
        return result.scalars().all()

    async def get_card_types(self, session: AsyncSession, game_id: UUID | None = None) -> list[str]:
        """Get unique card types (Creature, Instant, etc.).

        Parses type_line to extract main card types.
        """
        stmt = select(CatalogItem.type_line).distinct().where(
            CatalogItem.type_line.isnot(None)
        )

        if game_id:
            stmt = stmt.where(CatalogItem.game_id == game_id)

        result = await session.execute(stmt)
        types_set = set()

        for type_line in result.scalars().all():
            if type_line:
                # Extract types (first word(s) before "—")
                if "—" in type_line:
                    main_types = type_line.split("—")[0].strip()
                else:
                    main_types = type_line.strip()

                # Split by " // " for double-faced cards and by space
                for part in main_types.split(" // "):
                    # Extract main type (Creature, Instant, etc.)
                    words = part.strip().split()
                    if words:
                        # Take first word as main type
                        main_type = words[0].strip()
                        if main_type and main_type not in types_set:
                            types_set.add(main_type)

        return sorted(list(types_set))
