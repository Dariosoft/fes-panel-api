# Spec 010 — Proxy de shop_specs y ventas del vendedor

## Contexto y objetivo

El panel del vendedor necesita mostrar y actualizar la configuración de la tienda usada en los pedidos por WhatsApp y operar las ventas recibidas, sin que `panel-api` se convierta en dueño de esa información. Esta funcionalidad expone bajo `/panel` un proxy stateless hacia `account-api` para `shop_specs` y hacia `order-api` para las ventas del vendedor. Antes de reenviar cualquier operación, `panel-api` resuelve la sesión del panel contra `account-api` con el mecanismo de sesión existente y responde 401 o 503 con el cuerpo estándar del panel cuando corresponde; cuando la sesión es válida, reenvía cookies, encabezado CSRF, cuerpo, `Content-Type` y todos los parámetros de consulta recibidos, sin whitelist en este corte. `account-api` expone `GET /accounts/shop-specs` y `PUT /accounts/shop-specs` (además de `GET /accounts/shop-specs/by-account/{accountId}`), con una sola fila por tienda `{id, shopId, whatsappPhone, contactEmail, contactMethod}` y actualización `{whatsappPhone, contactEmail, contactMethod}`; `order-api` opera ventas con ítems en múltiples monedas, estados `PLACED`, `PREPARING`, `SHIPPED` y `RECEIVED`, listado paginado (`page`/`size`, 20 por defecto), totales por moneda `totalsByCurrency: [{currency, total}]` y detalle con `permissions` y `timeline`. Así la configuración de tienda, los pedidos, ítems, totales, stock y estados siguen viviendo en sus servicios de dominio y no se replican en este repositorio.

## Usuarios / actores

- Vendedor con sesión activa en el panel que configura los datos de su tienda y opera sus ventas.
- Cliente web del panel (`panel-web`), que consume las rutas `/panel/shop/specs` y `/panel/sales/...`.
- Servicio de cuentas (`account-api`), dueño de la sesión compartida, de las cuentas y de `shop_specs`.
- Servicio de pedidos (`order-api`), dueño de las ventas del vendedor, sus ítems, totales, estados, timeline y permisos.
- Equipo de operaciones, interesado en que el panel siga siendo una frontera sin persistencia propia.

## Historias de usuario

- H1: Como vendedor autenticado quiero consultar la fila de `shop_specs` de mi tienda desde el panel para ver la configuración vigente que se usará en los pedidos.
- H2: Como vendedor autenticado quiero actualizar la configuración de `shop_specs` de mi tienda (teléfono de WhatsApp, correo de contacto y método de contacto) desde el panel para mantener los datos usados en los pedidos.
- H3: Como vendedor autenticado quiero listar mis ventas para revisar los pedidos que recibí.
- H4: Como vendedor autenticado quiero ver el detalle de una venta para conocer su número, fecha, ítems, totales por moneda, dirección de entrega, observaciones, permisos y timeline.
- H5: Como vendedor autenticado quiero aceptar un pedido para pasarlo a preparación.
- H6: Como vendedor autenticado quiero editar las cantidades o los ítems de un pedido en preparación para ajustar lo que voy a enviar.
- H7: Como vendedor autenticado quiero marcar un pedido como enviado para avanzar en su timeline.
- H8: Como usuario del panel quiero que las operaciones conserven mi sesión y mi token CSRF para no volver a iniciar sesión ni perder mis acciones.
- H9: Como operador quiero que `panel-api` siga siendo solo una frontera stateless sin guardar datos de tienda, pedidos ni ventas.
- H10: Como vendedor autenticado quiero que los parámetros de consulta que envío (paginación o filtros) lleguen íntegros al servicio de dominio para consultar mis ventas y mi configuración.

## Requisitos funcionales (criterios de aceptación en EARS)

- RF-1: EL SISTEMA expondrá `GET /panel/shop/specs`.
- RF-2: EL SISTEMA expondrá `PUT /panel/shop/specs`.
- RF-3: EL SISTEMA expondrá `GET /panel/sales`.
- RF-4: EL SISTEMA expondrá `GET /panel/sales/{orderId}`.
- RF-5: EL SISTEMA expondrá `POST /panel/sales/{orderId}/accept`.
- RF-6: EL SISTEMA expondrá `PUT /panel/sales/{orderId}/items`.
- RF-7: EL SISTEMA expondrá `POST /panel/sales/{orderId}/ship`.
- RF-8: CUANDO un cliente solicita cualquiera de las siete rutas del proxy, EL SISTEMA resolverá la sesión del panel contra `account-api` antes de reenviar, usando el mecanismo de sesión existente del panel.
- RF-9: SI la petición no lleva sesión válida o la sesión resuelta no está autenticada, ENTONCES EL SISTEMA responderá 401 con el cuerpo estándar del panel `{"error":"no_autenticado","message":"..."}` en español y no reenviará la operación.
- RF-10: SI `account-api` no está disponible o falla al resolver la sesión, ENTONCES EL SISTEMA responderá 503 con el cuerpo estándar del panel `{"error":"servicio_no_disponible","message":"..."}` en español y no reenviará la operación.
- RF-11: CUANDO la sesión está autenticada, EL SISTEMA reenviará a `account-api` y `order-api` las cookies de sesión y CSRF recibidas del cliente.
- RF-12: CUANDO la sesión está autenticada, EL SISTEMA reenviará a `account-api` y `order-api` el encabezado CSRF recibido del cliente.
- RF-13: EL SISTEMA reenviará a `account-api` y `order-api` todos los parámetros de consulta recibidos tal cual, sin whitelist, incluida la paginación `page`/`size` de ventas y futuros filtros.
- RF-14: CUANDO un cliente solicita `GET /panel/shop/specs`, EL SISTEMA reenviará la solicitud a `GET {ACCOUNT_API_BASE_URL}/accounts/shop-specs`.
- RF-15: CUANDO un cliente solicita `PUT /panel/shop/specs`, EL SISTEMA reenviará la solicitud a `PUT {ACCOUNT_API_BASE_URL}/accounts/shop-specs`.
- RF-16: CUANDO un cliente solicita `GET /panel/sales`, EL SISTEMA reenviará la solicitud a `GET /orders/sales` de `order-api`.
- RF-17: CUANDO un cliente solicita `GET /panel/sales/{orderId}`, EL SISTEMA reenviará la solicitud a `GET /orders/sales/{orderId}` de `order-api`.
- RF-18: CUANDO un cliente solicita `POST /panel/sales/{orderId}/accept`, EL SISTEMA reenviará la solicitud a `POST /orders/sales/{orderId}/accept` de `order-api`.
- RF-19: CUANDO un cliente solicita `PUT /panel/sales/{orderId}/items`, EL SISTEMA reenviará la solicitud a `PUT /orders/sales/{orderId}/items` de `order-api`.
- RF-20: CUANDO un cliente solicita `POST /panel/sales/{orderId}/ship`, EL SISTEMA reenviará la solicitud a `POST /orders/sales/{orderId}/ship` de `order-api`.
- RF-21: EL SISTEMA usará `ACCOUNT_API_BASE_URL` como dirección base de `account-api`.
- RF-22: EL SISTEMA usará `ORDER_API_BASE_URL` como dirección base de `order-api`, con valor por defecto `http://order-api.apps.svc.cluster.local:8080`.
- RF-23: CUANDO `account-api` o `order-api` devuelva encabezados `Set-Cookie` de sesión o CSRF, EL SISTEMA los propagará al cliente.
- RF-24: EL SISTEMA reenviará el cuerpo y el `Content-Type` recibidos en las operaciones con cuerpo, sin interpretarlos, reconstruirlos ni validarlos.
- RF-25: CUANDO `account-api` o `order-api` responda con un estado distinto de 5xx, EL SISTEMA devolverá al cliente el mismo estado y el mismo cuerpo recibidos.
- RF-26: SI `account-api` o `order-api` no está disponible, agota el timeout o responde 5xx, ENTONCES EL SISTEMA responderá 503 con cuerpo `{"error":"servicio_no_disponible","message":"..."}` en español.
- RF-27: EL SISTEMA aplicará un timeout acotado a las llamadas a `account-api` y `order-api`.
- RF-28: EL SISTEMA no añadirá autenticación nueva ni exigirá credenciales distintas de la sesión existente del panel.
- RF-29: EL SISTEMA no persistirá datos de `shop_specs`, ventas, pedidos, ítems, totales, stock ni estados.
- RF-30: EL SISTEMA no creará tablas, modelos ni migraciones nuevas.
- RF-31: EL SISTEMA no validará ni aplicará reglas de pedidos, stock, precios, totales o estados; esas reglas y la propiedad de la tienda y del pedido las determinan `account-api` y `order-api` a partir de la sesión y la pertenencia.
- RF-32: EL SISTEMA no administrará direcciones de cuenta.
- RF-33: EL SISTEMA no enviará mensajes de WhatsApp ni construirá enlaces de pedido.
- RF-34: EL SISTEMA no implementará la interfaz de usuario de ventas ni de configuración de tienda.
- RF-35: EL SISTEMA conservará sin cambios las rutas existentes de identidad, catálogo, categorías, tienda (`/panel/shop`), analítica y notificaciones.
- RF-36: EL SISTEMA conservará `GET /health/live` y `GET /health/ready`.
- RF-37: EL SISTEMA aceptará peticiones CORS con credenciales desde el origen público del panel para los nuevos métodos y rutas.
- RF-38: EL SISTEMA mantendrá activa la sesión del vendedor cuando `account-api` o `order-api` no estén disponibles.
- RF-39: CUANDO `account-api` responda a `GET /panel/shop/specs` o `PUT /panel/shop/specs` con un objeto de tienda `{id, shopId, whatsappPhone, contactEmail, contactMethod}`, EL SISTEMA devolverá esa respuesta tal cual la reporta `account-api`, sin transformarla.
- RF-40: CUANDO el cliente envíe a `PUT /panel/shop/specs` el cuerpo `{whatsappPhone, contactEmail, contactMethod}`, EL SISTEMA lo reenviará sin validarlo ni reconstruirlo y propagará el objeto actualizado de `account-api`.
- RF-41: CUANDO `order-api` devuelva el listado paginado de ventas (`page`/`size`, 20 por defecto) con `totalsByCurrency: [{currency, total}]`, EL SISTEMA devolverá la página tal cual, sin recalcular paginación ni totales.
- RF-42: CUANDO `order-api` devuelva el detalle o la edición de una venta con `permissions`, `timeline` (`{eventType, occurredAt, actorRole}`) y `totalsByCurrency: [{currency, total}]`, EL SISTEMA devolverá esos campos tal cual, sin reinterpretarlos.
- RF-43: EL SISTEMA no reinterpretará ni traducirá los estados `PLACED`, `PREPARING`, `SHIPPED` y `RECEIVED` de las ventas ni recalculará los totales por moneda.

## Requisitos no funcionales

- El proxy es stateless: no guarda configuración de tienda, ventas, pedidos, ítems, totales ni estados en `panel-api`.
- La sesión y la identidad siguen perteneciendo a `account-api`; `shop_specs` pertenece a `account-api` y las ventas pertenecen a `order-api`.
- Antes de reenviar, el panel resuelve la sesión contra `account-api` con el guard/mixin existente; no añade autenticación, login, sesión ni validación CSRF nuevos.
- Los parámetros de consulta se reenvían tal cual se recibieron, sin whitelist en este corte.
- No se introducen secretos nuevos ni se exponen detalles internos en los errores.
- Los mensajes visibles al usuario generados por el panel estarán en español.
- Las respuestas de error propias de la frontera usan el shape `{"error","message"}` ya usado por las fronteras existentes del panel.
- Las llamadas a `account-api` y `order-api` tienen un timeout acotado configurable por entorno.
- No se accede a bases ni tablas de `account-api`, `order-api` ni `catalog-api`.
- Se conservan CORS con credenciales, las rutas existentes y los health checks.
- El panel no interpreta ni reconstruye los cuerpos reenviados: preserva cuerpo y `Content-Type` recibidos.
- `ORDER_API_BASE_URL` es configurable por entorno; su valor por defecto corresponde a la dirección interna de `order-api` en el clúster.

## Casos límite

- Petición sin cookie de sesión o con sesión no autenticada: 401 con `{"error":"no_autenticado","message":"..."}` en español y sin reenviar a `account-api` ni a `order-api` (RF-8, RF-9).
- `account-api` caído o con error al resolver la sesión: 503 con `{"error":"servicio_no_disponible","message":"..."}` en español y sin reenviar la operación (RF-10).
- `account-api` o `order-api` inalcanzable, con timeout o respuesta 5xx: 503 con cuerpo controlado en español (RF-26).
- Respuesta 4xx de `account-api` u `order-api` (por ejemplo datos inválidos, pedido inexistente, pedido de otra tienda o acción fuera del estado permitido): se propaga el estado y el cuerpo recibidos (RF-25, RF-31).
- Sesión válida pero operación sobre tienda o pedido de otra cuenta: `account-api` u `order-api` validan la pertenencia y el panel propaga su respuesta (RF-11, RF-12, RF-31).
- `{orderId}` inexistente o de otra tienda: la respuesta de `order-api` determina el resultado y el panel la propaga (RF-25, RF-31).
- Aceptar, editar ítems o enviar un pedido en un estado no permitido: la regla de estados `PLACED`/`PREPARING`/`SHIPPED`/`RECEIVED` vive en `order-api`; el panel reenvía la solicitud y propaga la respuesta (RF-25, RF-31, RF-43).
- Edición de ítems con productos inexistentes o sin stock suficiente: la validación y el recálculo de totales por moneda viven en `order-api`; el panel no interpreta el cuerpo ni aplica reglas (RF-24, RF-31).
- `GET/PUT /panel/shop/specs`: respuesta de `account-api` con un único objeto de tienda `{id, shopId, whatsappPhone, contactEmail, contactMethod}`; el panel lo devuelve tal cual y no existe lista de filas ni campos `label`, `value`, `type`, `description`, `extras`, `ownerAccountId` o `email` (RF-25, RF-39).
- `PUT /panel/shop/specs` con cuerpo `{whatsappPhone, contactEmail, contactMethod}` y `PUT /panel/sales/{orderId}/items` con cuerpo y `Content-Type` recibidos: se reenvían sin reconstruirlos y la validación corresponde al servicio aguas arriba (RF-24, RF-40).
- `GET /panel/sales` con parámetros de consulta `page`, `size` o filtros futuros: se reenvían tal cual a `order-api` sin whitelist; la paginación por defecto de 20 es responsabilidad de `order-api` (RF-13, RF-16, RF-41).
- `GET /panel/shop/specs` con parámetros de consulta: se reenvían tal cual a `account-api` sin whitelist (RF-13, RF-14).
- Detalle de venta con `permissions` como lista de acciones y `timeline` con `{eventType, occurredAt, actorRole}`: el panel devuelve esos campos tal cual (RF-25, RF-42).
- `account-api` expone `GET /accounts/shop-specs/by-account/{accountId}` con el mismo objeto de tienda `{id, shopId, whatsappPhone, contactEmail, contactMethod}`; en este corte el panel solo expone `GET/PUT /panel/shop/specs` y no agrega una ruta para ese endpoint (RF-1, RF-2, RF-14, RF-15).
- `/panel/shop/specs` convive con la ruta existente `/panel/shop`: la primera se ocupa de `shop_specs` y la segunda conserva su comportamiento actual (RF-35).
- Fallo de `account-api` u `order-api`: la sesión del vendedor permanece activa (RF-38).

## Fuera de alcance

- Persistir datos de `shop_specs`, ventas, pedidos, ítems, totales, stock o estados en `panel-api`.
- Crear tablas, modelos o migraciones nuevas en `panel-api`.
- Implementar reglas de pedidos, stock, precios, totales o estados (responsabilidad de `order-api` y `catalog-api`).
- Administrar direcciones de cuenta (responsabilidad de `account-api`; no se exponen rutas de direcciones en el panel).
- Enviar mensajes de WhatsApp ni construir el enlace del pedido (responsabilidad de `notifications-api`).
- Implementar la interfaz de usuario de ventas o de configuración de tienda (responsabilidad de `panel-web`).
- Implementar las compras del comprador ni la pantalla compartida del pedido.
- Añadir autenticación, inicio de sesión, sesión o CSRF nuevos distintos de la sesión existente del panel.
- Validar, normalizar o reconstruir en el panel los cuerpos de `shop_specs`, ventas o ítems.
- Validar, filtrar o aplicar whitelist a los parámetros de consulta reenviados en este corte.
- Traducir estados o códigos de error de `account-api` u `order-api`; el panel los reenvía tal cual.
- Exponer rutas adicionales no acordadas para el panel, como `GET /accounts/shop-specs/by-account/{accountId}`.
- Modificar o reemplazar las rutas existentes de identidad, catálogo, categorías, tienda (`/panel/shop`), analítica o notificaciones.
- Modificar manifiestos, secretos o configuración de infraestructura más allá de la variable `ORDER_API_BASE_URL` definida para este contrato.

## Criterios de finalización

- Todos los RF verificables con prueba automatizada o demostración manual del flujo principal (consultar y actualizar `shop_specs`, listar ventas con paginación, ver detalle con permisos y timeline, aceptar, editar ítems y enviar un pedido a través del panel).
- Las siete rutas nuevas resuelven la sesión contra `account-api` antes de reenviar: sin sesión válida responden 401 con `{"error":"no_autenticado","message":"..."}` y con `account-api` caído al resolver sesión responden 503 con `{"error":"servicio_no_disponible","message":"..."}`, sin reenviar la operación.
- Las cookies y encabezados de sesión y CSRF se reenvían, y los `Set-Cookie` de sesión o CSRF de los servicios aguas arriba se propagan al cliente.
- Todos los parámetros de consulta recibidos se reenvían tal cual, sin whitelist, incluida la paginación `page`/`size` de ventas y futuros filtros.
- Los estados y cuerpos de `account-api` y `order-api` se propagan según los RF, incluyendo el objeto de tienda `{id, shopId, whatsappPhone, contactEmail, contactMethod}` de `shop_specs`, cuerpo `{whatsappPhone, contactEmail, contactMethod}`, ventas paginadas con `totalsByCurrency: [{currency, total}]`, `permissions`, `timeline` `{eventType, occurredAt, actorRole}` y estados `PLACED`/`PREPARING`/`SHIPPED`/`RECEIVED` sin reinterpretación; los 5xx, timeouts e indisponibilidad se traducen a 503 con `{"error":"servicio_no_disponible","message":"..."}` en español.
- `ORDER_API_BASE_URL` y `ACCOUNT_API_BASE_URL` se usan como direcciones base de sus servicios.
- No existen tablas, modelos ni migraciones nuevas en el panel.
- `GET /health/live` y `GET /health/ready` siguen respondiendo tras el cambio.
- Las rutas existentes de identidad, catálogo, categorías, tienda (`/panel/shop`), analítica y notificaciones se conservan sin cambios.
- Ninguna duda queda sin resolver o sin una decisión explícita documentada en la spec.

## Decisiones resueltas

- ~~¿`panel-api` debe resolver la sesión del panel contra `account-api` antes de reenviar las operaciones de `shop_specs` y ventas, o debe reenviar cookies/CSRF y dejar que `account-api` y `order-api` validen la sesión?~~ → `panel-api` resuelve la sesión contra `account-api` antes de reenviar, usando el guard/mixin existente del panel: responde 401 con `{"error":"no_autenticado","message":"..."}` cuando no hay sesión válida y 503 con `{"error":"servicio_no_disponible","message":"..."}` cuando `account-api` falla al resolverla, sin reenviar la operación. Con sesión válida reenvía cookies y encabezado CSRF a `account-api` u `order-api`, que igualmente validan la pertenencia. (RF-8 a RF-12)
- ~~¿las operaciones `GET /panel/sales` y `GET /panel/shop/specs` deben reenviar los parámetros de consulta recibidos o solo la ruta sin query?~~ → Se reenvían todos los parámetros de consulta recibidos tal cual a `account-api`/`order-api`, sin whitelist en este corte, lo que incluye la paginación `page`/`size` de ventas y futuros filtros. (RF-13, RF-16, RF-41)
- Contrato de `account-api` para `shop_specs`: una sola fila por tienda con columnas `id`, `shop_id`, `whatsapp_phone`, `contact_email` y `contact_method`; `GET /accounts/shop-specs` devuelve un único objeto `{id, shopId, whatsappPhone, contactEmail, contactMethod}`; `PUT /accounts/shop-specs` acepta `{whatsappPhone, contactEmail, contactMethod}` y devuelve el objeto actualizado; `GET /accounts/shop-specs/by-account/{accountId}` devuelve el mismo objeto. No hay lista de filas, ni batch `[{id, value}]`, ni campos `type`, `label`, `description` o `extras`. `panel-api` propaga la respuesta tal cual y solo expone `GET/PUT /panel/shop/specs` en este corte. (RF-14, RF-15, RF-39, RF-40)
- Contrato de `order-api` para ventas: una orden puede tener ítems en múltiples monedas y las respuestas de listado, detalle y edición exponen `totalsByCurrency: [{currency, total}]` (en lugar de un único `total`/`currency`); estados `PLACED`, `PREPARING`, `SHIPPED` y `RECEIVED`; `GET /orders/sales` paginado (`page`/`size`, 20 por defecto); `GET /orders/sales/{orderId}`, `POST /orders/sales/{orderId}/accept`, `PUT /orders/sales/{orderId}/items` y `POST /orders/sales/{orderId}/ship`; el detalle incluye `permissions` como lista de acciones y `timeline` con `{eventType, occurredAt, actorRole}`. `panel-api` reenvía el JSON sin cambios, no agrega lógica de negocio ni bases y propaga estados, cuerpos y campos tal cual. (RF-16 a RF-20, RF-31, RF-41 a RF-43)
- El proxy es stateless y no añade modelos, migraciones, autenticación nueva ni traducción de estados o errores; conserva las rutas existentes, CORS con credenciales y health checks. (RF-28 a RF-38)

## Dudas abiertas

Ninguna.
