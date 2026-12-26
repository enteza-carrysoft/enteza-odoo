## 19.0.5.0.0 (2026-12-26)

Datos del evento en la solicitud (spec 015).

- Tipo de evento, comensales, hora del evento (14:00 por defecto), lugar y, opcionales, hora de
  entrega y de recogida. Se guardan en el pedido.
- No se puede enviar sin tipo, comensales, fecha y lugar. El borrador incompleto sí se guarda.
- Buscador de lugares del catálogo, sin datos de contacto. Si no está, el cliente escribe nombre y
  localidad y el pedido avisa al comercial de que falta darlo de alta.
- «Repetir» copia tipo, comensales y lugar.
- Punto de extensión en la rejilla (`enteza_portal_solicitud`), que usa `enteza_portal_boda`.

## 19.0.4.0.0 (2026-12-25)

Pantalla principal con pestañas, filtros y petición de cambios (spec 013).

- Pestañas «Solicitudes» y «Pedidos», con los pedidos de alquiler confirmados de toda la empresa y
  detalle de solo lectura. Las tarjetas de «Repetir un pedido anterior» pasan a un botón por pedido.
- Filtros por fecha del evento, periodo, estado, cambio solicitado, pendiente de mí y texto;
  paginación de 20 que los conserva.
- «Pedir un cambio» con un mensaje; bandeja «Cambios solicitados» y «Cambio atendido».
- El texto del cliente en la nota de las actividades se escapa (antes entraba como HTML).
- «Escribir a tu comercial» se rechaza si no hay comercial que lo reciba.
- Una solicitud cerrada que vuelve a presupuesto queda «En revisión».
- Con los importes apagados, la conversación de la solicitud deja fuera los mensajes que pueden
  llevar el total, y los del portal ya no generan el correo nativo.
- «Nueva solicitud» se crea por POST; abrir la dirección ya no crea nada.

## 19.0.3.0.0 (2026-12-24)

Revisión completa del recorrido, del cliente al comercial (spec 011).

- **Seguridad**: el cliente ya no puede firmar (y por tanto confirmar) una solicitud que el comercial
  no ha revisado. Los pedidos que no son del portal no se abren por sus rutas. Los mensajes internos
  siguen el criterio del portal nativo. Un error a medio guardar deshace todo lo escrito.
- **Cliente**: repaso antes de enviar, estados en lenguaje claro, resumen con artículos y con los cambios
  propuestos primero, fechas ajustadas que no se pierden, cantidades en formato español y pantalla
  adaptada al móvil. Lo que se teclea mientras se guarda ya no se pierde.
- **Comercial**: bandeja por fecha de entrega, con días restantes y falta de material; cambios respecto a
  lo pedido; devolver con motivo obligatorio; una sola actividad por solicitud, que se cierra sola.
- El resumen de la solicitud se puede filtrar por familia.
- **Importes ocultos** por defecto para el cliente. Se activan en Ajustes.
- Las líneas que añade el comercial se conservan cuando el cliente vuelve a editar.
- «Repetir pedido» rellena la solicitud del usuario conectado, no la del contacto del pedido.
- La referencia SOL se mantiene al reenviar.

## 19.0.2.2.0 (2026-10-22)

- Envases (spec 006): la cantidad no múltiplo del envase ya no se rechaza. El guardado guarda lo
  tecleado y la rejilla muestra el aviso; el envío no se rechaza por este motivo.
- «Repetir pedido» copia todas las líneas y avisa de las que no son múltiplo (solo omite una
  unidad distinta de la base, que el backend no admite).

## 19.0.2.1.0 (2026-10-21)

- Envases (spec 005): el guardado y el envío rechazan las cantidades no múltiplo del envase con
  el mismo mensaje que el backend, sin guardar nada de ese envío.
- «Repetir pedido» omite las líneas que ya no cumplen la regla de envases y avisa de ellas.
- La definición de envase del portal pasa a delegar en `rental_custom`.
