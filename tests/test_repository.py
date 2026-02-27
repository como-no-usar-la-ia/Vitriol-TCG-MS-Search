"""Tests for CatalogSearchRepository."""

import pytest
from uuid import uuid4

from search_service.db.repository import CatalogSearchRepository, SearchFilter, SearchSuggestion


class TestCatalogSearchRepository:
    """Tests for CatalogSearchRepository."""

    @pytest.mark.asyncio
    async def test_search_basic(self, db_session, sample_catalog_items):
        """Test basic search by name."""
        repo = CatalogSearchRepository()
        result = await repo.search(
            session=db_session,
            query="Lightning",
            page=1,
            limit=10,
        )

        assert result.total == 1
        assert len(result.items) == 1
        assert result.items[0]["name"] == "Lightning Bolt"
        assert result.has_next is False

    @pytest.mark.asyncio
    async def test_search_fuzzy(self, db_session, sample_catalog_items):
        """Test fuzzy search."""
        repo = CatalogSearchRepository()
        result = await repo.search(
            session=db_session,
            query="Bolt",  # Partial match
            page=1,
            limit=10,
        )

        assert result.total == 1
        assert result.items[0]["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_search_no_results(self, db_session, sample_catalog_items):
        """Test search with no matching results."""
        repo = CatalogSearchRepository()
        result = await repo.search(
            session=db_session,
            query="NonExistentCard",
            page=1,
            limit=10,
        )

        assert result.total == 0
        assert len(result.items) == 0
        assert result.has_next is False

    @pytest.mark.asyncio
    async def test_search_by_type(self, db_session, sample_catalog_items):
        """Test search by card type."""
        repo = CatalogSearchRepository()
        result = await repo.search(
            session=db_session,
            query="Instant",
            page=1,
            limit=10,
        )

        # Should find Lightning Bolt, Counterspell, Giant Growth (all Instants)
        assert result.total == 3

    @pytest.mark.asyncio
    async def test_search_with_set_filter(self, db_session, sample_catalog_items):
        """Test search with set filter."""
        repo = CatalogSearchRepository()
        filters = SearchFilter(set_code="neo")
        result = await repo.search(
            session=db_session,
            query="",  # Empty query to get all
            filters=filters,
            page=1,
            limit=10,
        )

        assert result.total == 2  # Lightning Bolt, Black Lotus from NEO
        set_codes = {item["set_code"] for item in result.items}
        assert set_codes == {"neo"}

    @pytest.mark.asyncio
    async def test_search_with_rarity_filter(self, db_session, sample_catalog_items):
        """Test search with rarity filter."""
        repo = CatalogSearchRepository()
        filters = SearchFilter(rarity="common")
        result = await repo.search(
            session=db_session,
            query="",
            filters=filters,
            page=1,
            limit=10,
        )

        assert result.total == 2  # Lightning Bolt, Giant Growth
        for item in result.items:
            assert item["rarity"] == "common"

    @pytest.mark.asyncio
    async def test_search_with_cmc_filter(self, db_session, sample_catalog_items):
        """Test search with CMC filter."""
        repo = CatalogSearchRepository()
        filters = SearchFilter(min_cmc=1.0, max_cmc=1.5)
        result = await repo.search(
            session=db_session,
            query="",
            filters=filters,
            page=1,
            limit=10,
        )

        # Should find Lightning Bolt and Giant Growth (CMC=1)
        assert result.total == 2
        for item in result.items:
            assert 1.0 <= item["cmc"] <= 1.5

    @pytest.mark.asyncio
    async def test_search_color_exact(self, db_session, sample_catalog_items):
        """Test color filter with exact mode."""
        repo = CatalogSearchRepository()
        filters = SearchFilter(colors=["R"], color_identity="exact")
        result = await repo.search(
            session=db_session,
            query="",
            filters=filters,
            page=1,
            limit=10,
        )

        # Should find Lightning Bolt (only red)
        assert result.total == 1
        assert result.items[0]["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_search_color_include(self, db_session, sample_catalog_items):
        """Test color filter with include mode."""
        repo = CatalogSearchRepository()
        filters = SearchFilter(colors=["U"], color_identity="include")
        result = await repo.search(
            session=db_session,
            query="",
            filters=filters,
            page=1,
            limit=10,
        )

        # Should find Counterspell (contains U)
        assert result.total == 1

    @pytest.mark.asyncio
    async def test_search_pagination(self, db_session, sample_catalog_items):
        """Test pagination."""
        repo = CatalogSearchRepository()
        result_page1 = await repo.search(
            session=db_session,
            query="",
            page=1,
            limit=2,
        )

        assert len(result_page1.items) == 2
        assert result_page1.page == 1
        assert result_page1.limit == 2
        assert result_page1.has_next is True
        assert result_page1.total == 4

        result_page2 = await repo.search(
            session=db_session,
            query="",
            page=2,
            limit=2,
        )

        assert len(result_page2.items) == 2
        assert result_page2.has_next is False

    @pytest.mark.asyncio
    async def test_get_by_id(self, db_session, sample_catalog_items):
        """Test getting item by ID."""
        repo = CatalogSearchRepository()
        item_id = sample_catalog_items[0].id

        result = await repo.get_by_id(session=db_session, item_id=item_id)

        assert result is not None
        assert result["id"] == str(item_id)
        assert result["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(self, db_session):
        """Test getting non-existent item."""
        repo = CatalogSearchRepository()
        result = await repo.get_by_id(session=db_session, item_id=uuid4())
        assert result is None

    @pytest.mark.asyncio
    async def test_suggest(self, db_session, sample_catalog_items):
        """Test autocomplete suggestions."""
        repo = CatalogSearchRepository()
        suggestions = await repo.suggest(
            session=db_session,
            query="Lig",
            limit=10,
        )

        assert len(suggestions) >= 1
        assert any(s.name == "Lightning Bolt" for s in suggestions)

    @pytest.mark.asyncio
    async def test_suggest_with_limit(self, db_session, sample_catalog_items):
        """Test suggestions with limit."""
        repo = CatalogSearchRepository()
        suggestions = await repo.suggest(
            session=db_session,
            query="",  # Get all
            limit=2,
        )

        assert len(suggestions) == 2

    @pytest.mark.asyncio
    async def test_get_sets(self, db_session, sample_catalog_items):
        """Test getting all sets."""
        repo = CatalogSearchRepository()
        sets = await repo.get_sets(session=db_session)

        assert len(sets) == 2
        set_ids = {s["set_id"] for s in sets}
        assert set_ids == {"neo", "dmu"}

        # Check card counts
        neo_set = next(s for s in sets if s["set_id"] == "neo")
        assert neo_set["card_count"] == 2

    @pytest.mark.asyncio
    async def test_get_sets_with_game_filter(self, db_session, sample_catalog_items, sample_game_id):
        """Test getting sets filtered by game."""
        repo = CatalogSearchRepository()
        sets = await repo.get_sets(session=db_session, game_id=sample_game_id)

        assert len(sets) == 2

    @pytest.mark.asyncio
    async def test_get_rarities(self, db_session, sample_catalog_items):
        """Test getting all rarities."""
        repo = CatalogSearchRepository()
        rarities = await repo.get_rarities(session=db_session)

        assert len(rarities) == 3
        assert set(rarities) == {"common", "uncommon", "rare"}

    @pytest.mark.asyncio
    async def test_get_card_types(self, db_session, sample_catalog_items):
        """Test getting all card types."""
        repo = CatalogSearchRepository()
        types = await repo.get_card_types(session=db_session)

        assert "Instant" in types
        assert "Artifact" in types


class TestFindByTranslatedName:
    """Tests for CatalogSearchRepository.find_by_translated_name()."""

    @pytest.mark.asyncio
    async def test_exact_match_spanish(self, db_session, catalog_items_with_translations):
        """Exact Spanish name returns the correct canonical card."""
        repo = CatalogSearchRepository()
        results = await repo.find_by_translated_name(
            session=db_session,
            name="Rayo",
            lang="es",
        )

        assert len(results) == 1
        assert results[0]["name"] == "Lightning Bolt"
        assert results[0].get("printed_name_es") == "Rayo"

    @pytest.mark.asyncio
    async def test_exact_match_case_insensitive(self, db_session, catalog_items_with_translations):
        """Case-insensitive exact match works for Spanish names."""
        repo = CatalogSearchRepository()
        results = await repo.find_by_translated_name(
            session=db_session,
            name="rayo",
            lang="es",
        )

        assert len(results) == 1
        assert results[0]["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_exact_match_french(self, db_session, catalog_items_with_translations):
        """Exact French name returns the correct canonical card."""
        repo = CatalogSearchRepository()
        results = await repo.find_by_translated_name(
            session=db_session,
            name="Dragon de Shiv",
            lang="fr",
        )

        assert len(results) == 1
        assert results[0]["name"] == "Shivan Dragon"

    @pytest.mark.asyncio
    async def test_partial_match_fallback(self, db_session, catalog_items_with_translations):
        """Partial match (ILIKE fallback) works when exact match fails."""
        repo = CatalogSearchRepository()
        results = await repo.find_by_translated_name(
            session=db_session,
            name="Dragón",  # Partial — matches "Dragón de Shivan"
            lang="es",
        )

        assert len(results) >= 1
        assert any(r["name"] == "Shivan Dragon" for r in results)

    @pytest.mark.asyncio
    async def test_unsupported_language_returns_empty(self, db_session, catalog_items_with_translations):
        """Unsupported language code returns empty list without error."""
        repo = CatalogSearchRepository()
        results = await repo.find_by_translated_name(
            session=db_session,
            name="Rayo",
            lang="zh",  # Not supported
        )

        assert results == []

    @pytest.mark.asyncio
    async def test_no_translation_populated_returns_empty(self, db_session, catalog_items_with_translations):
        """Returns empty list for a language not yet populated."""
        repo = CatalogSearchRepository()
        # Portuguese is not populated in catalog_items_with_translations
        results = await repo.find_by_translated_name(
            session=db_session,
            name="Raio",
            lang="pt",
        )

        assert results == []

    @pytest.mark.asyncio
    async def test_name_not_found_returns_empty(self, db_session, catalog_items_with_translations):
        """Returns empty list when name does not match any printed name."""
        repo = CatalogSearchRepository()
        results = await repo.find_by_translated_name(
            session=db_session,
            name="Contrahechizo",  # Spanish for Counterspell — not in fixture
            lang="es",
        )

        assert results == []

    @pytest.mark.asyncio
    async def test_limit_respected(self, db_session, catalog_items_with_translations):
        """Limit parameter restricts number of results."""
        repo = CatalogSearchRepository()
        results = await repo.find_by_translated_name(
            session=db_session,
            name="D",  # Partial — matches multiple via ILIKE
            lang="es",
            limit=1,
        )

        assert len(results) <= 1


class TestFindByAnyTranslatedName:
    """Tests for CatalogSearchRepository.find_by_any_translated_name()."""

    @pytest.mark.asyncio
    async def test_finds_by_spanish_name_without_accents(self, db_session, catalog_items_with_translations):
        """Finds a card by Spanish name that has no accented characters."""
        repo = CatalogSearchRepository()
        # "Dragón de Shivan" has an accent — but "Shivan Dragon" has no accent in Spanish
        # Using "Rayo" (exact match) to verify the cross-language search works
        results = await repo.find_by_any_translated_name(
            session=db_session,
            name="Rayo",
        )

        assert len(results) >= 1
        assert results[0]["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_finds_across_multiple_languages(self, db_session, catalog_items_with_translations):
        """Finds a card using a French name (not Spanish)."""
        repo = CatalogSearchRepository()
        results = await repo.find_by_any_translated_name(
            session=db_session,
            name="Dragon de Shiv",
        )

        assert len(results) >= 1
        assert results[0]["name"] == "Shivan Dragon"

    @pytest.mark.asyncio
    async def test_no_match_returns_empty(self, db_session, catalog_items_with_translations):
        """Returns empty list when name not found in any language."""
        repo = CatalogSearchRepository()
        results = await repo.find_by_any_translated_name(
            session=db_session,
            name="Zxqwerty Nonexistent",
        )

        assert results == []

    @pytest.mark.asyncio
    async def test_finds_when_ocr_drops_accent(self, db_session, catalog_items_with_translations):
        """Finds a card even when OCR loses accents from the printed name.

        The DB stores 'Dragón de Shivan' (with accent on ó) but OCR reads
        'Dragon de Shivan' (without accent). The search must still resolve
        to the correct card via accent-insensitive comparison.
        """
        repo = CatalogSearchRepository()
        results = await repo.find_by_any_translated_name(
            session=db_session,
            name="Dragon de Shivan",
        )

        assert len(results) >= 1
        assert results[0]["name"] == "Shivan Dragon"
