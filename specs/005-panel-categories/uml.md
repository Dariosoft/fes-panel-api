# UML 005 — Frontera de categorías del panel

Diagramas de la implementación planificada para `panel-api`. La sesión pertenece a
`account-api` (cookie `fes_session`) y las categorías pertenecen a `fes-catalog-api`;
el panel solo resuelve la sesión, fija el `ownerAccountId` autoritativo y reenvía la
operación.

## 1. Flujo principal: operación de categoría

```mermaid
sequenceDiagram
  actor Browser as panel-web
  participant View as categories.api PanelCategoryViewSet
  participant Guard as PanelCategorySessionGuardMixin
  participant SessionUC as resolve_panel_owner
  participant AccountPort as common AccountApiGateway
  participant AccountClient as common AccountApiClient
  participant Accounts as account-api
  participant CategoryUC as categories.use_cases
  participant CatalogPort as common CatalogApiGateway
  participant CatalogClient as common CatalogApiClient
  participant Catalog as fes-catalog-api

  Browser->>View: POST /panel/categories
  Note over Browser,View: Cookie fes_session + cuerpo y Content-Type recibidos
  View->>Guard: initial(request)
  Guard->>SessionUC: resolve_panel_owner(account_port, fes_session)
  SessionUC->>AccountPort: get_session(fes_session)
  AccountPort->>AccountClient: implementación compuesta
  AccountClient->>Accounts: GET /accounts/session + Cookie fes_session

  alt sin cookie o sesión no autenticada
    Accounts-->>AccountClient: AccountSession no autenticada
    AccountClient-->>Guard: AccountSession(authenticated=false)
    Guard-->>Browser: 401 {"error":"no_autenticado","message":"..."}
  else account-api no disponible o falla
    AccountClient-->>Guard: AccountApiUnavailable
    Guard-->>Browser: 503 {"error":"servicio_no_disponible","message":"..."}
  else sesión autenticada
    Accounts-->>AccountClient: AccountSession(authenticated=true, id)
    AccountClient-->>Guard: AccountSession
    Guard->>View: owner_account_id = session.account_id
    View->>CategoryUC: create_category(catalog_port, owner, request.body, Content-Type)
    CategoryUC->>CatalogPort: create_category(owner, body, content_type)
    CatalogPort->>CatalogClient: implementación compuesta
    CatalogClient->>Catalog: POST /catalog/categories?ownerAccountId={owner}<br/>cuerpo y Content-Type intactos

    alt respuesta 2xx o 4xx de catalog-api
      Catalog-->>CatalogClient: status + body
      CatalogClient-->>View: ServiceResponse(status_code, body)
      View-->>Browser: mismo status y body
    else 5xx, red o respuesta inválida de catalog-api
      CatalogClient-->>View: CatalogApiUnavailable
      View-->>Browser: 503 {"error":"servicio_no_disponible","message":"..."}
    end
  end
```

Las operaciones `GET /panel/categories`, `PUT /panel/categories/{id}` y
`DELETE /panel/categories/{id}` recorren el mismo guard y reenvío con
`list_categories`, `update_category` y `delete_category`, apuntando a
`GET|DELETE /catalog/categories?ownerAccountId={owner}` o
`PUT|DELETE /catalog/categories/{id}?ownerAccountId={owner}` según corresponda. Un
fallo de `fes-catalog-api` nunca borra ni invalida la cookie `fes_session`.

## 2. Estructura de componentes

```mermaid
flowchart TB
  Web["panel-web<br/>Cookie fes_session"]

  subgraph Panel["panel-api"]
    Urls["config/urls.py<br/>path('panel/categories', include('categories.api.urls'))<br/>+ rutas existentes y health"]
    subgraph Categories["categories"]
      CategoryView["api/views/panel_categories.py<br/>PanelCategoryViewSet<br/>list, create, update, destroy"]
      CategoryGuard["api/panel_session.py<br/>PanelCategorySessionGuardMixin<br/>401/503 + owner sesión"]
      CategoryUrls["api/urls.py<br/>'' y '/&lt;str:category_id&gt;'"]
      CategoryUC["use_cases/<br/>resolve_panel_owner, list_categories,<br/>create_category, update_category, delete_category"]
    end

    subgraph CatalogApp["catalog (existente)"]
      ProductView["api/views/panel_catalog_products.py<br/>GET|POST|PUT|DELETE /panel/catalog/products<br/>reenvía cuerpo opaco y devuelve category"]
    end

    subgraph Common["common"]
      Contracts["contracts/catalog_api.py<br/>CATALOG_CATEGORIES_PATH<br/>CATALOG_CATEGORY_ITEM_PATH<br/>OWNER_ACCOUNT_ID_QUERY_PARAM"]
      Ports["ports/<br/>AccountApiGateway<br/>CatalogApiGateway (+ categorías)"]
      DTOs["dtos/<br/>AccountSession<br/>ServiceResponse"]
      Errors["errors/<br/>AccountApiUnavailable<br/>CatalogApiUnavailable"]
      Factory["infrastructure/client_factory.py<br/>build_account_api_gateway<br/>build_catalog_api_gateway"]
      AccountClient["infrastructure/clients/account_api_client.py<br/>AccountApiClient"]
      CatalogClient["infrastructure/clients/catalog_api_client.py<br/>CatalogApiClient + operaciones de categorías"]
      Http["http.py<br/>request_json: 2xx/4xx -> ServiceResponse<br/>5xx/red -> RemoteServiceError"]
    end
  end

  Accounts["account-api<br/>/accounts/session"]
  CatalogService["fes-catalog-api<br/>/catalog/categories<br/>/catalog/categories/{id}<br/>/catalog/products"]

  Web --> Urls --> CategoryUrls --> CategoryView
  Web --> ProductView
  CategoryView --> CategoryGuard
  CategoryView --> CategoryUC
  CategoryGuard --> CategoryUC
  CategoryGuard --> Ports
  CategoryGuard --> Errors
  CategoryGuard --> Factory
  CategoryGuard --> DTOs
  CategoryUC --> Ports
  CategoryUC --> DTOs
  ProductView --> Ports
  ProductView --> DTOs

  Factory --> AccountClient
  Factory --> CatalogClient
  Factory --> Ports
  AccountClient -. implementa .-> Ports
  CatalogClient -. implementa .-> Ports
  CatalogClient --> Contracts
  CatalogClient --> Http
  CatalogClient --> Errors
  CatalogClient --> Accounts
  CatalogClient --> CatalogService
  ProductView --> CatalogService
```

## 3. Notas de contrato y límites

- Rutas expuestas: `GET /panel/categories`, `POST /panel/categories`,
  `PUT /panel/categories/{id}` y `DELETE /panel/categories/{id}`; el resto de rutas
  bajo `/panel`, `/health/live` y `/health/ready` se conserva.
- Sesión: `Cookie: fes_session=...` se resuelve siempre contra
  `ACCOUNT_API_BASE_URL`/`ACCOUNT_API_TIMEOUT_SECONDS` antes de llamar a catálogo.
- Catálogo: se reutilizan `CATALOG_API_BASE_URL` y `CATALOG_API_TIMEOUT_SECONDS`;
  el `ownerAccountId` enviado por el cliente en query o cuerpo no decide el owner de
  la operación, porque `CatalogApiClient` fija el de la sesión en la query.
- Errores propios de la frontera con shape `{"error","message"}` en español:
  `no_autenticado` (401) y `servicio_no_disponible` (503).
- Productos: `POST`/`PUT /panel/catalog/products` siguen reenviando el cuerpo sin
  interpretar, de modo que `categoryId` y `categoryName` viajan intactos, y las
  respuestas con `category` se devuelven tal como las entrega `fes-catalog-api`.
- Persistencia: `categories` no define `models.py` ni `migrations/`; el panel no
  guarda categorías ni aplica reglas de dominio.
