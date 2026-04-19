"""HTTP API routes for Search Service.

Updated to match the actual database schema as of 2026-02-05.
"""

import logging
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, HTTPException, status, Query

from search_service.api.dependencies import TenantIdDep, UserIdDep, CorrelationIdDep, DbSessionDep
from search_service.api.schemas import (
    SearchRequest,
    SearchResponse,
    SuggestRequest,
    SuggestResponse,
    SetsResponse,
    RaritiesResponse,
    CardTypesResponse,
    CatalogItemResponse,
    HealthResponse,
    UniqueNamesResponse,
    CardVersionsResponse,
    TranslatedNameResponse,
)
from search_service.db.repository import CatalogSearchRepository, SearchFilter


logger = logging.getLogger(__name__)

# Main router with /search prefix
router = APIRouter(prefix="/search", tags=["Search"])

# Separate health router without prefix (for /health endpoint)
health_router = APIRouter(tags=["Health"])


@router.post("", response_model=SearchResponse)
async def search_catalog(
    request: SearchRequest,
    tenant_id: TenantIdDep,
    user_id: UserIdDep,
    correlation_id: CorrelationIdDep,
    session: DbSessionDep,
):
    """
    Search catalog cards with fuzzy matching and filters.

    Uses ILIKE for text search on canonical_name, oracle_text, and type_line.
    Supports filtering by game, set, rarity, colors, CMC, and card type.
    """
    logger.info(
        "Search request",
        extra={
            "tenant_id": str(tenant_id),
            "user_id": user_id,
            "correlation_id": correlation_id,
            "query": request.query,
            "page": request.page,
            "limit": request.limit,
        },
    )

    # Build search filter
    filters = SearchFilter(
        game_id=request.game_id,
        set_code=request.set_code,
        rarity=request.rarity,
        colors=request.colors,
        color_identity=request.color_mode,
        min_cmc=request.min_cmc,
        max_cmc=request.max_cmc,
        card_type=request.card_type,
        legal_in=request.legal_in,
    )

    repo = CatalogSearchRepository()
    result = await repo.search(
        session=session,
        query=request.query,
        filters=filters,
        page=request.page,
        limit=request.limit,
    )

    return SearchResponse(
        items=result.items,
        total=result.total,
        page=result.page,
        limit=result.limit,
        has_next=result.has_next,
        query=request.query,
    )


@router.get("", response_model=SearchResponse)
async def search_catalog_get(
    tenant_id: TenantIdDep,
    user_id: UserIdDep,
    correlation_id: CorrelationIdDep,
    session: DbSessionDep,
    q: str = Query(..., min_length=1, max_length=200, description="Search query"),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(50, ge=1, le=100, description="Results per page"),
    game_id: UUID | None = Query(None, description="Filter by game ID"),
    set_code: str | None = Query(None, description="Filter by set code"),
    rarity: str | None = Query(None, description="Filter by rarity"),
    colors: str | None = Query(None, description="Colors: W,U,B,R,G,C (comma-separated)"),
    color_mode: str = Query("include", pattern="^(exact|include|any)$", description="Color mode"),
    min_cmc: float | None = Query(None, ge=0, le=20, description="Minimum CMC"),
    max_cmc: float | None = Query(None, ge=0, le=20, description="Maximum CMC"),
    card_type: str | None = Query(None, description="Filter by card type"),
    legal_in: str | None = Query(None, description="Filter by format legality (e.g. standard, modern)"),
):
    """
    Search catalog cards via GET request (for easier URL sharing).

    All parameters from POST /search are available as query parameters.
    """
    # Parse colors if provided
    colors_list = None
    if colors:
        colors_list = [c.strip().upper() for c in colors.split(",")]
        valid_colors = {"W", "U", "B", "R", "G", "C"}
        for color in colors_list:
            if color not in valid_colors:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid color: {color}",
                )

    # Build search filter
    filters = SearchFilter(
        game_id=game_id,
        set_code=set_code,
        rarity=rarity,
        colors=colors_list,
        color_identity=color_mode,
        min_cmc=min_cmc,
        max_cmc=max_cmc,
        card_type=card_type,
        legal_in=[legal_in] if legal_in else None,
    )

    repo = CatalogSearchRepository()
    result = await repo.search(
        session=session,
        query=q,
        filters=filters,
        page=page,
        limit=limit,
    )

    return SearchResponse(
        items=result.items,
        total=result.total,
        page=result.page,
        limit=result.limit,
        has_next=result.has_next,
        query=q,
    )


@router.post("/suggest", response_model=SuggestResponse)
async def suggest_cards(
    request: SuggestRequest,
    tenant_id: TenantIdDep,
    user_id: UserIdDep,
    correlation_id: CorrelationIdDep,
    session: DbSessionDep,
):
    """
    Get autocomplete suggestions for card names.

    Returns top matching cards with basic info for dropdowns.
    """
    logger.info(
        "Suggest request",
        extra={
            "tenant_id": str(tenant_id),
            "user_id": user_id,
            "correlation_id": correlation_id,
            "query": request.query,
        },
    )

    repo = CatalogSearchRepository()
    suggestions = await repo.suggest(
        session=session,
        query=request.query,
        limit=request.limit,
        game_id=request.game_id,
    )

    items = [
        {
            "id": str(s.id),
            "name": s.name,
            "set_code": s.set_code,
            "set_name": s.set_name,
            "image_uri": s.image_uri,
        }
        for s in suggestions
    ]

    return SuggestResponse(items=items, query=request.query)


@router.get("/item/{item_id}", response_model=CatalogItemResponse)
async def get_catalog_item(
    item_id: UUID,
    tenant_id: TenantIdDep,
    user_id: UserIdDep,
    correlation_id: CorrelationIdDep,
    session: DbSessionDep,
):
    """Get a specific catalog item by ID."""
    logger.info(
        "Fetching catalog item",
        extra={
            "tenant_id": str(tenant_id),
            "user_id": user_id,
            "correlation_id": correlation_id,
            "item_id": str(item_id),
        },
    )

    repo = CatalogSearchRepository()
    item = await repo.get_by_id(session=session, item_id=item_id)

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Catalog item {item_id} not found",
        )

    return CatalogItemResponse(**item)


@router.get("/sets", response_model=SetsResponse)
async def get_sets(
    tenant_id: TenantIdDep,
    user_id: UserIdDep,
    correlation_id: CorrelationIdDep,
    session: DbSessionDep,
    game_id: UUID | None = Query(None, description="Filter by game ID"),
):
    """Get all unique sets with card counts."""
    repo = CatalogSearchRepository()
    sets = await repo.get_sets(session=session, game_id=game_id)

    return SetsResponse(sets=sets)


@router.get("/rarities", response_model=RaritiesResponse)
async def get_rarities(
    tenant_id: TenantIdDep,
    user_id: UserIdDep,
    correlation_id: CorrelationIdDep,
    session: DbSessionDep,
    game_id: UUID | None = Query(None, description="Filter by game ID"),
):
    """Get all unique rarity values."""
    repo = CatalogSearchRepository()
    rarities = await repo.get_rarities(session=session, game_id=game_id)

    return RaritiesResponse(rarities=rarities)


@router.get("/types", response_model=CardTypesResponse)
async def get_card_types(
    tenant_id: TenantIdDep,
    user_id: UserIdDep,
    correlation_id: CorrelationIdDep,
    session: DbSessionDep,
    game_id: UUID | None = Query(None, description="Filter by game ID"),
):
    """Get all unique card types (Creature, Instant, etc.)."""
    repo = CatalogSearchRepository()
    types = await repo.get_card_types(session=session, game_id=game_id)

    return CardTypesResponse(types=types)


@router.get("/names", response_model=UniqueNamesResponse)
async def search_unique_names(
    tenant_id: TenantIdDep,
    user_id: UserIdDep,
    correlation_id: CorrelationIdDep,
    session: DbSessionDep,
    q: str = Query(..., min_length=1, max_length=200, description="Search query for card name"),
    limit: int = Query(20, ge=1, le=50, description="Maximum results"),
    game_id: UUID | None = Query(None, description="Filter by game ID"),
):
    """
    Search for unique card names (no duplicates).

    Returns card names grouped by canonical_name with:
    - name: The unique card name
    - print_count: How many different prints/sets exist
    - representative_id: ID of one card (for image preview)

    Use this for autocomplete where you want unique names,
    then use /search/versions to get all prints of a card.
    """
    logger.info(
        "Unique names search request",
        extra={
            "tenant_id": str(tenant_id),
            "user_id": user_id,
            "correlation_id": correlation_id,
            "query": q,
            "limit": limit,
        },
    )

    repo = CatalogSearchRepository()
    items = await repo.search_unique_names(
        session=session,
        query=q,
        limit=limit,
        game_id=game_id,
    )

    return UniqueNamesResponse(
        items=items,
        query=q,
        total=len(items),
    )


@router.get("/versions", response_model=CardVersionsResponse)
async def get_card_versions(
    tenant_id: TenantIdDep,
    user_id: UserIdDep,
    correlation_id: CorrelationIdDep,
    session: DbSessionDep,
    name: str = Query(..., min_length=1, max_length=300, description="Exact card name"),
    game_id: UUID | None = Query(None, description="Filter by game ID"),
):
    """
    Get all versions/prints of a specific card.

    Returns all cards matching the exact name, ordered by:
    - Release date (newest first)
    - Set code

    Use this after selecting a card name from /search/names
    to let the user choose which specific print to add.
    """
    logger.info(
        "Card versions request",
        extra={
            "tenant_id": str(tenant_id),
            "user_id": user_id,
            "correlation_id": correlation_id,
            "card_name": name,
        },
    )

    repo = CatalogSearchRepository()
    versions = await repo.get_card_versions(
        session=session,
        name=name,
        game_id=game_id,
    )

    return CardVersionsResponse(
        name=name,
        total=len(versions),
        versions=versions,
    )


@router.get("/by-translated-name", response_model=TranslatedNameResponse)
async def find_by_translated_name(
    tenant_id: TenantIdDep,
    user_id: UserIdDep,
    correlation_id: CorrelationIdDep,
    session: DbSessionDep,
    name: str = Query(..., min_length=1, max_length=300, description="Card name in target language"),
    lang: str = Query(..., description="Language code: es, fr, it, pt, de", pattern="^(es|fr|it|pt|de)$"),
    game_id: UUID | None = Query(None, description="Filter by game ID"),
    limit: int = Query(10, ge=1, le=20, description="Maximum results"),
):
    """
    Find cards by their printed name in a non-English language.

    Uses the printed_name_{lang} columns populated by the import-translations
    CLI command. Returns cards whose printed name matches the query (exact
    case-insensitive first, then partial ILIKE fallback).

    The 'name' field in each result item is the English canonical name.
    This endpoint is primarily used by the BFF OCR flow to resolve a
    non-English OCR-detected name to its English canonical form.
    """
    logger.info(
        "Translated name lookup request",
        extra={
            "tenant_id": str(tenant_id),
            "user_id": user_id,
            "correlation_id": correlation_id,
            "query_name": name,
            "lang": lang,
        },
    )

    repo = CatalogSearchRepository()
    items = await repo.find_by_translated_name(
        session=session,
        name=name,
        lang=lang,
        game_id=game_id,
        limit=limit,
    )

    return TranslatedNameResponse(
        items=items,
        name=name,
        lang=lang,
        total=len(items),
    )


@router.get("/by-any-translated-name", response_model=TranslatedNameResponse)
async def find_by_any_translated_name(
    tenant_id: TenantIdDep,
    user_id: UserIdDep,
    correlation_id: CorrelationIdDep,
    session: DbSessionDep,
    name: str = Query(..., min_length=1, max_length=300, description="Card name in any non-English language"),
    game_id: UUID | None = Query(None, description="Filter by game ID"),
    limit: int = Query(10, ge=1, le=20, description="Maximum results"),
):
    """
    Find cards by printed name across ALL supported non-English languages.

    Useful when language detection fails (e.g., Spanish names without accents
    like "Tolsimir Sangrelobo"). Searches printed_name_es/fr/it/pt/de at once.
    """
    repo = CatalogSearchRepository()
    items = await repo.find_by_any_translated_name(
        session=session,
        name=name,
        game_id=game_id,
        limit=limit,
    )

    return TranslatedNameResponse(
        items=items,
        name=name,
        lang="any",
        total=len(items),
    )


@router.get("/by-set", response_model=CatalogItemResponse | None)
async def find_by_set_and_number(
    tenant_id: TenantIdDep,
    user_id: UserIdDep,
    correlation_id: CorrelationIdDep,
    session: DbSessionDep,
    set_code: str = Query(..., min_length=1, max_length=20, description="Set code (e.g., 'ONE', 'BRO')"),
    collector_number: str = Query(..., min_length=1, max_length=10, description="Collector number (e.g., '123')"),
    game_id: UUID | None = Query(None, description="Filter by game ID"),
):
    """
    Find a specific card by set code and collector number.

    This is the most precise way to identify a card, as the combination
    of set_code + collector_number is unique.

    Use this for OCR-based matching where you have the set info from
    the bottom of the card.
    """
    logger.info(
        "Find by set and number request",
        extra={
            "tenant_id": str(tenant_id),
            "user_id": user_id,
            "correlation_id": correlation_id,
            "set_code": set_code,
            "collector_number": collector_number,
        },
    )

    repo = CatalogSearchRepository()
    item = await repo.find_by_set_and_number(
        session=session,
        set_code=set_code,
        collector_number=collector_number,
        game_id=game_id,
    )

    return item


@health_router.get("/health", tags=["Health"])
async def health_check() -> HealthResponse:
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        service="search-service",
        version="0.1.0",
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
