# Test plan

`tests` = pruebas de Odoo ejecutadas en la instancia de pruebas. `node` = prueba de JavaScript local, fila de
capa static. [P] = además se comprueba en pantalla en la instancia de pruebas.

| AC | Scenario | Layer (static/server/rpc/ui/tests/manual) | Status |
|----|----------|--------------------------------------------|--------|
| AC1 | `_has_to_be_signed` y `_has_to_be_paid` por estado; POST a `/my/orders/<id>/accept` con borrador devuelve error y no confirma; en `counter` confirma; pedido `none` sin cambios | tests | pending |
| AC2 | El HTML del resumen no contiene `/my/orders/` en `submitted` y sí en `counter` y confirmado; `portal_order_page` redirige | tests | pending |
| AC3 | API y resumen sobre un pedido `none` propio y sobre uno de otro cliente: no existe | tests | pending |
| AC4 | Nota interna, `is_internal` y mensaje sin subtipo no salen; el aviso de presupuesto enviado es nota interna | tests | pending |
| AC5 | Cantidades «abc», NaN, infinito, -1, booleano; producto «x»: ValidationError y líneas intactas | tests | pending |
| AC6 | Evento de ayer y entrega de ayer: enviar da UserError | tests | pending |
| AC7 | Fechas a mano; guardar líneas, comentario, cabecera con el mismo evento y enviar: iguales. Otro evento: automáticas y aviso [P] | tests | pending |
| AC8 | node: respuesta con el cesto cambiado conserva lo local y no da el borrador por guardado [P] | static | pending |
| AC9 | node: cabecera y líneas en espera se combinan; enviar espera y arrastra lo pendiente [P] | static | pending |
| AC10 | `_enteza_portal_guardar(customer_note)` se conserva en el payload del catálogo [P] | tests | pending |
| AC11 | node: «1.000», «1.500», «12,5», «1.234,5», «1.5», vacío y texto | static | pending |
| AC12 | Solicitud devuelta con un servicio y un material oculto: guardar el cesto no cambia esas líneas | tests | pending |
| AC13 | Enviar, devolver y reenviar: misma referencia y secuencia sin avanzar | tests | pending |
| AC14 | Dos contactos de la misma empresa: repetir el pedido de uno rellena la solicitud del otro usuario y no toca la del primero | tests | pending |
| AC15 | Etiqueta por estado, incluidas aceptada, confirmada y cancelada | tests | pending |
| AC16 | Repaso antes de enviar con fechas, artículos y avisos; las dos acciones | manual | pending |
| AC17 | HTML del resumen con artículos; en `counter`, cambios de cantidad y fechas primero y resto plegado [P] | tests | pending |
| AC18 | node: consultas solapadas se acumulan y todas se resuelven; en pantalla, el color cambia con la cantidad | manual | pending |
| AC19 | «Verlas» con filtro de texto, habituales y categoría | manual | pending |
| AC20 | Pantalla de 390 px: buscar, teclear, enviar, sin desplazamiento horizontal | manual | pending |
| AC21 | Ajuste apagado: catálogo, guardado y HTML sin importes; encendido: importe igual a `price_subtotal` con tarifa de alquiler distinta de `list_price` | tests | pending |
| AC22 | Aviso de envase en ámbar, propuestas y «Quitar» | manual | pending |
| AC23 | Asistente sin motivo: error; con motivo: conversación y correo lo contienen | tests | pending |
| AC24 | `action_confirm` que devuelve un diálogo: se propaga y la solicitud conserva su estado | tests | pending |
| AC25 | Usuario de portal firma y no se confirma: actividad para el comercial y marca de aceptada | tests | pending |
| AC26 | Días restantes, falta de material y filtros de la vista de búsqueda [P] | tests | pending |
| AC27 | Dos mensajes: una actividad; tomar, confirmar y cancelar la cierran; las de otro tipo siguen | tests | pending |
| AC28 | `enteza_portal_cambios` con cantidades y fechas cambiadas; vacío sin cambios [P] | tests | pending |
| AC29 | Las tres plantillas: enlace a la solicitud y hora local (08:00, no 06:00 ni 07:00) | tests | pending |
| AC30 | Aviso de la ficha sin almacén, sin comercial y completa | tests | pending |
| AC31 | Instalación limpia y pruebas del módulo en la instancia de pruebas: 0 fallos y 0 errores | tests | pending |
| AC32 | 100 líneas nuevas: una llamada a `create` de `sale.order.line` | tests | pending |
