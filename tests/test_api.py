"""Tests for Search Service HTTP API."""

import pytest
from uuid import uuid4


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
        assert data["total"] >= 1  # At least one card with CMC in range

    @pytest.mark.asyncio
    async def test_search_with_price_range(self, http_client, tenant_id_headers, sample_catalog_items):
        """Test search with price range filter."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "Bolt",  # Valid query (not empty)
                "min_price": 0.5,
                "max_price": 2.0,
                "page": 1,
                "limit": 10,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1  # Lightning Bolt ($1)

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
        """Test that invalid color is rejected."""
        response = await http_client.post(
            "/search",
            headers=tenant_id_headers,
            json={
                "query": "",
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
        assert len(data["items"]) >= 1
        assert any(item["name"] == "Lightning Bolt" for item in data["items"])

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
