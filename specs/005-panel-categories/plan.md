# Plan 005 — Frontera de categorías del panel

## 1. Objetivo técnico

Exponer en `panel-api` una frontera autenticada para que el vendedor gestione sus
categorías y asocie categorías a sus productos, delegando persistencia y reglas de
dominio en `fes-catalog-api`. `panel-api` **no** agrega modelos, migraciones ni
tablas: actúa como proxy autenticado que resuelve la sesión contra `account-api`,
fija el `ownerAccountId` de la sesión y reenvía cuerpo y `Content-Type` sin
interpretarlos.

Rutas nuevas (bajo `/panel`):

- `GET /panel/categories` → `GET /catalog/categories?ownerAccountId={id}`.
- `POST /panel/categories` → `POST /catalog/categories?ownerAccountId={id}`.
- `PUT /panel/categories/{id}` → `PUT /catalog/categories/{id}?ownerAccountId={id}`.
- `DELETE /panel/categories/{id}` → `DELETE /catalog/categories/{id}?ownerAccountId={id}`.

Las rutas de productos existentes `/panel/catalog/products` conservan su
comportamiento de reenvío opaco; el panel solo garantiza que `categoryId` y
`categoryName` viajen en el cuerpo y que el campo `category` de la respuesta se
devuelva tal cual lo entrega `catalog-api`.

## 2. Decisiones técnicas y su motivo

| Decisión | Motivo | RF |
|---|---|---|
| Crear la app de negocio `categories` (sin `models.py` ni `migrations/`) para la frontera | Sigue la organización por capacidad de negocio de `panel-api-architecture`; `catalog`, `shops`, `analytics` y `notifications` son el precedente de apps sin persistencia. | RF-1, RF-16 |
| Extender el contrato, puerto y cliente comunes de catálogo en `common/` | Los paths, `ownerAccountId` y transporte HTTP de `catalog-api` viven en una sola frontera compartida; evita clientes duplicados y mantiene la composición en `client_factory`. | RF-5 - RF-11, RF-13, RF-17 |
| Reutilizar `AccountApiClient`/`AccountApiGateway` y `CatalogApiClient`/`CatalogApiGateway` mediante la factory común | La sesión y el catálogo ya tienen adaptadores compartidos; `categories` solo consume puertos comunes. | RF-2 - RF-4, RF-13 |
| Replicar en `categories` un guard de sesión propio (`PanelCategorySessionGuardMixin`) con mensajes de categorías | Evita importar internals de `catalog` entre módulos; conserva el patrón de `catalog`/`analytics` y el cuerpo `{"error","message"}` en español. | RF-2 - RF-4, RF-20, RF-21 |
| Resolver la sesión antes de cualquier llamada a catálogo y usar siempre `session.account_id` | El `ownerAccountId` autoritativo es el de la sesión; sin cookie o sesión anónima no se reenvía nada. | RF-3, RF-4, RF-5, RF-10 |
| Usar un `ViewSet` con acciones `list`, `create`, `update`, `destroy` y mapeo manual de rutas | Las cuatro operaciones pertenecen al mismo recurso; el mapeo manual preserva `/panel/categories` sin barra final y `/panel/categories/{id}`. | RF-1 |
| Reenviar `request.body` y `request.META["CONTENT_TYPE"]` sin parsear, normalizar ni validar | Las reglas de dominio de categorías y productos pertenecen a `fes-catalog-api`; el panel no reinterpreta el cuerpo. | RF-11, RF-14, RF-17 |
| Propagar respuestas no 5xx como `ServiceResponse` (`status_code`, `body`) y traducir red/5xx a `CatalogApiUnavailable` | Conserva estado, cuerpo y error de `catalog-api` y devuelve 503 homogenizado cuando el servicio falla o no está disponible. | RF-12, RF-13, RF-20 |
| No modificar las operaciones de productos; blindarlas con pruebas de contrato de categoría | El reenvío opaco existente ya satisface `categoryId`/`categoryName` y `category`; las pruebas evitan regresiones. | RF-12 - RF-15, RF-18 |
| Reutilizar `CATALOG_API_BASE_URL`/`CATALOG_API_TIMEOUT_SECONDS` y `ACCOUNT_API_*` | No hay configuración nueva: la frontera de categorías usa la misma conexión a servicios. | RF-5, RF-13 |
| No tocar cookies ni sesión ante fallos de catálogo | Un fallo de `catalog-api` no invalida la sesión del vendedor. | RF-21 |

## 3. Estructura objetivo

```text
src/
├── common/
│   ├── contracts/catalog_api.py            # + CATALOG_CATEGORIES_PATH, CATALOG_CATEGORY_ITEM_PATH
│   ├── ports/catalog_api_gateway.py        # + list_categories, create_category, update_category, delete_category
│   └── infrastructure/clients/catalog_api_client.py  # implementa las cuatro operaciones
├── categories/
│   ├── __init__.py
│   ├── apps.py                             # CategoriesConfig(label="categories")
│   ├── api/
│   │   ├── __init__.py
│   │   ├── panel_session.py                # PanelCategorySessionGuardMixin
│   │   ├── urls.py                         # rutas /panel/categories y /panel/categories/{id}
│   │   └── views/
│   │       ├── __init__.py
│   │       └── panel_categories.py         # PanelCategoryViewSet
│   └── use_cases/
│       ├── __init__.py
│       ├── resolve_panel_owner.py          # resuelve sesión común
│       ├── list_categories.py
│       ├── create_category.py
│       ├── update_category.py
│       └── delete_category.py
└── config/
    ├── settings.py                         # + "categories" en INSTALLED_APPS
    └── urls.py                             # + path("panel/categories", include("categories.api.urls"))
```

No se crean `src/categories/models.py` ni `src/categories/migrations/`.

### Contrato común de catálogo

En `src/common/contracts/catalog_api.py` se agregan:

- `CATALOG_CATEGORIES_PATH = "/catalog/categories"`
- `CATALOG_CATEGORY_ITEM_PATH = "/catalog/categories/{category_id}"`

Se reutiliza `OWNER_ACCOUNT_ID_QUERY_PARAM = "ownerAccountId"` y no se extraen
constantes para `categoryId`, `categoryName` ni `category`: el cuerpo y la respuesta
de productos son opacos para el panel y no deben interpretarse.

En `CatalogApiGateway` y `CatalogApiClient` se agregan:

- `list_categories(owner_account_id: str) -> ServiceResponse`
- `create_category(owner_account_id: str, body: bytes, content_type: str | None) -> ServiceResponse`
- `update_category(owner_account_id: str, category_id: str, body: bytes, content_type: str | None) -> ServiceResponse`
- `delete_category(owner_account_id: str, category_id: str) -> ServiceResponse`

Todas usan el `_send` existente, que fija `ownerAccountId` en la query con el valor
de la sesión, adjunta `body`/`content_type` cuando corresponde y convierte fallos de
transporte, JSON inválido o 5xx en `CatalogApiUnavailable`.

## 4. Casos de uso y API de categorías

### Casos de uso

- `resolve_panel_owner(session_gateway, fes_session)`: delega en
  `AccountApiGateway.get_session`, propaga `AccountApiUnavailable` y mantiene el
  `AccountSession` resultante.
- `list_categories(catalog_gateway, owner_account_id)`: delega en el puerto común.
- `create_category(catalog_gateway, owner_account_id, body, content_type)`: delega
  el cuerpo y `Content-Type` sin tocarlos.
- `update_category(catalog_gateway, owner_account_id, category_id, body, content_type)`:
  delega con identificador y cuerpo opacos.
- `delete_category(catalog_gateway, owner_account_id, category_id)`: delega la baja.

### Guard de sesión

`src/categories/api/panel_session.py` expone `PanelCategorySessionGuardMixin` con el
mismo patrón que el guard de catálogo:

- Obtiene `fes_session` desde `request.COOKIES[SESSION_COOKIE_NAME]`.
- Resuelve la sesión con `build_account_api_gateway()` antes de atender la acción.
- Si `account-api` no está disponible: `503` con
  `{"error":"servicio_no_disponible","message":"El servicio de cuentas no está disponible. Inténtalo de nuevo más tarde."}`.
- Si falta cookie o la sesión no está autenticada (o no trae `account_id`): `401` con
  `{"error":"no_autenticado","message":"Debes iniciar sesión para gestionar las categorías."}`.
- En ambos casos no se invoca `catalog-api`.
- Si la sesión es válida, fija `self.owner_account_id` y delega en `_forward`, que
  captura `CatalogApiUnavailable` y responde `503` con
  `{"error":"servicio_no_disponible","message":"El servicio de catálogo no está disponible. Inténtalo de nuevo más tarde."}`.
- Los fallos de catálogo no eliminan ni modifican la cookie `fes_session`.

### Vista y rutas

`PanelCategoryViewSet(PanelCategorySessionGuardMixin, ViewSet)`:

- `list`: `GET /panel/categories`.
- `create`: `POST /panel/categories` con `request.body` y `request.META.get("CONTENT_TYPE")`.
- `update`: `PUT /panel/categories/{category_id}` con cuerpo y `Content-Type` intactos.
- `destroy`: `DELETE /panel/categories/{category_id}`.

`src/categories/api/urls.py` mapea el collection en `""` y el item en
`"/<str:category_id>"`; `src/config/urls.py` incluye
`path("panel/categories", include("categories.api.urls"))` para exponer exactamente
`/panel/categories` y `/panel/categories/{id}` sin barra final en el collection.

## 5. Contrato HTTP

| Panel | Reenvío a `catalog-api` | RF |
|---|---|---|
| `GET /panel/categories` | `GET /catalog/categories?ownerAccountId={id}` | RF-5, RF-6 |
| `POST /panel/categories` | `POST /catalog/categories?ownerAccountId={id}` + cuerpo y `Content-Type` recibidos | RF-5, RF-7, RF-11 |
| `PUT /panel/categories/{id}` | `PUT /catalog/categories/{id}?ownerAccountId={id}` + cuerpo y `Content-Type` recibidos | RF-5, RF-8, RF-11 |
| `DELETE /panel/categories/{id}` | `DELETE /catalog/categories/{id}?ownerAccountId={id}` | RF-5, RF-9 |
| `POST /panel/catalog/products` | Se conserva el reenvío actual; `categoryId`/`categoryName` viajan en el cuerpo intacto | RF-12 - RF-15 |
| `PUT /panel/catalog/products/{id}` | Se conserva el reenvío actual; `categoryId`/`categoryName` viajan en el cuerpo intacto | RF-12 - RF-15 |

Comportamiento de respuestas:

- `catalog-api` con estado no 5xx (2xx o 4xx): se responde el mismo estado y cuerpo,
  incluyendo errores de validación, categoría inexistente o de otra cuenta, y el campo
  `category` de productos tal cual.
- `catalog-api` con 5xx o inalcanzable: `503` con el cuerpo de servicio no disponible.
- Cualquier `ownerAccountId` enviado por el cliente en query o cuerpo no se usa para
  fijar el owner: el cliente siempre agrega el de la sesión en la query; el cuerpo se
  reenvía opaco y `catalog-api` resuelve la propiedad con el owner autoritativo.
- Errores propios de la frontera siempre con shape `{"error","message"}` y mensajes en
  español.

## 6. Productos y categoría (sin cambios de contrato)

No se modifica la vista, casos de uso ni cliente de productos. Se agregan pruebas de
contrato que demuestren que:

- `POST` y `PUT /panel/catalog/products` reenvían `categoryId` y `categoryName` byte a
  byte dentro del cuerpo, con su `Content-Type` original.
- Las respuestas de `GET`/`POST`/`PUT` que incluyan el campo `category` se devuelven
  sin reconstruir ni normalizar.
- Los errores no 5xx de `catalog-api` en productos se propagan y los 5xx/red se
  traducen a `503`, sin tocar la cookie.

## 7. Configuración, rutas existentes y CORS

- `INSTALLED_APPS`: agregar `"categories"`. No hay variables de entorno nuevas.
- `config/urls.py`: agregar `path("panel/categories", include("categories.api.urls"))`
  conservando todas las rutas existentes de identidad, catálogo de productos, tienda,
  analítica, notificaciones y health.
- `CORS_ALLOW_CREDENTIALS`, `CORS_ALLOWED_ORIGINS` y `PANEL_PUBLIC_ORIGIN` no cambian.
- `/health/live` y `/health/ready` no cambian.
- No se crean tablas ni migraciones.

## 8. Pruebas previstas

| Ubicación | Cobertura |
|---|---|
| `tests/common/test_catalog_api_client.py` | Métodos de categorías: paths, método HTTP, `ownerAccountId` de sesión, cuerpo/`Content-Type`, 2xx/4xx como `ServiceResponse`, 5xx/red como `CatalogApiUnavailable`. |
| `tests/categories/test_use_cases.py` | Delegación de listado, creación, actualización y eliminación; cuerpo y `Content-Type` intactos; resolución de sesión y propagación de `AccountApiUnavailable`. |
| `tests/categories/test_ports.py` | Fakes conformes a `CatalogApiGateway` ampliado. |
| `tests/categories/test_panel_category_viewset.py` | 401 sin cookie/sesión anónima sin reenvío; 503 de cuentas sin reenvío; owner de sesión ignorando `ownerAccountId` del cliente; cuerpo/`Content-Type` opacos; proxy 2xx/4xx; 503 de catálogo; cookie intacta. |
| `tests/integration/test_panel_category_urls.py` o ampliación de URLs | Resolución de `/panel/categories` y `/panel/categories/{id}`; preservación de rutas existentes y health. |
| `tests/integration/test_panel_category_operations.py` | Flujo completo con gateways falsos; creación/edición/borrado/listado; propagación de errores; `categoryId`/`categoryName` en productos y `category` en respuestas. |
| `tests/integration/test_rf_closure.py` o equivalente | `categories` sin modelos ni `migrations/`; CORS con credenciales y health conservados. |

La suite debe mantener `make verify` en verde (Ruff, formato, checks de Django,
`makemigrations --check` y cobertura ≥ 90 %).

## 9. Riesgos

- **Contrato cross-repo de `catalog-api`:** se asume que `catalog-api` acepta
  `/catalog/categories`, `{id}` y `ownerAccountId` en query. Cambios allí impactan esta
  frontera.
- **Ambigüedad `ownerAccountId` en cuerpo vs. reenvío opaco:** se resuelve fijando el
  owner autoritativo en query y no interpretando el cuerpo; la prueba de contrato debe
  verificar que el owner usado es el de la sesión.
- **Ruta sin barra final:** el mapeo manual con collection en `""` e item en
  `"/<str:category_id>"` debe probarse con `resolve()` para evitar rutas rotas.
- **Fakes de ejercicios existentes:** al ampliar `CatalogApiGateway`, los fakes de
  pruebas deben cubrir los nuevos métodos para no romper pruebas de conformidad.
- **Cobertura:** las ramas de error (401, 503 de cuentas, 503 de catálogo, cookie
  intacta, 4xx propagado) requieren pruebas explícitas para mantener el mínimo del 90 %.

## 10. Trazabilidad RF → plan

| RF | Cómo se cubre en el plan |
|---|---|
| RF-1 | App `categories`, `PanelCategoryViewSet`, `categories/api/urls.py` y registro en `config/urls.py` (§3, §4, §5). |
| RF-2 | `PanelCategorySessionGuardMixin` y `resolve_panel_owner` con `AccountApiGateway` (§4). |
| RF-3 | Guard responde 401 con shape `{"error","message"}` y corta antes de catálogo (§4, §5, §8). |
| RF-4 | Guard traduce `AccountApiUnavailable` a 503 con shape `{"error","message"}` y corta antes de catálogo (§4, §5). |
| RF-5 | Puerto/cliente común agregan/usan `/catalog/categories` con `ownerAccountId` de sesión (§3, §5). |
| RF-6 | `list_categories` + `GET /catalog/categories?ownerAccountId={id}` (§3, §4, §5). |
| RF-7 | `create_category` + `POST /catalog/categories?ownerAccountId={id}` (§3, §4, §5). |
| RF-8 | `update_category` + `PUT /catalog/categories/{id}?ownerAccountId={id}` (§3, §4, §5). |
| RF-9 | `delete_category` + `DELETE /catalog/categories/{id}?ownerAccountId={id}` (§3, §4, §5). |
| RF-10 | El owner sale siempre de `session.account_id`; el enviado por el cliente se ignora para fijar la query (§2, §4, §5, §8). |
| RF-11 | `request.body` y `request.META["CONTENT_TYPE"]` se reenvían sin modificar (§2, §4, §5). |
| RF-12 | `ServiceResponse` propaga estado y cuerpo 2xx/4xx de categorías y productos (§2, §5, §6). |
| RF-13 | `CatalogApiUnavailable` se traduce a 503 en categorías y productos (§2, §4, §5, §6). |
| RF-14 | Productos conservan reenvío opaco de cuerpo; pruebas cubren `categoryId`/`categoryName` (§6, §8). |
| RF-15 | Las respuestas de productos se devuelven sin modificar; pruebas cubren campo `category` (§6, §8). |
| RF-16 | App `categories` sin `models.py` ni `migrations/`; sin migraciones nuevas (§1, §3, §7, §8). |
| RF-17 | No se valida ni normaliza el dominio; el panel solo resuelve sesión y reenvía (§2, §4, §6). |
| RF-18 | Se preservan las rutas existentes en `config/urls.py` y sus pruebas (§7, §8). |
| RF-19 | Health views y rutas `/health/live` y `/health/ready` intactas (§7, §8). |
| RF-20 | Cuerpos de error propios con shape `{"error","message"}` en español (§4, §5). |
| RF-21 | Los fallos de catálogo devuelven 503 sin borrar ni modificar la cookie de sesión (§2, §4, §8). |
| RF-22 | Settings CORS y middleware sin cambios; prueba de preflight conservada (§7, §8). |

## 11. Fuera de alcance

- Persistir categorías o reglas de dominio en `panel-api`.
- Validar, normalizar o reconstruir `categoryId`, `categoryName` o `category`.
- Modificar el contrato existente de `/panel/catalog/products` más allá de las pruebas
  de no regresión.
- Añadir autenticación distinta de la sesión compartida `fes_session`.
- Cambiar rutas existentes, health, CORS o configuración de entorno.
- Crear modelos, migraciones o clientes de microservicio fuera de `common/`.
