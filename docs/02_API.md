# Search Service - API Documentation

## Base URL

```
http://localhost:8004
```

## Headers __REDACTADO_AUTH__s

Todos los endpoints requieren:

```
X-Tenant-ID: UUID del tenant
X-User-ID: ID del usuario
X-Correlation-ID: UUID para tracing (opcional)
```

## Endpoints

### 1. Buscar Cartas (POST)

**POST** `/search`

Búsqueda con filtros avanzados.

**Request Body:**
```json
{
  "query": "Lightning Bolt",
  "page": 1,
  "limit": 50,
  "game_id": null,
  "set_id": "neo",
  "rarity": "common",
  "colors": ["R"],
  "color_mode": "exact",
  "min_cmc": 1.0,
  "max_cmc": 3.0,
  "min_price": 0.5,
  "max_price": 10.0,
  "card_type": "Instant",
  "is_foil": false,
  "legal_in": ["standard", "commander"]
}
```

**Campos:**

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `query` | string | Texto a buscar (mínimo 1 carácter, máximo 200) |
| `page` | integer | Número de página (default: 1, mínimo: 1) |
| `limit` | integer | Resultados por página (default: 50, 1-100) |
| `game_id` | UUID opcional | Filtrar por juego |
| `set_id` | string opcional | Filtrar por set code |
| `rarity` | string opcional | Filtrar por rareza |
| `colors` | string[] opcional | Colores: W, U, B, R, G, C |
| `color_mode` | string | Modo: "exact", "include", "any" |
| `min_cmc` | float opcional | CMC mínimo (0-20) |
| `max_cmc` | float opcional | CMC máximo (0-20) |
| `min_price` | float opcional | Precio mínimo en USD |
| `max_price` | float opcional | Precio máximo en USD |
| `card_type` | string opcional | Filtrar por tipo de carta |
| `is_foil` | boolean | Solo cartas con precio foil |
| `legal_in` | string[] opcional | Filtrar por legalidad en formatos (e.g. `["standard"]`, `["commander"]`). Solo retorna cartas con status `legal` o `restricted` en los formatos indicados. |

**Response:** `200 OK`

```json
{
  "items": [...],
  "total": 42,
  "page": 1,
  "limit": 50,
  "has_next": true,
  "query": "Lightning Bolt"
}
```

---

### 2. Buscar Cartas (GET)

**GET** `/search`

Búsqueda vía parámetros de query (para compartir URLs).

**Query Parameters:**

| Parámetro | Tipo | Descripción |
|-----------|------|-------------|
| `q` | string | Texto a buscar (__REDACTADO_AUTH__) |
| `page` | integer | Número de página |
| `limit` | integer | Resultados por página |
| `game_id` | UUID | Filtrar por juego ID |
| `set_id` | string | Filtrar por set code |
| `rarity` | string | Filtrar por rareza |
| `colors` | string | Colores: W,U,B,R,G,C (comma-separated) |
| `color_mode` | string | Modo de color (exact/include/any) |
| `min_cmc` | float | CMC mínimo |
| `max_cmc` | float | CMC máximo |
| `min_price` | float | Precio mínimo USD |
| `max_price` | float | Precio máximo USD |
| `card_type` | string | Filtrar por tipo |
| `is_foil` | boolean | Solo foil |

---

### 3. Autocompletado

**POST** `/search/suggest`

Sugerencias para dropdowns de búsqueda.

**Request Body:**
```json
{
  "query": "Light",
  "limit": 10,
  "game_id": null
}
```

**Response:** `200 OK`

```json
{
  "items": [
    {
      "id": "uuid",
      "name": "Lightning Bolt",
      "set_name": "Kamigawa: Neon Dynasty",
      "image_uri": "https://..."
    }
  ],
  "query": "Light"
}
```

---

### 4. Obtener Item por ID

**GET** `/search/item/{item_id}`

Obtener un item específico del catálogo.

**Parámetros:**

| Parámetro | Tipo | Descripción |
|-----------|------|-------------|
| `item_id` | UUID | ID del item |

**Response:** `200 OK`

```json
{
  "id": "uuid",
  "game_id": "uuid",
  "set_id": "neo",
  "set_name": "Kamigawa: Neon Dynasty",
  "release_date": "2022-02-18",
  "name": "Lightning Bolt",
  "oracle_name": "Lightning Bolt",
  "lang": "en",
  "type_line": "Instant",
  "colors": ["R"],
  "color_identity": ["R"],
  "mana_cost": "{R}",
  "cmc": 1.0,
  "rarity": "common",
  "price_usd": 1.0,
  "image_uris": {...},
  "legalities": {...}
}
```

**Errores:**
- `404 Not Found` - Item no existe

---

### 5. Listar Sets

**GET** `/search/sets`

Lista todos los sets de cartas con conteo de cartas.

**Query Parameters:**

| Parámetro | Tipo | Descripción |
|-----------|------|-------------|
| `game_id` | UUID | Filtrar por juego ID |

**Response:** `200 OK`

```json
{
  "items": [
    {
      "set_id": "neo",
      "set_name": "Kamigawa: Neon Dynasty",
      "card_count": 250
    }
  ]
}
```

---

### 6. Listar Rarezas

**GET** `/search/rarities`

Lista todos los valores de rareza disponibles.

**Response:** `200 OK`

```json
{
  "items": ["common", "uncommon", "rare", "mythic"]
}
```

---

### 7. Listar Tipos de Carta

**GET** `/search/types`

Lista todos los tipos de carta disponibles.

**Response:** `200 OK`

```json
{
  "items": ["Creature", "Instant", "Sorcery", "Artifact", ...]
}
```

---

### 8. Health Check

**GET** `/search/health`

Verifica el estado del servicio.

**Response:** `200 OK`

```json
{
  "status": "healthy",
  "service": "search-service",
  "version": "0.1.0",
  "timestamp": "2024-01-29T12:00:00Z"
}
```

## Códigos de Error

| Código | Descripción |
|--------|-------------|
| `400 Bad Request` | Request inválido |
| `404 Not Found` | Item no encontrado |
| `422 Unprocessable Entity` | Error de validación (schema) |

## Ejemplos

### cURL

```bash
# Buscar cartas
curl -X POST http://localhost:8004/search \
  -H "Content-Type: application/json" \
  -H "X-Tenant-ID: 00000000-0000-0000-0000-000000000001" \
  -H "X-User-ID: user123" \
  -d '{
    "query": "Lightning Bolt",
    "set_id": "neo"
  }'

# Autocompletado
curl -X POST http://localhost:8004/search/suggest \
  -H "Content-Type: application/json" \
  -H "X-Tenant-ID: 00000000-0000-0000-0000-000000000001" \
  -H "X-User-ID: user123" \
  -d '{"query": "Light", "limit": 10}'
```

### Python

```python
import httpx

async def search_cards(query: str, filters: dict | None = None):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8004/search",
            headers={
                "X-Tenant-ID": "00000000-0000-0000-0000-000000000001",
                "X-User-ID": "user123",
            },
            json={
                "query": query,
                **(filters or {})
            }
        )
        return response.json()
```
