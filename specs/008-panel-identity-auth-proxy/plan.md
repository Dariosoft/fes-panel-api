# Plan 008 — Proxy de identidad del panel para registro, login y recuperación

Plan técnico de implementación de `specs/008-panel-identity-auth-proxy/spec.md`.
Respeta la arquitectura real de `panel-api` en `src/`: módulo `identity` con capas
`api`, `use_cases`, `ports`, `dtos`, `navigation`, `domain`, `infrastructure`, y
contratos, puertos, DTOs, errores, cliente HTTP y factory compartidos en `common/`.

## 1. Objetivo técnico

Exponer seis rutas POST bajo `/panel/identity/` como frontera transparente hacia
`account-api`, reenviando cuerpo y `Content-Type`, componiendo únicamente en tres
flujos el campo `return_to` del cuerpo JSON a partir del origen público del panel y
una ruta relativa segura, y propagando estado, cuerpo y la cookie `fes_session` de
`account-api`. **RF-1 a RF-8, RF-16 a RF-25, RF-27 a RF-29**

`panel-api` no persiste cuentas, tokens ni sesiones, no valida reglas de identidad,
no envía correos ni conoce RabbitMQ/outbox; el envío asíncrono de correos pertenece
a `account-api`. **RF-30 a RF-33**

## 2. Decisiones técnicas y su motivo

| Decisión | Motivo | RF |
|---|---|---|
| Extender el contrato común `common/contracts/account_api.py` con las seis rutas `/accounts/...` | La frontera de `account-api` es compartida y única; evita literales dispersos en la app `identity`. | RF-7, RF-25 |
| Reutilizar `RETURN_TO_PARAM = "return_to"` como clave del campo del cuerpo JSON en los tres flujos que lo admiten | Ya es la constante de contrato del parámetro `return_to`; mantiene un único nombre de contrato para query de Google y cuerpo JSON. | RF-9, RF-11, RF-12, RF-34 |
| Ampliar `common/http.py` para devolver también las cabeceras `Set-Cookie` de la respuesta | El helper actual solo devuelve estado y cuerpo; la propagación de `fes_session` requiere capturar cabeceras sin romper a los clientes existentes. | RF-16, RF-17 |
| Añadir un DTO común `AccountIdentityResponse` con `status_code`, `body` y cabeceras `Set-Cookie` de `fes_session` | Modela la respuesta de la frontera de identidad sin reutilizar `ServiceResponse` ni exponer cabeceras a clientes que no las necesitan. | RF-16, RF-17, RF-18 |
| Extender `AccountApiGateway` y `AccountApiClient` con los seis métodos de identidad | Mantiene el patrón de puerto común + adaptador común + factory ya usado por sesión, tienda, catálogo, analítica y notificaciones. | RF-7, RF-8, RF-25 |
| Crear una regla pura reutilizable de `return_to` seguro y hacer que el login Google use la misma | Garantiza que `register`, `verify-email/resend` y `password/forgot` apliquen exactamente la regla del login Google existente. | RF-11, RF-12, RF-26, RF-34 |
| Reescribir solo el campo `return_to` del cuerpo JSON en los tres flujos que lo admiten, conservando el resto de campos y el `Content-Type` | Cumple el contrato decidido para `panel-web` y `account-api` sin reinterpretar credenciales, emails ni tokens. | RF-8, RF-9, RF-13, RF-26 |
| No tocar el cuerpo ni el `Content-Type` en `login`, `verify-email` y `password/reset` | Esos flujos no admiten `return_to`; el frontend conserva la ruta y el token guarda el retorno. | RF-8, RF-15 |
| Si el cuerpo de los tres flujos con `return_to` no es objeto JSON o el `Content-Type` no es JSON, reenviar tal cual | Evita inventar errores en el panel y deja la validación de payload a `account-api`. | RF-8, RF-14, RF-16 |
| Propagar respuestas 2xx/4xx de `account-api` con el mismo estado y cuerpo; traducir red, timeout, 5xx o respuesta no utilizable a `AccountApiUnavailable` → 503 | Conserva errores de negocio (incluido 404 de correo desconocido) y homogeneiza fallos de disponibilidad. | RF-16, RF-19, RF-20, RF-23 |
| Propagar solo la cookie `fes_session` recibida en `Set-Cookie`; no crear, borrar ni modificar la cookie cuando `account-api` no la envía | La sesión es propiedad de `account-api`; el panel solo la transporta al navegador. | RF-17, RF-18, RF-21 |
| Usar un `ViewSet` con seis acciones y mapeo manual de rutas en `identity/api/urls.py` | Agrupa las operaciones del ciclo de identidad bajo el prefijo existente y preserva exactamente rutas sin barra final. | RF-1 a RF-6 |
| Reutilizar `ACCOUNT_API_BASE_URL`, `ACCOUNT_API_TIMEOUT_SECONDS`, `PANEL_PUBLIC_ORIGIN` y CORS existentes | No se requieren variables de entorno, dependencias ni cambios de infraestructura nuevos. | RF-24, RF-25, RF-26, RF-29 |
| No añadir modelos, migraciones, colas ni envío de correo | La persistencia y el envío asíncrono con RabbitMQ + outbox viven en `account-api`. | RF-30 a RF-33 |

## 3. Estructura objetivo

Sobre el layout real existente (`src/` + `tests/`):

```text
src/
├── common/
│   ├── contracts/
│   │   └── account_api.py                    # + rutas /accounts/ de identidad
│   ├── dtos/
│   │   ├── account_identity_response.py      # nuevo DTO de respuesta proxy
│   │   └── __init__.py                       # exporta AccountIdentityResponse
│   ├── ports/
│   │   └── account_api_gateway.py            # + register, login, verify_email, ...
│   ├── infrastructure/
│   │   ├── client_factory.py                 # reutiliza build_account_api_gateway
│   │   └── clients/
│   │       └── account_api_client.py         # + sección IdentityController
│   └── http.py                               # + captura de Set-Cookie
├── identity/
│   ├── api/
│   │   ├── cookies.py                        # + propagate_session_cookie
│   │   ├── urls.py                           # + seis rutas POST
│   │   └── views/
│   │       ├── panel_identity.py             # nuevo PanelIdentityViewSet
│   │       └── __init__.py                   # exporta PanelIdentityViewSet
│   ├── navigation/
│   │   ├── google_login_redirect.py          # reutiliza la regla segura extraída
│   │   └── panel_return_to.py                # regla pura de return_to seguro
│   └── use_cases/
│       ├── identity_request_body.py          # reescritura JSON de return_to
│       ├── register_account.py
│       ├── login_account.py
│       ├── verify_email.py
│       ├── resend_verification_email.py
│       ├── request_password_reset.py
│       ├── reset_password.py
│       └── __init__.py
└── config/
    ├── settings.py                           # sin cambios
    └── urls.py                               # conserva include("identity.api.urls")
tests/
├── common/
│   ├── test_http.py                          # + Set-Cookie y compatibilidad
│   └── test_account_api_client.py            # + seis métodos de identidad
├── identity/
│   ├── test_ports.py                         # fakes conformes al puerto ampliado
│   ├── test_use_cases.py                     # + casos de uso y return_to
│   └── test_navigation.py                    # + regla segura y regresión Google
└── integration/
    ├── test_panel_identity_endpoints.py      # nuevo flujo HTTP de los seis POST
    └── test_panel_proxy_urls.py              # + preservación de rutas y health
```

No se crean `src/identity/models.py` ni `src/identity/migrations/`.

## 4. Contrato común de cuentas y transporte HTTP

### 4.1 Contrato

En `src/common/contracts/account_api.py` se agregan las constantes de las rutas
homónimas de `account-api`:

- `ACCOUNT_REGISTER_PATH = "/accounts/register"`
- `ACCOUNT_LOGIN_PATH = "/accounts/login"`
- `ACCOUNT_VERIFY_EMAIL_PATH = "/accounts/verify-email"`
- `ACCOUNT_VERIFY_EMAIL_RESEND_PATH = "/accounts/verify-email/resend"`
- `ACCOUNT_PASSWORD_FORGOT_PATH = "/accounts/password/forgot"`
- `ACCOUNT_PASSWORD_RESET_PATH = "/accounts/password/reset"`

Se mantienen `ACCOUNT_LOGIN_GOOGLE_PATH`, `ACCOUNT_LOGOUT_PATH`,
`ACCOUNT_SESSION_PATH`, `RETURN_TO_PARAM = "return_to"` y
`SESSION_COOKIE_NAME = "fes_session"`. **RF-7, RF-9, RF-17, RF-25**

### 4.2 Transporte HTTP con cabeceras

`common/http.py` hoy devuelve `(status_code, body)` desde `request_json` y descarta
cabeceras. Para propagar `Set-Cookie`:

- Añadir un resultado inmutable de transporte (`JsonHttpResponse`) con
  `status_code`, `body` y `set_cookie_headers: tuple[str, ...]`.
- Añadir `request_json_response(base_url, call) -> JsonHttpResponse` que:
  - captura todas las cabeceras `Set-Cookie` de respuestas 2xx/3xx/4xx (incluidas
    las leídas de `HTTPError` con código menor a 500);
  - mantiene la semántica actual: 4xx devuelve `status_code` + cuerpo JSON,
    5xx lanza `RemoteServiceError`, red/timeout lanzan `RemoteServiceError`, cuerpo
    vacío se normaliza a `{}` y JSON que no sea objeto/array lanza
    `RemoteServiceError`;
  - reenvía cuerpo y `Content-Type` recibidos cuando se le pasan.
- Mantener `request_json(base_url, call) -> tuple[int, JsonBody]` delegando en
  `request_json_response` para no romper clientes ni pruebas existentes.
  **RF-8, RF-16, RF-19, RF-20, RF-23**

### 4.3 DTO, puerto y cliente de identidad

- Nuevo DTO `common/dtos/account_identity_response.py`:
  - `status_code: int`
  - `body: JsonBody`
  - `fes_session_cookies: tuple[str, ...] = ()` (valores crudos de `Set-Cookie`
    correspondientes a `fes_session`).
- `AccountApiGateway` (`common/ports/account_api_gateway.py`) suma:
  - `register(body: bytes, content_type: str | None) -> AccountIdentityResponse`
  - `login(body: bytes, content_type: str | None) -> AccountIdentityResponse`
  - `verify_email(body: bytes, content_type: str | None) -> AccountIdentityResponse`
  - `resend_verification(body: bytes, content_type: str | None) -> AccountIdentityResponse`
  - `request_password_reset(body: bytes, content_type: str | None) -> AccountIdentityResponse`
  - `reset_password(body: bytes, content_type: str | None) -> AccountIdentityResponse`
- `AccountApiClient` agrega una sección `IdentityController` con esos seis métodos,
  cada uno invocando `request_json_response` con `POST`, la ruta común
  correspondiente, `body` y `content_type` recibidos sin modificar, y mapeando
  `RemoteServiceError` a `AccountApiUnavailable`.
- El cliente filtra las cabeceras `Set-Cookie` y conserva únicamente la(s) que
  comienzan con `fes_session=`; las demás cookies de `account-api` no se exponen al
  navegador. La propagación se prevé en login manual, verificación de email y reset
  de contraseña, que son los flujos donde `account-api` abre sesión.
  **RF-7, RF-8, RF-16, RF-17, RF-18, RF-19, RF-20, RF-23, RF-25**

## 5. Regla de `return_to` y casos de uso

### 5.1 Regla pura de retorno seguro

Extraer de `identity/navigation/google_login_redirect.py` la regla privada
`_safe_path` a `identity/navigation/panel_return_to.py`:

- `build_panel_return_to(panel_public_origin: str, return_to: str | None) -> str`
- Ruta relativa segura: cadena no vacía que empieza con `/` y no empieza con `//`.
- Si falta, no es cadena o no cumple la regla: devuelve el origen público del panel
  normalizado sin barra final.
- Si es segura: devuelve `origen_publico_sin_barra_final + ruta_relativa`.
- `build_google_login_redirect_url` pasa a delegar en esta función conservando su
  contrato actual de redirección a `ACCOUNTS_PUBLIC_BASE_URL`. **RF-11, RF-12,
  RF-26, RF-34**

### 5.2 Reescritura del cuerpo JSON

Nuevo módulo puro `identity/use_cases/identity_request_body.py` con la función
`with_panel_return_to(body: bytes, content_type: str | None, panel_public_origin: str)`
que devuelva `(body_bytes, content_type)`:

- Detecta `Content-Type` JSON comparando el tipo de medio (sin parámetros, en
  minúsculas) con `application/json`.
- Si el `Content-Type` es JSON y el cuerpo parsea a un objeto JSON (`dict`), copia el
  objeto, fija `return_to = build_panel_return_to(origen, objeto.get("return_to"))`
  y serializa de nuevo el objeto en UTF-8 conservando los demás campos.
- Si el `Content-Type` no es JSON, el cuerpo no parsea o no es un objeto JSON,
  devuelve el cuerpo y `Content-Type` recibidos sin cambios. **RF-8, RF-9, RF-10,
  RF-11, RF-12, RF-13, RF-14, RF-26**

### 5.3 Casos de uso

Un archivo por caso de uso en `src/identity/use_cases/`:

- `register_account(gateway, body, content_type, panel_public_origin)`:
  reescribe `return_to` y delega `gateway.register`.
- `resend_verification_email(gateway, body, content_type, panel_public_origin)`:
  reescribe `return_to` y delega `gateway.resend_verification`.
- `request_password_reset(gateway, body, content_type, panel_public_origin)`:
  reescribe `return_to` y delega `gateway.request_password_reset`.
- `login_account(gateway, body, content_type)`: delega `gateway.login` con cuerpo y
  `Content-Type` intactos, sin mirar `return_to`.
- `verify_email(gateway, body, content_type)`: delega `gateway.verify_email` con
  cuerpo y `Content-Type` intactos, sin mirar `return_to`.
- `reset_password(gateway, body, content_type)`: delega `gateway.reset_password` con
  cuerpo y `Content-Type` intactos, sin mirar `return_to`.

Todos propagan `AccountApiUnavailable` y traducen cualquier fallo no esperado a
`AccountApiUnavailable`, igual que `resolve_panel_session` y
`logout_panel_session`. Ninguno valida credenciales, emails, tokens ni reglas de
cuenta. **RF-1 a RF-16, RF-19 a RF-23, RF-27, RF-28, RF-30, RF-31**

## 6. API, vista y rutas

### 6.1 Vista

Crear `src/identity/api/views/panel_identity.py` con `PanelIdentityViewSet(ViewSet)`:

- `permission_classes = [AllowAny]` y `authentication_classes = []` para que las
  seis acciones funcionen sin sesión previa y sin membresía/tienda. **RF-27, RF-28**
- Seis acciones delgadas que leen `request.body` y
  `request.META.get("CONTENT_TYPE")` y llaman al caso de uso correspondiente con
  `build_account_api_gateway()`:
  - `register` → `register_account(..., settings.PANEL_PUBLIC_ORIGIN)`
  - `login` → `login_account(...)`
  - `verify_email` → `verify_email(...)`
  - `resend_verification` → `resend_verification_email(..., settings.PANEL_PUBLIC_ORIGIN)`
  - `forgot_password` → `request_password_reset(..., settings.PANEL_PUBLIC_ORIGIN)`
  - `reset_password` → `reset_password(...)`
- Construye `Response(result.body, status=result.status_code)` para propagar el mismo
  estado y cuerpo de `account-api`. **RF-16, RF-19, RF-20, RF-22**
- Ante `AccountApiUnavailable` responde `503` con el cuerpo en español existente de
  la frontera de cuentas:
  `{"error":"servicio_no_disponible","message":"El servicio de cuentas no está disponible. Inténtalo de nuevo más tarde."}`.
  **RF-23**
- No añade ni modifica `Set-Cookie` por sí misma; delega en el helper de cookies.
  **RF-17, RF-18**

### 6.2 Propagación de `fes_session`

Ampliar `src/identity/api/cookies.py` con un helper para adjuntar al `Response` las
cabeceras crudas de `fes_session` recibidas de `account-api`, preservando sus
atributos (`Value`, `Path`, `Domain`, `Max-Age`, `Expires`, `Secure`, `HttpOnly`,
`SameSite`). Si la lista está vacía, no toca la cookie de la respuesta. No se propaga
ninguna otra cookie. **RF-17, RF-18, RF-21**

### 6.3 Rutas

En `src/identity/api/urls.py` se conservan:

- `path("login/google", GoogleLoginRedirectView.as_view(), name="panel-login-google")`
- `path("session", PanelSessionViewSet.as_view({"get": "retrieve", "delete": "destroy"}), name="panel-session")`

Y se añaden, mapeando `PanelIdentityViewSet.as_view(...)`:

| Ruta del panel | Acción | RF |
|---|---|---|
| `POST /panel/identity/register` | `register` | RF-1 |
| `POST /panel/identity/login` | `login` | RF-2 |
| `POST /panel/identity/verify-email` | `verify_email` | RF-3 |
| `POST /panel/identity/verify-email/resend` | `resend_verification` | RF-4 |
| `POST /panel/identity/password/forgot` | `forgot_password` | RF-5 |
| `POST /panel/identity/password/reset` | `reset_password` | RF-6 |

No se cambia el prefijo existente `path("panel/identity/", include("identity.api.urls"))`
en `config/urls.py`. **RF-1 a RF-6, RF-34, RF-35**

## 7. Contrato HTTP resumido

| Panel | Reenvío a `account-api` | Cuerpo reenviado | RF |
|---|---|---|---|
| `POST /panel/identity/register` | `POST /accounts/register` | JSON con `return_to` absoluto seguro; demás campos y `Content-Type` conservados | RF-1, RF-7 a RF-14 |
| `POST /panel/identity/login` | `POST /accounts/login` | Cuerpo y `Content-Type` intactos | RF-2, RF-7, RF-8, RF-15 |
| `POST /panel/identity/verify-email` | `POST /accounts/verify-email` | Cuerpo y `Content-Type` intactos | RF-3, RF-7, RF-8, RF-15 |
| `POST /panel/identity/verify-email/resend` | `POST /accounts/verify-email/resend` | JSON con `return_to` absoluto seguro; demás campos y `Content-Type` conservados | RF-4, RF-7 a RF-14 |
| `POST /panel/identity/password/forgot` | `POST /accounts/password/forgot` | JSON con `return_to` absoluto seguro; demás campos y `Content-Type` conservados | RF-5, RF-7 a RF-14, RF-20 |
| `POST /panel/identity/password/reset` | `POST /accounts/password/reset` | Cuerpo y `Content-Type` intactos | RF-6, RF-7, RF-8, RF-15 |

Respuestas:

- 2xx y 4xx de `account-api`: mismo estado y cuerpo; se propaga `Set-Cookie: fes_session`
  solo si `account-api` la envía. **RF-16, RF-17, RF-18, RF-19, RF-20, RF-21, RF-22**
- 5xx, timeout, indisponibilidad o respuesta no utilizable: `503` con
  `{"error":"servicio_no_disponible","message":"..."}` en español. **RF-23, RF-24**
- `return_to` nunca se lee de query en estos POST; solo del campo JSON en los tres
  flujos indicados. **RF-9, RF-10**

## 8. Configuración, rutas existentes, CORS y persistencia

- `config/settings.py` no cambia: se reutilizan `ACCOUNT_API_BASE_URL`,
  `ACCOUNT_API_TIMEOUT_SECONDS`, `PANEL_PUBLIC_ORIGIN`, `CORS_ALLOW_CREDENTIALS` y
  `CORS_ALLOWED_ORIGINS`. **RF-24, RF-25, RF-26, RF-29**
- `config/urls.py` conserva las rutas de `panel/identity/`, catálogo, categorías,
  tienda, analítica, notificaciones, `/health/live` y `/health/ready`. **RF-34 a
  RF-37**
- La app `identity` sigue registrada en `INSTALLED_APPS`; no se agregan apps ni
  dependencias. **RF-36, RF-37**
- No se crean `models.py` ni `migrations/` en `identity` ni en `common`; no se
  incorporan RabbitMQ, outbox ni envío de correos. **RF-30 a RF-33**

## 9. Pruebas previstas

| Ubicación | Qué verificar | RF |
|---|---|---|
| `tests/common/test_http.py` | Captura de `Set-Cookie` en 2xx y 4xx; 5xx/red/timeout/JSON inválido siguen lanzando `RemoteServiceError`; `request_json` conserva su firma y comportamiento. | RF-16, RF-17, RF-23 |
| `tests/common/test_account_api_client.py` | Los seis métodos usan `POST` y la ruta `/accounts/...` correcta; cuerpo y `Content-Type` exactos; estado/cuerpo 2xx/4xx propagados (incluido 404); fallo/5xx → `AccountApiUnavailable`; solo se conserva `Set-Cookie` de `fes_session`. | RF-7, RF-8, RF-16 a RF-20, RF-23, RF-25 |
| `tests/identity/test_navigation.py` | Regla segura: ruta relativa válida, ausente, absoluta, con esquema, `//`, sin `/`, valor no textual → origen público; regresión del redirect Google con la misma regla. | RF-11, RF-12, RF-26, RF-34 |
| `tests/identity/test_use_cases.py` | `register`, `resend_verification_email` y `request_password_reset` reescriben solo `return_to` conservando campos y `Content-Type`; cuerpo no JSON pasa intacto; `login`, `verify_email` y `reset_password` no tocan cuerpo; propagación de `AccountApiUnavailable`. | RF-8 a RF-16, RF-19, RF-20, RF-23, RF-30, RF-31 |
| `tests/identity/test_ports.py` | Fakes conformes al `AccountApiGateway` ampliado con los seis métodos. | RF-7, RF-8, RF-16, RF-17 |
| `tests/integration/test_panel_identity_endpoints.py` | Las seis rutas resuelven y funcionan sin sesión; `return_to` por cuerpo reescrito solo en los tres flujos; `return_to` por query ignorado; `return_to` en login/verify/reset sin tocar; propagación de estados/cuerpos y códigos; 404 de recuperación; `Set-Cookie: fes_session` propagada solo cuando corresponde; 503 en fallo de cuentas; sin membresía/tienda. | RF-1 a RF-23, RF-26, RF-27, RF-28 |
| `tests/integration/test_panel_proxy_urls.py` y `tests/integration/test_rf_closure.py` | Se conservan login Google, sesión, catálogo, categorías, tienda, analítica, notificaciones, health y CORS con credenciales; `identity` no tiene modelos ni migraciones; no hay clientes de RabbitMQ ni envío de correo. | RF-29 a RF-37 |

La suite debe mantener `make verify` en verde: Ruff, formato, checks de Django,
`makemigrations --check` y cobertura ≥ 90 %.

## 10. Riesgos

- **Contrato cross-repo con `account-api`:** se asumen las rutas homónimas bajo
  `/accounts/`, el campo JSON `return_to`, los códigos de error y que el `404` de
  recuperación viaja con cuerpo JSON. Cambios allí impactan esta frontera.
- **Captura y reenvío de `Set-Cookie`:** `urllib` expone múltiples cabeceras
  `Set-Cookie`; el filtrado debe conservar atributos exactos de `fes_session` y no
  arrastrar otras cookies.
- **Compatibilidad de `request_json`:** ampliar el transporte no debe alterar la
  firma ni el comportamiento observado por los clientes de catálogo, tienda,
  analítica, notificaciones y sesión.
- **Reescritura JSON parcial:** en los tres flujos con `return_to` se reserializa el
  objeto; el contrato exige conservar campos y `Content-Type`, no bytes exactos. En
  los otros tres flujos los bytes se reenvían sin tocar.
- **Detección de JSON:** `Content-Type` con parámetros (`application/json; charset=utf-8`)
  debe reconocerse como JSON; un cuerpo no objeto o no JSON no debe romper el proxy.
- **Fakes de pruebas existentes:** al ampliar `AccountApiGateway`, los fakes usados por
  otras suites deben implementar los nuevos métodos para mantener conformidad.
- **Envío asíncrono de correos:** el panel no espera ni verifica outbox/RabbitMQ;
  cualquier decisión sobre latencia o reintentos de correo pertenece a `account-api`.

## 11. Trazabilidad RF → plan

| RF | Cómo se cubre en el plan |
|---|---|
| RF-1 | `PanelIdentityViewSet.register` y ruta `POST /panel/identity/register` (§6). |
| RF-2 | `PanelIdentityViewSet.login` y ruta `POST /panel/identity/login` (§6). |
| RF-3 | `PanelIdentityViewSet.verify_email` y ruta `POST /panel/identity/verify-email` (§6). |
| RF-4 | `PanelIdentityViewSet.resend_verification` y ruta `POST /panel/identity/verify-email/resend` (§6). |
| RF-5 | `PanelIdentityViewSet.forgot_password` y ruta `POST /panel/identity/password/forgot` (§6). |
| RF-6 | `PanelIdentityViewSet.reset_password` y ruta `POST /panel/identity/password/reset` (§6). |
| RF-7 | Constantes `/accounts/...`, puerto/cliente de identidad y casos de uso (§4, §5.3, §7). |
| RF-8 | Reenvío de `request.body` y `Content-Type` en los seis POST (§4, §5.2, §5.3, §7). |
| RF-9 | Lectura de `return_to` solo del cuerpo JSON en `register`, `verify-email/resend` y `password/forgot` (§5.2, §5.3, §7). |
| RF-10 | Los casos de uso y la vista no leen query params; solo `request.body` (§5.3, §6.1, §7). |
| RF-11 | `build_panel_return_to` compone origen público + ruta relativa segura y se escribe en el cuerpo (§5.1, §5.2, §7). |
| RF-12 | Valor ausente o inseguro reemplazado por el origen público del panel (§5.1, §5.2, §7). |
| RF-13 | Reescritura de JSON copiando el objeto y fijando solo `return_to`, conservando `Content-Type` (§5.2, §7). |
| RF-14 | Cuerpo no JSON o `Content-Type` no JSON se devuelve sin cambios desde el helper (§5.2, §7). |
| RF-15 | `login_account`, `verify_email` y `reset_password` no llaman al helper de `return_to` (§5.3, §7). |
| RF-16 | `AccountIdentityResponse` y `Response(result.body, status=result.status_code)` (§4.2, §4.3, §6.1, §7). |
| RF-17 | Captura de `Set-Cookie`, filtrado de `fes_session` y `propagate_session_cookie` (§4.2, §4.3, §6.2, §7). |
| RF-18 | Si no hay cabecera `fes_session`, la vista no toca la cookie (§6.1, §6.2, §9). |
| RF-19 | Propagación de 4xx con estado y cuerpo intactos desde el transporte hasta la vista (§4.2, §4.3, §6.1, §7). |
| RF-20 | El transporte devuelve 404 con cuerpo y la vista lo propaga sin traducirlo a 503 (§4.2, §6.1, §7, §9). |
| RF-21 | `EMAIL_NOT_VERIFIED` llega sin `Set-Cookie`; el panel no crea cookie si no viene (§4.3, §6.2, §7). |
| RF-22 | `EMAIL_ALREADY_EXISTS` se propaga como 4xx con cuerpo (§4.3, §6.1, §7). |
| RF-23 | `AccountApiUnavailable` → 503 con cuerpo en español; 5xx/red/timeout/JSON inválido se traducen en cliente/transporte (§4.2, §4.3, §6.1). |
| RF-24 | `build_account_api_gateway()` usa `ACCOUNT_API_TIMEOUT_SECONDS` existente (§8). |
| RF-25 | `build_account_api_gateway()` usa `ACCOUNT_API_BASE_URL` existente y rutas `/accounts/` (§4, §8). |
| RF-26 | `settings.PANEL_PUBLIC_ORIGIN` alimenta `build_panel_return_to` y CORS se conserva (§5.1, §8). |
| RF-27 | `permission_classes = [AllowAny]` y `authentication_classes = []` en la vista (§6.1). |
| RF-28 | La vista de identidad no usa guard de sesión/membresía/tienda (§6.1, §8). |
| RF-29 | `CORS_ALLOW_CREDENTIALS` y `CORS_ALLOWED_ORIGINS` existentes cubren los nuevos POST (§8, §9). |
| RF-30 | Sin modelos ni migraciones para cuentas, tokens o sesiones (§3, §8, §9). |
| RF-31 | Casos de uso delegan sin validar contraseñas, tokens ni códigos (§5.3, §8). |
| RF-32 | Sin plantillas, correo saliente ni dependencias de envío (§8, §9). |
| RF-33 | El panel solo reenvía y devuelve la respuesta HTTP de `account-api`; no espera ni representa outbox/RabbitMQ (§1, §2, §8, §10). |
| RF-34 | Se conserva `GET /panel/identity/login/google` y su regla segura compartida (§3, §5.1, §6.3, §9). |
| RF-35 | Se conservan `GET` y `DELETE /panel/identity/session` en `identity/api/urls.py` (§6.3, §9). |
| RF-36 | `config/urls.py` no modifica las rutas de catálogo, categorías, tienda, analítica y notificaciones (§8, §9). |
| RF-37 | Health views y rutas `/health/live` y `/health/ready` intactos (§8, §9). |

## 12. Fuera de alcance

- Persistir cuentas, tokens, sesiones o reglas de identidad en `panel-api`.
- Validar o normalizar credenciales, emails, tokens o códigos.
- Renderizar plantillas, generar enlaces de correo o enviar correos.
- Implementar RabbitMQ, outbox o procesamiento asíncrono en `panel-api`.
- Cambiar las rutas existentes de identidad, catálogo, categorías, tienda,
  analítica, notificaciones o health.
- Introducir variables de entorno, dependencias, modelos, migraciones o cambios de
  infraestructura nuevos.
- Construir pantallas de `panel-web` o cambiar Google OAuth/callbacks de
  `account-api`.
