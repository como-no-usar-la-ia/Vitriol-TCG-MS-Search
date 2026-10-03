"""Test fixtures for Search Service."""

import asyncio
import os
import uuid
from collections.abc import AsyncGenerator, Generator
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from mtcg_common.db.catalog import CatalogItem, CatalogItemExternalId, Game, GameFormat
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from search_service.config import Settings

# Test database URL
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://__REDACTADO_URL_CON_CREDENCIAL_DE_MICROSERVICES_SEAR__@localhost:5432/mtcg_test"
)
TEST_NATS_URL = os.environ.get("TEST_NATS_URL", "__REDACTADO_NATS_USER_PASS__//localhost:4223")


def utc_now() -> datetime:
    """Get current UTC time as naive datetime for PostgreSQL."""
    return datetime.now(UTC).replace(tzinfo=None)


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Mock settings for testing."""
    return Settings(
        database_url=TEST_DATABASE_URL,
        nats_url=TEST_NATS_URL,
        nats_client_id="test-search-service",
        api_port=8004,
        api_host="0.0.0.0",
        log_level="WARNING",
        default_tenant_id="00000000-0000-0000-0000-000000000001",
        max_results_per_page=100,
        default_results_per_page=50,
        max_search_length=200,
    )


@pytest_asyncio.fixture(scope="session")
async def test_engine(test_settings: Settings):
    """Create test database engine."""
    engine = create_async_engine(
        test_settings.database_url,
        echo=False,
        poolclass=NullPool,
    )

    # CI crea mtcg_test vacía (el template no corre Alembic): el suite es
    # auto-suficiente. Se crean SOLO las tablas de catálogo que mapean los
    # modelos read-only: el metadata compartido arrastra outbox/auth (requieren
    # uuid-ossp) y embeddings (requieren pgvector) que este servicio no usa.
    # Ambos statements son no-op si el schema ya existe (checkfirst).
    catalog_tables = [
        Game.__table__,
        GameFormat.__table__,
        CatalogItem.__table__,
        CatalogItemExternalId.__table__,
    ]
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS unaccent"))
        await conn.run_sync(
            lambda sync_conn: CatalogItem.metadata.create_all(sync_conn, tables=catalog_tables)
        )

    yield engine

    await engine.dispose()


@pytest_asyncio.fixture()
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create database session for tests."""
    async_session = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session() as session:
        yield session
        # Clean up all data after each test
        await session.rollback()
        await session.execute(text("DELETE FROM catalog_item"))
        # VIT-52: los games test-* creados por sample_game_id quedaban
        # acumulándose corrida tras corrida; game_format no los toca.
        await session.execute(text("DELETE FROM game WHERE code LIKE 'test-%'"))
        await session.commit()


@pytest_asyncio.fixture()
async def sample_game_id(db_session: AsyncSession) -> uuid.UUID:
    """Sample game ID for testing - creates the game record."""
    from sqlalchemy import text

    game_id = uuid.uuid4()
    game_code = f"test-{game_id.hex[:8]}"

    # Create the game record first
    now = utc_now()
    await db_session.execute(text("""
        INSERT INTO game (id, code, name, is_active, created_at, updated_at)
        VALUES (:gid, :code, :name, true, :now, :now)
        ON CONFLICT (id) DO NOTHING
    """), {"gid": str(game_id), "code": game_code, "name": "Test Game", "now": now})
    await db_session.commit()

    return game_id


@pytest_asyncio.fixture()
async def sample_catalog_items(db_session: AsyncSession, sample_game_id: uuid.UUID):
    """Insert sample catalog items for testing."""
    from datetime import date

    now = utc_now()

    items = [
        CatalogItem(
            id=uuid.uuid4(),
            game_id=sample_game_id,
            set_code="neo",
            set_name="Kamigawa: Neon Dynasty",
            collector_number="1",
            canonical_name="Lightning Bolt",
            rarity="common",
            type_line="Instant",
            oracle_text="Deal 3 damage to any target.",
            mana_cost="{R}",
            cmc=1.0,
            attributes={
                "colors": ["R"],
                "color_identity": ["R"],
                "power": None,
                "toughness": None,
                "loyalty": None,
            },
            image_uri="https://example.com/lightning-bolt.jpg",
            image_uri_small="https://example.com/lightning-bolt-small.jpg",
            released_at=date(2022, 2, 18),
            is_reprint=False,
            is_digital=False,
            created_at=now,
            updated_at=now,
        ),
        CatalogItem(
            id=uuid.uuid4(),
            game_id=sample_game_id,
            set_code="neo",
            set_name="Kamigawa: Neon Dynasty",
            collector_number="2",
            canonical_name="Black Lotus",
            rarity="rare",
            type_line="Artifact",
            oracle_text="{T}, Sacrifice Black Lotus: Add three mana of any one color.",
            mana_cost=None,
            cmc=0.0,
            attributes={
                "colors": [],
                "color_identity": [],
                "power": None,
                "toughness": None,
                "loyalty": None,
            },
            image_uri="https://example.com/black-lotus.jpg",
            image_uri_small="https://example.com/black-lotus-small.jpg",
            released_at=date(2022, 2, 18),
            is_reprint=False,
            is_digital=False,
            created_at=now,
            updated_at=now,
        ),
        CatalogItem(
            id=uuid.uuid4(),
            game_id=sample_game_id,
            set_code="dmu",
            set_name="Dominaria United",
            collector_number="3",
            canonical_name="Counterspell",
            rarity="uncommon",
            type_line="Instant",
            oracle_text="Counter target spell.",
            mana_cost="{U}{U}",
            cmc=2.0,
            attributes={
                "colors": ["U"],
                "color_identity": ["U"],
                "power": None,
                "toughness": None,
                "loyalty": None,
            },
            image_uri="https://example.com/counterspell.jpg",
            image_uri_small="https://example.com/counterspell-small.jpg",
            released_at=date(2022, 9, 1),
            is_reprint=False,
            is_digital=False,
            created_at=now,
            updated_at=now,
        ),
        CatalogItem(
            id=uuid.uuid4(),
            game_id=sample_game_id,
            set_code="dmu",
            set_name="Dominaria United",
            collector_number="4",
            canonical_name="Giant Growth",
            rarity="common",
            type_line="Instant",
            oracle_text="Target creature gets +3/+3 until end of turn.",
            mana_cost="{G}",
            cmc=1.0,
            attributes={
                "colors": ["G"],
                "color_identity": ["G"],
                "power": None,
                "toughness": None,
                "loyalty": None,
            },
            image_uri="https://example.com/giant-growth.jpg",
            image_uri_small="https://example.com/giant-growth-small.jpg",
            released_at=date(2022, 9, 1),
            is_reprint=False,
            is_digital=False,
            created_at=now,
            updated_at=now,
        ),
    ]

    for item in items:
        db_session.add(item)

    await db_session.flush()
    return items


@pytest_asyncio.fixture()
async def http_client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Create HTTP client for testing."""
    from search_service.api.dependencies import get_db_session
    from search_service.main import app

    # Override the DB session dependency for tests
    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            yield client
    finally:
        # Clean up override
        app.dependency_overrides.clear()


@pytest.fixture
def tenant_id_headers():
    """Standard headers for API requests."""
    return {
        "X-Tenant-ID": "00000000-0000-0000-0000-000000000001",
        "X-User-ID": "test-user",
        "X-Correlation-ID": "test-correlation-123",
    }


@pytest_asyncio.fixture()
async def catalog_items_with_translations(db_session: AsyncSession, sample_game_id: uuid.UUID):
    """Insert catalog items that have printed_name_* fields populated for translation tests."""
    from datetime import date

    now = utc_now()

    oracle_id_bolt = "oracle-lightning-bolt-001"

    items = [
        CatalogItem(
            id=uuid.uuid4(),
            game_id=sample_game_id,
            set_code="7ed",
            set_name="Seventh Edition",
            collector_number="207",
            canonical_name="Lightning Bolt",
            rarity="common",
            type_line="Instant",
            oracle_text="Deal 3 damage to any target.",
            mana_cost="{R}",
            cmc=1.0,
            attributes={"colors": ["R"], "oracle_id": oracle_id_bolt},
            image_uri="https://example.com/lb.jpg",
            image_uri_small=None,
            released_at=date(1999, 4, 9),
            is_reprint=True,
            is_digital=False,
            printed_name_es="Rayo",
            printed_name_fr="Éclair foudroyant",
            printed_name_de="Blitzstrahl",
            printed_name_it="Fulmine",
            printed_name_pt="Raio",
            created_at=now,
            updated_at=now,
        ),
        CatalogItem(
            id=uuid.uuid4(),
            game_id=sample_game_id,
            set_code="7ed",
            set_name="Seventh Edition",
            collector_number="181",
            canonical_name="Shivan Dragon",
            rarity="rare",
            type_line="Creature — Dragon",
            oracle_text="Flying. {R}: Shivan Dragon gets +1/+0 until end of turn.",
            mana_cost="{4}{R}{R}",
            cmc=6.0,
            attributes={"colors": ["R"], "oracle_id": "oracle-shivan-dragon-001"},
            image_uri="https://example.com/sd.jpg",
            image_uri_small=None,
            released_at=date(1999, 4, 9),
            is_reprint=True,
            is_digital=False,
            printed_name_es="Dragón de Shivan",
            printed_name_fr="Dragon de Shiv",
            printed_name_it="Drago di Shivan",
            printed_name_pt="Dragão de Shivan",
            created_at=now,
            updated_at=now,
        ),
    ]

    for item in items:
        db_session.add(item)

    await db_session.flush()
    return items


@pytest_asyncio.fixture()
async def catalog_items_multi_version(db_session: AsyncSession, sample_game_id: uuid.UUID):
    """Insert multiple versions of the same card + una carta con ñ para tests de OCR variants."""
    from datetime import date

    now = utc_now()

    items = [
        # 2 versiones de Lightning Bolt en sets distintos
        CatalogItem(
            id=uuid.uuid4(),
            game_id=sample_game_id,
            set_code="m10",
            set_name="Magic 2010",
            collector_number="146",
            canonical_name="Lightning Bolt",
            rarity="common",
            type_line="Instant",
            oracle_text="Deal 3 damage to any target.",
            mana_cost="{R}",
            cmc=1.0,
            attributes={"colors": ["R"]},
            image_uri="https://example.com/lb-m10.jpg",
            image_uri_small=None,
            released_at=date(2009, 7, 17),
            is_reprint=True,
            is_digital=False,
            created_at=now,
            updated_at=now,
        ),
        CatalogItem(
            id=uuid.uuid4(),
            game_id=sample_game_id,
            set_code="a25",
            set_name="Masters 25",
            collector_number="141",
            canonical_name="Lightning Bolt",
            rarity="uncommon",
            type_line="Instant",
            oracle_text="Deal 3 damage to any target.",
            mana_cost="{R}",
            cmc=1.0,
            attributes={"colors": ["R"]},
            image_uri="https://example.com/lb-a25.jpg",
            image_uri_small=None,
            released_at=date(2018, 3, 16),
            is_reprint=True,
            is_digital=False,
            created_at=now,
            updated_at=now,
        ),
        # Carta con ñ en canonical_name para testear OCR variant fallback
        CatalogItem(
            id=uuid.uuid4(),
            game_id=sample_game_id,
            set_code="tst",
            set_name="Test Set",
            collector_number="99",
            canonical_name="Mecaraña Protectora",
            rarity="rare",
            type_line="Land",
            oracle_text="Tap: add one mana.",
            mana_cost=None,
            cmc=0.0,
            attributes={"colors": []},
            image_uri="https://example.com/mecarana.jpg",
            image_uri_small=None,
            released_at=date(2020, 1, 1),
            is_reprint=False,
            is_digital=False,
            created_at=now,
            updated_at=now,
        ),
        # Carta con acento en vocal (ó) para testear unaccent en search_unique_names
        CatalogItem(
            id=uuid.uuid4(),
            game_id=sample_game_id,
            set_code="tst",
            set_name="Test Set",
            collector_number="100",
            canonical_name="Dragón Ardiente",
            rarity="uncommon",
            type_line="Creature",
            oracle_text="Flying.",
            mana_cost="{3}{R}",
            cmc=4.0,
            attributes={"colors": ["R"]},
            image_uri="https://example.com/dragon-ardiente.jpg",
            image_uri_small=None,
            released_at=date(2020, 1, 1),
            is_reprint=False,
            is_digital=False,
            created_at=now,
            updated_at=now,
        ),
    ]

    for item in items:
        db_session.add(item)

    await db_session.flush()
    return items
