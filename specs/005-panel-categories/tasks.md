# Tasks 005 — Frontera de categorías del panel

Tareas de implementación derivadas de `spec.md` y `plan.md`, en orden de
dependencia. Cada tarea cubre sus RF y termina con un criterio verificable.

## Fase A — Contrato y cliente común de catálogo

- [x] **T1. Ampliar el contrato común de catálogo con las rutas de categorías**
  - Cubre: RF-5, RF-6, RF-7, RF-8, RF-9.
  - Agregar en `src/common/contracts/catalog_api.py` las constantes
    `CATALOG_CATEGORIES_PATH = "/catalog/categories"` y
    `CATALOG_CATEGORY_ITEM_PATH = "/catalog/categories/{category_id}"`
    reutilizando `OWNER_ACCOUNT_ID_QUERY_PARAM`.
  - Done when: las constantes existen y no se agregan claves de cuerpo de producto o
    categoría que impliquen interpretar el payload.

- [x] **T2. Extender `CatalogApiGateway` con las operaciones de categorías**
  - Cubre: RF-5, RF-6, RF-7, RF-8, RF-9, RF-11.
  - Declarar en `src/common/ports/catalog_api_gateway.py` los métodos
    `list_categories(owner_account_id)`,
    `create_category(owner_account_id, body, content_type)`,
    `update_category(owner_account_id, category_id, body, content_type)` y
    `delete_category(owner_account_id, category_id)`, todos retornando
    `ServiceResponse`.
  - Done when: el protocolo declara las cuatro operaciones y los fakes de pruebas que
    implementan `CatalogApiGateway` compilan sin errores de tipado/conformidad.

- [x] **T3. Implementar las operaciones de categorías en `CatalogApiClient`**
  - Cubre: RF-5, RF-6, RF-7, RF-8, RF-9, RF-11, RF-12, RF-13.
  - Implementar los cuatro métodos en
    `src/common/infrastructure/clients/catalog_api_client.py` usando `_send`, con
    `ownerAccountId` en query, cuerpo/`Content-Type` intactos y traducción de
    red/5xx a `CatalogApiUnavailable`.
  - Done when: el cliente llama a `/catalog/categories` y
    `/catalog/categories/{id}` con el owner recibido y propaga respuestas no 5xx como
    `ServiceResponse`.

- [x] **T4. Cubrir el cliente de categorías con pruebas HTTP**
  - Cubre: RF-5, RF-6, RF-7, RF-8, RF-9, RF-11, RF-12, RF-13.
  - Ampliar `tests/common/test_catalog_api_client.py` con casos de listar, crear,
    actualizar y eliminar categorías: método, path, query `ownerAccountId`, cuerpo y
    `Content-Type` verbatim, 2xx/4xx propagados y 5xx/red como
    `CatalogApiUnavailable`.
  - Done when: las pruebas nuevas pasan y protegen los cuatro métodos sin romper los
    casos existentes de productos.

## Fase B — App de categorías y casos de uso

- [x] **T5. Crear la app `categories` sin persistencia**
  - Cubre: RF-1, RF-16.
  - Crear `src/categories/__init__.py`, `src/categories/apps.py` con
    `CategoriesConfig` (`name="categories"`, `label="categories"`), y los paquetes
    `api/`, `api/views/` y `use_cases/` con sus `__init__.py`. No crear `models.py`
    ni `migrations/`.
  - Done when: la app importa y no contiene modelos ni migraciones.

- [x] **T6. Implementar casos de uso de categorías y resolución de sesión**
  - Cubre: RF-2, RF-5, RF-6, RF-7, RF-8, RF-9, RF-11, RF-17.
  - Crear `src/categories/use_cases/resolve_panel_owner.py`,
    `list_categories.py`, `create_category.py`, `update_category.py` y
    `delete_category.py`, delegando en los puertos comunes sin reglas de dominio ni
    transformación del cuerpo.
  - Done when: cada caso de uso delega los argumentos recibidos (owner de sesión,
    id, cuerpo y `Content-Type`) en el puerto y propaga errores de cuentas.

- [x] **T7. Probar casos de uso y conformidad del puerto**
  - Cubre: RF-2, RF-5, RF-6, RF-7, RF-8, RF-9, RF-11, RF-17.
  - Crear `tests/categories/__init__.py`, `tests/categories/test_use_cases.py` y
    `tests/categories/test_ports.py`: delegación de las cuatro operaciones, cuerpo y
    `Content-Type` sin alterar, resolución de sesión autenticada/anónima y
    proposición de `AccountApiUnavailable`.
  - Done when: las pruebas unitarias pasan con fakes que satisfacen los puertos
    comunes.

## Fase C — API, guard, rutas y configuración

- [x] **T8. Implementar el guard de sesión de categorías**
  - Cubre: RF-2, RF-3, RF-4, RF-20, RF-21.
  - Crear `src/categories/api/panel_session.py` con
    `PanelCategorySessionGuardMixin`: 401 `no_autenticado` sin cookie o sesión no
    autenticada, 503 `servicio_no_disponible` si `account-api` falla, ambos en
    español y sin reenviar a catálogo; fijar `owner_account_id` desde la sesión;
    `_forward` distingue 2xx/4xx y traduce `CatalogApiUnavailable` a 503 sin tocar la
    cookie.
  - Done when: los mensajes y estados cumplen el shape `{"error","message"}` y la
    sesión no se modifica ante fallos.

- [x] **T9. Implementar `PanelCategoryViewSet`, URLs y registro de la app**
  - Cubre: RF-1, RF-10, RF-11, RF-18, RF-19.
  - Crear `src/categories/api/views/panel_categories.py` con acciones `list`,
    `create`, `update` y `destroy`, reenviando `request.body` y
    `request.META.get("CONTENT_TYPE")`; crear `src/categories/api/urls.py` con el
    collection en `""` y el item en `"/<str:category_id>"`; registrar `"categories"`
    en `INSTALLED_APPS` y `path("panel/categories", include("categories.api.urls"))`
    en `config/urls.py` conservando las rutas existentes.
  - Done when: `resolve("/panel/categories")` y
    `resolve("/panel/categories/c1")` apuntan al ViewSet con las acciones esperadas y
    las rutas previas siguen resolviendo.

- [x] **T10. Probar el ViewSet y el guard de categorías**
  - Cubre: RF-1 - RF-13, RF-20, RF-21.
  - Crear `tests/categories/test_panel_category_viewset.py` con fakes de puertos:
    401 sin cookie/sesión anónima y 503 de cuentas sin llamada a catálogo; owner de
    sesión frente a `ownerAccountId` intruso en query/cuerpo; reenvío opaco de cuerpo
    y `Content-Type`; propagación 2xx/4xx; 503 de catálogo; cookie intacta.
  - Done when: todas las ramas del guard, el ViewSet y `_forward` quedan cubiertas y
    en verde.

## Fase D — Integración, productos y verificación

- [x] **T11. Agregar pruebas de integración de categorías y no regresión**
  - Cubre: RF-1, RF-5 - RF-13, RF-16, RF-18, RF-19, RF-20, RF-21, RF-22.
  - Crear pruebas de integración para rutas y operaciones de `/panel/categories` con
    gateways falsos; verificar propagación de errores, ausencia de modelos/migraciones
    en `categories`, conservación de rutas de identidad, catálogo de productos,
    tienda, analítica, notificaciones y health, y preflight CORS con credenciales.
  - Done when: el flujo listar/crear/editar/eliminar categorías pasa con 401/503
    esperados y las rutas existentes, health y CORS siguen verdes.

- [x] **T12. Blindar la categoría en operaciones de productos**
  - Cubre: RF-12, RF-13, RF-14, RF-15, RF-17.
  - Ampliar pruebas de integración de `/panel/catalog/products` para comprobar que
    `POST`/`PUT` reenvían `categoryId` y `categoryName` sin interpretarlos, que las
    respuestas con campo `category` se devuelven tal cual y que 4xx/503 siguen el
    contrato de la frontera.
  - Done when: las pruebas nuevas pasan sin modificar la vista, casos de uso ni
    cliente de productos.

- [x] **T13. Ejecutar la verificación completa del corte**
  - Cubre: RF-1 - RF-22.
  - Ejecutar lint, formato, checks de Django, chequeo de migraciones y cobertura.
  - Done when: `make verify` finaliza en verde con cobertura ≥ 90 % y sin migraciones
    nuevas en `panel-api`.

## Cobertura RF

| RF | Tareas principales |
|---|---|
| RF-1 | T5, T9, T10, T11, T13 |
| RF-2 | T6, T7, T8, T10, T11, T13 |
| RF-3 | T8, T10, T11, T13 |
| RF-4 | T8, T10, T11, T13 |
| RF-5 | T1 - T4, T6, T7, T10, T11, T13 |
| RF-6 | T1 - T4, T6, T7, T10, T11, T13 |
| RF-7 | T1 - T4, T6, T7, T10, T11, T13 |
| RF-8 | T1 - T4, T6, T7, T10, T11, T13 |
| RF-9 | T1 - T4, T6, T7, T10, T11, T13 |
| RF-10 | T9, T10, T11, T13 |
| RF-11 | T2 - T4, T6, T7, T9, T10, T11, T13 |
| RF-12 | T3, T4, T10, T11, T12, T13 |
| RF-13 | T3, T4, T8, T10, T11, T12, T13 |
| RF-14 | T12, T13 |
| RF-15 | T12, T13 |
| RF-16 | T5, T11, T13 |
| RF-17 | T6, T7, T12, T13 |
| RF-18 | T9, T11, T13 |
| RF-19 | T9, T11, T13 |
| RF-20 | T8, T10, T11, T13 |
| RF-21 | T8, T10, T11, T13 |
| RF-22 | T11, T13 |
