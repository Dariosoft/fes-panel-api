# UML 008 — Proxy de identidad del panel para registro, login y recuperación

Diagramas de la implementación planificada para `panel-api`, alineados con
`spec.md`, `plan.md` y `tasks.md`. La prosa está en español; los identificadores
Mermaid conservan los nombres previstos de código, rutas, variables de entorno y
contratos.

`panel-api` es solo frontera: `account-api` posee cuentas, contraseñas, tokens,
sesión `fes_session` y el envío asíncrono de correos con RabbitMQ + outbox. El panel
reenvía los seis POST, compone `return_to` en tres flujos y propaga estado, cuerpo y
cookie sin persistir ni validar identidad.

## 1. Estructura de componentes

```mermaid
flowchart TB
  Web["panel-web<br/>JSON body return_to<br/>Cookie fes_session"]

  subgraph Panel["panel-api (src/)"]
    subgraph Config["config"]
      Urls["config/urls.py<br/>panel/identity/<br/>+ rutas existentes y health"]
      Settings["config/settings.py<br/>ACCOUNT_API_BASE_URL<br/>ACCOUNT_API_TIMEOUT_SECONDS<br/>PANEL_PUBLIC_ORIGIN<br/>CORS_ALLOWED_ORIGINS"]
    end

    subgraph Identity["identity"]
      IdentityUrls["api/urls.py<br/>register, login, verify-email,<br/>verify-email/resend, password/forgot,<br/>password/reset + login/google + session"]
      IdentityView["api/views/panel_identity.py<br/>PanelIdentityViewSet<br/>AllowAny, authentication_classes=[]"]
      Cookies["api/cookies.py<br/>propagate_session_cookie"]
      ReturnTo["navigation/panel_return_to.py<br/>build_panel_return_to"]
      GoogleNav["navigation/google_login_redirect.py<br/>build_google_login_redirect_url"]
      BodyHelper["use_cases/identity_request_body.py<br/>reescritura JSON de return_to"]
      UseCases["use_cases/<br/>register_account, login_account,<br/>verify_email, resend_verification_email,<br/>request_password_reset, reset_password"]
    end

    subgraph Common["common"]
      Contracts["contracts/account_api.py<br/>ACCOUNT_*_PATH<br/>RETURN_TO_PARAM<br/>SESSION_COOKIE_NAME"]
      Ports["ports/account_api_gateway.py<br/>AccountApiGateway (+ 6 métodos)"]
      DTOs["dtos/account_identity_response.py<br/>AccountIdentityResponse"]
      Errors["errors/account_api_unavailable.py<br/>AccountApiUnavailable"]
      Factory["infrastructure/client_factory.py<br/>build_account_api_gateway"]
      Client["infrastructure/clients/account_api_client.py<br/>AccountApiClient + IdentityController"]
      Http["http.py<br/>request_json_response<br/>JsonHttpResponse"]
      Health["health/views.py<br/>/health/live, /health/ready"]
    end

    Other["Rutas existentes<br/>catálogo, categorías, tienda,<br/>analítica, notificaciones"]
  end

  Accounts["account-api<br/>POST /accounts/register, /accounts/login,<br/>/accounts/verify-email, /accounts/verify-email/resend,<br/>/accounts/password/forgot, /accounts/password/reset"]
  AsyncMail["account-api: outbox + RabbitMQ<br/>(envío asíncrono de correos)"]

  Web --> Urls
  Urls --> IdentityUrls
  Urls --> Health
  Urls --> Other
  IdentityUrls --> IdentityView
  IdentityUrls --> GoogleNav
  IdentityView --> UseCases
  IdentityView --> Cookies
  IdentityView --> Settings
  UseCases --> BodyHelper
  UseCases --> ReturnTo
  UseCases --> Ports
  GoogleNav --> ReturnTo
  IdentityView --> Factory
  Factory --> Client
  Client -. implementa .-> Ports
  Client --> Http
  Client --> Contracts
  Client --> DTOs
  Client --> Errors
  Ports --> DTOs
  Client --> Accounts
  Accounts --> AsyncMail
```

## 2. Diagrama de clases (identity y frontera común)

```mermaid
classDiagram
  direction TB

  class PanelIdentityViewSet {
    +permission_classes = AllowAny
    +authentication_classes = []
    +register(request) Response
    +login(request) Response
    +verify_email(request) Response
    +resend_verification(request) Response
    +forgot_password(request) Response
    +reset_password(request) Response
  }

  class propagate_session_cookie {
    <<function>>
    +propagate_session_cookie(response, fes_session_cookies)
  }

  class build_panel_return_to {
    <<function>>
    +build_panel_return_to(panel_public_origin, return_to) str
  }

  class build_google_login_redirect_url {
    <<function>>
    +build_google_login_redirect_url(account_api_base_url, panel_public_origin, return_to) str
  }

  class with_panel_return_to {
    <<function>>
    +with_panel_return_to(body, content_type, panel_public_origin) tuple
  }

  class register_account {
    <<use case>>
    +register_account(gateway, body, content_type, panel_public_origin) AccountIdentityResponse
  }
  class login_account {
    <<use case>>
    +login_account(gateway, body, content_type) AccountIdentityResponse
  }
  class verify_email {
    <<use case>>
    +verify_email(gateway, body, content_type) AccountIdentityResponse
  }
  class resend_verification_email {
    <<use case>>
    +resend_verification_email(gateway, body, content_type, panel_public_origin) AccountIdentityResponse
  }
  class request_password_reset {
    <<use case>>
    +request_password_reset(gateway, body, content_type, panel_public_origin) AccountIdentityResponse
  }
  class reset_password {
    <<use case>>
    +reset_password(gateway, body, content_type) AccountIdentityResponse
  }

  class AccountApiGateway {
    <<Protocol>>
    +register(body, content_type) AccountIdentityResponse
    +login(body, content_type) AccountIdentityResponse
    +verify_email(body, content_type) AccountIdentityResponse
    +resend_verification(body, content_type) AccountIdentityResponse
    +request_password_reset(body, content_type) AccountIdentityResponse
    +reset_password(body, content_type) AccountIdentityResponse
  }

  class AccountApiClient {
    -_base_url: str
    -_timeout_seconds: float
    +register(body, content_type) AccountIdentityResponse
    +login(body, content_type) AccountIdentityResponse
    +verify_email(body, content_type) AccountIdentityResponse
    +resend_verification(body, content_type) AccountIdentityResponse
    +request_password_reset(body, content_type) AccountIdentityResponse
    +reset_password(body, content_type) AccountIdentityResponse
  }

  class AccountIdentityResponse {
    +status_code: int
    +body: JsonBody
    +fes_session_cookies: tuple
  }

  class JsonHttpResponse {
    +status_code: int
    +body: JsonBody
    +set_cookie_headers: tuple
  }

  class request_json_response {
    <<function>>
    +request_json_response(base_url, call) JsonHttpResponse
  }

  class AccountApiUnavailable

  PanelIdentityViewSet --> register_account
  PanelIdentityViewSet --> login_account
  PanelIdentityViewSet --> verify_email
  PanelIdentityViewSet --> resend_verification_email
  PanelIdentityViewSet --> request_password_reset
  PanelIdentityViewSet --> reset_password
  PanelIdentityViewSet --> propagate_session_cookie

  register_account --> AccountApiGateway
  login_account --> AccountApiGateway
  verify_email --> AccountApiGateway
  resend_verification_email --> AccountApiGateway
  request_password_reset --> AccountApiGateway
  reset_password --> AccountApiGateway

  register_account --> with_panel_return_to
  resend_verification_email --> with_panel_return_to
  request_password_reset --> with_panel_return_to
  with_panel_return_to --> build_panel_return_to
  build_google_login_redirect_url --> build_panel_return_to

  AccountApiClient ..|> AccountApiGateway
  AccountApiClient --> request_json_response
  AccountApiClient --> AccountIdentityResponse
  request_json_response --> JsonHttpResponse
  AccountApiClient --> AccountApiUnavailable
```

## 3. Secuencia — flujo principal con `return_to`

Aplica a `POST /panel/identity/register`, `POST /panel/identity/verify-email/resend`
y `POST /panel/identity/password/forgot`, los tres flujos que generan correo.

```mermaid
sequenceDiagram
  actor Browser as panel-web
  participant View as PanelIdentityViewSet
  participant UC as use case (register / resend / forgot)
  participant Body as identity_request_body
  participant Nav as build_panel_return_to
  participant Client as AccountApiClient
  participant Http as common.http.request_json_response
  participant Accounts as account-api
  participant Mail as outbox + RabbitMQ (account-api)

  Browser->>View: POST /panel/identity/{flujo}<br/>JSON { ..., "return_to": "/panel/..." }<br/>Content-Type: application/json
  View->>View: lee request.body y CONTENT_TYPE<br/>(ignora query return_to)
  View->>UC: use case(gateway, body, content_type, PANEL_PUBLIC_ORIGIN)
  UC->>Body: with_panel_return_to(body, content_type, origin)
  Body->>Nav: build_panel_return_to(origin, return_to)
  alt return_to es ruta relativa segura
    Nav-->>Body: origen_publico + ruta_relativa
  else ausente, absoluto, //, sin / o no textual
    Nav-->>Body: origen_publico
  end
  Body-->>UC: cuerpo JSON con return_to absoluto<br/>demás campos y Content-Type conservados
  UC->>Client: método de identidad(body, content_type)
  Client->>Http: POST /accounts/{homónima}<br/>ACCOUNT_API_BASE_URL + timeout
  Http->>Accounts: cuerpo y Content-Type recibidos/reescritos

  alt cuenta creada / correo encolado (2xx)
    Accounts-->>Mail: registra correo en outbox (asíncrono)
    Accounts-->>Http: status + body JSON (sin Set-Cookie)
    Http-->>Client: JsonHttpResponse(status, body, set_cookie_headers=())
    Client-->>UC: AccountIdentityResponse
    UC-->>View: AccountIdentityResponse
    View-->>Browser: mismo status y body<br/>sin tocar fes_session
  else error de negocio 4xx
    Accounts-->>Http: status + body JSON (p. ej. EMAIL_ALREADY_EXISTS)
    Http-->>Client: JsonHttpResponse(status, body, headers)
    Client-->>UC: AccountIdentityResponse
    UC-->>View: AccountIdentityResponse
    View-->>Browser: mismo status y mismo error
  else account-api inalcanzable, timeout, 5xx o respuesta no utilizable
    Http-->>Client: RemoteServiceError
    Client-->>UC: AccountApiUnavailable
    UC-->>View: AccountApiUnavailable
    View-->>Browser: 503 {"error":"servicio_no_disponible","message":"..."}
  end
```

Si en esos tres flujos el cuerpo no es objeto JSON o el `Content-Type` no es JSON,
`with_panel_return_to` devuelve el cuerpo y `Content-Type` sin agregar ni reescribir
`return_to`, y el reenvío sigue el mismo camino.

## 4. Secuencia — login/verificación/reset sin `return_to`

Aplica a `POST /panel/identity/login`, `POST /panel/identity/verify-email` y
`POST /panel/identity/password/reset`. El cuerpo y `Content-Type` se reenvían
intactos; `return_to` no se lee, agrega ni reescribe.

```mermaid
sequenceDiagram
  actor Browser as panel-web
  participant View as PanelIdentityViewSet
  participant UC as use case (login / verify_email / reset_password)
  participant Client as AccountApiClient
  participant Http as common.http.request_json_response
  participant Accounts as account-api
  participant Cookie as propagate_session_cookie

  Browser->>View: POST /panel/identity/{login|verify-email|password/reset}<br/>cuerpo y Content-Type recibidos
  View->>UC: use case(gateway, body, content_type)
  UC->>Client: método homónimo(body, content_type)
  Client->>Http: POST /accounts/{homónima}<br/>cuerpo y Content-Type intactos
  Http->>Accounts: ACCOUNT_API_BASE_URL + timeout

  alt login/verify/reset exitoso con sesión
    Accounts-->>Http: 2xx + body + Set-Cookie: fes_session=...
    Http-->>Client: JsonHttpResponse(status, body, set_cookie_headers)
    Client-->>UC: AccountIdentityResponse(fes_session_cookies=(...))
    UC-->>View: AccountIdentityResponse
    View->>Cookie: propagate_session_cookie(response, cookies)
    Cookie-->>View: Set-Cookie fes_session con atributos de account-api
    View-->>Browser: mismo status y body + Set-Cookie fes_session
  else EMAIL_NOT_VERIFIED / INVALID_CREDENTIALS / INVALID_TOKEN / EXPIRED_TOKEN
    Accounts-->>Http: 4xx + body JSON (posible 404 en password/forgot)
    Http-->>Client: JsonHttpResponse(status, body, headers sin fes_session)
    Client-->>UC: AccountIdentityResponse(fes_session_cookies=())
    UC-->>View: AccountIdentityResponse
    View-->>Browser: mismo status y error<br/>sin agregar ni modificar fes_session
  else account-api inalcanzable, timeout, 5xx o respuesta no utilizable
    Http-->>Client: RemoteServiceError
    Client-->>UC: AccountApiUnavailable
    UC-->>View: AccountApiUnavailable
    View-->>Browser: 503 {"error":"servicio_no_disponible","message":"..."}
  end
```

## 5. Notas de contrato y límites

- Rutas expuestas: `POST /panel/identity/register`, `POST /panel/identity/login`,
  `POST /panel/identity/verify-email`, `POST /panel/identity/verify-email/resend`,
  `POST /panel/identity/password/forgot` y `POST /panel/identity/password/reset`;
  se conservan `GET /panel/identity/login/google`, `GET|DELETE /panel/identity/session`,
  catálogo, categorías, tienda, analítica, notificaciones, `/health/live` y
  `/health/ready`.
- `return_to` solo se admite en `register`, `verify-email/resend` y
  `password/forgot`, viaja como campo del cuerpo JSON (nunca por query) y se
  reescribe a `PANEL_PUBLIC_ORIGIN` + ruta relativa segura, con la misma regla del
  login Google (`/` inicial y no `//`).
- `account-api` responde con el mismo estado y cuerpo que el panel propaga; los 4xx
  de negocio (incluido `404` de recuperación para correo desconocido) y los códigos
  `EMAIL_ALREADY_EXISTS`, `EMAIL_NOT_VERIFIED`, `INVALID_CREDENTIALS`,
  `INVALID_TOKEN` y `EXPIRED_TOKEN` viajan intactos; 5xx, timeout, red o respuesta
  no utilizable se traducen a `503 servicio_no_disponible`.
- `Set-Cookie: fes_session` se propaga solo cuando `account-api` la envía en
  login manual, verificación de email o reset de contraseña (los flujos donde abre
  sesión); el panel no crea ni modifica la cookie en los demás casos.
- El envío de correos es asíncrono con outbox y RabbitMQ únicamente en `account-api`;
  `panel-api` no incorpora colas, outbox, plantillas ni correo saliente.
- `identity` no tiene `models.py` ni `migrations/`; no hay persistencia nueva en el
  panel.
