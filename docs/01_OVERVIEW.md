# Search Service - Overview

## Descripción

El **Search Service** proporciona búsqueda de cartas en el catálogo con coincidencia aproximada (fuzzy matching) y filtros avanzados. Consulta directamente la tabla `catalog_item` creada por el Catalog Service.

## Responsabilidades

- **Búsqueda full-text**: Búsqueda por nombre de carta con coincidencias aproximadas
- **Filtros avanzados**: Por juego, set, rareza, colores, CMC, precio, tipo de carta
- **Autocompletado**: Sugerencias para dropdowns de búsqueda
- **Metadatos**: Endpoints para obtener sets, rarezas y tipos de carta

## Arquitectura

```
Cliente (BFF)           Search Service              Catalog Service
     │                         │                           │
     │ GET /search?q=Bolt      │                           │
     │─────────────────────────>│                           │
     │                         │ 1. Buscar en catalog_item  │
     │                         │ 2. Aplicar filtros          │
     │                         │ 3. Retornar resultados      │
     │                         │                           │
     │ {items, total}          │                           │
     │<─────────────────────────│                           │
```

## Stack Tecnológico

- **Lenguaje**: Python 3.11+
- **Framework**: FastAPI
- **Base de datos**: PostgreSQL con SQLAlchemy (async)
- **Pydantic v2**: Validación de requests

## Endpoints HTTP

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/search` | Búsqueda con filtros (body) |
| GET | `/search` | Búsqueda con filtros (query params) |
| POST | `/search/suggest` | Autocompletado de nombres |
| GET | `/search/item/{id}` | Obtener item por ID |
| GET | `/search/sets` | Listar todos los sets |
| GET | `/search/rarities` | Listar todas las rarezas |
| GET | `/search/types` | Listar todos los tipos |
| GET | `/search/health` | Health check |

## Modelos de Datos

### CatalogItem (read-only, owned by Catalog Service)

Campos consultados:
- **id**: UUID del item
- **game_id**: UUID del juego
- **set_id**: Código del set (ej: "neo", "dmu")
- **set_name**: Nombre del set
- **name**: Nombre de la carta
- **oracle_name**: Nombre canónico
- **type_line**: Tipo de carta
- **colors**: Colores (W, U, B, R, G, C)
- **color_identity**: Identidad de colores
- **cmc**: Converted mana cost
- **rarity**: Rareza
- **price_usd**: Precio en centavos de USD
- **image_uris**: URLs de imágenes

## Filtros Disponibles

### Búsqueda
- `query`: Texto a buscar (mínimo 1 carácter)

### Filtros
- `game_id`: Filtrar por juego (UUID)
- `set_id`: Filtrar por set (ej: "neo", "dmu")
- `rarity`: Filtrar por rareza (exact match)
- `colors`: Filtrar por colores (W,U,B,R,G,C separados por coma)
- `color_mode`: Modo de coincidencia ("exact", "include", "any")
- `min_cmc` / `max_cmc`: Rango de CMC
- `min_price` / `max_price`: Rango de precio en USD
- `card_type`: Filtrar por tipo de carta
- `is_foil`: Solo cartas con precio foil

### Paginación
- `page`: Número de página (default: 1)
- `limit`: Resultados por página (default: 50, max: 100)

## Configuración

Variables de entorno:

```bash
# API
API_PORT=8004
API_HOST=0.0.0.0

# Búsqueda
SEARCH_MAX_RESULTS_PER_PAGE=100
SEARCH_DEFAULT_RESULTS_PER_PAGE=50
SEARCH_MAX_SEARCH_LENGTH=200
```
