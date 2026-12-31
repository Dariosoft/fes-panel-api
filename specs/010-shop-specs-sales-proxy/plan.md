# Plan 010 — Proxy de shop_specs y ventas del vendedor

Plan técnico de implementación de `specs/010-shop-specs-sales-proxy/spec.md`.
Respeta la arquitectura real de `panel-api` en `src/`: módulos por capacidad de
negocio con capas `api`, `use_cases`, `ports`, `dtos`, `domain` e
`infrastructure`, y contratos, puertos, DTOs, errores, clientes HTTP y factory
compartidos en `common/`.

## 1. Objetivo técnico

Exponer siete rutas bajo `/panel` como frontera stateless hacia `account-api`
(`shop_specs`) y `order-api` (ventas del vendedor):

| Panel | Upstream | Método |
|---|---|---|
| `GET /panel/shop/specs` | `GET /accounts/shop-specs` (`account-api`) | GET |
| `PUT /panel/shop/specs` | `PUT /accounts/shop-specs` (`account-api`) | PUT |
| `GET /panel/sales` | `GET /orders/sales` (`order-api`) | GET |
| `GET /panel/sales/{orderId}` | `GET /orders/sales/{orderId}` (`order-api`) | GET |
| `POST /panel/sales/{orderId}/accept` | `POST /orders/sales/{orderId}/accept` (`order-api`) | POST |
| `PUT /panel/sales/{orderId}/items` | `PUT /orders/sales/{orderId}/items` (`order-api`) | PUT |
| `POST /panel/sales/{orderId}/ship` | `POST /orders/sales/{orderId}/ship` (`order-api`) | POST |

Antes de reenviar cualquiera de las siete operaciones, el panel resuelve la
sesión contra `account-api` con el guard/mixin existente del panel; responde
401/503 con el cuerpo estándar del panel cuando corresponde y, con sesión
válida, reenvía cookies, encabezado CSRF, cuerpo, `Content-Type` y todos los
query params recibidos tal cual, sin whitelist. **RF-1 a RF-13**

`panel-api` no persiste datos de tienda, pedidos, ítems, totales, stock ni
estados, no crea modelos ni migraciones y no agrega lógica de negocio.
**RF-29 a RF-31, RF-38**

## 2. Decisiones técnicas y su motivo

| Decisión | Motivo | RF |
|---|---|---|
| Reutilizar `PanelSessionGuardMixin` de `common/panel_session.py` en un guard por módulo (`shops/api/panel_session.py` y `sales/api/panel_session.py`) | Resuelve la sesión contra `account-api` antes de reenviar y devuelve 401/503 con el cuerpo estándar del panel sin inventar autenticación nueva. | RF-8 a RF-10, RF-28 |
| Enviar a los upstream la cookie `fes_session`, la cookie `XSRF-TOKEN` y el encabezado `X-XSRF-TOKEN` recibidos | Conserva la sesión y CSRF existentes; `account-api` y `order-api` siguen validando la pertenencia y los permisos. | RF-11, RF-12 |
| Reenviar el query string crudo recibido (`request.META["QUERY_STRING"]`) mediante un helper común `append_raw_query` | Evita whitelists y reinterpretaciones; preserva `page`/`size` de ventas y futuros filtros tal cual llegaron. | RF-13, RF-16, RF-41 |
| Extender `AccountApiGateway`/`AccountApiClient` con `shop_specs` y crear `OrderApiGateway`/`OrderApiClient` | Mantiene el patrón común de puerto + adaptador + factory ya usado por sesión, tienda, catálogo, analítica y notificaciones. | RF-14 a RF-22 |
| Extraer los helpers de reenvío de contexto (`Cookie`, `X-XSRF-TOKEN`) y filtrado de `Set-Cookie` a un módulo compartido de clientes | Evita duplicar la lógica de sesión/CSRF y el filtrado de cookies de sesión/CSRF entre `account-api` y `order-api`. | RF-11, RF-12, RF-23 |
| Capturar `Set-Cookie` de ambos upstream con `request_json_response` y propagar solo cookies de sesión/CSRF con `propagate_account_cookies` | Mantiene la sesión del panel sincronizada si un upstream la refresca, sin exponer otras cookies. | RF-23 |
| Usar `APIView` para `PanelShopSpecsView` y `ViewSet` para `PanelSalesViewSet` con mapeo manual de rutas | `shop_specs` es un único recurso con GET/PUT; ventas comparte un agregado con acciones `list`, `retrieve`, `accept`, `update_items` y `ship`. Sigue `python-clean-code` y el estilo de `catalog`. | RF-1 a RF-7 |
| Ampliar la app `shops` para `/panel/shop/specs` y crear la app `sales` para ventas | `shops` ya posee la frontera `/panel/shop`; ventas es una capacidad distinta. Ambas viven como apps de negocio sin `models.py` ni `migrations/`. | RF-1 a RF-7, RF-29, RF-30 |
| Reutilizar los bodies de error estándar del panel (`servicio_no_disponible`, `no_autenticado`) y mapear 5xx/red/timeout a `503` | Homogeneiza los fallos de disponibilidad sin traducir errores de negocio 4xx de los upstream. | RF-24 a RF-27, RF-39 a RF-43 |
| No crear rutas para `GET /accounts/shop-specs/by-account/{accountId}` ni whitelists de query | El contrato del panel en este corte solo incluye las siete rutas acordadas y el reenvío crudo de query params. | RF-1 a RF-7, RF-13 |

## 3. Estructura objetivo

Sobre el layout real existente (`src/` + `tests/`):

```text
src/
├── common/
│   ├── contracts/
│   │   ├── account_api.py                    # + ACCOUNT_SHOP_SPECS_PATH = "/accounts/shop-specs"
│   │   └── order_api.py                      # nuevo: rutas /orders/sales...
│   ├── errors/
│   │   ├── order_api_unavailable.py          # nuevo: OrderApiUnavailable
│   │   └── __init__.py                       # exporta OrderApiUnavailable
│   ├── ports/
│   │   ├── account_api_gateway.py            # + get_shop_specs / save_shop_specs
│   │   ├── order_api_gateway.py              # nuevo: OrderApiGateway
│   │   └── __init__.py
│   ├── infrastructure/
│   │   ├── client_factory.py                 # + build_order_api_gateway
│   │   ├── __init__.py                       # exporta build_order_api_gateway
│   │   └── clients/
│   │       ├── context_forwarding.py         # nuevo: cabeceras de contexto y filtro cookies
│   │       ├── account_api_client.py         # + sección ShopSpecsController
│   │       ├── order_api_client.py           # nuevo: SalesController
│   │       └── __init__.py
│   └── http.py                               # + append_raw_query
├── shops/
│   ├── api/
│   │   ├── panel_session.py                  # nuevo: PanelShopSpecsSessionGuardMixin
│   │   ├── urls.py                           # + path("specs", PanelShopSpecsView...)
│   │   └── views/
│   │       ├── panel_shop_specs.py           # nuevo: PanelShopSpecsView
│   │       └── __init__.py
│   └── use_cases/
│       ├── get_shop_specs.py                 # nuevo
│       ├── save_shop_specs.py                # nuevo
│       └── __init__.py
├── sales/
│   ├── __init__.py
│   ├── apps.py                               # SalesConfig(label="sales")
│   ├── api/
│   │   ├── __init__.py
│   │   ├── panel_session.py                  # PanelSalesSessionGuardMixin
│   │   ├── urls.py                           # rutas /panel/sales...
│   │   └── views/
│   │       ├── __init__.py
│   │       └── panel_sales.py                # PanelSalesViewSet
│   └── use_cases/
│       ├── __init__.py
│       ├── list_sales.py
│       ├── get_sale.py
│       ├── accept_sale.py
│       ├── update_sale_items.py
│       └── ship_sale.py
└── config/
    ├── settings.py                           # + ORDER_API_BASE_URL, ORDER_API_TIMEOUT_SECONDS, "sales"
    └── urls.py                               # + path("panel/sales", include("sales.api.urls"))
tests/
├── common/
│   ├── test_http.py                          # + append_raw_query
│   ├── test_account_api_client.py            # + shop_specs
│   ├── test_order_api_client.py              # nuevo
│   └── test_client_factory.py                # + order gateway
├── shops/
│   ├── fakes.py                              # + métodos shop_specs
│   ├── test_use_cases.py                     # + shop_specs
│   └── test_ports.py                         # + conformidad
├── sales/
│   ├── __init__.py
│   ├── fakes.py
│   ├── test_use_cases.py
│   └── test_ports.py
└── integration/
    ├── test_panel_shop_specs_operations.py   # nuevo
    ├── test_panel_sales_operations.py        # nuevo
    ├── test_panel_proxy_urls.py              # + rutas y CORS
    └── test_rf_closure.py                    # + no persistencia y rutas
```

No se crean `src/sales/models.py`, `src/sales/migrations/`, ni cambios de
persistencia en `shops` o `common`.

## 4. Contrato de servicios y transporte

### 4.1 Contratos comunes

`src/common/contracts/account_api.py` suma:

- `ACCOUNT_SHOP_SPECS_PATH = "/accounts/shop-specs"`

El contrato de `account-api` incluye además
`GET /accounts/shop-specs/by-account/{accountId}` con el mismo objeto de tienda;
`panel-api` no lo consume ni expone una ruta para él en este corte.

`src/common/contracts/order_api.py` nuevo define:

- `ORDER_SALES_PATH = "/orders/sales"`
- `ORDER_SALE_ITEM_PATH = "/orders/sales/{order_id}"`
- `ORDER_SALE_ACCEPT_PATH = "/orders/sales/{order_id}/accept"`
- `ORDER_SALE_ITEMS_PATH = "/orders/sales/{order_id}/items"`
- `ORDER_SALE_SHIP_PATH = "/orders/sales/{order_id}/ship"`

Contratos considerados en la frontera, sin transformarlos:

- `shop_specs` (`account-api`): una sola fila por tienda con columnas `id`,
  `shop_id`, `whatsapp_phone`, `contact_email` y `contact_method`;
  `GET /accounts/shop-specs` devuelve un único objeto
  `{id, shopId, whatsappPhone, contactEmail, contactMethod}`;
  `PUT /accounts/shop-specs` acepta `{whatsappPhone, contactEmail, contactMethod}`
  y devuelve el objeto actualizado; `GET /accounts/shop-specs/by-account/{accountId}`
  devuelve el mismo objeto. No hay lista de filas, ni batch `[{id, value}]`, ni
  campos `type`, `label`, `description` o `extras`.
- Ventas (`order-api`): una orden puede tener ítems en múltiples monedas y las
  respuestas de listado, detalle y edición exponen
  `totalsByCurrency: [{currency, total}]` (en lugar de un único `total`/`currency`);
  estados `PLACED`, `PREPARING`, `SHIPPED`, `RECEIVED`;
  `GET /orders/sales` paginado (`page`/`size`, 20 por defecto); el detalle
  incluye `permissions` como lista de acciones y `timeline` con
  `{eventType, occurredAt, actorRole}`. `panel-api` reenvía el JSON sin cambios.
  **RF-14 a RF-20, RF-39 a RF-43**

### 4.2 Query string y cuerpo

- `common/http.py` incorpora `append_raw_query(path: str, query_string: str | None) -> str`
  que devuelve `path` si no hay query o `f"{path}?{query_string}"` en caso
  contrario, sin parsear, ordenar ni filtrar. Se usa en ambos clientes.
- Cada vista lee `request.META.get("QUERY_STRING", "")` y lo pasa al caso de
  uso y al cliente; aplica a las siete rutas. **RF-13**
- `PUT /panel/shop/specs` y `PUT /panel/sales/{orderId}/items` leen
  `request.body` y `request.META.get("CONTENT_TYPE")` y los reenvían sin
  parsear ni reconstruir. **RF-24, RF-40**
- Las operaciones `GET`, `POST /accept` y `POST /ship` no agregan cuerpo
  propio; el método y la ruta son los del contrato. **RF-14 a RF-20**

### 4.3 Puertos, clientes, errores y factory

- `AccountApiGateway` suma:
  - `get_shop_specs(context: AccountRequestContext, query_string: str = "") -> ServiceResponse`
  - `save_shop_specs(context: AccountRequestContext, body: bytes, content_type: str | None, query_string: str = "") -> ServiceResponse`
- `AccountApiClient` agrega sección `ShopSpecsController` con esos dos métodos,
  usando `GET/PUT ACCOUNT_SHOP_SPECS_PATH`, cabeceras de contexto, query crudo,
  `request_json_response` y filtrado de `Set-Cookie` de sesión/CSRF; traduce
  `RemoteServiceError` a `AccountApiUnavailable`. **RF-14, RF-15, RF-21, RF-23, RF-25, RF-26**
- Nuevo `OrderApiGateway`:
  - `list_sales(context, query_string="") -> ServiceResponse`
  - `get_sale(context, order_id, query_string="") -> ServiceResponse`
  - `accept_sale(context, order_id, query_string="") -> ServiceResponse`
  - `update_sale_items(context, order_id, body, content_type, query_string="") -> ServiceResponse`
  - `ship_sale(context, order_id, query_string="") -> ServiceResponse`
- Nuevo `OrderApiClient` con sección `SalesController` y `Privates`; usa las
  rutas de `order_api.py`, reenvía cabeceras de contexto y query crudo, captura
  `Set-Cookie` con `request_json_response` y traduce `RemoteServiceError` a
  `OrderApiUnavailable`. **RF-16 a RF-23, RF-25 a RF-27**
- Nuevo `common/errors/order_api_unavailable.py` con `OrderApiUnavailable`,
  exportado en `common/errors/__init__.py`.
- Nuevo `common/infrastructure/clients/context_forwarding.py` con helpers para
  componer `Cookie` y CSRF desde `AccountRequestContext` y para filtrar
  `Set-Cookie` a `ACCOUNT_COOKIE_NAMES`; `AccountApiClient` y `OrderApiClient`
  lo reutilizan. **RF-11, RF-12, RF-23**
- `common/infrastructure/client_factory.py` agrega
  `build_order_api_gateway()` con `settings.ORDER_API_BASE_URL` y
  `settings.ORDER_API_TIMEOUT_SECONDS`; se exporta en
  `common/infrastructure/__init__.py`. **RF-22, RF-27**

## 5. Sesión, guard/mixin y errores

- `shops/api/panel_session.py`: `PanelShopSpecsSessionGuardMixin` extiende
  `PanelSessionGuardMixin` con:
  - `unauthenticated_body` en español para el 401;
  - `_session_gateway()` y `_account_gateway()` con `build_account_api_gateway()`;
  - `_forward_account(operation)` que captura `AccountApiUnavailable` y responde
    503 con `{"error":"servicio_no_disponible","message":"El servicio de cuentas no está disponible. Inténtalo de nuevo más tarde."}`,
    y en el camino feliz devuelve `Response(result.body, status=result.status_code)`
    propagando cookies con `propagate_account_cookies`.
- `sales/api/panel_session.py`: `PanelSalesSessionGuardMixin` extiende
  `PanelSessionGuardMixin` con:
  - `unauthenticated_body` en español para el 401;
  - `_session_gateway()` con `build_account_api_gateway()`;
  - `_order_gateway()` con `build_order_api_gateway()`;
  - `_forward_order(operation)` que captura `OrderApiUnavailable` y responde
    503 con `{"error":"servicio_no_disponible","message":"El servicio de pedidos no está disponible. Inténtalo de nuevo más tarde."}`,
    propagando cookies de la respuesta.
- El `initial` heredado de `PanelSessionGuardMixin` resuelve la sesión contra
  `account-api` antes de ejecutar la acción; si no hay sesión autenticada
  levanta 401 con `unauthenticated_body`; si `account-api` falla levanta 503
  con el cuerpo estándar de cuentas. **RF-8 a RF-11, RF-28, RF-38**
- Las vistas leen `build_account_request_context(request)` para reenviar
  cookies y CSRF, y `request.META["QUERY_STRING"]` para el query crudo.
- Los estados 4xx de `account-api` u `order-api` se propagan con su cuerpo sin
  traducirlos; 5xx, timeout, red o respuesta no utilizable se traducen en el
  cliente a la excepción de servicio no disponible y en la vista a 503.
  **RF-25, RF-26, RF-39, RF-41 a RF-43**
- Ningún error de upstream borra ni invalida `fes_session`; el panel solo
  propaga `Set-Cookie` cuando el upstream lo envía. **RF-23, RF-38**

## 6. Casos de uso, vistas y rutas

### 6.1 App `shops` (`/panel/shop/specs`)

- `use_cases/get_shop_specs.py`: `get_shop_specs(gateway, context, query_string)`
  delega en `gateway.get_shop_specs(context, query_string)`.
- `use_cases/save_shop_specs.py`: `save_shop_specs(gateway, context, body, content_type, query_string)`
  delega en `gateway.save_shop_specs(context, body, content_type, query_string)`.
- `api/views/panel_shop_specs.py`: `PanelShopSpecsView(PanelShopSpecsSessionGuardMixin, APIView)`
  con `permission_classes = [AllowAny]` y `authentication_classes = []`:
  - `get(request)` construye contexto, query crudo y llama
    `_forward_account(lambda gateway: get_shop_specs(...))`.
  - `put(request)` lee `request.body`, `Content-Type` y query crudo y llama
    `_forward_account(lambda gateway: save_shop_specs(...))`.
- `shops/api/urls.py` conserva `path("", PanelShopView...)` y añade
  `path("specs", PanelShopSpecsView.as_view(), name="panel-shop-specs")`.
  `config/urls.py` conserva `path("panel/shop", include("shops.api.urls"))`.
  **RF-1, RF-2, RF-14, RF-15, RF-39, RF-40**

### 6.2 App `sales` (`/panel/sales`)

- `use_cases/`: un archivo por operación (`list_sales`, `get_sale`,
  `accept_sale`, `update_sale_items`, `ship_sale`), todos delgados y sin
  validaciones ni reglas de negocio; delegan en `OrderApiGateway` con
  `context`, `order_id`, `query_string` y, en `update_sale_items`, `body` y
  `content_type`.
- `api/views/panel_sales.py`: `PanelSalesViewSet(PanelSalesSessionGuardMixin, ViewSet)`
  con `permission_classes = [AllowAny]` y `authentication_classes = []`:
  - `list(request)` → `GET /panel/sales`.
  - `retrieve(request, order_id)` → `GET /panel/sales/{orderId}`.
  - `accept(request, order_id)` → `POST /panel/sales/{orderId}/accept`.
  - `update_items(request, order_id)` → `PUT /panel/sales/{orderId}/items`,
    reenviando `request.body` y `Content-Type`.
  - `ship(request, order_id)` → `POST /panel/sales/{orderId}/ship`.
  Cada acción lee el query crudo y delega en `_forward_order`.
- `sales/api/urls.py` mapea manualmente las cinco rutas con
  `PanelSalesViewSet.as_view(...)` sin barra final:
  - `""` → `{"get": "list"}` (`panel-sales`)
  - `<str:order_id>` → `{"get": "retrieve"}` (`panel-sale`)
  - `<str:order_id>/accept` → `{"post": "accept"}` (`panel-sale-accept`)
  - `<str:order_id>/items` → `{"put": "update_items"}` (`panel-sale-items`)
  - `<str:order_id>/ship` → `{"post": "ship"}` (`panel-sale-ship`)
- `config/urls.py` añade `path("panel/sales", include("sales.api.urls"))`.
  **RF-3 a RF-7, RF-16 a RF-20, RF-41 a RF-43**

## 7. Configuración, CORS y no persistencia

- `config/settings.py` añade:
  - `ORDER_API_BASE_URL` con default `http://order-api.apps.svc.cluster.local:8080`
    y `.rstrip("/")`.
  - `ORDER_API_TIMEOUT_SECONDS` con default `5` (float, configurable por entorno).
  - `"sales"` en `INSTALLED_APPS`.
- Se reutilizan `ACCOUNT_API_BASE_URL`, `ACCOUNT_API_TIMEOUT_SECONDS`,
  `CORS_ALLOW_CREDENTIALS`, `CORS_ALLOWED_ORIGINS` y `CORS_ALLOW_HEADERS`
  (incluye `x-xsrf-token`); CORS cubre los nuevos métodos/rutas.
  **RF-21, RF-22, RF-27, RF-37**
- `shops` añade `panel_session.py`, `panel_shop_specs.py` y dos casos de uso;
  `sales` se registra como app nueva sin `models.py` ni `migrations/`. No se
  crean tablas ni migraciones. **RF-29, RF-30**
- Se conservan las rutas y vistas existentes (`identity`, `catalog`,
  `categories`, `shops` `/panel/shop`, `analytics`, `notifications`) y
  `/health/live`, `/health/ready`. **RF-35, RF-36**

## 8. Pruebas previstas

| Ubicación | Qué verificar | RF |
|---|---|---|
| `tests/common/test_http.py` | `append_raw_query` preserva query vacío, `page=1&size=20`, filtros repetidos y codificación tal cual; `request_json_response` existente sin regresión. | RF-13 |
| `tests/common/test_account_api_client.py` | `get_shop_specs`/`save_shop_specs` usan `GET/PUT /accounts/shop-specs`; reenvían cookie, CSRF, body, `Content-Type` y query crudo; propagan el objeto de tienda `{id, shopId, whatsappPhone, contactEmail, contactMethod}` y el cuerpo `{whatsappPhone, contactEmail, contactMethod}` con estados 2xx/4xx; `Set-Cookie` filtrado; 5xx/red → `AccountApiUnavailable`. | RF-11 a RF-15, RF-21, RF-23 a RF-27, RF-39, RF-40 |
| `tests/common/test_order_api_client.py` | Las cinco operaciones usan método y ruta `order-api` correctos; query crudo (`page`/`size` y filtros); body y `Content-Type` en `items`; respuesta paginada, `permissions` y `timeline` propagados; `Set-Cookie` filtrado; 5xx/red → `OrderApiUnavailable`. | RF-11 a RF-13, RF-16 a RF-20, RF-23 a RF-27, RF-41 a RF-43 |
| `tests/common/test_client_factory.py` | `build_order_api_gateway` usa `ORDER_API_BASE_URL` y `ORDER_API_TIMEOUT_SECONDS`; `build_account_api_gateway` sin cambios. | RF-21, RF-22, RF-27 |
| `tests/shops/test_use_cases.py`, `test_ports.py`, `fakes.py` | `get_shop_specs`/`save_shop_specs` delegan argumentos verbatim; fake conforme al `AccountApiGateway` ampliado. | RF-14, RF-15, RF-24, RF-40 |
| `tests/sales/test_use_cases.py`, `test_ports.py`, `fakes.py` | Los cinco casos de uso delegan en el `OrderApiGateway` sin validar ni transformar; fake conforme al protocolo. | RF-16 a RF-20, RF-24, RF-31, RF-42, RF-43 |
| `tests/integration/test_panel_shop_specs_operations.py` | Guard resuelve sesión: sin sesión 401 `no_autenticado` sin reenvío; `account-api` caído en sesión 503 estándar sin reenvío; con sesión reenvía cookies/CSRF/query/body/`Content-Type`; GET/PUT propagan el objeto de tienda `{id, shopId, whatsappPhone, contactEmail, contactMethod}` y el cuerpo `{whatsappPhone, contactEmail, contactMethod}`; 4xx propagado; 5xx → 503; `Set-Cookie` propagado; la respuesta no contiene lista de filas ni campos `label`, `value`, `type`, `description`, `extras`. | RF-1, RF-2, RF-8 a RF-15, RF-23 a RF-26, RF-38 a RF-40 |
| `tests/integration/test_panel_sales_operations.py` | Guard 401/503 sin reenvío; listado reenvía `page`/`size` y filtros tal cual y propaga `totalsByCurrency: [{currency, total}]`; detalle devuelve `permissions`, `timeline` `{eventType, occurredAt, actorRole}` y `totalsByCurrency`; accept/items/ship reenvían método/ruta/body con el JSON intacto; 4xx por estado o pertenencia se propaga; 5xx → 503 con cuerpo de pedidos; estados `PLACED`/`PREPARING`/`SHIPPED`/`RECEIVED` sin reinterpretar; `Set-Cookie` propagado. | RF-3 a RF-13, RF-16 a RF-20, RF-23 a RF-26, RF-31, RF-38, RF-41 a RF-43 |
| `tests/integration/test_panel_proxy_urls.py`, `test_rf_closure.py` | Las siete rutas resuelven con sus métodos; se conservan identidad, catálogo, categorías, `/panel/shop`, analítica, notificaciones, health y preflight CORS con credenciales; `sales` y `shops` no añaden modelos ni migraciones; no hay lógica de negocio ni acceso a bases de pedidos en `panel-api`. | RF-1 a RF-7, RF-28 a RF-38 |

La suite debe mantener `make verify` en verde: Ruff, formato, checks de Django,
`makemigrations --check` y cobertura ≥ 90 %.

## 9. Riesgos

- **Ampliación de `AccountApiGateway`:** los fakes existentes en pruebas de
  `shops`, catálogo, categorías, identidad e integración deben implementar o
  heredar los nuevos métodos `get_shop_specs`/`save_shop_specs` para no romper
  su conformidad.
- **Query string crudo:** usar `request.META["QUERY_STRING"]` y no
  `request.GET.urlencode()` para no reordenar ni recodificar parámetros;
  revisar que las rutas sin query no añadan `?`.
- **Sesión doble validada:** el guard consulta `account-api` y luego el
  upstream vuelve a validar pertenencia/permisos; es el comportamiento
  acordado y debe documentarse en pruebas de integración con gateway mockeado.
- **Guardado de cookies:** `Set-Cookie` de `order-api` debe filtrarse a
  `fes_session`/`XSRF-TOKEN` y propagarse con los atributos recibidos; no se
  debe borrar la sesión ante un 503.
- **Contrato de `shop_specs` actualizado:** eliminar expectativas del contrato
  anterior de lista de filas (`label`, `value`, `type`, `description`, `extras`
  y payload `[{id, value}]`) y cubrir el objeto único de tienda
  `{id, shopId, whatsappPhone, contactEmail, contactMethod}` y el payload
  `{whatsappPhone, contactEmail, contactMethod}`.
- **Respuestas no JSON o vacías:** `common/http.py` normaliza cuerpo vacío y
  rechaza respuestas no objeto/array como `RemoteServiceError`; verificar que
  el mapeo a 503 sea el acordado y no rompa respuestas 2xx/4xx JSON.
- **Cobertura:** nuevas ramas de guard, errores upstream, filtrado de cookies,
  query vacío/con parámetros y métodos HTTP deben tener pruebas para mantener
  el mínimo del 90 %.

## 10. Trazabilidad RF → plan

| RF | Cómo se cubre en el plan |
|---|---|
| RF-1, RF-2 | `PanelShopSpecsView` y ruta `path("specs", ...)` en `shops/api/urls.py` (§6.1, §3). |
| RF-3 a RF-7 | `PanelSalesViewSet` y cinco rutas en `sales/api/urls.py`; include en `config/urls.py` (§6.2, §3). |
| RF-8, RF-9, RF-10 | Guard `PanelShopSpecsSessionGuardMixin`/`PanelSalesSessionGuardMixin` sobre `PanelSessionGuardMixin`: sesión previa, 401 y 503 estándar (§5, §8). |
| RF-11, RF-12 | Helpers de contexto reenvían `Cookie` (`fes_session`, `XSRF-TOKEN`) y `X-XSRF-TOKEN` en ambos clientes (§4.3, §5). |
| RF-13 | `append_raw_query` y `request.META["QUERY_STRING"]` en las siete rutas (§4.2, §8). |
| RF-14, RF-15 | `AccountApiGateway`/`AccountApiClient` + casos de uso y vista de `shop_specs` hacia `/accounts/shop-specs` (§4.3, §6.1). |
| RF-16 a RF-20 | `OrderApiGateway`/`OrderApiClient`, casos de uso y `PanelSalesViewSet` hacia `/orders/sales...` (§4.3, §6.2). |
| RF-21 | `build_account_api_gateway` reutilizado con `ACCOUNT_API_BASE_URL` (§4.3, §7). |
| RF-22 | `ORDER_API_BASE_URL` en settings y `build_order_api_gateway` (§4.3, §7). |
| RF-23 | `request_json_response`, filtro `ACCOUNT_COOKIE_NAMES` y `propagate_account_cookies` (§4.3, §5). |
| RF-24 | `request.body` y `Content-Type` reenviados sin parsear en PUT de specs e items (§4.2, §6). |
| RF-25 | `Response(result.body, status=result.status_code)` para respuestas no 5xx (§5, §8). |
| RF-26 | `AccountApiUnavailable`/`OrderApiUnavailable` → 503 con shape `{"error","message"}` en español (§4.3, §5). |
| RF-27 | `ORDER_API_TIMEOUT_SECONDS` y timeout existente de cuentas en los clientes (§4.3, §7). |
| RF-28 | Sin autenticación nueva: guard existente, `AllowAny`/`authentication_classes=[]` (§2, §5). |
| RF-29, RF-30 | Apps `shops`/`sales` sin `models.py` ni `migrations/`; sin persistencia (§3, §7). |
| RF-31 | Casos de uso y vistas delgados; sin reglas de estados, stock, totales ni propiedad (§5, §6, §8). |
| RF-32, RF-33, RF-34 | Sin lógica de direcciones, WhatsApp, enlaces ni UI en `panel-api` (§1, §7). |
| RF-35 | Se conservan rutas y vistas existentes y `/panel/shop` (§6, §7). |
| RF-36 | `/health/live` y `/health/ready` sin cambios (§7, §8). |
| RF-37 | CORS existente con credenciales y `x-xsrf-token` cubre nuevas rutas (§7, §8). |
| RF-38 | Manejo de 503 no borra ni invalida la cookie de sesión (§5, §8). |
| RF-39, RF-40 | Propagación sin transformar del objeto de tienda `{id, shopId, whatsappPhone, contactEmail, contactMethod}` y cuerpo `{whatsappPhone, contactEmail, contactMethod}` (§4.1, §4.2, §6.1, §8). |
| RF-41 | Query crudo `page`/`size` reenviado y página de `order-api` con `totalsByCurrency: [{currency, total}]` propagada sin recalcular (§4.2, §6.2, §8). |
| RF-42 | Detalle con `permissions`, `timeline` `{eventType, occurredAt, actorRole}` y `totalsByCurrency` propagado tal cual (§4.1, §6.2, §8). |
| RF-43 | Estados `PLACED`/`PREPARING`/`SHIPPED`/`RECEIVED` y totales por moneda reenviados sin traducir ni recalcular (§4.1, §8). |
