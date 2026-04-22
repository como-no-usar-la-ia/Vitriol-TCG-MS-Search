"""Repository for catalog search operations."""

import logging
import re
from dataclasses import dataclass
from itertools import product
from uuid import UUID

from sqlalchemy import and_, func, or_, select, cast, JSON, literal_column, text
from sqlalchemy.ext.asyncio import AsyncSession

from search_service.db.models import CatalogItem


logger = logging.getLogger(__name__)


def _generate_ocr_variants(name: str) -> list[str]:
    """Generate variants of a card name to handle common OCR errors.

    OCR often misreads accented characters as their unaccented equivalents:
    - ñ → n, Ñ → N
    - á/à/â → a, é/è/ê → e, etc.

    Returns variants in priority order:
    1. Simple n→ñ substitutions only (most likely OCR error)
    2. Full accent combinations (fallback)

    Args:
        name: Original card name from OCR (e.g., "Mecarana protectora")

    Returns:
        List of variants (e.g., ["Mecaraña protectora", ...])
    """
    variants = []

    # Priority 1: Simple n→ñ substitutions only (most common OCR error for Spanish)
    n_positions = [i for i, c in enumerate(name) if c in ('n', 'N')]
    if n_positions:
        for combo in product(*[(['n', 'ñ'] if c == 'n' else ['N', 'Ñ']) for c in [name[i] for i in n_positions]]):
            name_list = list(name)
            for pos, char in zip(n_positions, combo):
                name_list[pos] = char
            variant = ''.join(name_list)
            if variant != name:
                variants.append(variant)

    # Priority 2: Full accent substitutions (but limited)
    # Common OCR substitutions: unaccented → possible accented versions
    substitutions = {
        'n': ['ñ'],
        'N': ['Ñ'],
        'a': ['á', 'à', 'â', 'ã'],
        'A': ['Á', 'À', 'Â', 'Ã'],
        'e': ['é', 'è', 'ê'],
        'E': ['É', 'È', 'Ê'],
        'i': ['í', 'ì', 'î'],
        'I': ['Í', 'Ì', 'Î'],
        'o': ['ó', 'ò', 'ô', 'õ'],
        'O': ['Ó', 'Ò', 'Ô', 'Õ'],
        'u': ['ú', 'ù', 'û', 'ü'],
        'U': ['Ú', 'Ù', 'Û', 'Ü'],
    }

    # Find positions of characters that have substitutions
    positions = []
    chars_at_pos = []
    for i, char in enumerate(name):
        if char in substitutions:
            positions.append(i)
            chars_at_pos.append(substitutions[char])

    if positions:
        # Limit combinations to prevent explosion
        max_variants = 30
        count = 0
        for combo in product(*chars_at_pos):
            if count >= max_variants:
                break
            name_list = list(name)
            for pos, char in zip(positions, combo):
                name_list[pos] = char
            variant = ''.join(name_list)
            if variant != name and variant not in variants:
                variants.append(variant)
                count += 1

    return variants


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
    card_type: str | None = None  # "Creature", "Instant", etc.
    legal_in: list[str] | None = None  # Formatos donde la carta es legal/restricted (["standard", "commander"])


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
        Search catalog items with hybrid matching strategy:

        1. Prefix search (name starts with query) - highest relevance
        2. If < 5 results, expand to ranked search with CASE scoring

        This provides fast, relevant results while maintaining flexibility.
        """
        if filters is None:
            filters = SearchFilter()

        if not query:
            return await self._execute_search(
                session=session, query="", filters=filters, page=page, limit=limit
            )

        # Step 1: Try prefix search first (fastest and most relevant)
        prefix_result = await self._execute_search(
            session=session,
            query=query,
            filters=filters,
            page=page,
            limit=limit,
            search_mode="prefix",
        )

        # If we have enough results with prefix search, return them
        if prefix_result.total >= 5:
            return prefix_result

        # Step 2: Not enough results, use ranked search with relevance scoring
        return await self._execute_search(
            session=session,
            query=query,
            filters=filters,
            page=page,
            limit=limit,
            search_mode="ranked",
        )

    async def _execute_search(
        self,
        session: AsyncSession,
        query: str,
        filters: SearchFilter,
        page: int,
        limit: int,
        search_mode: str = "prefix",
    ) -> SearchResult:
        """
        Execute the actual search query with the specified mode.

        Modes:
        - "prefix": Only matches at start of canonical_name (fastest, most relevant)
        - "ranked": Matches anywhere with relevance scoring
        - None: No text filtering (for filtered searches without query)
        """

        # Build base query
        from sqlalchemy import case
        stmt = select(CatalogItem)

        # Apply text search based on mode
        if query and search_mode == "prefix":
            # Prefix search: only matches at START of canonical_name
            # This is the fastest and most relevant for autocomplete
            stmt = stmt.where(CatalogItem.canonical_name.ilike(f"{query}%"))

        elif query and search_mode == "ranked":
            # Ranked search: use CASE WHEN for relevance scoring
            # Note: SQLAlchemy's ilike() handles special characters safely, no manual escape needed

            relevance_case = case(
                # 1. Exact match (best)
                (func.lower(CatalogItem.canonical_name) == func.lower(query), 100),
                # 2. Starts with query (very good)
                (CatalogItem.canonical_name.ilike(f"{query}%"), 90),
                # 3. Query as whole word at start (e.g., "bolt" in "Lightning Bolt")
                (CatalogItem.canonical_name.ilike(f"{query} %"), 85),
                # 4. Contains query as whole word in middle
                (CatalogItem.canonical_name.ilike(f"% {query} %"), 80),
                # 5. Contains query as whole word at end
                (CatalogItem.canonical_name.ilike(f"% {query}"), 75),
                # 6. Query anywhere in name (acceptable)
                (CatalogItem.canonical_name.ilike(f"%{query}%"), 60),
                # 7. Query in oracle_text (less relevant)
                (CatalogItem.oracle_text.ilike(f"%{query}%"), 30),
                # 8. Query in type_line (least relevant)
                (CatalogItem.type_line.ilike(f"%{query}%"), 20),
                else_=10,
            ).label("relevance_score")

            # Add relevance column to query
            stmt = stmt.add_columns(relevance_case)

            # Search condition (same as before)
            search_pattern = f"%{query}%"
            search_conditions = [
                CatalogItem.canonical_name.ilike(search_pattern),
                CatalogItem.oracle_text.ilike(search_pattern),
                CatalogItem.type_line.ilike(search_pattern),
                CatalogItem.printed_name_es.ilike(search_pattern),
                CatalogItem.printed_name_fr.ilike(search_pattern),
                CatalogItem.printed_name_it.ilike(search_pattern),
                CatalogItem.printed_name_pt.ilike(search_pattern),
                CatalogItem.printed_name_de.ilike(search_pattern),
            ]
            stmt = stmt.where(or_(*search_conditions))

        # Apply filters
        conditions = []
        if filters.game_id:
            conditions.append(CatalogItem.game_id == filters.game_id)
        if filters.set_code:
            conditions.append(func.lower(CatalogItem.set_code) == filters.set_code.lower())
        if filters.rarity:
            conditions.append(CatalogItem.rarity == filters.rarity)
        if filters.card_type:
            conditions.append(CatalogItem.type_line.ilike(f"%{filters.card_type}%"))
        if filters.min_cmc is not None:
            conditions.append(CatalogItem.cmc >= filters.min_cmc)
        if filters.max_cmc is not None:
            conditions.append(CatalogItem.cmc <= filters.max_cmc)

        # Filtro por legalidad: carta debe ser legal o restricted en el formato solicitado
        if filters.legal_in:
            legality_conds = []
            for fmt in filters.legal_in:
                legality_conds.append(
                    or_(
                        CatalogItem.attributes["legalities"][fmt].astext == "legal",
                        CatalogItem.attributes["legalities"][fmt].astext == "restricted",
                    )
                )
            conditions.append(or_(*legality_conds))

        if conditions:
            stmt = stmt.where(and_(*conditions))

        # Apply color filter using JSONB attributes
        if filters.colors:
            stmt = self._apply_color_filter(stmt, filters.colors, filters.color_identity or "include")

        # Get total count
        count_stmt = select(func.count()).select_from(CatalogItem)
        if query and search_mode == "prefix":
            count_stmt = count_stmt.where(CatalogItem.canonical_name.ilike(f"{query}%"))
        elif query and search_mode == "ranked":
            search_pattern = f"%{query}%"
            search_conditions = [
                CatalogItem.canonical_name.ilike(search_pattern),
                CatalogItem.oracle_text.ilike(search_pattern),
                CatalogItem.type_line.ilike(search_pattern),
            ]
            count_stmt = count_stmt.where(or_(*search_conditions))

        # Apply same filters to count
        count_conditions = []
        if filters.game_id:
            count_conditions.append(CatalogItem.game_id == filters.game_id)
        if filters.set_code:
            count_conditions.append(func.lower(CatalogItem.set_code) == filters.set_code.lower())
        if filters.rarity:
            count_conditions.append(CatalogItem.rarity == filters.rarity)
        if filters.card_type:
            count_conditions.append(CatalogItem.type_line.ilike(f"%{filters.card_type}%"))
        if filters.min_cmc is not None:
            count_conditions.append(CatalogItem.cmc >= filters.min_cmc)
        if filters.max_cmc is not None:
            count_conditions.append(CatalogItem.cmc <= filters.max_cmc)

        # Filtro por legalidad (replicado del query principal)
        if filters.legal_in:
            legality_conds = []
            for fmt in filters.legal_in:
                legality_conds.append(
                    or_(
                        CatalogItem.attributes["legalities"][fmt].astext == "legal",
                        CatalogItem.attributes["legalities"][fmt].astext == "restricted",
                    )
                )
            count_conditions.append(or_(*legality_conds))

        if count_conditions:
            count_stmt = count_stmt.where(and_(*count_conditions))

        if filters.colors:
            count_stmt = self._apply_color_filter(count_stmt, filters.colors, filters.color_identity or "include")

        total_result = await session.execute(count_stmt)
        total = total_result.scalar() or 0

        # Apply pagination and ordering
        offset = (page - 1) * limit

        if search_mode == "ranked" and query:
            # For ranked mode, order by relevance score DESC, then by name
            stmt = stmt.order_by(text("relevance_score DESC"), CatalogItem.canonical_name)
        else:
            # For prefix mode or no query, order by name
            stmt = stmt.order_by(CatalogItem.canonical_name)

        stmt = stmt.offset(offset).limit(limit)

        # Execute query
        result = await session.execute(stmt)

        if search_mode == "ranked" and query:
            # When using add_columns, we get tuples of (CatalogItem, relevance_score)
            items = []
            for row in result.all():
                item, _score = row
                items.append(item.to_dict())
        else:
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
            # Para "any": OR lógico — la carta debe tener AL MENOS UNO de estos colores.
            # Cada condición usa un nombre de parámetro único (color_0, color_1…) para evitar
            # colisiones cuando SQLAlchemy compila múltiples text() con el mismo nombre.
            color_conditions = []
            for i, color in enumerate(colors):
                param_name = f"color_{i}"
                color_conditions.append(
                    text(f"catalog_item.attributes->'colors' ? :{param_name}").bindparams(
                        **{param_name: color.upper()}
                    )
                )
            if color_conditions:
                stmt = stmt.where(or_(*color_conditions))
        else:  # "exact" or "include"
            # Para "exact" e "include": AND lógico — la carta debe tener TODOS estos colores.
            # También se usan nombres únicos para evitar colisiones con múltiples colores.
            for i, color in enumerate(colors):
                param_name = f"color_{i}"
                stmt = stmt.where(
                    text(f"catalog_item.attributes->'colors' ? :{param_name}").bindparams(
                        **{param_name: color.upper()}
                    )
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
        # scalars() returns the values directly, not Row objects; filter out None
        return [r for r in result.scalars().all() if r is not None]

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

    async def search_unique_names(
        self,
        session: AsyncSession,
        query: str,
        limit: int = 20,
        game_id: UUID | None = None,
    ) -> list[dict]:
        """
        Search for unique card names (grouped by canonical_name).

        Returns names with:
        - name: The canonical card name
        - print_count: Number of different prints/sets
        - representative_id: ID of one card with this name (for image preview)
        - representative_set: Set code of the representative card

        This is useful for autocomplete where you want to show unique names
        and then let the user select which version/print to add.
        """
        query_normalized = query.strip()

        # Helper to execute the search
        async def _do_search(search_term: str) -> list[dict]:
            stmt = select(
                CatalogItem.canonical_name,
                func.count().over(partition_by=CatalogItem.canonical_name).label("print_count"),
                CatalogItem.id,
                CatalogItem.set_code,
                CatalogItem.image_uri,
            ).where(
                func.unaccent(func.lower(CatalogItem.canonical_name)).like(
                    func.concat(func.unaccent(search_term.lower()), "%")
                )
            )

            if game_id:
                stmt = stmt.where(CatalogItem.game_id == game_id)

            stmt = stmt.order_by(CatalogItem.canonical_name, CatalogItem.released_at.desc().nullslast())
            stmt = stmt.limit(limit * 10)

            result = await session.execute(stmt)

            seen_names = set()
            unique_cards = []

            for row in result.all():
                name = row.canonical_name
                if name not in seen_names:
                    seen_names.add(name)
                    unique_cards.append({
                        "name": name,
                        "print_count": row.print_count,
                        "representative_id": str(row.id),
                        "representative_set": row.set_code,
                        "image_uri": row.image_uri,
                    })
                    if len(unique_cards) >= limit:
                        break

            return unique_cards

        # Try exact prefix search first
        unique_cards = await _do_search(query_normalized)

        # If no results, try OCR variants (handles n→ñ, o→ó, etc.)
        if not unique_cards:
            variants = _generate_ocr_variants(query_normalized)
            logger.info(
                "No exact match for '%s' in names search, trying %d OCR variants",
                query_normalized, len(variants)
            )

            for variant in variants:
                if variant.lower() == query_normalized.lower():
                    continue

                unique_cards = await _do_search(variant)
                if unique_cards:
                    logger.info(
                        "Found names using OCR variant: '%s' -> '%s'",
                        query_normalized, variant
                    )
                    break

        return unique_cards

    async def get_card_versions(
        self,
        session: AsyncSession,
        name: str,
        game_id: UUID | None = None,
    ) -> list[dict]:
        """
        Get all versions/prints of a card by its canonical name.

        Returns a list of all cards with this name, including:
        - id: Card UUID
        - set_code: Set code (e.g., "LEA", "2ED")
        - set_name: Full set name
        - collector_number: Card number in set
        - rarity: Card rarity
        - released_at: Release date
        - image_uri: Card image URL
        """
        name_normalized = name.strip()

        # Try exact case-insensitive match first using lower() for proper Unicode handling
        stmt = select(CatalogItem).where(
            func.lower(CatalogItem.canonical_name) == name_normalized.lower()
        )

        if game_id:
            stmt = stmt.where(CatalogItem.game_id == game_id)

        stmt = stmt.order_by(
            CatalogItem.released_at.desc().nullslast(),
            CatalogItem.set_code
        )

        result = await session.execute(stmt)
        items = result.scalars().all()

        # If no exact match, try OCR variants (handles n→ñ, o→ó, etc.)
        if not items:
            variants = _generate_ocr_variants(name_normalized)
            logger.info(
                "No exact match for '%s', trying %d OCR variants",
                name_normalized, len(variants)
            )

            for variant in variants:
                if variant.lower() == name_normalized.lower():
                    continue  # Skip the original we already tried

                stmt = select(CatalogItem).where(
                    func.lower(CatalogItem.canonical_name) == variant.lower()
                )
                if game_id:
                    stmt = stmt.where(CatalogItem.game_id == game_id)
                stmt = stmt.order_by(
                    CatalogItem.released_at.desc().nullslast(),
                    CatalogItem.set_code
                )

                result = await session.execute(stmt)
                items = result.scalars().all()

                if items:
                    logger.info(
                        "Found match using OCR variant: '%s' -> '%s'",
                        name_normalized, variant
                    )
                    break

        versions = []
        for item in items:
            versions.append({
                "id": str(item.id),
                "set_code": item.set_code,
                "set_name": item.set_name,
                "collector_number": item.collector_number,
                "rarity": item.rarity,
                "released_at": item.released_at.isoformat() if item.released_at else None,
                "image_uri": item.image_uri,
            })

        return versions

    async def find_by_translated_name(
        self,
        session: AsyncSession,
        name: str,
        lang: str,
        game_id: UUID | None = None,
        limit: int = 10,
    ) -> list[dict]:
        """Find catalog items by their printed name in a specific language.

        Uses the printed_name_{lang} columns populated by import-translations.
        First tries exact match, then falls back to partial ILIKE.

        Args:
            session: Database session
            name: Printed card name in the target language (e.g., "Dragón de Shivan")
            lang: Language code: es, fr, it, pt, de
            game_id: Optional game filter
            limit: Maximum results to return

        Returns:
            List of matching card dicts (canonical_name in "name" key)
        """
        lang_col_map = {
            "es": CatalogItem.printed_name_es,
            "fr": CatalogItem.printed_name_fr,
            "it": CatalogItem.printed_name_it,
            "pt": CatalogItem.printed_name_pt,
            "de": CatalogItem.printed_name_de,
        }
        col = lang_col_map.get(lang)
        if col is None:
            return []

        name_normalized = name.strip()

        # Step 1: exact case-insensitive match
        stmt = select(CatalogItem).where(
            func.lower(col) == name_normalized.lower()
        )
        if game_id:
            stmt = stmt.where(CatalogItem.game_id == game_id)
        stmt = stmt.order_by(CatalogItem.released_at.desc().nullslast()).limit(limit)

        result = await session.execute(stmt)
        items = [item.to_dict() for item in result.scalars().all()]

        if items:
            return items

        # Step 2: partial match fallback
        stmt = select(CatalogItem).where(
            col.ilike(f"%{name_normalized}%")
        )
        if game_id:
            stmt = stmt.where(CatalogItem.game_id == game_id)
        stmt = stmt.order_by(CatalogItem.released_at.desc().nullslast()).limit(limit)

        result = await session.execute(stmt)
        return [item.to_dict() for item in result.scalars().all()]

    async def find_by_any_translated_name(
        self,
        session: AsyncSession,
        name: str,
        game_id: UUID | None = None,
        limit: int = 10,
    ) -> list[dict]:
        """Find catalog items by printed name across ALL supported languages.

        Useful when language detection fails (e.g., Spanish names without accents
        like "Tolsimir Sangrelobo"). Searches es, fr, it, pt, de columns at once.

        Returns:
            List of matching card dicts (canonical_name in "name" key)
        """
        name_normalized = name.strip()
        lang_cols = [
            CatalogItem.printed_name_es,
            CatalogItem.printed_name_fr,
            CatalogItem.printed_name_it,
            CatalogItem.printed_name_pt,
            CatalogItem.printed_name_de,
        ]

        # Step 1: exact case-insensitive + accent-insensitive match.
        # Uses unaccent() on both sides so OCR output that lost accents
        # (e.g. "Dragon de Shivan") still matches the stored form ("Dragón de Shivan").
        unaccent_name = func.unaccent(name_normalized.lower())
        exact_conds = [func.unaccent(func.lower(col)) == unaccent_name for col in lang_cols]
        stmt = select(CatalogItem).where(or_(*exact_conds))
        if game_id:
            stmt = stmt.where(CatalogItem.game_id == game_id)
        stmt = stmt.order_by(CatalogItem.released_at.desc().nullslast()).limit(limit)
        result = await session.execute(stmt)
        items = [item.to_dict() for item in result.scalars().all()]
        if items:
            return items

        # Step 2: partial accent-insensitive ILIKE fallback
        ilike_pattern = f"%{name_normalized}%"
        ilike_conds = [func.unaccent(col).ilike(func.unaccent(ilike_pattern)) for col in lang_cols]
        stmt = select(CatalogItem).where(or_(*ilike_conds))
        if game_id:
            stmt = stmt.where(CatalogItem.game_id == game_id)
        stmt = stmt.order_by(CatalogItem.released_at.desc().nullslast()).limit(limit)
        result = await session.execute(stmt)
        return [item.to_dict() for item in result.scalars().all()]

    async def find_by_set_and_number(
        self,
        session: AsyncSession,
        set_code: str,
        collector_number: str,
        game_id: UUID | None = None,
    ) -> dict | None:
        """Find a specific card by set code and collector number.

        This is the most precise way to identify a card, as the combination
        of set_code + collector_number is unique.

        Args:
            session: Database session
            set_code: Set code (e.g., "ONE", "BRO", "LAI-001")
            collector_number: Collector number (e.g., "123", "001")
            game_id: Optional game filter

        Returns:
            Card dict or None if not found
        """
        # Normalize set code to __REDACTADO_PASSWORDS__ for case-insensitive match
        set_code_normalized = set_code.lower().strip()

        stmt = select(CatalogItem).where(
            func.lower(CatalogItem.set_code) == set_code_normalized,
            CatalogItem.collector_number == collector_number,
        )

        if game_id:
            stmt = stmt.where(CatalogItem.game_id == game_id)

        result = await session.execute(stmt)
        item = result.scalar_one_or_none()

        return item.to_dict() if item else None
