# Spec 008 — Proxy de identidad del panel para registro, login y recuperación

## Contexto y objetivo

El panel necesita ofrecer registro manual, inicio de sesión con contraseña, verificación de email, reenvío de verificación y recuperación de contraseña sin convertirse en dueño de la identidad. Esta funcionalidad amplía la frontera de identidad existente en `panel-api` para reenviar esos flujos hacia `account-api`, propagar la cookie de sesión compartida `fes_session` y componer el `return_to` del panel a partir de una ruta relativa segura, de modo que las cuentas, credenciales, tokens, correos y sesiones sigan viviendo fuera de este repositorio.

## Usuarios / actores

- Persona que crea una cuenta o inicia sesión en el panel desde el navegador.
- Vendedor u operador que ya tiene o crea una cuenta de Friendly E-Shop y necesita recuperar su contraseña o verificar su email.
- Cliente web del panel (`panel-web`), que expone las pantallas de registro, login, verificación y recuperación y consume las rutas `/panel/identity/...`.
- Servicio de cuentas (`account-api`), dueño de cuentas, contraseñas, tokens, envío de correos y sesión compartida `fes_session`.

## Historias de usuario

- H1: Como persona quiero crear una cuenta manual desde el panel para acceder con email y contraseña.
- H2: Como persona quiero iniciar sesión con mi email y contraseña para entrar al panel con la misma cuenta de Friendly E-Shop.
- H3: Como persona registrada quiero verificar mi email mediante el enlace recibido para desbloquear el inicio de sesión.
- H4: Como persona con una verificación pendiente o expirada quiero solicitar un nuevo correo de verificación.
- H5: Como persona que olvidó su contraseña, o que creó su cuenta con Google, quiero solicitar la recuperación y fijar una contraseña nueva.
- H6: Como persona que completó verificación o reset quiero volver a la ruta del panel donde empecé, con la sesión ya abierta.
- H7: Como cliente del panel quiero que los errores de cuenta lleguen con su estado y código para poder mostrarlos en español.
- H8: Como operador quiero que `panel-api` siga siendo solo una frontera sin guardar cuentas ni tokens.

## Requisitos funcionales (criterios de aceptación en EARS)

- RF-1: EL SISTEMA expondrá `POST /panel/identity/register`.
- RF-2: EL SISTEMA expondrá `POST /panel/identity/login`.
- RF-3: EL SISTEMA expondrá `POST /panel/identity/verify-email`.
- RF-4: EL SISTEMA expondrá `POST /panel/identity/verify-email/resend`.
- RF-5: EL SISTEMA expondrá `POST /panel/identity/password/forgot`.
- RF-6: EL SISTEMA expondrá `POST /panel/identity/password/reset`.
- RF-7: EL SISTEMA reenviará cada solicitud POST de identidad a la ruta homónima de `account-api` bajo `/accounts/`.
- RF-8: EL SISTEMA reenviará a `account-api` el cuerpo recibido y el `Content-Type` recibido en cada solicitud POST de identidad, salvo la sustitución del campo `return_to` descrita en RF-11 a RF-15.
- RF-9: DONDE el flujo de identidad es `POST /panel/identity/register`, `POST /panel/identity/verify-email/resend` o `POST /panel/identity/password/forgot`, EL SISTEMA leerá `return_to` únicamente del campo `return_to` del cuerpo JSON recibido.
- RF-10: EL SISTEMA no leerá el parámetro de query `return_to` en ninguna solicitud POST de identidad.
- RF-11: CUANDO en uno de los tres flujos de RF-9 el campo `return_to` del cuerpo JSON sea una ruta relativa segura, EL SISTEMA enviará a `account-api` en ese campo la URL absoluta formada por el origen público del panel más esa ruta relativa.
- RF-12: SI el campo `return_to` está ausente o no es una ruta relativa segura en un cuerpo JSON de uno de los tres flujos de RF-9, ENTONCES EL SISTEMA enviará a `account-api` en ese campo el origen público del panel.
- RF-13: CUANDO en uno de los tres flujos de RF-9 el cuerpo recibido es un objeto JSON con `Content-Type` JSON, EL SISTEMA conservará los demás campos del cuerpo y el `Content-Type` recibido al reenviar la solicitud con el `return_to` reescrito.
- RF-14: SI en uno de los tres flujos de RF-9 el cuerpo recibido no es un objeto JSON o el `Content-Type` no es JSON, ENTONCES EL SISTEMA reenviará el cuerpo y el `Content-Type` recibidos sin agregar ni reescribir `return_to`.
- RF-15: EL SISTEMA no agregará ni reescribirá el campo `return_to` en `POST /panel/identity/login`, `POST /panel/identity/verify-email` ni `POST /panel/identity/password/reset`.
- RF-16: CUANDO `account-api` responde a una solicitud POST de identidad con un estado y un cuerpo, EL SISTEMA devolverá al cliente el mismo estado y el mismo cuerpo recibidos.
- RF-17: CUANDO `account-api` abre sesión en login manual, verificación de email o reset de contraseña, EL SISTEMA propagará al navegador el encabezado `Set-Cookie` de `fes_session` recibido de `account-api`.
- RF-18: CUANDO `account-api` no abre sesión, EL SISTEMA no añadirá ni modificará la cookie `fes_session` en la respuesta.
- RF-19: SI `account-api` responde `EMAIL_ALREADY_EXISTS`, `EMAIL_NOT_VERIFIED`, `INVALID_CREDENTIALS`, `INVALID_TOKEN` o `EXPIRED_TOKEN`, ENTONCES EL SISTEMA devolverá al cliente ese mismo estado y ese mismo error.
- RF-20: SI `account-api` responde `404` en `POST /panel/identity/password/forgot` para un correo desconocido, ENTONCES EL SISTEMA devolverá al cliente ese mismo estado y ese mismo cuerpo.
- RF-21: CUANDO un cliente intenta iniciar sesión con una cuenta no verificada y `account-api` responde `EMAIL_NOT_VERIFIED`, EL SISTEMA devolverá ese error sin propagar la cookie `fes_session`.
- RF-22: CUANDO un cliente registra un email que ya existe por vía manual o de Google y `account-api` responde `EMAIL_ALREADY_EXISTS`, EL SISTEMA devolverá ese conflicto al cliente.
- RF-23: SI `account-api` no está disponible, agota el timeout o responde 5xx o una respuesta no utilizable, ENTONCES EL SISTEMA responderá 503 con cuerpo `{"error":"servicio_no_disponible","message":"..."}` en español.
- RF-24: EL SISTEMA aplicará el timeout configurado por entorno a las llamadas a `account-api`.
- RF-25: EL SISTEMA usará `ACCOUNT_API_BASE_URL` como dirección base de `account-api`.
- RF-26: EL SISTEMA usará el origen público configurable por entorno del panel para componer `return_to` y para CORS.
- RF-27: EL SISTEMA permitirá solicitar las rutas POST de identidad sin sesión previa.
- RF-28: EL SISTEMA permitirá los flujos de identidad sin exigir membresía de vendedor ni alta de tienda.
- RF-29: EL SISTEMA aceptará peticiones CORS con credenciales desde el origen público del panel para los nuevos métodos y rutas.
- RF-30: EL SISTEMA no persistirá cuentas, contraseñas, tokens ni sesiones.
- RF-31: EL SISTEMA no generará ni validará contraseñas, tokens ni códigos.
- RF-32: EL SISTEMA no renderizará ni enviará correos electrónicos.
- RF-33: EL SISTEMA devolverá la respuesta de `account-api` en registro, reenvío de verificación y recuperación sin esperar ni representar el envío asíncrono de correos gestionado por `account-api`.
- RF-34: EL SISTEMA conservará `GET /panel/identity/login/google` con su redirección a `account-api` y su `return_to` seguro.
- RF-35: EL SISTEMA conservará `GET /panel/identity/session` y `DELETE /panel/identity/session`.
- RF-36: EL SISTEMA conservará sin cambios las rutas existentes de catálogo, categorías, tienda, analítica y notificaciones.
- RF-37: EL SISTEMA conservará `GET /health/live` y `GET /health/ready`.

## Requisitos no funcionales

- La identidad, las credenciales, los tokens y la sesión siguen perteneciendo a `account-api`; `panel-api` solo actúa como frontera.
- No se crean tablas, modelos ni migraciones nuevas en el panel para cuentas, tokens o sesiones.
- Los mensajes visibles al usuario generados por el panel estarán en español.
- Las llamadas a `account-api` tienen un timeout acotado configurable por entorno.
- No se introducen secretos nuevos ni se exponen detalles internos en los errores.
- Se conservan CORS con credenciales, las rutas existentes y los health checks.
- La regla de `return_to` seguro es la misma que ya usa el login con Google del panel.
- El envío asíncrono de correos con RabbitMQ y outbox vive en `account-api`; `panel-api` no incorpora colas, outbox ni correo saliente.

## Casos límite

- `return_to` ausente en `register`, `verify-email/resend` o `password/forgot`: se envía el origen público del panel (RF-12).
- `return_to` absoluto, con esquema, con `//` inicial o sin `/` inicial en los tres flujos que lo admiten: se considera inseguro y se envía el origen público del panel (RF-12).
- `return_to` no textual en el cuerpo JSON de los tres flujos que lo admiten: se considera inseguro y se envía el origen público del panel (RF-12).
- `return_to` enviado por query en un POST de identidad: se ignora; solo se lee del cuerpo JSON en los tres flujos admitidos (RF-9, RF-10).
- `return_to` enviado en `login`, `verify-email` o `password/reset`: el panel no lo agrega ni lo reescribe; el cuerpo se reenvía tal cual se recibió (RF-8, RF-15).
- Cuerpo no JSON o con `Content-Type` no JSON en `register`, `verify-email/resend` o `password/forgot`: se reenvía sin agregar ni reescribir `return_to` (RF-14).
- Cuenta registrada con email existente manual o de Google: se propaga `EMAIL_ALREADY_EXISTS` (RF-19, RF-22).
- Login con cuenta no verificada: se propaga `EMAIL_NOT_VERIFIED` sin abrir sesión ni propagar cookie (RF-19, RF-21).
- Credenciales inválidas: se propaga `INVALID_CREDENTIALS` (RF-19).
- Token de verificación o reset inválido o expirado: se propaga `INVALID_TOKEN` o `EXPIRED_TOKEN` (RF-19).
- Recuperación para correo desconocido: se propaga el `404` de `account-api` con su mismo cuerpo (RF-16, RF-20).
- Cuenta creada con Google que usa recuperación de contraseña: el flujo se reenvía a `account-api` y se propaga su respuesta (RF-5, RF-6, RF-16).
- Verificación o reset exitosos: se propaga la cookie `fes_session` y el cuerpo con el retorno recibidos de `account-api` (RF-16, RF-17).
- Reenvío de verificación o solicitud de recuperación: se propaga el estado y cuerpo de `account-api` sin abrir sesión (RF-16, RF-18).
- Envío asíncrono de correo pendiente o fallido en `account-api`: el panel no lo detecta ni cambia su respuesta; propaga lo que `account-api` responda (RF-16, RF-33).
- `account-api` inalcanzable, con timeout, con 5xx o con respuesta no utilizable: 503 con cuerpo controlado en español (RF-23).
- Petición a las nuevas rutas sin sesión previa: se procesa igual porque no exigen sesión (RF-27).

## Fuera de alcance

- Guardar cuentas, contraseñas, tokens o sesiones en `panel-api`.
- Implementar autenticación, validar credenciales, decidir estado de verificación, unicidad de email o vinculación entre cuentas manuales y de Google.
- Generar, validar, expirar o consumir tokens de verificación y recuperación.
- Renderizar plantillas, construir enlaces de correo o enviar correos electrónicos.
- Implementar colas RabbitMQ, outbox o envío asíncrono de correos en `panel-api`.
- Implementar Google OAuth o sus callbacks.
- Construir las pantallas web de login, registro, verificación, recuperación o reset, incluidas `/auth/verify-email` y `/auth/reset-password` de `panel-web`.
- Traducir al español los códigos de error de `account-api`; `panel-api` los reenvía tal cual.
- Persistir o replicar datos de cuentas en la base del panel.
- Cambiar las rutas existentes de identidad, catálogo, categorías, tienda, analítica o notificaciones.
- Añadir autenticación distinta de la sesión compartida de cuentas.
- Introducir variables de entorno o cambios de infraestructura nuevos.

## Criterios de finalización

- Todos los RF verificables con prueba automatizada o demostración manual del flujo principal (registro, login, verificación, reenvío, recuperación y reset a través del panel).
- El estado, el cuerpo, los códigos de error y la cookie `fes_session` de `account-api` se propagan según los RF.
- La indisponibilidad o el fallo de `account-api` en los nuevos flujos devuelve 503 con `{"error":"servicio_no_disponible","message":"..."}` en español.
- No existen tablas, modelos ni migraciones nuevas en el panel.
- `GET /health/live` y `GET /health/ready` siguen respondiendo tras el cambio.
- Las rutas existentes de identidad (incluido Google y sesión), catálogo, categorías, tienda, analítica y notificaciones se conservan sin cambios.
- Ninguna duda marcada como `[NECESITA ACLARACIÓN]` queda sin resolver o sin decisión explícita documentada en la spec.

## Decisiones resueltas

- ~~¿en cuáles de los seis POST de identidad (`register`, `login`, `verify-email`, `verify-email/resend`, `password/forgot`, `password/reset`) admiten `panel-web` y `account-api` el parámetro `return_to`?~~ → Solo `POST /panel/identity/register`, `POST /panel/identity/verify-email/resend` y `POST /panel/identity/password/forgot`, que son los flujos que generan correo. No se admite en `login`, `verify-email` ni `password/reset`: el frontend conserva su ruta y el token guarda el retorno. (RF-9, RF-15)
- ~~en los POST de identidad que admiten `return_to`, ¿la ruta relativa segura viaja como campo del cuerpo JSON, como parámetro de query o por ambos medios?~~ → Viaja como campo `return_to` del cuerpo JSON, no por query. `panel-api` reenvía el cuerpo y el `Content-Type` recibidos y sustituye el campo `return_to` por la URL absoluta formada por el origen público del panel más la ruta relativa segura; si falta o no es una ruta relativa segura, usa el origen público del panel con la misma regla segura del login Google. (RF-8 a RF-14, RF-26)
- Propagación de respuestas: se conserva el mismo estado y cuerpo de `account-api`; el `404` de recuperación para correo desconocido y los códigos `EMAIL_ALREADY_EXISTS`, `EMAIL_NOT_VERIFIED`, `INVALID_CREDENTIALS`, `INVALID_TOKEN` y `EXPIRED_TOKEN` se propagan; 5xx, timeout o indisponibilidad de `account-api` sigue siendo 503 `servicio_no_disponible`; se propaga `Set-Cookie: fes_session` cuando `account-api` abre sesión. (RF-16 a RF-23)
- El envío de correos es asíncrono con RabbitMQ y outbox en `account-api`; `panel-api` no cambia por eso: solo reenvía los POST y propaga la respuesta. (RF-32, RF-33)
- Las rutas de identidad existentes (Google, sesión), catálogo, categorías, tienda, analítica, notificaciones y health checks se conservan; no hay persistencia de cuentas/tokens ni migraciones. (RF-30, RF-31, RF-34 a RF-37)

## Dudas abiertas

Ninguna.
