# Search Service - Guía de Tests

## Ejecutar Tests

```bash
cd /home/desarrollador/ProyectoMagicTCG/microservices/search

# Todos los tests
/home/desarrollador/ProyectoMagicTCG/.venv/bin/pytest tests/ -v

# Con coverage
/home/desarrollador/ProyectoMagicTCG/.venv/bin/pytest tests/ --cov=src/search_service --cov-report=html

# Solo un archivo
/home/desarrollador/ProyectoMagicTCG/.venv/bin/pytest tests/test_repository.py -v

# Solo una clase de tests
/home/desarrollador/ProyectoMagicTCG/.venv/bin/pytest tests/test_api.py::TestSearchAPI -v

# Solo un test específico
/home/desarrollador/ProyectoMagicTCG/.venv/bin/pytest tests/test_api.py::TestSearchAPI::test_search_post_basic -v
```

## Estructura de Tests

```
tests/
├── conftest.py              # Fixtures compartidos
├── test_repository.py        # Tests de repositorio (19)
└── test_api.py              # Tests de HTTP API (17)
```

## Fixtures

### db_session

Sesión de base de datos aislada con cleanup automático.

```python
async def test_example(db_session: AsyncSession):
    # Usar db_session
    repo = CatalogSearchRepository()
    result = await repo.search(
        session=db_session,
        query="Lightning",
        page=1,
        limit=10
    )
    # Cleanup automático después del test
```

### sample_catalog_items

Items de catálogo creados automáticamente para tests.

```python
async def test_example(sample_catalog_items):
    # 4 items pre-creados:
    # - Lightning Bolt (neo, common, R, CMC=1.0)
    # - Black Lotus (neo, rare, colorless, CMC=0.0)
    # - Counterspell (dmu, uncommon, U, CMC=2.0)
    # - Giant Growth (dmu, common, G, CMC=1.0)
    pass
```

### http_client

Cliente HTTP FastAPI con sesión override.

```python
async def test_example(http_client: AsyncClient):
    response = await http_client.post(
        "/search",
        headers={"X-Tenant-ID": "...", "X-User-ID": "test"},
        json={"query": "Lightning", "limit": 10}
    )
    assert response.status_code == 200
```

## Configuración de Tests

### Base de datos

**URL:** `postgresql+asyncpg://__REDACTADO_URL_CON_CREDENCIAL_DE_MICROSERVICES_SEAR__@localhost:5432/mtcg_test`

La tabla `catalog_item` se crea automáticamente en cada sesión de tests.

### Settings Mock

Los tests usan un mock de settings configurado en `conftest.py`:

```python
@pytest.fixture(scope="session")
def test_settings() -> Settings:
    return Settings(
        database_url=TEST_DATABASE_URL,
        max_results_per_page=100,
        ...
    )
```

### Patch de Settings

El settings se patchea automáticamente para todos los tests:

```python
@pytest.fixture(autouse=True)
def patch_settings(test_settings: Settings, monkeypatch):
    import search_service.config
    import search_service.api.routes

    monkeypatch.setattr(search_service.config, "get_settings", lambda: test_settings)
    monkeypatch.setattr(search_service.api.routes, "get_settings", lambda: test_settings)
    yield
```

## Tests por Categoría

### 1. Repository Tests (19 tests)

**Archivo:** `tests/test_repository.py`

Prueban las operaciones del `CatalogSearchRepository`:

- `test_search_basic` - Búsqueda básica por nombre
- `test_search_fuzzy` - Coincidencia aproximada
- `test_search_no_results` - Búsqueda sin resultados
- `test_search_by_type` - Búsqueda por tipo de carta
- `test_search_with_set_filter` - Filtro por set
- `test_search_with_rarity_filter` - Filtro por rareza
- `test_search_with_cmc_filter` - Filtro por rango de CMC
- `test_search_with_price_filter` - Filtro por rango de precio
- `test_search_color_exact` - Filtro de color exacto
- `test_search_color_include` - Filtro de color inclusivo
- `test_search_pagination` - Paginación
- `test_get_by_id` - Obtener item por ID
- `test_get_by_id_not_found` - Item no encontrado
- `test_suggest` - Autocompletado
- `test_suggest_with_limit` - Autocompletado con límite
- `test_get_sets` - Listar sets
- `test_get_sets_with_game_filter` - Sets filtrados por juego
- `test_get_rarities` - Listar rarezas
- `test_get_card_types` - Listar tipos de carta

**Ejecutar:**
```bash
pytest tests/test_repository.py -v
```

### 2. API Tests (17 tests)

**Archivo:** `tests/test_api.py`

Prueban los endpoints HTTP:

**TestSearchAPI:**
- `test_search_post_basic` - Búsqueda POST básica
- `test_search_get_basic` - Búsqueda GET básica
- `test_search_with_filters` - Búsqueda con filtros
- `test_search_with_colors` - Búsqueda con filtro de colores
- `test_search_with_cmc_range` - Búsqueda con rango de CMC
- `test_search_with_price_range` - Búsqueda con rango de precio
- `test_search_pagination` - Paginación
- `test_search_empty_query_rejected` - Query vacío rechazado
- `test_search_invalid_color_rejected` - Color inválido rechazado

**TestSuggestAPI:**
- `test_suggest_basic` - Autocompletado básico
- `test_suggest_includes_set_name` - Incluye nombre del set

**TestCatalogItemAPI:**
- `test_get_item_by_id` - Obtener item por ID
- `test_get_item_not_found` - 404 si no existe

**TestMetadataAPI:**
- `test_get_sets` - Listar sets
- `test_get_rarities` - Listar rarezas
- `test_get_card_types` - Listar tipos

**TestHealthAPI:**
- `test_health_check` - Health check

**Ejecutar:**
```bash
pytest tests/test_api.py -v
```

## Debug de Tests

### Ver SQL queries

```bash
# Ejecutar con echo de SQL
SQLALCHEMY_ECHO=1 pytest tests/test_repository.py::test_search_basic -v
```

### Ver logs

```bash
# Con debug logging
pytest tests/ -v --log-cli-level=DEBUG
```

## Troubleshooting

### Tests fallan con "relation does not exist"

```bash
# Asegurar que la DB de tests existe
psql -c "CREATE DATABASE mtcg_test;"

# Recrear la tabla catalog_item
psql -d mtcg_test -c "
CREATE TABLE IF NOT EXISTS catalog_item (
    id UUID PRIMARY KEY,
    game_id UUID NOT NULL,
    set_id VARCHAR(50) NOT NULL,
    set_name TEXT NOT NULL,
    name TEXT NOT NULL,
    ...
);
"
```

### Tests lentos

```bash
# Tests más rápidos (sin DB real)
pytest tests/ -v

# Con paralelización
pytest tests/ -v -n auto
```

## Cobertura

```bash
# Generar reporte HTML
pytest tests/ --cov=src/search_service --cov-report=html

# Ver reporte
firefox htmlcov/index.html
```

## Resultados Actuales

```
======================== 36 passed, 4 warnings in 6.10s ========================

test_api.py ........... 17 passed
test_repository.py ........... 19 passed
```

## Próximos Tests a Implementar

1. Tests de integración con Catalog Service
2. Tests de carga (stress test) para límites de items
3. Tests de búsqueda con pg_trgm (requiere extensión en DB)
4. Tests de filtros combinados
