Portal de pedidos de alquiler: el cliente, con sus credenciales del portal, monta su propia
solicitud de material para un evento en una rejilla tipo hoja de cálculo (pensada para pedidos
de 80-100 líneas), con filtros por categoría y por las dimensiones de búsqueda que el negocio
configure (marca, modelo, color...), un semáforo de disponibilidad orientativo y control de
envases cerrados.

La solicitud **es** un pedido de alquiler (`sale.order`) en borrador. Al enviarla, el comercial
asignado recibe un aviso (conversación, actividad y correo) y la confirma, propone cambios o la
devuelve. El cliente solo puede firmar cuando hay una propuesta del comercial, y firmar confirma el
pedido.

No es comercio electrónico: no instala `website` ni `website_sale`, solo `portal`, y no hay
pago online. La disponibilidad la calcula el motor nativo de `sale_stock_renting`.

## Pantalla principal y cambios (desde la `19.0.4.0.0`)

El cliente tiene dos pestañas: **Solicitudes** (lo nacido en el portal y sin confirmar) y
**Pedidos** (los pedidos de alquiler confirmados de toda su empresa, también los que hizo el
comercial sin portal). Sobre una solicitud enviada o en revisión, y sobre un pedido con evento hoy
o posterior, puede **pedir un cambio** con un mensaje. El pedido no cambia solo: el comercial lo
aplica a mano y contesta. No se muestran estados de entrega ni de devolución.

## Envases (desde la `19.0.2.1.0`; solo avisan desde la `19.0.2.2.0`)

Los artículos con un envase configurado (unidad «Envase de N» en «Envases» de la ficha,
definida en `rental_custom`) conviene pedirlos en múltiplos de N unidades; si no, se avisa pero no se bloquea:

- Al guardar, si alguna cantidad no es múltiplo, **se guarda lo tecleado** y la rejilla muestra
  el aviso, por ejemplo «BOL BARCO (25): 30 uds no es múltiplo del envase de 25. Prueba con 25
  o 50.».
- El envío de la solicitud no se rechaza por este motivo.
- «Repetir pedido» copia **todas** las líneas del pedido anterior y avisa de las que no son
  múltiplo.
