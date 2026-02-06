# Migración Completa: Agregar set_name y precios a catalog_item

## Fecha: 2026-02-06

## Resumen Ejecutivo

Se realizó una migración de la base de datos para agregar las columnas faltantes `set_name` y `price_*` a la tabla `catalog_item`, y se restauró la funcionalidad completa del Search Service.

## Cambios Realizados

### 1. Migración de Base de Datos

**Archivo:** `microservices/search/migrations/001_add_set_name_and_prices.sql`

```sql
-- Agregadas columnas:
ALTER TABLE catalog_item ADD COLUMN set_name VARCHAR(300);
ALTER TABLE catalog_item ADD COLUMN price_usd INTEGER;
ALTER TABLE catalog_item ADD COLUMN price_usd_foil INTEGER;
ALTER TABLE catalog_item ADD COLUMN price_eur INTEGER;

-- Índices creados para filtrado:
CREATE INDEX idx_catalog_item_price_usd ON catalog_item(price_usd);
CREATE INDEX idx_catalog_item_price_usd_foil ON catalog_item(price_usd_foil);
CREATE INDEX idx_catalog_item_price_eur ON catalog_item(price_eur);
CREATE INDEX idx_catalog_item_set_name ON catalog_item(set_name);
```

**Resultado:**
- ✅ `set_name` poblado: 112,059 de 112,075 items (99.99%)
- ℹ️ `price_*` columnas creadas pero vacías (Scryfall no incluye precios en attributes)

### 2. Modelo SQLAlchemy Resturado

**Archivo:** `src/search_service/db/models.py`

```python
class CatalogItem(Base):
    # Restauradas columnas:
    set_name: Mapped[str | None] = mapped_column(String(300), nullable=True, index=True)
    price_usd: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    price_usd_foil: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    price_eur: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
```

### 3. API Schemas Restaurados

**Archivo:** `src/search_service/api/schemas.py`

- `SearchRequest`: Restaurados `min_price` y `max_price`
- `CatalogItemResponse`: Restaurados `set_name` y precios
- `SuggestionItem`: Restaurado `set_name`

### 4. Repository Restaurado

**Archivo:** `src/search_service/db/repository.py`

- `SearchFilter`: Restaurados `min_price` y `max_price`
- `SearchSuggestion`: Restaurado `set_name`
- Filtros de precios restaurados en consultas SQL

### 5. API Routes Restauradas

**Archivo:** `src/search_service/api/routes.py`

- Endpoints POST y GET `/search` con filtros de precios
- Endpoint `/search/suggest` devuelve `set_name`

### 6. CLI Mejorado

**Archivo:** `src/search_service/main.py`

```python
# Ahora muestra set_name si está disponible, sino set_code
set_display = item.get('set_name') or item['set_code']
click.echo(f"  - {item['name']} ({set_display}) - {item['rarity']}")
```

### 7. Tests Restaurados

**Archivos:** `tests/test_repository.py`, `tests/test_api.py`, `tests/conftest.py`

- Restaurado test `test_search_with_price_filter`
- Restaurado test `test_suggest_includes_set_name`
- Datos de prueba actualizados con `set_name` y precios

## Resultados

### Tests

```
======================== 36 passed, 4 warnings in 5.46s ========================
```

### CLI Output

```bash
$ search-service search "Lightning" --limit 3
Found 403 results:
  - Arc Lightning (Planechase) - common
  - Arc Lightning (Battle Royale Box Set) - common
  - Arc Lightning (Arena League 2002) - rare
```

### Base de Datos

```sql
SELECT COUNT(*) FILTER (WHERE set_name IS NOT NULL) as with_set_name
FROM catalog_item;
-- Result: 112059
```

## Archivos Modificados

1. `microservices/search/migrations/001_add_set_name_and_prices.sql` - NUEVO
2. `microservices/search/src/search_service/db/models.py`
3. `microservices/search/src/search_service/api/schemas.py`
4. `microservices/search/src/search_service/db/repository.py`
5. `microservices/search/src/search_service/api/routes.py`
6. `microservices/search/src/search_service/main.py`
7. `microservices/search/tests/conftest.py`
8. `microservices/search/tests/test_repository.py`
9. `microservices/search/tests/test_api.py`

## Próximos Pasos

### Precios (Opcional)

Los precios están vacíos porque Scryfall no los incluye en el bulk data. Para poblarlos:

1. **Opción A:** Usar API de TCGplayer, CardMarket, o CardKingdom
2. **Opción B:** Poblar desde archivo de precios externo
3. **Opción C:** Dejar vacíos y usar servicio de precios externo

### Deployment

Para deployment en producción:

```bash
cd microservices/search

# 1. Ejecutar migración
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f migrations/001_add_set_name_and_prices.sql

# 2. Reiniciar servicio
systemctl restart search-service
```

## Notas

- La migración es reversible: puede hacer DROP de las columnas si es necesario
- Los índices de precios están optimizados para filtros de rango
- El CLI muestra `set_name` si está disponible, sino muestra `set_code`
