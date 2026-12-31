# UML 010 — Proxy de shop_specs y ventas del vendedor

Diagramas de la implementación planificada para `panel-api`, alineados con
`spec.md`, `plan.md` y `tasks.md`. La prosa está en español; los identificadores
Mermaid conservan los nombres previstos de código, rutas, cookies, variables de
entorno y contratos.

`panel-api` es solo frontera stateless: `account-api` posee la sesión
`fes_session`, las cuentas y `shop_specs`; `order-api` posee las ventas, sus
ítems, totales, estados, timeline y permisos. El panel resuelve primero la
sesión contra `account-api`, reenvía cookies/CSRF/query crudo/cuerpo y propaga
estado, cuerpo y `Set-Cookie` de sesión o CSRF sin persistir ni aplicar reglas de
negocio.

## 1. Estructura de componentes

```mermaid
flowchart TB
  Web["panel-web<br/>Cookie fes_session + XSRF-TOKEN<br/>Header X-XSRF-TOKEN"]

  subgraph Panel["panel-api (src/)"]
    subgraph Config["config"]
      Urls["config/urls.py<br/>panel/shop (incluye specs)<br/>panel/sales<br/>+ rutas existentes y health"]
      Settings["config/settings.py<br/>ACCOUNT_API_BASE_URL<br/>ACCOUNT_API_TIMEOUT_SECONDS<br/>ORDER_API_BASE_URL (default http://order-api.apps.svc.cluster.local:8080)<br/>ORDER_API_TIMEOUT_SECONDS<br/>PANEL_PUBLIC_ORIGIN, CORS"]
    end

    subgraph Shops["shops"]
      ShopsUrls["api/urls.py<br/>'' -> PanelShopView<br/>specs -> PanelShopSpecsView"]
      ShopsGuard["api/panel_session.py<br/>PanelShopSpecsSessionGuardMixin"]
      ShopsView["api/views/panel_shop_specs.py<br/>PanelShopSpecsView<br/>GET/PUT /panel/shop/specs"]
      ShopsUC["use_cases/<br/>get_shop_specs, save_shop_specs"]
    end

    subgraph Sales["sales (nueva app)"]
      SalesUrls["api/urls.py<br/>list, retrieve, accept, items, ship"]
      SalesGuard["api/panel_session.py<br/>PanelSalesSessionGuardMixin"]
      SalesView["api/views/panel_sales.py<br/>PanelSalesViewSet"]
      SalesUC["use_cases/<br/>list_sales, get_sale, accept_sale,<br/>update_sale_items, ship_sale"]
    end

    subgraph Common["common"]
      Contracts["contracts/account_api.py<br/>ACCOUNT_SHOP_SPECS_PATH = /accounts/shop-specs<br/>contracts/order_api.py<br/>ORDER_SALES_PATH, ORDER_SALE_ITEM_PATH,<br/>ORDER_SALE_ACCEPT_PATH, ORDER_SALE_ITEMS_PATH,<br/>ORDER_SALE_SHIP_PATH"]
      Session["panel_session.py<br/>PanelSessionGuardMixin<br/>(401/503 estándar)"]
      AccountPort["ports/account_api_gateway.py<br/>AccountApiGateway<br/>+ get_shop_specs, save_shop_specs"]
      OrderPort["ports/order_api_gateway.py<br/>OrderApiGateway<br/>list_sales, get_sale, accept_sale,<br/>update_sale_items, ship_sale"]
      Errors["errors/<br/>AccountApiUnavailable<br/>OrderApiUnavailable"]
      Factory["infrastructure/client_factory.py<br/>build_account_api_gateway<br/>build_order_api_gateway"]
      AccountClient["infrastructure/clients/account_api_client.py<br/>AccountApiClient + ShopSpecsController"]
      OrderClient["infrastructure/clients/order_api_client.py<br/>OrderApiClient + SalesController"]
      Forwarding["infrastructure/clients/context_forwarding.py<br/>Cookie/X-XSRF-TOKEN + filtro Set-Cookie"]
      Http["http.py<br/>request_json_response<br/>append_raw_query"]
      Cookies["identity/api/cookies.py<br/>build_account_request_context<br/>propagate_account_cookies"]
      Health["health/views.py<br/>/health/live, /health/ready"]
    end

    Other["Rutas existentes<br/>identidad, catálogo, categorías,<br/>/panel/shop, analítica, notificaciones"]
  end

  Accounts["account-api<br/>GET /accounts/session<br/>GET|PUT /accounts/shop-specs<br/>GET /accounts/shop-specs/by-account/{accountId}<br/>una fila por tienda {id, shopId, whatsappPhone, contactEmail, contactMethod}<br/>PUT body {whatsappPhone, contactEmail, contactMethod}"]
  Orders["order-api<br/>GET /orders/sales?page&size (20 por defecto)<br/>GET /orders/sales/{orderId}<br/>POST /orders/sales/{orderId}/accept<br/>PUT /orders/sales/{orderId}/items<br/>POST /orders/sales/{orderId}/ship<br/>estados PLACED/PREPARING/SHIPPED/RECEIVED<br/>ítems en múltiples monedas, totalsByCurrency [{currency, total}]<br/>detalle con permissions y timeline<br/>{eventType, occurredAt, actorRole}"]

  Web --> Urls
  Urls --> ShopsUrls
  Urls --> SalesUrls
  Urls --> Health
  Urls --> Other
  ShopsUrls --> ShopsView
  ShopsView --> ShopsGuard
  ShopsView --> ShopsUC
  ShopsView --> Cookies
  ShopsGuard --> Session
  ShopsGuard --> Factory
  ShopsUC --> AccountPort
  SalesUrls --> SalesView
  SalesView --> SalesGuard
  SalesView --> SalesUC
  SalesView --> Cookies
  SalesGuard --> Session
  SalesGuard --> Factory
  SalesUC --> OrderPort
  Factory --> AccountClient
  Factory --> OrderClient
  AccountClient ..|> AccountPort
  OrderClient ..|> OrderPort
  AccountClient --> Forwarding
  OrderClient --> Forwarding
  AccountClient --> Http
  OrderClient --> Http
  AccountClient --> Contracts
  OrderClient --> Contracts
  AccountClient --> Accounts
  OrderClient --> Orders
  AccountClient --> Errors
  OrderClient --> Errors
  ShopsView --> Settings
  SalesView --> Settings
```

## 2. Diagrama de clases

```mermaid
classDiagram
  direction TB

  class PanelSessionGuardMixin {
    +account_id_attribute = "owner_account_id"
    +unauthenticated_body: dict
    +initial(request, *args, **kwargs) None
    +handle_exception(exc) Response
  }

  class PanelShopSpecsSessionGuardMixin {
    +unauthenticated_body
    +_session_gateway() AccountApiGateway
    +_account_gateway() AccountApiGateway
    +_forward_account(operation) Response
  }

  class PanelSalesSessionGuardMixin {
    +unauthenticated_body
    +_session_gateway() AccountApiGateway
    +_order_gateway() OrderApiGateway
    +_forward_order(operation) Response
  }

  class PanelShopSpecsView {
    +permission_classes = [AllowAny]
    +authentication_classes = []
    +get(request) Response
    +put(request) Response
  }

  class PanelSalesViewSet {
    +permission_classes = [AllowAny]
    +authentication_classes = []
    +list(request) Response
    +retrieve(request, order_id) Response
    +accept(request, order_id) Response
    +update_items(request, order_id) Response
    +ship(request, order_id) Response
  }

  class get_shop_specs {
    <<use case>>
    +get_shop_specs(gateway, context, query_string) ServiceResponse
  }

  class save_shop_specs {
    <<use case>>
    +save_shop_specs(gateway, context, body, content_type, query_string) ServiceResponse
  }

  class list_sales {
    <<use case>>
    +list_sales(gateway, context, query_string) ServiceResponse
  }
  class get_sale {
    <<use case>>
    +get_sale(gateway, context, order_id, query_string) ServiceResponse
  }
  class accept_sale {
    <<use case>>
    +accept_sale(gateway, context, order_id, query_string) ServiceResponse
  }
  class update_sale_items {
    <<use case>>
    +update_sale_items(gateway, context, order_id, body, content_type, query_string) ServiceResponse
  }
  class ship_sale {
    <<use case>>
    +ship_sale(gateway, context, order_id, query_string) ServiceResponse
  }

  class AccountApiGateway {
    <<Protocol>>
    +get_session(context) AccountSession
    +get_shop_specs(context, query_string) ServiceResponse
    +save_shop_specs(context, body, content_type, query_string) ServiceResponse
  }

  class OrderApiGateway {
    <<Protocol>>
    +list_sales(context, query_string) ServiceResponse
    +get_sale(context, order_id, query_string) ServiceResponse
    +accept_sale(context, order_id, query_string) ServiceResponse
    +update_sale_items(context, order_id, body, content_type, query_string) ServiceResponse
    +ship_sale(context, order_id, query_string) ServiceResponse
  }

  class AccountApiClient {
    -_base_url: str
    -_timeout_seconds: float
    +get_shop_specs(context, query_string) ServiceResponse
    +save_shop_specs(context, body, content_type, query_string) ServiceResponse
  }

  class OrderApiClient {
    -_base_url: str
    -_timeout_seconds: float
    +list_sales(context, query_string) ServiceResponse
    +get_sale(context, order_id, query_string) ServiceResponse
    +accept_sale(context, order_id, query_string) ServiceResponse
    +update_sale_items(context, order_id, body, content_type, query_string) ServiceResponse
    +ship_sale(context, order_id, query_string) ServiceResponse
  }

  class ServiceResponse {
    +status_code: int
    +body: JsonBody
    +set_cookie_headers: tuple
  }

  class AccountApiUnavailable
  class OrderApiUnavailable

  class build_account_api_gateway {
    <<factory>>
    +build_account_api_gateway() AccountApiGateway
  }
  class build_order_api_gateway {
    <<factory>>
    +build_order_api_gateway() OrderApiGateway
  }

  class append_raw_query {
    <<common/http.py>>
    +append_raw_query(path, query_string) str
  }

  class ACCOUNT_SHOP_SPECS_PATH {
    <<constant>>
    = "/accounts/shop-specs"
  }

  class ORDER_SALES_PATHS {
    <<constants>>
    ORDER_SALES_PATH = "/orders/sales"
    ORDER_SALE_ITEM_PATH = "/orders/sales/{order_id}"
    ORDER_SALE_ACCEPT_PATH = "/orders/sales/{order_id}/accept"
    ORDER_SALE_ITEMS_PATH = "/orders/sales/{order_id}/items"
    ORDER_SALE_SHIP_PATH = "/orders/sales/{order_id}/ship"
  }

  PanelShopSpecsSessionGuardMixin --|> PanelSessionGuardMixin
  PanelSalesSessionGuardMixin --|> PanelSessionGuardMixin
  PanelShopSpecsView --> PanelShopSpecsSessionGuardMixin
  PanelSalesViewSet --> PanelSalesSessionGuardMixin

  PanelShopSpecsView --> get_shop_specs
  PanelShopSpecsView --> save_shop_specs
  PanelSalesViewSet --> list_sales
  PanelSalesViewSet --> get_sale
  PanelSalesViewSet --> accept_sale
  PanelSalesViewSet --> update_sale_items
  PanelSalesViewSet --> ship_sale

  get_shop_specs --> AccountApiGateway
  save_shop_specs --> AccountApiGateway
  list_sales --> OrderApiGateway
  get_sale --> OrderApiGateway
  accept_sale --> OrderApiGateway
  update_sale_items --> OrderApiGateway
  ship_sale --> OrderApiGateway

  get_shop_specs ..> ServiceResponse
  save_shop_specs ..> ServiceResponse
  list_sales ..> ServiceResponse
  get_sale ..> ServiceResponse
  accept_sale ..> ServiceResponse
  update_sale_items ..> ServiceResponse
  ship_sale ..> ServiceResponse

  AccountApiClient ..|> AccountApiGateway
  OrderApiClient ..|> OrderApiGateway
  build_account_api_gateway ..> AccountApiClient
  build_order_api_gateway ..> OrderApiClient
  PanelShopSpecsSessionGuardMixin ..> build_account_api_gateway
  PanelSalesSessionGuardMixin ..> build_account_api_gateway
  PanelSalesSessionGuardMixin ..> build_order_api_gateway

  AccountApiClient --> append_raw_query
  OrderApiClient --> append_raw_query
  AccountApiClient ..> ACCOUNT_SHOP_SPECS_PATH
  OrderApiClient ..> ORDER_SALES_PATHS
  AccountApiClient ..> AccountApiUnavailable
  OrderApiClient ..> OrderApiUnavailable
```

## 3. Secuencia — flujo principal con sesión previa y reenvío

El flujo aplica a las siete rutas del proxy. El ejemplo muestra
`GET /panel/sales?page=1&size=20` hacia `order-api`; para `shop_specs` cambia el
upstream a `account-api` y los métodos `get_shop_specs`/`save_shop_specs`. En
`PUT /panel/shop/specs` y `PUT /panel/sales/{orderId}/items` se reenvían además
`request.body` y `Content-Type` recibidos.

```mermaid
sequenceDiagram
  actor Browser as panel-web
  participant View as PanelShopSpecsView / PanelSalesViewSet
  participant Guard as PanelShopSpecsSessionGuardMixin / PanelSalesSessionGuardMixin
  participant Session as PanelSessionGuardMixin (initial)
  participant AccountClient as AccountApiClient
  participant Accounts as account-api
  participant UC as casos de uso
  participant OrderClient as OrderApiClient
  participant Orders as order-api
  participant Cookies as identity/api/cookies.py

  Browser->>View: GET /panel/sales?page=1&size=20<br/>Cookie: fes_session=...; XSRF-TOKEN=...<br/>X-XSRF-TOKEN: ...
  View->>Guard: initial(request)
  Guard->>Session: resolver sesión con el guard existente
  Session->>AccountClient: get_session(AccountRequestContext)
  AccountClient->>Accounts: GET /accounts/session<br/>Cookie y X-XSRF-TOKEN reenviados
  alt Sin cookie o sesión no autenticada
    Accounts-->>AccountClient: 200 authenticated=false
    AccountClient-->>Session: AccountSession(authenticated=false)
    Session-->>Browser: 401 {"error":"no_autenticado","message":"..."}<br/>(sin reenviar la operación)
  else account-api caído o falla al resolver sesión
    AccountClient--xSession: AccountApiUnavailable
    Session-->>Browser: 503 {"error":"servicio_no_disponible","message":"..."}<br/>(sin reenviar la operación)
  else Sesión autenticada
    Accounts-->>AccountClient: 200 authenticated=true, id
    AccountClient-->>Session: AccountSession válida
    Session-->>Guard: continúa
    View->>View: lee QUERY_STRING crudo y<br/>build_account_request_context(request)
    alt shop_specs
      View->>UC: get_shop_specs / save_shop_specs(gateway, context, query, body?, content_type?)
      UC->>AccountClient: get_shop_specs / save_shop_specs(...)
      AccountClient->>Accounts: GET /accounts/shop-specs?query<br/>o PUT /accounts/shop-specs?query<br/>body {whatsappPhone, contactEmail, contactMethod}, Content-Type
      Accounts-->>AccountClient: estado + body<br/>objeto {id, shopId, whatsappPhone, contactEmail, contactMethod}
    else ventas
      View->>UC: list_sales / get_sale / accept_sale /<br/>update_sale_items / ship_sale(...)
      UC->>OrderClient: método homónimo(context, orderId?, query, body?, content_type?)
      OrderClient->>Orders: GET /orders/sales?page=1&size=20<br/>o GET/POST/PUT /orders/sales/{orderId}/...
      Orders-->>OrderClient: estado + body<br/>página, totalsByCurrency [{currency, total}],<br/>permissions, timeline {eventType, occurredAt, actorRole}, estados
    end
    alt Respuesta no 5xx (2xx/4xx)
      UC-->>View: ServiceResponse(status_code, body, set_cookie_headers)
      View->>Cookies: propagate_account_cookies(response, set_cookie_headers)
      Cookies-->>View: Set-Cookie fes_session/XSRF-TOKEN si upstream lo envía
      View-->>Browser: mismo estado y cuerpo recibidos<br/>sin recalcular paginación ni traducir estados
    else Upstream inalcanzable, timeout o 5xx
      UC--xView: AccountApiUnavailable / OrderApiUnavailable
      View-->>Browser: 503 {"error":"servicio_no_disponible","message":"..."}<br/>sesión permanece activa
    end
  end
```

## 4. Notas de contrato y límites

- Rutas expuestas: `GET|PUT /panel/shop/specs`, `GET /panel/sales`,
  `GET /panel/sales/{orderId}`, `POST /panel/sales/{orderId}/accept`,
  `PUT /panel/sales/{orderId}/items` y `POST /panel/sales/{orderId}/ship`; se
  conservan identidad, catálogo, categorías, `/panel/shop`, analítica,
  notificaciones, `/health/live` y `/health/ready`.
- La sesión se resuelve siempre contra `account-api GET /accounts/session`
  mediante `PanelSessionGuardMixin` antes de reenviar; 401/503 usan el cuerpo
  estándar del panel y no llaman al upstream de negocio.
- Query params: se reenvía `request.META["QUERY_STRING"]` crudo con
  `append_raw_query`, sin whitelist; `page`/`size` y futuros filtros llegan
  intactos a `order-api` o `account-api`. La paginación por defecto de 20 es de
  `order-api`.
- `shop_specs`: `account-api` mantiene una sola fila por tienda con columnas
  `id`, `shop_id`, `whatsapp_phone`, `contact_email` y `contact_method`; expone
  `GET /accounts/shop-specs` (un único objeto
  `{id, shopId, whatsappPhone, contactEmail, contactMethod}`), `PUT
  /accounts/shop-specs` (cuerpo `{whatsappPhone, contactEmail, contactMethod}`,
  devuelve el objeto actualizado) y
  `GET /accounts/shop-specs/by-account/{accountId}` (mismo objeto, no expuesto
  por el panel en este corte). No hay lista de filas, ni batch `[{id, value}]`,
  ni campos `type`, `label`, `description` o `extras`.
- Ventas: una orden puede tener ítems en múltiples monedas y las respuestas de
  listado, detalle y edición exponen `totalsByCurrency: [{currency, total}]` en
  lugar de un único `total`/`currency`; `panel-api` reenvía el JSON sin cambios.
  `order-api` opera estados `PLACED`, `PREPARING`, `SHIPPED` y `RECEIVED`; el
  detalle incluye `permissions` como lista de acciones y `timeline` con
  `{eventType, occurredAt, actorRole}`. `panel-api` no aplica reglas de negocio,
  no valida stock/totales/estados ni accede a bases.
- `Set-Cookie` de sesión (`fes_session`) o CSRF (`XSRF-TOKEN`) de cualquier
  upstream se propaga con sus atributos; un fallo 503 no borra ni invalida la
  sesión.
- `sales` y `shops` no tienen `models.py` ni `migrations/`; no hay persistencia
  nueva en el panel.
