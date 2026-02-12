"""Test fixtures for Search Service."""

import asyncio
import os
import uuid
from collections.abc import AsyncGenerator, Generator
from datetime import datetime, timezone
from unittest.mock import Mock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.pool import NullPool
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from search_service.config import Settings
from search_service.db.models import Base, CatalogItem


# Test database URL
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://__REDACTADO_URL_CON_CREDENCIAL_DE_MICROSERVICES_SEAR__@localhost:5432/mtcg_test"
)
TEST_NATS_URL = os.environ.get("TEST_NATS_URL", "__REDACTADO_NATS_USER_PASS__//mtcg:__REDACTADO_NATS_PASSWORD__@localhost:4222")


def utc_now() -> datetime:
    """Get current UTC time as naive datetime for PostgreSQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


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

    # Create tables
    async with engine.begin() as conn:
        # Enable pg_trgm extension (optional)
        try:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
        except Exception:
            pass  # Extension may not be available

        # Create catalog_item table manually (matches actual schema as of 2026-02-06)
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS catalog_item (
                id UUID PRIMARY KEY,
                game_id UUID NOT NULL,
                set_code VARCHAR(20) NOT NULL,
                set_name VARCHAR(300),
                collector_number VARCHAR(20) NOT NULL,
                canonical_name VARCHAR(300) NOT NULL,
                rarity VARCHAR(20),
                type_line VARCHAR(300),
                oracle_text TEXT,
                mana_cost VARCHAR(100),
                cmc NUMERIC(10, 2),
                attributes JSONB NOT NULL DEFAULT '{}',
                image_uri TEXT,
                image_uri_small TEXT,
                released_at DATE,
                price_usd INTEGER,
                price_usd_foil INTEGER,
                price_eur INTEGER,
                is_reprint BOOLEAN NOT NULL DEFAULT FALSE,
                is_digital BOOLEAN NOT NULL DEFAULT FALSE,
                created_at TIMESTAMP NOT NULL,
                updated_at TIMESTAMP NOT NULL
            );
        """))

        # Create indexes
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_catalog_game_id ON catalog_item(game_id)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_catalog_set_code ON catalog_item(set_code)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_catalog_rarity ON catalog_item(rarity)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_catalog_canonical_name ON catalog_item(canonical_name)"))

    yield engine

    # Drop table
    async with engine.begin() as conn:
        await conn.execute(text("DROP TABLE IF EXISTS catalog_item CASCADE"))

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
        await session.commit()


@pytest_asyncio.fixture()
async def sample_game_id(db_session: AsyncSession) -> uuid.UUID:
    """Sample game ID for testing - creates the game record."""
    from sqlalchemy import text

    game_id = uuid.uuid4()
    game_code = f"test-{game_id.hex[:8]}"

    # Create the game record first
    await db_session.execute(text("""
        INSERT INTO game (id, code, name)
        VALUES (:gid, :code, :name)
        ON CONFLICT (id) DO NOTHING
    """), {"gid": str(game_id), "code": game_code, "name": "Test Game"})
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
            price_usd=100,  # $1.00 (in cents)
            price_usd_foil=300,  # $3.00
            price_eur=80,  # €0.80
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
            price_usd=50000,  # $500.00 (in cents)
            price_usd_foil=None,
            price_eur=45000,  # €450.00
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
            price_usd=50,  # $0.50 (in cents)
            price_usd_foil=150,  # $1.50
            price_eur=40,  # €0.40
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
            price_usd=10,  # $0.10 (in cents)
            price_usd_foil=30,  # $0.30
            price_eur=8,  # €0.08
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
    from search_service.main import app
    from search_service.api.dependencies import get_db_session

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
