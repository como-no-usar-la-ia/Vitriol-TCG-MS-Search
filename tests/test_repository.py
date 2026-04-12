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

        assert len(suggestions) == 1
        assert suggestions[0].name == "Lightning Bolt"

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

        assert len(results) == 1
        assert results[0]["name"] == "Shivan Dragon"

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
    async def test_portuguese_name_found(self, db_session, catalog_items_with_translations):
        """Portuguese printed_name_pt lookup works when populated."""
        repo = CatalogSearchRepository()
        results = await repo.find_by_translated_name(
            session=db_session,
            name="Raio",
            lang="pt",
        )

        assert len(results) == 1
        assert results[0]["name"] == "Lightning Bolt"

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


class TestSearchUniqueNames:
    """Tests para CatalogSearchRepository.search_unique_names()."""

    @pytest.mark.asyncio
    async def test_prefix_search_basic(self, db_session, sample_catalog_items):
        """Prefix search 'Lig' encuentra Lightning Bolt."""
        repo = CatalogSearchRepository()
        results = await repo.search_unique_names(
            session=db_session,
            query="Lig",
        )

        assert len(results) == 1
        assert results[0]["name"] == "Lightning Bolt"
        assert results[0]["print_count"] == 1

    @pytest.mark.asyncio
    async def test_print_count_multiple_versions(self, db_session, catalog_items_multi_version):
        """print_count refleja la cantidad de versiones de una carta."""
        repo = CatalogSearchRepository()
        results = await repo.search_unique_names(
            session=db_session,
            query="Lightning",
        )

        assert len(results) == 1
        assert results[0]["name"] == "Lightning Bolt"
        assert results[0]["print_count"] == 2

    @pytest.mark.asyncio
    async def test_ocr_variant_fallback(self, db_session, catalog_items_multi_version):
        """OCR variant n→ñ encuentra carta cuando el prefix search directo falla."""
        repo = CatalogSearchRepository()
        # "Mecarana" sin ñ → debe encontrar "Mecaraña Protectora" vía OCR variants
        results = await repo.search_unique_names(
            session=db_session,
            query="Mecarana",
        )

        assert len(results) == 1
        assert results[0]["name"] == "Mecaraña Protectora"

    @pytest.mark.asyncio
    async def test_unaccent_prefix_search(self, db_session, catalog_items_multi_version):
        """OCR pierde acento en vocal: 'Dragon Ardiente' debe encontrar 'Dragón Ardiente'."""
        repo = CatalogSearchRepository()
        results = await repo.search_unique_names(
            session=db_session,
            query="Dragon Ardiente",
        )

        assert len(results) == 1
        assert results[0]["name"] == "Dragón Ardiente"

    @pytest.mark.asyncio
    async def test_no_results(self, db_session, sample_catalog_items):
        """Query sin matches retorna lista vacía."""
        repo = CatalogSearchRepository()
        results = await repo.search_unique_names(
            session=db_session,
            query="Zzzyxnotexist",
        )

        assert results == []

    @pytest.mark.asyncio
    async def test_game_id_filter(self, db_session, catalog_items_multi_version, sample_game_id):
        """game_id filtra resultados correctamente."""
        repo = CatalogSearchRepository()
        results = await repo.search_unique_names(
            session=db_session,
            query="Lightning",
            game_id=sample_game_id,
        )

        assert len(results) == 1
        assert results[0]["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_game_id_filter_no_match(self, db_session, catalog_items_multi_version):
        """game_id inexistente retorna vacío."""
        repo = CatalogSearchRepository()
        results = await repo.search_unique_names(
            session=db_session,
            query="Lightning",
            game_id=uuid4(),
        )

        assert results == []


class TestGetCardVersions:
    """Tests para CatalogSearchRepository.get_card_versions()."""

    @pytest.mark.asyncio
    async def test_single_version(self, db_session, sample_catalog_items):
        """Nombre exacto con una sola versión."""
        repo = CatalogSearchRepository()
        versions = await repo.get_card_versions(
            session=db_session,
            name="Lightning Bolt",
        )

        assert len(versions) == 1
        assert versions[0]["set_code"] == "neo"

    @pytest.mark.asyncio
    async def test_multiple_versions_ordered_by_date(self, db_session, catalog_items_multi_version):
        """Múltiples versiones ordenadas por released_at DESC."""
        repo = CatalogSearchRepository()
        versions = await repo.get_card_versions(
            session=db_session,
            name="Lightning Bolt",
        )

        assert len(versions) == 2
        # a25 (2018) antes que m10 (2009) — orden DESC
        assert versions[0]["set_code"] == "a25"
        assert versions[1]["set_code"] == "m10"

    @pytest.mark.asyncio
    async def test_case_insensitive(self, db_session, sample_catalog_items):
        """Búsqueda case-insensitive."""
        repo = CatalogSearchRepository()
        versions = await repo.get_card_versions(
            session=db_session,
            name="lightning bolt",
        )

        assert len(versions) == 1
        assert versions[0]["set_code"] == "neo"

    @pytest.mark.asyncio
    async def test_ocr_variant_fallback(self, db_session, catalog_items_multi_version):
        """OCR variant n→ñ encuentra carta cuando nombre exacto falla."""
        repo = CatalogSearchRepository()
        versions = await repo.get_card_versions(
            session=db_session,
            name="Mecarana Protectora",
        )

        assert len(versions) == 1
        assert versions[0]["set_code"] == "tst"

    @pytest.mark.asyncio
    async def test_not_found(self, db_session, sample_catalog_items):
        """Nombre inexistente retorna vacío."""
        repo = CatalogSearchRepository()
        versions = await repo.get_card_versions(
            session=db_session,
            name="Black Lotus That Does Not Exist",
        )

        assert versions == []

    @pytest.mark.asyncio
    async def test_game_id_filter(self, db_session, catalog_items_multi_version, sample_game_id):
        """game_id filtra versiones correctamente."""
        repo = CatalogSearchRepository()
        versions = await repo.get_card_versions(
            session=db_session,
            name="Lightning Bolt",
            game_id=sample_game_id,
        )

        assert len(versions) == 2

    @pytest.mark.asyncio
    async def test_version_fields_present(self, db_session, catalog_items_multi_version):
        """Cada versión tiene todos los campos esperados."""
        repo = CatalogSearchRepository()
        versions = await repo.get_card_versions(
            session=db_session,
            name="Lightning Bolt",
        )

        v = versions[0]
        assert "id" in v
        assert "set_code" in v
        assert "set_name" in v
        assert "collector_number" in v
        assert "rarity" in v
        assert "released_at" in v
        assert "image_uri" in v


class TestFindBySetAndNumber:
    """Tests para CatalogSearchRepository.find_by_set_and_number()."""

    @pytest.mark.asyncio
    async def test_exact_match(self, db_session, sample_catalog_items):
        """set_code + collector_number exacto encuentra la carta."""
        repo = CatalogSearchRepository()
        result = await repo.find_by_set_and_number(
            session=db_session,
            set_code="neo",
            collector_number="1",
        )

        assert result is not None
        assert result["name"] == "Lightning Bolt"
        assert result["set_code"] == "neo"
        assert result["collector_number"] == "1"

    @pytest.mark.asyncio
    async def test_case_insensitive_set_code(self, db_session, sample_catalog_items):
        """set_code es case-insensitive."""
        repo = CatalogSearchRepository()
        result = await repo.find_by_set_and_number(
            session=db_session,
            set_code="NEO",
            collector_number="1",
        )

        assert result is not None
        assert result["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_mixed_case_set_code(self, db_session, sample_catalog_items):
        """set_code mixto (Neo) también funciona."""
        repo = CatalogSearchRepository()
        result = await repo.find_by_set_and_number(
            session=db_session,
            set_code="Neo",
            collector_number="1",
        )

        assert result is not None
        assert result["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_not_found_wrong_number(self, db_session, sample_catalog_items):
        """collector_number inexistente retorna None."""
        repo = CatalogSearchRepository()
        result = await repo.find_by_set_and_number(
            session=db_session,
            set_code="neo",
            collector_number="999",
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_not_found_wrong_set(self, db_session, sample_catalog_items):
        """set_code inexistente retorna None."""
        repo = CatalogSearchRepository()
        result = await repo.find_by_set_and_number(
            session=db_session,
            set_code="xxx",
            collector_number="1",
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_game_id_filter(self, db_session, sample_catalog_items, sample_game_id):
        """game_id filtra correctamente."""
        repo = CatalogSearchRepository()
        result = await repo.find_by_set_and_number(
            session=db_session,
            set_code="neo",
            collector_number="1",
            game_id=sample_game_id,
        )

        assert result is not None
        assert result["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_game_id_filter_no_match(self, db_session, sample_catalog_items):
        """game_id inexistente retorna None."""
        repo = CatalogSearchRepository()
        result = await repo.find_by_set_and_number(
            session=db_session,
            set_code="neo",
            collector_number="1",
            game_id=uuid4(),
        )

        assert result is None


class TestColorModeAny:
    """Tests para color_identity="any" (OR lógico entre colores)."""

    @pytest.mark.asyncio
    async def test_color_any_or_logic(self, db_session, sample_catalog_items):
        """colors=[R, U] con mode any retorna cartas que tienen R O U."""
        repo = CatalogSearchRepository()
        filters = SearchFilter(colors=["R", "U"], color_identity="any")
        result = await repo.search(
            session=db_session,
            query="",
            filters=filters,
            page=1,
            limit=10,
        )

        # Lightning Bolt (R) y Counterspell (U) — Giant Growth (G) y Black Lotus ([]) excluidos
        assert result.total == 2
        names = {item["name"] for item in result.items}
        assert names == {"Lightning Bolt", "Counterspell"}

    @pytest.mark.asyncio
    async def test_color_any_single_color(self, db_session, sample_catalog_items):
        """colors=[G] con mode any retorna solo las cartas verdes."""
        repo = CatalogSearchRepository()
        filters = SearchFilter(colors=["G"], color_identity="any")
        result = await repo.search(
            session=db_session,
            query="",
            filters=filters,
            page=1,
            limit=10,
        )

        assert result.total == 1
        assert result.items[0]["name"] == "Giant Growth"

    @pytest.mark.asyncio
    async def test_color_any_excludes_colorless(self, db_session, sample_catalog_items):
        """colors=[R, G] con mode any excluye cartas sin color (Black Lotus)."""
        repo = CatalogSearchRepository()
        filters = SearchFilter(colors=["R", "G"], color_identity="any")
        result = await repo.search(
            session=db_session,
            query="",
            filters=filters,
            page=1,
            limit=10,
        )

        # Lightning Bolt (R) + Giant Growth (G) — Black Lotus ([]) y Counterspell (U) excluidos
        assert result.total == 2
        names = {item["name"] for item in result.items}
        assert "Black Lotus" not in names
        assert "Counterspell" not in names
        assert names == {"Lightning Bolt", "Giant Growth"}


class TestCombinedFilters:
    """Tests para combinaciones simultáneas de filtros."""

    @pytest.mark.asyncio
    async def test_color_and_cmc_combined(self, db_session, sample_catalog_items):
        """colors=[R] + min_cmc=1.0 + max_cmc=1.5 retorna solo Lightning Bolt."""
        repo = CatalogSearchRepository()
        filters = SearchFilter(colors=["R"], color_identity="include", min_cmc=1.0, max_cmc=1.5)
        result = await repo.search(
            session=db_session,
            query="",
            filters=filters,
            page=1,
            limit=10,
        )

        assert result.total == 1
        assert result.items[0]["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_set_and_rarity_combined(self, db_session, sample_catalog_items):
        """set_code=neo + rarity=common retorna solo Lightning Bolt."""
        repo = CatalogSearchRepository()
        filters = SearchFilter(set_code="neo", rarity="common")
        result = await repo.search(
            session=db_session,
            query="",
            filters=filters,
            page=1,
            limit=10,
        )

        assert result.total == 1
        assert result.items[0]["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_color_and_set_combined(self, db_session, sample_catalog_items):
        """colors=[U] + set_code=dmu retorna solo Counterspell."""
        repo = CatalogSearchRepository()
        filters = SearchFilter(colors=["U"], color_identity="include", set_code="dmu")
        result = await repo.search(
            session=db_session,
            query="",
            filters=filters,
            page=1,
            limit=10,
        )

        assert result.total == 1
        assert result.items[0]["name"] == "Counterspell"


class TestEdgeCasesRepo:
    """Tests de edge cases en el repository."""

    @pytest.mark.asyncio
    async def test_pagination_out_of_range(self, db_session, sample_catalog_items):
        """page=9999 retorna items vacíos sin error, con total correcto."""
        repo = CatalogSearchRepository()
        result = await repo.search(
            session=db_session,
            query="",
            page=9999,
            limit=10,
        )

        assert result.total == 4  # El total real no cambia
        assert result.items == []
        assert result.has_next is False

    @pytest.mark.asyncio
    async def test_query_with_sql_injection_chars(self, db_session, sample_catalog_items):
        """Query con caracteres SQL especiales no causa error ni SQL injection."""
        repo = CatalogSearchRepository()
        result = await repo.search(
            session=db_session,
            query="'; DROP TABLE catalog_item --",
            page=1,
            limit=10,
        )

        # La tabla sigue existiendo (sin DROP), y no hay resultados para ese string literal
        assert result.total == 0
        assert result.items == []
