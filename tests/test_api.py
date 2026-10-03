"""Tests for Search Service HTTP API."""

from uuid import uuid4

import pytest


class TestSearchAPI:
    """Tests for search endpoints."""

    @pytest.mark.asyncio
    async def test_search_post_basic(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test POST /search with basic query."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "Lightning",
                "page": 1,
                "limit": 10,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "Lightning Bolt"
        assert data["query"] == "Lightning"

    @pytest.mark.asyncio
    async def test_search_get_basic(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test GET /search with basic query."""
        response = await http_client.get(
            "/search?q=Lightning",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_search_with_filters(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test POST /search with filters."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "Instant",  # Valid query (not empty)
                "set_code": "neo",
                "rarity": "common",
                "page": 1,
                "limit": 10,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1  # Lightning Bolt (common from neo)

    @pytest.mark.asyncio
    async def test_search_with_colors(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test search with color filter."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "Bolt",  # Valid query (not empty)
                "colors": "R",
                "color_mode": "exact",
                "page": 1,
                "limit": 10,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_search_with_cmc_range(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test search with CMC range filter."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "o",  # A letter that appears in multiple card names
                "min_cmc": 1.0,
                "max_cmc": 1.5,
                "page": 1,
                "limit": 10,
            },
        )

        assert response.status_code == 200
        data = response.json()
        # "o" matches "Lightning Bolt", "Counterspell", "Giant Growth"
        # Of these, Lightning Bolt and Giant Growth have CMC=1.0
        assert data["total"] == 2

    @pytest.mark.asyncio
    async def test_search_pagination(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test pagination in search."""
        response = await http_client.get(
            "/search?q=Instant&limit=2&page=1",  # Query that matches multiple cards
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 2  # 3 Instant cards total, showing 2 per page
        assert data["page"] == 1
        assert data["limit"] == 2
        assert data["has_next"] is True
        assert data["total"] == 3

    @pytest.mark.asyncio
    async def test_search_empty_query_rejected(self, http_client, tenant_id_headers):
        """Test that empty query is rejected."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "",
                "page": 1,
                "limit": 10,
            },
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_search_invalid_color_rejected(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test that invalid color value is rejected by schema validation."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "Bolt",
                "colors": "INVALID",
                "page": 1,
                "limit": 10,
            },
        )

        assert response.status_code == 422


class TestSuggestAPI:
    """Tests for autocomplete endpoint."""

    @pytest.mark.asyncio
    async def test_suggest_basic(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test POST /suggest."""
        response = await http_client.post(
            "/search/suggest",
            headers=tenant_id_headers,
            json={
                "query": "Lig",
                "limit": 10,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_suggest_includes_set_name(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test that suggestions include set name."""
        response = await http_client.post(
            "/search/suggest",
            headers=tenant_id_headers,
            json={
                "query": "Bolt",
                "limit": 10,
            },
        )

        assert response.status_code == 200
        data = response.json()
        suggestion = next((s for s in data["items"] if "Bolt" in s["name"]), None)
        assert suggestion is not None
        assert "set_name" in suggestion
        assert suggestion["set_name"] == "Kamigawa: Neon Dynasty"


class TestCatalogItemAPI:
    """Tests for catalog item endpoint."""

    @pytest.mark.asyncio
    async def test_get_item_by_id(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test GET /search/item/{id}."""
        item_id = sample_catalog_items[0].id

        response = await http_client.get(
            f"/search/item/{item_id}",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(item_id)
        assert data["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_get_item_not_found(self, http_client, tenant_id_headers):
        """Test GET /search/item/{id} with non-existent ID."""
        response = await http_client.get(
            f"/search/item/{uuid4()}",
            headers=tenant_id_headers,
        )

        assert response.status_code == 404


class TestMetadataAPI:
    """Tests for metadata endpoints."""

    @pytest.mark.asyncio
    async def test_get_sets(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test GET /search/sets."""
        response = await http_client.get(
            "/search/sets",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["sets"]) == 2  # API returns "sets" not "items"
        set_ids = {s["set_id"] for s in data["sets"]}
        assert set_ids == {"neo", "dmu"}

    @pytest.mark.asyncio
    async def test_get_rarities(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test GET /search/rarities."""
        response = await http_client.get(
            "/search/rarities",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["rarities"]) == 3  # API returns "rarities" not "items"
        assert set(data["rarities"]) == {"common", "uncommon", "rare"}

    @pytest.mark.asyncio
    async def test_get_card_types(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test GET /search/types."""
        response = await http_client.get(
            "/search/types",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert "Instant" in data["types"]  # API returns "types" not "items"
        assert "Artifact" in data["types"]


class TestHealthAPI:
    """Tests for health endpoint."""

    @pytest.mark.asyncio
    async def test_health_check(self, http_client):
        """Test GET /health."""
        response = await http_client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "search-service"
        assert "version" in data
        assert "timestamp" in data


class TestByTranslatedNameAPI:
    """Tests for GET /search/by-translated-name endpoint."""

    @pytest.mark.asyncio
    async def test_find_spanish_name(
        self, http_client, tenant_id_headers, catalog_items_with_translations
    ):
        """Returns the correct canonical card for a Spanish printed name."""
        response = await http_client.get(
            "/search/by-translated-name?name=Rayo&lang=es",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["lang"] == "es"
        assert data["name"] == "Rayo"
        assert data["total"] == 1
        assert data["items"][0]["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_find_french_name(
        self, http_client, tenant_id_headers, catalog_items_with_translations
    ):
        """Returns the correct canonical card for a French printed name."""
        response = await http_client.get(
            "/search/by-translated-name?name=Dragon+de+Shiv&lang=fr",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "Shivan Dragon"

    @pytest.mark.asyncio
    async def test_not_found_returns_empty(
        self, http_client, tenant_id_headers, catalog_items_with_translations
    ):
        """Returns empty items list when no match is found."""
        response = await http_client.get(
            "/search/by-translated-name?name=Contramagía&lang=es",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["items"] == []

    @pytest.mark.asyncio
    async def test_invalid_lang_returns_422(
        self, http_client, tenant_id_headers, catalog_items_with_translations
    ):
        """Invalid language code returns HTTP 422 validation error."""
        response = await http_client.get(
            "/search/by-translated-name?name=Rayo&lang=zh",
            headers=tenant_id_headers,
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_name_returns_422(
        self, http_client, tenant_id_headers
    ):
        """Missing required name parameter returns HTTP 422."""
        response = await http_client.get(
            "/search/by-translated-name?lang=es",
            headers=tenant_id_headers,
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_lang_returns_422(
        self, http_client, tenant_id_headers
    ):
        """Missing required lang parameter returns HTTP 422."""
        response = await http_client.get(
            "/search/by-translated-name?name=Rayo",
            headers=tenant_id_headers,
        )

        assert response.status_code == 422


class TestUniqueNamesAPI:
    """Tests for GET /search/names endpoint."""

    @pytest.mark.asyncio
    async def test_prefix_search(self, http_client, tenant_id_headers, sample_catalog_items):
        """Prefix search returns unique card names."""
        response = await http_client.get(
            "/search/names?q=Lig",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "Lightning Bolt"
        assert data["items"][0]["print_count"] == 1
        assert data["query"] == "Lig"

    @pytest.mark.asyncio
    async def test_print_count_multiple_versions(
        self, http_client, tenant_id_headers, catalog_items_multi_version
    ):
        """print_count reflects number of versions when multiple exist."""
        response = await http_client.get(
            "/search/names?q=Lightning",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "Lightning Bolt"
        assert data["items"][0]["print_count"] == 2

    @pytest.mark.asyncio
    async def test_ocr_variant_fallback(
        self, http_client, tenant_id_headers, catalog_items_multi_version
    ):
        """OCR variant fallback finds cards with ñ when queried without it."""
        response = await http_client.get(
            "/search/names?q=Mecarana",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "Mecaraña Protectora"

    @pytest.mark.asyncio
    async def test_no_results(self, http_client, tenant_id_headers, sample_catalog_items):
        """Query with no matches returns empty list."""
        response = await http_client.get(
            "/search/names?q=Zzzyxnotexist",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["items"] == []

    @pytest.mark.asyncio
    async def test_missing_query_returns_422(self, http_client, tenant_id_headers):
        """Missing required q parameter returns 422."""
        response = await http_client.get(
            "/search/names",
            headers=tenant_id_headers,
        )

        assert response.status_code == 422


class TestCardVersionsAPI:
    """Tests for GET /search/versions endpoint."""

    @pytest.mark.asyncio
    async def test_single_version(self, http_client, tenant_id_headers, sample_catalog_items):
        """Returns single version for a card with one printing."""
        response = await http_client.get(
            "/search/versions?name=Lightning+Bolt",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Lightning Bolt"
        assert data["total"] == 1
        assert len(data["versions"]) == 1
        assert data["versions"][0]["set_code"] == "neo"

    @pytest.mark.asyncio
    async def test_multiple_versions_ordered(
        self, http_client, tenant_id_headers, catalog_items_multi_version
    ):
        """Multiple versions ordered by release date DESC."""
        response = await http_client.get(
            "/search/versions?name=Lightning+Bolt",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        # a25 (2018) antes que m10 (2009) — orden DESC
        assert data["versions"][0]["set_code"] == "a25"
        assert data["versions"][1]["set_code"] == "m10"

    @pytest.mark.asyncio
    async def test_not_found(self, http_client, tenant_id_headers, sample_catalog_items):
        """Non-existent card name returns empty versions."""
        response = await http_client.get(
            "/search/versions?name=NonExistentCard",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["versions"] == []

    @pytest.mark.asyncio
    async def test_missing_name_returns_422(self, http_client, tenant_id_headers):
        """Missing required name parameter returns 422."""
        response = await http_client.get(
            "/search/versions",
            headers=tenant_id_headers,
        )

        assert response.status_code == 422


class TestFindBySetAndNumberAPI:
    """Tests for GET /search/by-set endpoint."""

    @pytest.mark.asyncio
    async def test_exact_match(self, http_client, tenant_id_headers, sample_catalog_items):
        """Exact set_code + collector_number finds the card."""
        response = await http_client.get(
            "/search/by-set?set_code=neo&collector_number=1",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Lightning Bolt"
        assert data["set_code"] == "neo"
        assert data["collector_number"] == "1"

    @pytest.mark.asyncio
    async def test_case_insensitive_set_code(
        self, http_client, tenant_id_headers, sample_catalog_items
    ):
        """set_code is case-insensitive."""
        response = await http_client.get(
            "/search/by-set?set_code=NEO&collector_number=1",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Lightning Bolt"

    @pytest.mark.asyncio
    async def test_not_found(self, http_client, tenant_id_headers, sample_catalog_items):
        """Non-existent set_code + collector_number returns null."""
        response = await http_client.get(
            "/search/by-set?set_code=xxx&collector_number=999",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        assert response.json() is None

    @pytest.mark.asyncio
    async def test_missing_params_returns_422(self, http_client, tenant_id_headers):
        """Missing required parameters returns 422."""
        response = await http_client.get(
            "/search/by-set?set_code=neo",
            headers=tenant_id_headers,
        )

        assert response.status_code == 422


class TestColorModeAnyAPI:
    """Tests para color_mode="any" (OR lógico) en la API."""

    @pytest.mark.asyncio
    async def test_color_mode_any_or_logic(self, http_client, tenant_id_headers, sample_catalog_items):
        """color_mode=any con R,U retorna cartas que tienen R O U."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "o",  # Aparece en "Bolt", "Lotus", "Counterspell", "Growth"
                "colors": ["R", "U"],
                "color_mode": "any",
                "page": 1,
                "limit": 10,
            },
        )

        assert response.status_code == 200
        data = response.json()
        names = {item["name"] for item in data["items"]}
        assert "Lightning Bolt" in names   # tiene R
        assert "Counterspell" in names     # tiene U
        assert "Giant Growth" not in names  # tiene G, no R ni U
        assert "Black Lotus" not in names   # sin color


class TestCombinedFiltersAPI:
    """Tests para combinaciones de filtros en la API."""

    @pytest.mark.asyncio
    async def test_color_cmc_set_combined(self, http_client, tenant_id_headers, sample_catalog_items):
        """colors=R + min_cmc=1.0 + set_code=neo combinados retornan únicamente Lightning Bolt."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "Lightning",
                "colors": ["R"],
                "color_mode": "include",
                "min_cmc": 1.0,
                "max_cmc": 1.5,
                "set_code": "neo",
                "page": 1,
                "limit": 10,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "Lightning Bolt"


class TestEdgeCasesAPI:
    """Tests de edge cases y error paths en la API."""

    @pytest.mark.asyncio
    async def test_pagination_page_out_of_range(self, http_client, tenant_id_headers, sample_catalog_items):
        """page=9999 retorna 200 con items vacíos, total correcto y has_next=False."""
        response = await http_client.get(
            "/search?q=Instant&page=9999&limit=10",
            headers=tenant_id_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3  # 3 Instants en la fixture
        assert data["items"] == []
        assert data["has_next"] is False

    @pytest.mark.asyncio
    async def test_invalid_game_id_returns_422(self, http_client, tenant_id_headers):
        """game_id con formato inválido (no UUID) retorna 422."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "Lightning",
                "game_id": "not-a-uuid",
                "page": 1,
                "limit": 10,
            },
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_limit_below_minimum_returns_422(self, http_client, tenant_id_headers):
        """limit=0 (< mínimo de 1) retorna 422."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "Lightning",
                "page": 1,
                "limit": 0,
            },
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_limit_above_maximum_returns_422(self, http_client, tenant_id_headers):
        """limit=101 (> máximo de 100) retorna 422."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "Lightning",
                "page": 1,
                "limit": 101,
            },
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_query_with_sql_injection_returns_safe_response(
        self, http_client, tenant_id_headers, sample_catalog_items
    ):
        """Query con caracteres SQL especiales retorna 200 sin error ni SQL injection."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "'; DROP TABLE catalog_item --",
                "page": 1,
                "limit": 10,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["items"] == []
