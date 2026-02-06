# Search Service - Changelog 2026-02-06

## Correcciones y Mejoras

### Model (`src/search_service/db/models.py`)

**Campos agregados:**
- `set_name` (VARCHAR(300), nullable): Nombre legible del set (ej: "Kamigawa: Neon Dynasty")
- `price_usd` (INTEGER, nullable): Precio en USD en centavos (ej: 100 = $1.00)
- `price_usd_foil` (INTEGER, nullable): Precio foil en USD en centavos
- `price_eur` (INTEGER, nullable): Precio en EUR en centavos

**Cambios en `to_dict()`:**
- Agregados `set_name`, `price_usd`, `price_usd_foil`, `price_eur` al diccionario de respuesta

### Repository (`src/search_service/db/repository.py`)

**SearchFilter - Nuevos campos:**
- `min_price` (float | None): Precio mínimo en USD (dólares, no centavos)
- `max_price` (float | None): Precio máximo en USD (dólares, no centavos)

**SearchSuggestion - Campo agregado:**
- `set_name` (str | None): Nombre del set para mostrar en sugerencias

**Método `search()` - Filtros de precio:**
- Conversión de dólares a centavos para comparación con DB
- Aplicado tanto a query principal como a count query

**Método `suggest()` - Actualizado:**
- Ahora incluye `set_name` en las sugerencias

### API Schemas (`src/search_service/api/schemas.py`)

**SearchRequest - Nuevos campos:**
- `min_price` (float | None, ge=0): Precio mínimo en USD
- `max_price` (float | None, ge=0): Precio máximo en USD

**SuggestionItem - Campo agregado:**
- `set_name` (str | None): Nombre del set

**CatalogItemResponse - Campos agregados:**
- `set_name` (str | None)
- `price_usd` (int | None)
- `price_usd_foil` (int | None)
- `price_eur` (int | None)

### API Routes (`src/search_service/api/routes.py`)

**POST /search y GET /search:**
- Agregados `min_price` y `max_price` como parámetros
- Pasados a `SearchFilter` en el repository

**POST /search/suggest:**
- Respuesta ahora incluye `set_name`

### Tests (`tests/`)

**conftest.py:**
- Esquema SQL actualizado con nuevas columnas
- Fixture `sample_catalog_items` actualizado con datos de prueba (precios, set_name)
- Agregada función `utc_now()` para datetimes naive (__REDACTADO_AUTH__ por asyncpg)

**test_repository.py:**
- Removido `@pytest.mark.skip` de `test_search_with_price_filter`
- Actualizado para usar `set_code` en lugar de `set_id`

**test_api.py:**
- Removidos `@pytest.mark.skip` de:
  - `test_search_with_price_range`
  - `test_suggest_includes_set_name`
- Actualizados `test_get_sets`, `test_get_rarities`, `test_get_card_types` para usar formato correcto
  - `sets` en lugar de `items`
  - `rarities` en lugar de `items`
  - `types` en lugar de `items`
- Actualizado `test_health_check` para usar `/health` en lugar de `/search/health`
- Actualizado `test_search_with_filters` para usar `set_code`

## Resultados

| Antes | Después |
|-------|---------|
| 33/36 passing (3 skipped) | **36/36 passing (0 skipped)** ✅ |

## Compatibilidad

Todos los cambios son **backwards compatible**:
- Los nuevos campos son opcionales (nullable)
- Los clientes existentes que no envían los nuevos parámetros siguen funcionando
- Los tests existentes no se rompieron con los cambios
