# Spec 005 — Frontera de categorías del panel

## Contexto y objetivo
El panel necesita que un vendedor con sesión gestione las categorías de su catálogo y asocie categorías a sus productos sin que `panel-api` se convierta en dueño de las categorías. Esta funcionalidad expone `/panel/categories` como frontera autenticada hacia `fes-catalog-api`, reenvía la categoría en las operaciones de productos y devuelve la categoría tal como la entrega el servicio de catálogo, de modo que la persistencia y las reglas de dominio de categorías sigan viviendo fuera de este repositorio.

## Usuarios / actores
- Vendedor u operador con sesión activa en el panel que gestiona categorías y productos.
- Cliente web del panel (`panel-web`), que consume las rutas de categorías y de productos.
- Servicio de cuentas (`account-api`), dueño de la sesión compartida y de la cookie `fes_session`.
- Servicio de catálogo (`fes-catalog-api`), fuente de verdad de categorías, productos y su asociación.

## Historias de usuario
- H1: Como vendedor del panel quiero listar, crear, editar y eliminar mis categorías para organizar mi catálogo sin que el panel guarde copia.
- H2: Como vendedor del panel quiero que la categoría viaje con el producto al crearlo o editarlo para asociar cada producto a su categoría.
- H3: Como vendedor del panel quiero recibir en los productos la categoría tal como la reporta el catálogo para mostrar la asociación vigente.
- H4: Como operador sin sesión quiero recibir una respuesta de no autorizado clara para saber que debo iniciar sesión antes de gestionar categorías.
- H5: Como vendedor del panel quiero que un fallo del servicio de catálogo me informe de forma clara sin perder mi sesión.

## Requisitos funcionales (criterios de aceptación en EARS)
- RF-1: EL SISTEMA expondrá `GET /panel/categories`, `POST /panel/categories`, `PUT /panel/categories/{id}` y `DELETE /panel/categories/{id}`.
- RF-2: CUANDO un cliente solicita una operación de categorías del panel, EL SISTEMA resolverá la cookie `fes_session` contra el servicio de cuentas.
- RF-3: SI la petición no lleva cookie `fes_session` o la sesión resuelta no está autenticada, ENTONCES EL SISTEMA responderá 401 con cuerpo `{"error":"no_autenticado","message":"..."}` en español y no reenviará la operación al servicio de catálogo.
- RF-4: SI el servicio de cuentas no está disponible o falla al resolver la sesión, ENTONCES EL SISTEMA responderá 503 con cuerpo `{"error":"servicio_no_disponible","message":"..."}` en español y no reenviará la operación al servicio de catálogo.
- RF-5: CUANDO la sesión resuelta está autenticada, EL SISTEMA reenviará la operación al servicio de catálogo en `/catalog/categories` fijando el `ownerAccountId` con la cuenta de la sesión.
- RF-6: CUANDO un cliente solicita `GET /panel/categories`, EL SISTEMA consultará al servicio de catálogo las categorías del `ownerAccountId` de la sesión.
- RF-7: CUANDO un cliente solicita `POST /panel/categories`, EL SISTEMA creará en el servicio de catálogo la categoría con el `ownerAccountId` de la sesión.
- RF-8: CUANDO un cliente solicita `PUT /panel/categories/{id}`, EL SISTEMA actualizará en el servicio de catálogo la categoría `{id}` del `ownerAccountId` de la sesión.
- RF-9: CUANDO un cliente solicita `DELETE /panel/categories/{id}`, EL SISTEMA eliminará en el servicio de catálogo la categoría `{id}` del `ownerAccountId` de la sesión.
- RF-10: EL SISTEMA ignorará cualquier `ownerAccountId` enviado por el cliente y usará siempre el de la sesión, incluso para operar sobre categorías de otra cuenta.
- RF-11: EL SISTEMA reenviará sin reinterpretar el cuerpo y el `Content-Type` recibidos en las operaciones de categorías.
- RF-12: CUANDO el servicio de catálogo devuelve una respuesta que no es 5xx a una operación de categorías o de productos, EL SISTEMA reenviará al cliente el mismo estado, cuerpo y error recibidos.
- RF-13: SI el servicio de catálogo responde 5xx o está inalcanzable en una operación de categorías o de productos, ENTONCES EL SISTEMA responderá 503 con cuerpo `{"error":"servicio_no_disponible","message":"..."}` en español.
- RF-14: CUANDO un cliente crea o actualiza un producto en `/panel/catalog/products`, EL SISTEMA reenviará al servicio de catálogo el cuerpo recibido con los campos de categoría `categoryId` y `categoryName`, sin interpretarlos ni normalizarlos.
- RF-15: CUANDO el servicio de catálogo responde a una operación de `/panel/catalog/products` con el campo `category`, EL SISTEMA devolverá ese campo tal como lo entrega el servicio de catálogo.
- RF-16: EL SISTEMA no persistirá categorías en la base de datos del panel.
- RF-17: EL SISTEMA no validará, normalizará ni aplicará reglas de dominio de categorías; esas reglas corresponden al servicio de catálogo.
- RF-18: EL SISTEMA conservará sin cambios las rutas existentes de identidad, catálogo de productos, tienda, analítica y notificaciones.
- RF-19: EL SISTEMA conservará `GET /health/live` y `GET /health/ready`.
- RF-20: EL SISTEMA conservará las respuestas de error propias de la frontera con el shape `{"error","message"}` en español.
- RF-21: EL SISTEMA mantendrá activa la sesión del vendedor cuando el servicio de catálogo no esté disponible.
- RF-22: EL SISTEMA conservará la aceptación de peticiones CORS con credenciales desde el origen del panel.

## Requisitos no funcionales
- La sesión y la identidad siguen perteneciendo al servicio de cuentas; esta funcionalidad no añade autenticación nueva.
- Las categorías pertenecen al dominio de `fes-catalog-api`; esta funcionalidad solo actúa como frontera.
- No se crean tablas ni migraciones nuevas en el panel.
- Los mensajes visibles al usuario estarán en español.
- Los fallos del servicio de catálogo no cierran ni invalidan la sesión del vendedor.
- La frontera reutiliza el patrón de sesión, errores y reenvío ya usado por la frontera de catálogo.
- El panel no interpreta ni reconstruye el cuerpo de las operaciones de categorías: lo reenvía tal cual, preservando su `Content-Type` entrante.

## Casos límite
- Petición sin cookie `fes_session`: 401 con `{"error":"no_autenticado","message":"..."}` y sin reenvío (RF-3).
- Petición con cookie `fes_session` que la sesión resuelta marca como no autenticada: 401 con `{"error":"no_autenticado","message":"..."}` y sin reenvío (RF-3).
- Servicio de cuentas caído o con error al resolver la sesión: 503 con `{"error":"servicio_no_disponible","message":"..."}` y sin reenvío (RF-4).
- Servicio de catálogo inalcanzable o con 5xx: 503 con `{"error":"servicio_no_disponible","message":"..."}` (RF-13).
- Servicio de catálogo con 4xx (datos inválidos, categoría inexistente o de otra cuenta): se reenvía el estado, cuerpo y error de catálogo tal cual (RF-12).
- Categoría `{id}` inexistente o de otra cuenta en `PUT` o `DELETE`: se reenvía la operación y la respuesta del servicio de catálogo determina el resultado (RF-8, RF-9, RF-12).
- Cliente que envía `ownerAccountId` en el cuerpo o en la consulta: se ignora y se usa el de la sesión (RF-10).
- Producto creado o actualizado con `categoryId` o `categoryName`: se reenvían sin interpretarlos y la validación corresponde al servicio de catálogo (RF-14, RF-17).
- Producto sin categoría o con categoría inexistente: el resultado lo determina el servicio de catálogo y el panel lo propaga (RF-12, RF-17).
- Respuesta de producto con el campo `category`: se devuelve tal como la entrega el servicio de catálogo (RF-15).
- Eliminación de una categoría con productos asociados: la regla vive en el servicio de catálogo; el panel reenvía la solicitud y propaga la respuesta (RF-12, RF-17).

## Fuera de alcance
- Persistir categorías en la base de datos del panel.
- Implementar reglas de dominio de categorías (validación, unicidad, borrado o asociación de productos), responsabilidad de `fes-catalog-api`.
- Construir la interfaz de gestión de categorías, responsabilidad de `fes-panel-web`.
- Agrupar productos por categoría o mostrar categorías en el catálogo público, responsabilidad de `fes-client-web`.
- Modificar el contrato de productos más allá de reenviar `categoryId`/`categoryName` y devolver `category` tal como lo entrega `fes-catalog-api`.
- Añadir filtros de productos por categoría que no estén definidos en el contrato de `/panel/catalog/products`.
- Añadir autenticación distinta de la sesión compartida de cuentas.
- Validar, normalizar o derivar campos del dominio de categorías o de productos.
- Cambiar las rutas existentes de identidad, catálogo de productos, tienda, analítica o notificaciones.

## Criterios de finalización
- Todos los RF verificables con prueba automatizada o demostración manual del flujo principal (listar, crear, editar y eliminar categorías propias y operar productos con categoría).
- La frontera responde 401 sin sesión con `{"error":"no_autenticado","message":"..."}` y 503 con `{"error":"servicio_no_disponible","message":"..."}` cuando el servicio de cuentas o el servicio de catálogo no está disponible.
- Los estados, cuerpos y errores de `fes-catalog-api` se propagan según los RF, con los 5xx y la indisponibilidad traducidos a 503.
- Las operaciones de productos reenvían `categoryId`/`categoryName` sin interpretarlos y devuelven `category` tal como lo entrega el servicio de catálogo.
- No existen tablas ni migraciones nuevas en el panel.
- `GET /health/live` y `GET /health/ready` siguen respondiendo tras el cambio.
- Las rutas existentes de identidad, catálogo de productos, tienda, analítica y notificaciones se conservan sin cambios.

## Dudas abiertas
Ninguna.
