# Tasks 010 — Proxy de shop_specs y ventas del vendedor

Tareas de implementación derivadas de `spec.md` y `plan.md`, en orden de
dependencia. Cada tarea dura ~20–30 minutos, indica los RF que cubre y termina
con un criterio verificable.

## Fase A — Contratos, transporte y capa común

- [x] **T1. Ampliar los contratos comunes de `account-api` y `order-api`**
  - Cubre: RF-14, RF-15, RF-16, RF-17, RF-18, RF-19, RF-20
  - Añadir `ACCOUNT_SHOP_SPECS_PATH = "/accounts/shop-specs"` en
    `src/common/contracts/account_api.py`.
  - Crear `src/common/contracts/order_api.py` con `ORDER_SALES_PATH`,
    `ORDER_SALE_ITEM_PATH`, `ORDER_SALE_ACCEPT_PATH`, `ORDER_SALE_ITEMS_PATH` y
    `ORDER_SALE_SHIP_PATH` apuntando a `/orders/sales...`.
  - Done when: las constantes importan con los valores exactos acordados y no
    se modifica todavía ningún cliente ni vista.

- [x] **T2. Agregar el helper de query string crudo en `common/http.py`**
  - Cubre: RF-13
  - Añadir `append_raw_query(path, query_string)` que devuelva `path` si el
    query está vacío o `f"{path}?{query_string}"` sin parsear, ordenar ni
    filtrar.
  - Done when: un path sin query queda intacto y un query con
    `page=1&size=20`, filtros repetidos y caracteres codificados se conserva
    byte a byte.

- [x] **T3. Crear `OrderApiUnavailable` y los helpers compartidos de contexto/cookies**
  - Cubre: RF-11, RF-12, RF-23, RF-26
  - Crear `src/common/errors/order_api_unavailable.py` con `OrderApiUnavailable`
    y exportarlo en `common/errors/__init__.py`.
  - Crear `src/common/infrastructure/clients/context_forwarding.py` con helpers
    para componer `Cookie`/`X-XSRF-TOKEN` desde `AccountRequestContext` y filtrar
    `Set-Cookie` a `ACCOUNT_COOKIE_NAMES`; hacer que `AccountApiClient` los use
    sin cambiar su comportamiento.
  - Done when: los tests actuales de `AccountApiClient` siguen verdes y ambos
    helpers están disponibles para el nuevo cliente de pedidos.

- [x] **T4. Extender `AccountApiGateway` y `AccountApiClient` con `shop_specs`**
  - Cubre: RF-14, RF-15, RF-21, RF-23, RF-24, RF-25, RF-26, RF-39, RF-40
  - Declarar en `AccountApiGateway`:
    `get_shop_specs(context, query_string="")` y
    `save_shop_specs(context, body, content_type, query_string="")`.
  - Añadir la sección `ShopSpecsController` en `AccountApiClient` con `GET/PUT`
    a `ACCOUNT_SHOP_SPECS_PATH`, query crudo, cabeceras de contexto, captura de
    `Set-Cookie`, cuerpo/`Content-Type` verbatim en PUT y mapeo de
    `RemoteServiceError` a `AccountApiUnavailable`.
  - Done when: los métodos usan la ruta y el método correctos, propagan estado,
    cuerpo y cookies filtradas, y no alteran el cuerpo recibido.

- [x] **T5. Crear `OrderApiGateway` y `OrderApiClient` para las cinco operaciones de ventas**
  - Cubre: RF-16, RF-17, RF-18, RF-19, RF-20, RF-23, RF-24, RF-25, RF-26, RF-27, RF-41, RF-42, RF-43
  - Crear `src/common/ports/order_api_gateway.py` con `list_sales`, `get_sale`,
    `accept_sale`, `update_sale_items` y `ship_sale`; exportarlo en
    `common/ports/__init__.py`.
  - Crear `src/common/infrastructure/clients/order_api_client.py` con sección
    `SalesController` y `Privates`, usando las constantes de `order_api.py`,
    `request_json_response`, cabeceras de contexto, query crudo y filtrado de
    `Set-Cookie`; en `update_sale_items` reenvía `body` y `content_type`
    verbatim; traduce `RemoteServiceError` a `OrderApiUnavailable`; exportarlo
    en `common/infrastructure/clients/__init__.py`.
  - Done when: cada método apunta a su método/path de `order-api`, propaga
    estado/cuerpo/cookies y no interpreta paginación, `permissions`, `timeline`
    ni estados.

- [x] **T6. Configurar `order-api` en settings y en el factory común**
  - Cubre: RF-21, RF-22, RF-27
  - Añadir en `src/config/settings.py` `ORDER_API_BASE_URL` con default
    `http://order-api.apps.svc.cluster.local:8080` (`.rstrip("/")`) y
    `ORDER_API_TIMEOUT_SECONDS` default `5`.
  - Agregar `build_order_api_gateway()` en
    `src/common/infrastructure/client_factory.py` y exportarlo en
    `common/infrastructure/__init__.py`.
  - Done when: el factory construye `OrderApiClient` con base URL y timeout de
    settings y no cambia `build_account_api_gateway`.

- [x] **T7. Probar `append_raw_query` y el cliente de cuentas con `shop_specs`**
  - Cubre: RF-13, RF-14, RF-15, RF-21, RF-23, RF-24, RF-25, RF-26, RF-39, RF-40
  - Ampliar `tests/common/test_http.py` con `append_raw_query` (vacío,
    `page`/`size`, filtros repetidos, codificación).
  - Ampliar `tests/common/test_account_api_client.py` con `get_shop_specs` y
    `save_shop_specs`: ruta/método, cookie y CSRF, query crudo, cuerpo y
    `Content-Type` verbatim, respuesta con el objeto de tienda
    `{id, shopId, whatsappPhone, contactEmail, contactMethod}`, cuerpo
    `{whatsappPhone, contactEmail, contactMethod}`, 4xx propagado, 5xx/red →
    `AccountApiUnavailable` y `Set-Cookie` filtrado.
  - Done when: las pruebas nuevas pasan y los casos previos de sesión, logout,
    tienda e identidad siguen verdes.

- [x] **T8. Probar `OrderApiClient` y el factory de pedidos**
  - Cubre: RF-16, RF-17, RF-18, RF-19, RF-20, RF-21, RF-22, RF-23, RF-24, RF-25, RF-26, RF-27, RF-41, RF-42, RF-43
  - Crear `tests/common/test_order_api_client.py` con las cinco rutas de ventas,
    query crudo (`page`/`size` y filtros), cookie/CSRF, cuerpo y `Content-Type`
    en `items`, propagación de página, `permissions` y `timeline`
    `{eventType, occurredAt, actorRole}`, estados sin traducir, 4xx propagado,
    5xx/red → `OrderApiUnavailable` y filtrado de `Set-Cookie`.
  - Ampliar `tests/common/test_client_factory.py` con
    `build_order_api_gateway` usando `ORDER_API_BASE_URL` y
    `ORDER_API_TIMEOUT_SECONDS`.
  - Done when: `python src/manage.py test tests.common` pasa en verde y cubre
    las ramas nuevas de ambos clientes.

- [x] **T9. Actualizar fakes existentes para el `AccountApiGateway` ampliado**
  - Cubre: RF-14, RF-15
  - Añadir métodos `get_shop_specs` y `save_shop_specs` a los fakes de pruebas
    que implementen `AccountApiGateway` (empezando por `tests/shops/fakes.py`) o
    centralizar los stubs sin romper conformidad.
  - Done when: todos los tests existentes que usan fakes de `AccountApiGateway`
    importan y pasan sin errores de atributos.

## Fase B — App `shops`: sesión y `shop_specs`

- [x] **T10. Crear `PanelShopSpecsSessionGuardMixin` en `shops`**
  - Cubre: RF-8, RF-9, RF-10, RF-11, RF-28, RF-38
  - Crear `src/shops/api/panel_session.py` con un mixin que extienda
    `PanelSessionGuardMixin`, defina `unauthenticated_body` en español, use
    `build_account_api_gateway()` para sesión y cuenta, y añada
    `_forward_account(operation)` con mapeo `AccountApiUnavailable` → 503 y
    propagación de cookies con `propagate_account_cookies`.
  - Done when: sin sesión el mixin responde 401 `no_autenticado`; con
    `account-api` caído responde 503 `servicio_no_disponible`; con sesión
    autenticada deja continuar y no borra cookies en los errores.

- [x] **T11. Implementar casos de uso, vista y ruta de `shop_specs`**
  - Cubre: RF-1, RF-2, RF-14, RF-15, RF-24, RF-39, RF-40
  - Crear `src/shops/use_cases/get_shop_specs.py` y
    `save_shop_specs.py` (delegación pura al gateway con `context`,
    `query_string` y, en save, `body`/`content_type`), exportarlos en
    `shops/use_cases/__init__.py`.
  - Crear `src/shops/api/views/panel_shop_specs.py` con
    `PanelShopSpecsView(PanelShopSpecsSessionGuardMixin, APIView)`
    (`AllowAny`, `authentication_classes=[]`), `get` y `put` con
    `build_account_request_context`, `QUERY_STRING` crudo,
    `request.body`/`CONTENT_TYPE` en `put` y respuesta con estado/cuerpo/cookies.
  - Agregar `path("specs", PanelShopSpecsView.as_view(), name="panel-shop-specs")`
    en `src/shops/api/urls.py`, conservando `path("", PanelShopView...)`.
  - Done when: `resolve("/panel/shop/specs")` apunta a la nueva vista,
    `/panel/shop` sigue intacto y GET/PUT delegan sin validar el objeto ni el
    cuerpo.

## Fase C — App `sales`

- [x] **T12. Crear el esqueleto de la app `sales` y registrarla**
  - Cubre: RF-3, RF-4, RF-5, RF-6, RF-7, RF-29, RF-30
  - Crear `src/sales/__init__.py`, `src/sales/apps.py` (`SalesConfig`,
    `name="sales"`, `label="sales"`), `src/sales/api/__init__.py`,
    `src/sales/api/views/__init__.py` y `src/sales/use_cases/__init__.py`.
  - Agregar `"sales"` a `INSTALLED_APPS` en `src/config/settings.py`.
  - Done when: `python src/manage.py check` pasa, `apps.get_app_config("sales")`
    no tiene modelos y no existe `sales/models.py` ni `sales/migrations/`.

- [x] **T13. Crear `PanelSalesSessionGuardMixin` en `sales`**
  - Cubre: RF-8, RF-9, RF-10, RF-11, RF-28, RF-38
  - Crear `src/sales/api/panel_session.py` con un mixin que extienda
    `PanelSessionGuardMixin`, defina `unauthenticated_body` en español, use
    `build_account_api_gateway()` para sesión y `build_order_api_gateway()`
    para pedidos, y añada `_forward_order(operation)` con mapeo
    `OrderApiUnavailable` → 503 (`"El servicio de pedidos no está disponible.
    Inténtalo de nuevo más tarde."`) y propagación de cookies.
  - Done when: sin sesión responde 401 `no_autenticado` sin llamar a
    `order-api`; con sesión resuelta correctamente delega; con pedidos caído
    responde 503 con el cuerpo estándar en español.

- [x] **T14. Crear los cinco casos de uso de ventas**
  - Cubre: RF-16, RF-17, RF-18, RF-19, RF-20, RF-24, RF-31
  - Crear en `src/sales/use_cases/` un archivo por operación:
    `list_sales.py`, `get_sale.py`, `accept_sale.py`,
    `update_sale_items.py` y `ship_sale.py`; exportarlos en
    `sales/use_cases/__init__.py`.
  - Cada función recibe gateway, contexto, `order_id`/query y (en items)
    `body`/`content_type`, y delega sin validar estados, stock, totales ni
    pertenencia.
  - Done when: cada caso de uso llama al método correcto del `OrderApiGateway`
    con los argumentos verbatim y no contiene reglas de negocio.

- [x] **T15. Implementar `PanelSalesViewSet`, sus URLs y el include en config**
  - Cubre: RF-3, RF-4, RF-5, RF-6, RF-7, RF-13, RF-16, RF-17, RF-18, RF-19, RF-20, RF-24, RF-41, RF-42, RF-43
  - Crear `src/sales/api/views/panel_sales.py` con
    `PanelSalesViewSet(PanelSalesSessionGuardMixin, ViewSet)` y acciones
    `list`, `retrieve`, `accept`, `update_items` y `ship`; leer
    `QUERY_STRING` crudo y, en `update_items`, `request.body`/`CONTENT_TYPE`;
    delegar en los casos de uso con `_forward_order`.
  - Crear `src/sales/api/urls.py` con las cinco rutas sin barra final y mapeo
    manual (`get: list`, `get: retrieve`, `post: accept`, `put: update_items`,
    `post: ship`); exportar la vista en `sales/api/views/__init__.py`.
  - Añadir `path("panel/sales", include("sales.api.urls"))` en
    `src/config/urls.py`.
  - Done when: las cinco rutas resuelven con sus métodos y acciones, conservan
    las rutas existentes y propagan estado, cuerpo y cookies sin recalcular
    paginación ni reinterpretar `permissions`, `timeline` o estados.

## Fase D — Pruebas unitarias e integración

- [x] **T16. Probar casos de uso, fakes y puerto de `shops`**
  - Cubre: RF-14, RF-15, RF-24, RF-40
  - Ampliar `tests/shops/fakes.py`, `tests/shops/test_use_cases.py` y
    `tests/shops/test_ports.py` con `get_shop_specs`/`save_shop_specs`:
    delegación con query crudo, cuerpo y `Content-Type` verbatim y
    conformidad con `AccountApiGateway`.
  - Done when: `python src/manage.py test tests.shops` pasa y el cuerpo
    `{whatsappPhone, contactEmail, contactMethod}` se conserva byte a byte.

- [x] **T17. Probar casos de uso, fakes y puerto de `sales`**
  - Cubre: RF-16, RF-17, RF-18, RF-19, RF-20, RF-24, RF-31, RF-42, RF-43
  - Crear `tests/sales/__init__.py`, `tests/sales/fakes.py`,
    `tests/sales/test_use_cases.py` y `tests/sales/test_ports.py` para las
    cinco operaciones: delegación verbatim, query crudo en listado/detalle,
    body/`Content-Type` en items, ausencia de reglas de negocio y conformidad
    con `OrderApiGateway`.
  - Done when: `python src/manage.py test tests.sales` pasa y los tests
    demuestran que el panel no interpreta estados ni campos de pedido.

- [x] **T18. Integración HTTP de `shop_specs` con guard y errores**
  - Cubre: RF-1, RF-2, RF-8, RF-9, RF-10, RF-11, RF-12, RF-13, RF-14, RF-15, RF-23, RF-24, RF-25, RF-26, RF-38, RF-39, RF-40
  - Crear `tests/integration/test_panel_shop_specs_operations.py` con parches
    de sesión/gateway: 401 sin sesión y 503 con cuentas caído sin reenviar;
    reenvío de cookie/CSRF/query crudo/body/`Content-Type`; GET/PUT propagando
    el objeto de tienda `{id, shopId, whatsappPhone, contactEmail, contactMethod}`
    y `{whatsappPhone, contactEmail, contactMethod}`; 4xx propagado; 5xx → 503;
    `Set-Cookie` propagado y ausencia de lista de filas o campos `label`,
    `value`, `type`, `description`, `extras`.
  - Done when: todos los escenarios pasan y la sesión permanece activa en los
    503.

- [x] **T19. Integración HTTP de ventas con guard, paginación y acciones**
  - Cubre: RF-3, RF-4, RF-5, RF-6, RF-7, RF-8, RF-9, RF-10, RF-11, RF-12, RF-13, RF-16, RF-17, RF-18, RF-19, RF-20, RF-23, RF-24, RF-25, RF-26, RF-31, RF-38, RF-41, RF-42, RF-43
  - Crear `tests/integration/test_panel_sales_operations.py` con parches de
    sesión/gateway: 401/503 sin reenviar; listado reenvía `page`/`size` y
    filtros tal cual y propaga la página con `totalsByCurrency:
    [{currency, total}]`; detalle propaga `permissions`, `timeline`
    `{eventType, occurredAt, actorRole}` y `totalsByCurrency`; accept/items/ship
    reenvían método/ruta/body; 4xx de estado o pertenencia se propaga; 5xx →
    503 de pedidos; estados `PLACED`/`PREPARING`/`SHIPPED`/`RECEIVED` viajan
    intactos; `Set-Cookie` se propaga.
  - Done when: toda la matriz de operaciones y errores pasa y las cookies de
    sesión no se borran ante fallos.

- [x] **T20. Probar URLs, CORS, health y no persistencia**
  - Cubre: RF-1, RF-2, RF-3, RF-4, RF-5, RF-6, RF-7, RF-28, RF-29, RF-30, RF-31, RF-32, RF-33, RF-34, RF-35, RF-36, RF-37
  - Ampliar `tests/integration/test_panel_proxy_urls.py` y
    `tests/integration/test_rf_closure.py`: las siete rutas nuevas resuelven
    con sus métodos; se conservan identidad, catálogo, categorías,
    `/panel/shop`, analítica, notificaciones, `/health/live` y
    `/health/ready`; preflight CORS con credenciales desde el origen público
    para los nuevos métodos; `sales`/`shops` sin `models.py` ni `migrations/`
    y sin lógica de negocio de pedidos.
  - Done when: las pruebas de cierre pasan y fallan si se rompe una ruta,
    health, CORS o se añade persistencia nueva.

- [x] **T21. Ejecutar la verificación completa del corte**
  - Cubre: RF-1 a RF-43
  - Ejecutar `make verify` (Ruff, formato, checks de Django, migraciones y
    cobertura) tras completar la implementación y las pruebas.
  - Done when: `make verify` termina en verde, sin migraciones nuevas, con
    cobertura ≥ 90 % y la matriz de RF cubierta por pruebas.

## Cobertura RF

| RF | Tareas |
|---|---|
| RF-1 | T11, T18, T20, T21 |
| RF-2 | T11, T18, T20, T21 |
| RF-3 | T12, T15, T19, T20, T21 |
| RF-4 | T12, T15, T19, T20, T21 |
| RF-5 | T12, T15, T19, T20, T21 |
| RF-6 | T12, T15, T19, T20, T21 |
| RF-7 | T12, T15, T19, T20, T21 |
| RF-8 | T10, T13, T18, T19, T20, T21 |
| RF-9 | T10, T13, T18, T19, T20, T21 |
| RF-10 | T10, T13, T18, T19, T20, T21 |
| RF-11 | T3, T10, T13, T18, T19, T20, T21 |
| RF-12 | T3, T18, T19, T20, T21 |
| RF-13 | T2, T7, T15, T18, T19, T20, T21 |
| RF-14 | T1, T4, T7, T9, T11, T16, T18, T21 |
| RF-15 | T1, T4, T7, T9, T11, T16, T18, T21 |
| RF-16 | T1, T5, T8, T14, T15, T17, T19, T21 |
| RF-17 | T1, T5, T8, T14, T15, T17, T19, T21 |
| RF-18 | T1, T5, T8, T14, T15, T17, T19, T21 |
| RF-19 | T1, T5, T8, T14, T15, T17, T19, T21 |
| RF-20 | T1, T5, T8, T14, T15, T17, T19, T21 |
| RF-21 | T4, T6, T7, T8, T21 |
| RF-22 | T6, T8, T21 |
| RF-23 | T3, T4, T5, T7, T8, T18, T19, T21 |
| RF-24 | T4, T5, T7, T8, T11, T14, T16, T17, T18, T19, T21 |
| RF-25 | T4, T5, T7, T8, T18, T19, T21 |
| RF-26 | T3, T4, T5, T7, T8, T18, T19, T21 |
| RF-27 | T5, T6, T8, T21 |
| RF-28 | T10, T13, T20, T21 |
| RF-29 | T12, T20, T21 |
| RF-30 | T12, T20, T21 |
| RF-31 | T14, T17, T19, T20, T21 |
| RF-32 | T20, T21 |
| RF-33 | T20, T21 |
| RF-34 | T20, T21 |
| RF-35 | T20, T21 |
| RF-36 | T20, T21 |
| RF-37 | T20, T21 |
| RF-38 | T10, T13, T18, T19, T20, T21 |
| RF-39 | T4, T7, T11, T16, T18, T21 |
| RF-40 | T4, T7, T11, T16, T18, T21 |
| RF-41 | T5, T8, T15, T19, T21 |
| RF-42 | T5, T8, T15, T17, T19, T21 |
| RF-43 | T5, T8, T15, T17, T19, T21 |
