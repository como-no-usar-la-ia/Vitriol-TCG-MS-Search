# Search Service

Card catalog search with fuzzy matching and advanced filters for the Multi-TCG Card Collection Management System.

## Status

**Last Updated:** 2026-02-13
**Tests:** 36/36 passing (100%)

## Features

- **Full-text search** with ILIKE pattern matching
- **Advanced filters**: game, set, rarity, colors, CMC, price, card type
- **Autocomplete** suggestions for dropdowns
- **Pagination** support for large result sets
- **Metadata endpoints**: sets, rarities, card types

## Stack

- Python 3.11+
- FastAPI
- SQLAlchemy (async)
- PostgreSQL
- Pydantic v2

## Installation

```bash
cd /home/desarrollador/ProyectoMagicTCG/microservices/search
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## CLI Usage

```bash
# Start HTTP API server
search-service serve

# Search from CLI
search-service search "Lightning Bolt" --set neo --rarity common

# Health check
search-service health
```

## HTTP API

### Search Cards

**POST** `/search`

```json
{
  "query": "Lightning Bolt",
  "page": 1,
  "limit": 50,
  "set_id": "neo",
  "rarity": "common",
  "colors": ["R"],
  "color_mode": "exact",
  "min_cmc": 1.0,
  "max_cmc": 3.0,
  "min_price": 0.5,
  "max_price": 10.0
}
```

**GET** `/search?q=Lightning&page=1&limit=10`

### Autocomplete

**POST** `/search/suggest`

```json
{
  "query": "Light",
  "limit": 10
}
```

### Metadata

- `GET /search/sets` - List all card sets
- `GET /search/rarities` - List all rarities
- `GET /search/types` - List all card types

### Health Check

**GET** `/search/health`

## Testing

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=src/search_service --cov-report=html

# Run specific test file
pytest tests/test_repository.py -v
```

## Configuration

Environment variables:

```bash
# Database
DATABASE_URL=postgresql+asyncpg://mtcg:__REDACTADO_URL_CON_CREDENCIAL_DE_MICROSERVICES_SEAR__@localhost:5432/mtcg

# API
API_PORT=8004
API_HOST=0.0.0.0

# Search
SEARCH_MAX_RESULTS_PER_PAGE=100
SEARCH_DEFAULT_RESULTS_PER_PAGE=50
SEARCH_MAX_SEARCH_LENGTH=200

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json

# Multi-tenancy
DEFAULT_TENANT_ID=default
```

## Requirements

- PostgreSQL with catalog_item table populated (by Catalog Service)
- For production: pg_trgm extension enabled for better fuzzy search

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for recent updates.

---

**Version:** 0.1.0 | **Port:** 8004
