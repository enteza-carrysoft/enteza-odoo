# Spec 013 — Portal: pantalla principal con pestañas, filtros y petición de cambios (`enteza_portal_pedidos`)

## Context

La pantalla principal del portal (`/my/solicitudes`) muestra hoy una sola lista de solicitudes, sin
filtros, y tarjetas para repetir pedidos. El cliente no ve ahí sus pedidos confirmados ni puede pedir
un cambio sobre ellos. Parte de la 19.0.3.0.0 (spec 011), que sigue vigente salvo en lo que esta
spec cambia.

Decisiones del usuario (2026-12-25):
- **D1** Los cambios se piden con un mensaje libre al comercial, que los aplica a mano. El pedido no
  cambia solo.
- **D2** En «Pedidos» un contacto ve los pedidos de alquiler confirmados de toda su empresa, nacidos o
  no en el portal.
- **D3** Se puede pedir un cambio hasta el día del evento; desde el martes anterior se avisa de que
  puede tener recargo o no ser posible.
- **D4** Filtros: fecha del evento, estado, próximos/pasados, referencia, «pendiente de mí» y artículo.

## Acceptance Criteria

Términos: «pedido» = pedido de alquiler confirmado (`state = sale`) cuyo cliente tiene el mismo
`commercial_partner_id` que el usuario. «Solicitud» = pedido nacido en el portal, de cualquier contacto
de la empresa del usuario, que no está confirmado. «Material» = líneas con artículo de tipo bien y `rent_ok`. «Hoy» y «fecha del
evento» son fechas en la zona horaria de España.

### Pestañas y detalle

- [ ] AC1: La pantalla principal tiene dos pestañas, «Solicitudes» y «Pedidos», cada una con el total de sus registros sin aplicar filtros. Ningún registro sale en las dos: una solicitud confirmada pasa a «Pedidos»; una cancelada queda en «Solicitudes». Una solicitud cerrada que vuelve a presupuesto se muestra como «En revisión».
- [ ] AC2: «Pedidos» incluye los creados por el comercial sin portal y los de otros contactos de la misma empresa; no incluye presupuestos sin confirmar, cancelados, ventas que no son de alquiler ni nada de otra empresa. Lista, contador, detalle, «Repetir» y petición usan la misma condición.
- [ ] AC3: Los únicos botones de creación son «Nueva solicitud» y «Repetir», que aparece en cada pedido, sustituye a las tarjetas actuales y pide confirmación antes de reemplazar una solicitud en preparación. No se puede crear, confirmar, editar ni cancelar un pedido.
- [ ] AC4: El detalle de un pedido es de solo lectura y el mismo para todos, nacidos o no en el portal (el resumen de una solicitud confirmada lleva a él): referencia, fechas de evento, entrega y retirada, y el material con sus cantidades. Su conversación contiene solo las peticiones de cambio y sus respuestas. No enlaza el pedido nativo ni las facturas, que se consultan en la opción «Facturas» del portal. Con «Mostrar importes en el portal» apagado en la compañía del pedido no aparece ningún importe.
- [ ] AC5: El detalle y la petición de un pedido de otra empresa, o de un registro que no es un pedido, responden «no existe». Cualquier contacto de la empresa ve las solicitudes de sus compañeros y actúa sobre ellas como en las propias (spec 011, AC3); la lista muestra qué contacto inició cada una. Un usuario sin el portal de pedidos activado es redirigido a «Mi cuenta».

### Filtros

- [ ] AC6: Ambas pestañas filtran por fecha del evento (desde / hasta, cada extremo opcional e incluido). Una fecha mal escrita se ignora. Con algún extremo puesto, los registros sin fecha quedan fuera y, si no se ha elegido periodo, se aplica «Todos».
- [ ] AC7: Por defecto se muestran los «Próximos» (evento hoy o posterior), del más cercano al más lejano; «Pasados», los anteriores, del más reciente al más antiguo; «Todos», del más reciente al más antiguo. Los sin fecha salen al final: en «Solicitudes» dentro de «Próximos» y «Todos»; en «Pedidos» solo en «Todos».
- [ ] AC8: El filtro «Estado» de «Solicitudes» ofrece En preparación, Enviada, En revisión, Tienes una propuesta, Propuesta aceptada y Cancelada; el de «Pedidos», «Confirmado» (sin cambio solicitado). Ambas pestañas permiten filtrar además por «Cambio solicitado», que es una marca que acompaña al estado y no lo sustituye.
- [ ] AC9: «Pendiente de mí», en «Solicitudes», deja las que están en preparación o con propuesta sin aceptar, de cualquier periodo salvo que se elija uno.
- [ ] AC10: Un solo buscador, por coincidencia parcial y sin distinguir mayúsculas, sobre la referencia de solicitud, el número de pedido y el nombre o código del material. `%` y `_` se tratan como texto.
- [ ] AC11: Los filtros se combinan, se conservan al paginar (20 por página), tienen «Quitar filtros», y la pestaña y los filtros van en la dirección de la página para que «Atrás» y recargar los mantengan. Un valor desconocido se ignora. Sin resultados se muestra un mensaje que lo dice.

### Pedir un cambio

- [ ] AC12: Una solicitud enviada o en revisión, y un pedido con fecha de evento hoy o posterior, ofrecen «Pedir un cambio» con un texto obligatorio de hasta 5.000 caracteres; si está vacío o se pasa, se avisa y no se envía ni se recorta. En preparación se edita directamente. Con propuesta se usa el «Pedir cambios» de la spec 011, sin cambios.
- [ ] AC13: Con el evento pasado o sin fecha de evento no hay «Pedir un cambio» y enviar la petición a mano la rechaza. «Escribir a tu comercial» sigue en las solicitudes, no marca «Cambio solicitado» y, sin destinatario, se rechaza como en AC16; en los pedidos no existe y su ruta lo rechaza.
- [ ] AC14: Desde el martes anterior a la fecha del evento (incluido; si el evento es en martes, el de la semana anterior) se avisa, antes de enviar, de que el cambio puede tener recargo o no ser posible. La petición se admite igual.
- [ ] AC15: Al enviar una petición, el texto queda en la conversación, el comercial recibe una actividad propia de cambio, distinta de la de revisión (una sola abierta por pedido; una segunda petición la actualiza y ambos textos quedan), el registro muestra «Cambio solicitado» y se guarda qué contacto la hizo. No cambian líneas, fechas, estado, comercial, albaranes ni importes.
- [ ] AC16: Destinatario, por este orden: comercial del pedido; el del contacto del pedido; el de su empresa; el por defecto de la compañía del pedido. Se salta a los usuarios archivados o sin acceso a esa compañía. Si no queda ninguno, la petición no se acepta y el cliente ve que debe contactar con Enteza.
- [ ] AC17: El comercial ve en el pedido que hay un cambio solicitado y puede listarlos. «Cambio atendido», solo para usuarios internos de ventas con acceso al pedido, exige una respuesta, que aparece en el detalle y se envía por correo al contacto que pidió el cambio; quita la marca y solo esa actividad. Sin petición abierta da error. Tomar o confirmar la solicitud no las quita; enviar propuesta, devolver al cliente o cancelar sí.
- [ ] AC18: El texto del cliente se muestra literal en el portal, la conversación, la actividad y el correo (`<b>x</b>` se lee tal cual). El cliente nunca ve notas ni mensajes internos.

### Calidad

- [ ] AC19: En una pantalla de 390 px se cambia de pestaña, se filtra y se pide un cambio sin desplazamiento horizontal; los filtros secundarios empiezan plegados y los activos se ven sin desplegarlos.
- [ ] AC20: Actualización e instalación limpias y pruebas del módulo en la instancia de pruebas con 0 fallos y 0 errores, incluidas las de la spec 011 (adaptadas donde esta spec la cambia).

## Constraints

- No se toca `rental_custom` ni ningún módulo distinto de `enteza_portal_pedidos`; no se añade dependencia de `website`.
- Sin grupos, ACL ni reglas de registro nuevos para el portal; `sudo()` solo tras comprobar la propiedad; rutas `auth='user'`, escrituras por POST con CSRF.
- Los presupuestos hechos por el comercial fuera del portal y sin confirmar no se muestran.
- No se muestran estados de entrega o devolución (`rental_status`): el almacén no se gestiona en Odoo.
- La regla del martes es solo un aviso. La congelación y las ampliaciones son de la spec 010; el aviso puede salir más tarde que la congelación real cuando la entrega se adelanta.
- Archivos de menos de 500 líneas y funciones de menos de 50.
- Las pruebas se hacen en la instancia de pruebas; producción no se toca.

## Target Odoo Version

19.0 Enterprise. Versión de entrega del módulo: 19.0.4.0.0.
