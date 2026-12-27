# Tasks 008 — Proxy de identidad del panel para registro, login y recuperación

Tareas de implementación derivadas de `spec.md` y `plan.md`, en orden de
dependencia. Cada tarea dura ~20–30 minutos, indica los RF que cubre y termina con
un criterio verificable.

## Fase A — Contrato común, transporte y cliente de cuentas

- [x] **T1. Ampliar el contrato común de `account-api` con las rutas de identidad**
  - Cubre: RF-7, RF-25
  - Agregar en `src/common/contracts/account_api.py` las constantes
    `ACCOUNT_REGISTER_PATH`, `ACCOUNT_LOGIN_PATH`, `ACCOUNT_VERIFY_EMAIL_PATH`,
    `ACCOUNT_VERIFY_EMAIL_RESEND_PATH`, `ACCOUNT_PASSWORD_FORGOT_PATH` y
    `ACCOUNT_PASSWORD_RESET_PATH` con sus rutas `/accounts/...`; reutilizar
    `RETURN_TO_PARAM = "return_to"` y `SESSION_COOKIE_NAME = "fes_session"`.
  - Done when: las seis constantes existen con las rutas homónimas bajo `/accounts/`
    y la suite actual sigue importando el contrato sin cambios.

- [x] **T2. Capturar cabeceras `Set-Cookie` en `common/http.py` sin romper clientes**
  - Cubre: RF-8, RF-16, RF-17, RF-23
  - Añadir `JsonHttpResponse` (`status_code`, `body`, `set_cookie_headers`) y
    `request_json_response(base_url, call)` que capture `Set-Cookie` en 2xx/3xx/4xx,
    mantenga 4xx con cuerpo, 5xx/red/timeout/JSON inválido como
    `RemoteServiceError` y cuerpo vacío como `{}`; hacer que `request_json` delegue
    en la nueva función conservando su firma.
  - Done when: `request_json` mantiene el comportamiento de las suites existentes y
    `request_json_response` devuelve las cabeceras `Set-Cookie` recibidas.

- [x] **T3. Crear `AccountIdentityResponse` y extender `AccountApiGateway`**
  - Cubre: RF-7, RF-8, RF-16, RF-17, RF-18, RF-19, RF-20, RF-23
  - Crear `src/common/dtos/account_identity_response.py` con `status_code`, `body`,
    `fes_session_cookies` (tupla vacía por defecto) y exportarlo en
    `common/dtos/__init__.py`; declarar en `AccountApiGateway` los seis métodos
    `register`, `login`, `verify_email`, `resend_verification`,
    `request_password_reset` y `reset_password` recibiendo `body` y `content_type`.
  - Done when: el DTO y el protocolo existen y un fake de pruebas puede implementar
    los seis métodos sin importar DRF ni el cliente concreto.

- [x] **T4. Implementar los seis métodos en `AccountApiClient`**
  - Cubre: RF-7, RF-8, RF-16, RF-17, RF-18, RF-19, RF-20, RF-23, RF-25
  - Agregar la sección `IdentityController` en
    `src/common/infrastructure/clients/account_api_client.py`: cada método hace
    `POST` a la ruta común con `body` y `content_type` exactos vía
    `request_json_response`, traduce `RemoteServiceError` a `AccountApiUnavailable`
    y conserva solo cabeceras `Set-Cookie` cuyo nombre sea `fes_session`.
  - Done when: los seis métodos apuntan a sus rutas `/accounts/...`, propagan
    estado/cuerpo 2xx/4xx (incluido 404) y filtran cookies ajenas a `fes_session`.

- [x] **T5. Cubrir transporte y cliente de identidad con pruebas**
  - Cubre: RF-7, RF-8, RF-16, RF-17, RF-18, RF-19, RF-20, RF-23, RF-24, RF-25
  - Ampliar `tests/common/test_http.py` con captura de `Set-Cookie` en 2xx/4xx y
    errores 5xx/red/JSON inválido; ampliar `tests/common/test_account_api_client.py`
    con método, path, cuerpo, `Content-Type`, 2xx/4xx, 404 propagado, fallo como
    `AccountApiUnavailable`, filtrado de `Set-Cookie` de `fes_session` y uso de base
    URL y timeout recibidos del cliente.
  - Done when: las pruebas nuevas pasan y las pruebas previas de `common` siguen
    verdes.

## Fase B — Regla de `return_to`, body JSON y casos de uso

- [x] **T6. Extraer la regla pura de `return_to` seguro y reutilizarla en Google**
  - Cubre: RF-11, RF-12, RF-26, RF-34
  - Crear `src/identity/navigation/panel_return_to.py` con
    `build_panel_return_to(panel_public_origin, return_to)` que acepte solo cadenas
    que empiecen con `/` y no con `//`, y devuelva origen público + ruta u origen
    público si falta o es insegura; hacer que
    `build_google_login_redirect_url` delegue en esa regla sin cambiar su contrato.
  - Done when: la regla cubre ruta válida, ausente, absoluta, con esquema, `//`, sin
    `/` y valor no textual, y el redirect Google mantiene exactamente su salida.

- [x] **T7. Implementar la reescritura de `return_to` en el cuerpo JSON**
  - Cubre: RF-8, RF-9, RF-10, RF-11, RF-12, RF-13, RF-14, RF-26
  - Crear `src/identity/use_cases/identity_request_body.py`: si el `Content-Type`
    es `application/json` (sin importar parámetros) y el cuerpo es un objeto JSON,
    copiarlo, fijar `return_to` con `build_panel_return_to` y serializar en UTF-8
    conservando los demás campos; en cualquier otro caso devolver cuerpo y
    `Content-Type` sin cambios.
  - Done when: el helper conserva campos y `Content-Type`, reemplaza solo
    `return_to`, usa el origen público si falta o es inseguro y no altera cuerpos no
    JSON.

- [x] **T8. Crear los seis casos de uso de identidad**
  - Cubre: RF-1 a RF-16, RF-19, RF-20, RF-23, RF-27, RF-28, RF-30, RF-31
  - Crear un archivo por caso de uso en `src/identity/use_cases/`:
    `register_account.py`, `resend_verification_email.py` y
    `request_password_reset.py` reescriben `return_to` y delegan en el método de
    puerto correspondiente; `login_account.py`, `verify_email.py` y
    `reset_password.py` delegan sin tocar cuerpo ni `Content-Type`; todos propagan
    `AccountApiUnavailable` y traducen fallos inesperados a esa misma excepción.
  - Done when: cada caso de uso delega en el método correcto del gateway, los tres
    con `return_to` lo reescriben y los tres sin `return_to` no lo interpretan.

- [x] **T9. Probar navegación, body JSON, casos de uso y conformidad del puerto**
  - Cubre: RF-8 a RF-20, RF-23, RF-26, RF-30, RF-31, RF-34
  - Crear `tests/identity/test_navigation.py`, ampliar
    `tests/identity/test_use_cases.py` y actualizar `tests/identity/test_ports.py` y
    los fakes existentes de `AccountApiGateway`: regla segura, reescritura de JSON,
    cuerpo no JSON intacto, tres flujos con `return_to`, tres sin `return_to`,
    propagación de errores y conformidad del protocolo.
  - Done when: las pruebas unitarias de `identity` y los fakes de otras suites pasan
    con el puerto ampliado y cubren todas las ramas del helper de retorno.

## Fase C — API, cookie y rutas

- [x] **T10. Implementar la propagación de `Set-Cookie: fes_session`**
  - Cubre: RF-17, RF-18, RF-21
  - Ampliar `src/identity/api/cookies.py` con un helper que adjunte al `Response`
    las cabeceras crudas de `fes_session` recibidas de `account-api` preservando
    `Value`, `Path`, `Domain`, `Max-Age`, `Expires`, `Secure`, `HttpOnly` y
    `SameSite`; si no hay cabeceras, no debe tocar la cookie.
  - Done when: con cabecera de `account-api` la respuesta del panel conserva los
    atributos de `fes_session`; sin cabecera, la respuesta no añade ni borra cookies.

- [x] **T11. Crear `PanelIdentityViewSet` con las seis acciones**
  - Cubre: RF-1 a RF-8, RF-16 a RF-23, RF-27, RF-28
  - Crear `src/identity/api/views/panel_identity.py` con acciones `register`,
    `login`, `verify_email`, `resend_verification`, `forgot_password` y
    `reset_password`; `AllowAny` y `authentication_classes = []`; leer
    `request.body` y `request.META.get("CONTENT_TYPE")`; invocar los casos de uso con
    `build_account_api_gateway()` y `settings.PANEL_PUBLIC_ORIGIN` solo en los tres
    flujos que lo admiten; devolver `Response(result.body, status=result.status_code)`
    con propagación de cookie; ante `AccountApiUnavailable` responder `503` con
    `{"error":"servicio_no_disponible","message":"El servicio de cuentas no está disponible. Inténtalo de nuevo más tarde."}`.
  - Done when: las seis acciones delegan sin lógica de dominio, no exigen sesión ni
    membresía y propagan estado, cuerpo, cookie y error 503 según la spec.

- [x] **T12. Cablear las seis rutas conservando las existentes**
  - Cubre: RF-1 a RF-6, RF-29, RF-34 a RF-37
  - En `src/identity/api/urls.py` añadir los `path` de `register`, `login`,
    `verify-email`, `verify-email/resend`, `password/forgot` y `password/reset`
    mapeados a `PanelIdentityViewSet.as_view(...)`, manteniendo `login/google` y
    `session`; no modificar `config/urls.py` ni settings de CORS/base URL.
  - Done when: las seis rutas nuevas y las dos existentes de identidad resuelven con
    sus métodos correctos, y el resto de rutas y health siguen resolviendo.

## Fase D — Integración, no persistencia y verificación

- [x] **T13. Probar los flujos HTTP de identidad de extremo a extremo**
  - Cubre: RF-1 a RF-23, RF-26, RF-27, RF-28
  - Crear `tests/integration/test_panel_identity_endpoints.py` con gateway/cliente
    mockeado: seis rutas sin sesión; reenvío de cuerpo y `Content-Type`; `return_to`
    reescrito solo en `register`, `verify-email/resend` y `password/forgot`;
    `return_to` por query ignorado; cuerpo no JSON sin reescribir; propagación de
    estado/cuerpo y de `EMAIL_ALREADY_EXISTS`, `EMAIL_NOT_VERIFIED`,
    `INVALID_CREDENTIALS`, `INVALID_TOKEN`, `EXPIRED_TOKEN` y `404` de recuperación;
    `Set-Cookie: fes_session` propagada solo cuando `account-api` la envía; `503` en
    fallo de cuentas.
  - Done when: toda la matriz de respuestas, retorno y cookies pasa en integración y
    las ramas de error quedan cubiertas.

- [x] **T14. Verificar no persistencia, asincronía y ausencia de correo/colas**
  - Cubre: RF-30, RF-31, RF-32, RF-33
  - Ampliar pruebas de cierre para comprobar que `identity` no tiene `models.py` ni
    `migrations/`, que no se valida identidad en `use_cases`, que el panel no espera
    ni procesa envío asíncrono de correos y que no existe dependencia de RabbitMQ,
    outbox o correo saliente.
  - Done when: las pruebas documentan y protegen RF-30 a RF-33 sin introducir
    modelos, migraciones ni dependencias nuevas.

- [x] **T15. Probar conservación de rutas, CORS y health**
  - Cubre: RF-29, RF-34, RF-35, RF-36, RF-37
  - Ampliar `tests/integration/test_panel_proxy_urls.py` o
    `tests/integration/test_rf_closure.py` para verificar login Google con su
    `return_to` seguro, `GET`/`DELETE /panel/identity/session`, catálogo,
    categorías, tienda, analítica, notificaciones, `/health/live`,
    `/health/ready` y preflight CORS con credenciales desde el origen público.
  - Done when: las rutas existentes, health y CORS responden igual que antes y las
    pruebas nuevas fallan si alguna se rompe.

- [x] **T16. Ejecutar la verificación completa del corte**
  - Cubre: RF-1 a RF-37
  - Ejecutar `make verify` (Ruff, formato, checks de Django, migraciones y cobertura)
    tras completar las tareas de implementación.
  - Done when: `make verify` termina en verde, sin migraciones nuevas y con cobertura
    ≥ 90 % y la matriz de RF del plan cubierta por pruebas.

## Cobertura RF

| RF | Tareas |
|---|---|
| RF-1 | T8, T11, T12, T13, T16 |
| RF-2 | T8, T11, T12, T13, T16 |
| RF-3 | T8, T11, T12, T13, T16 |
| RF-4 | T8, T11, T12, T13, T16 |
| RF-5 | T8, T11, T12, T13, T16 |
| RF-6 | T8, T11, T12, T13, T16 |
| RF-7 | T1, T3, T4, T5, T11, T13, T16 |
| RF-8 | T2, T3, T4, T5, T7, T8, T9, T11, T13, T16 |
| RF-9 | T7, T8, T9, T13, T16 |
| RF-10 | T7, T8, T9, T13, T16 |
| RF-11 | T6, T7, T8, T9, T13, T16 |
| RF-12 | T6, T7, T8, T9, T13, T16 |
| RF-13 | T7, T8, T9, T13, T16 |
| RF-14 | T7, T8, T9, T13, T16 |
| RF-15 | T8, T9, T13, T16 |
| RF-16 | T2, T3, T4, T5, T8, T9, T11, T13, T16 |
| RF-17 | T2, T3, T4, T5, T9, T10, T11, T13, T16 |
| RF-18 | T3, T4, T5, T10, T11, T13, T16 |
| RF-19 | T3, T4, T5, T8, T9, T11, T13, T16 |
| RF-20 | T3, T4, T5, T8, T9, T11, T13, T16 |
| RF-21 | T10, T11, T13, T16 |
| RF-22 | T11, T13, T16 |
| RF-23 | T2, T3, T4, T5, T8, T9, T11, T13, T16 |
| RF-24 | T4, T5, T12, T15, T16 |
| RF-25 | T1, T4, T5, T12, T16 |
| RF-26 | T6, T7, T9, T11, T13, T15, T16 |
| RF-27 | T8, T11, T13, T16 |
| RF-28 | T8, T11, T13, T16 |
| RF-29 | T12, T15, T16 |
| RF-30 | T8, T9, T14, T16 |
| RF-31 | T8, T9, T14, T16 |
| RF-32 | T14, T16 |
| RF-33 | T14, T16 |
| RF-34 | T6, T9, T12, T15, T16 |
| RF-35 | T12, T15, T16 |
| RF-36 | T12, T15, T16 |
| RF-37 | T12, T15, T16 |
