# Spec 011 — Portal de pedidos de alquiler: corrección y mejora de uso (`enteza_portal_pedidos`)

## Context

El módulo `enteza_portal_pedidos` (19.0.2.2.0) permite a un cliente montar su solicitud de alquiler en el
portal y al comercial revisarla. Requisitos de partida: `PRP-PORTAL-PEDIDOS-CLIENTE.md` y
`PRP-PORTAL-PEDIDOS-V2-REPARACION.md`, que siguen vigentes salvo en lo que esta spec cambia.

Situación (RPC de solo lectura, 2026-12-24): el módulo está **sin instalar** en `enteza`, hay **0 usuarios
de portal** y ningún cliente de los 2.037 alquileres confirmados tiene comercial en su ficha. Sus pruebas
no se han ejecutado nunca. Corregirlo no afecta a nadie.

### Fallos encontrados en la revisión

Comprobados leyendo el módulo; los marcados (19) también contra el código de Odoo 19 del servidor de pruebas.

| # | Fallo | Dónde |
|---|---|---|
| F1 | (19) Un borrador se puede firmar: `_has_to_be_signed` admite `draft` y las dos compañías piden firma. El cliente puede confirmar su pedido **sin revisión**; el resumen le enlaza esa página | `sale_order.py` `_enteza_portal_timeline` |
| F2 | Las fechas ajustadas a mano se pierden al enviar o al salir del comentario: la cabecera viaja sin ellas y el servidor vuelve a derivarlas | `request_grid.js` `_construirHeader` |
| F3 | Lo tecleado mientras hay un guardado en curso se borra: la respuesta sustituye el cesto entero y limpia el borrador local | `request_grid.js` `_aplicarResultadoGuardado` |
| F4 | Dos guardados seguidos: el último en espera sustituye al anterior aunque lleve otra cosa (líneas por cabecera) | `request_service.js` `guardar` |
| F5 | El comentario no se guarda hasta enviar | `request_grid.js` `_guardarHeaderAhora` |
| F6 | «1.000» se lee como 1 | `qty_cell.js` `_parsear` |
| F7 | (19) El importe estimado usa el precio de **venta** (`lst_price`), no la tarifa de alquiler (`product.pricing`) | `_enteza_portal_payload_catalogo` |
| F8 | «Devolver al cliente» y guardar borra las líneas que añadió el comercial (portes, precio por plaza) | `_enteza_portal_reconciliar_lineas` |
| F9 | Si al confirmar falta material, el préstamo devuelve un diálogo y el pedido no se confirma, pero la solicitud se cierra y sale de la bandeja | `action_confirm` |
| F10 | «Devolver» publica al cliente un aviso interno; los mensajes sin subtipo o `is_internal` también le llegan | `action_enteza_portal_devolver`, `_enteza_portal_mensajes` |
| F11 | Al reenviar una solicitud devuelta cambia su referencia SOL | `action_enteza_portal_submit` |
| F12 | El semáforo se calcula con cantidad 0 y no se refresca al teclear; las peticiones solapadas no se resuelven | `onQtyChange`, `disponibilidad` |
| F13 | «Repetir pedido» usa el contacto del pedido original: puede pisar el borrador de un compañero de la misma empresa | `action_enteza_portal_repetir` |
| F14 | «Verlas» no muestra las líneas ocultas si el filtro es de texto o de habituales | `onClearAllFilters` |
| F15 | Se admite una fecha de evento pasada; una cantidad no numérica da error interno | `_enteza_portal_escribir_header`, `_reconciliar_lineas` |
| F16 | Se puede usar la API del portal sobre pedidos que no son solicitudes | `common.py` `enteza_get_solicitud` |

### Decisiones del usuario (2026-12-24)

- **D1 — Importes.** En pedidos de alquiler confirmados desde el 01-09-2026, 29.986 de 32.395 líneas de
  material van a 0 € porque se cobra por plaza u otros servicios. Ajuste de compañía «Mostrar importes en
  el portal», **apagado** por defecto. Apagado, no viaja ningún precio al navegador en las páginas y rutas
  de solicitud; el presupuesto nativo de Odoo que envía el comercial sí lleva sus importes.
- **D2 — Aceptación.** La firma del cliente solo es posible sobre una propuesta que el comercial le ha
  enviado, y esa firma confirma el pedido (comportamiento nativo).
- **D3 — Pruebas.** En la instancia nueva preparada por el usuario en la máquina enteza19.enteza.es.
  Producción, no.

## Acceptance Criteria

### Seguridad y control

- [ ] AC1: En `composing`, `submitted` y `reviewing`, `_has_to_be_signed()` y `_has_to_be_paid()` son falsos y la ruta nativa de firma devuelve error sin confirmar. En `counter` funcionan como en Odoo. Los pedidos con estado `none` no cambian.
- [ ] AC2: El resumen no enlaza el presupuesto nativo hasta que hay propuesta (`counter`) o pedido confirmado.
- [ ] AC3: La API y las páginas de solicitud responden «no existe» para un pedido con estado `none`, y para uno de otro cliente.
- [ ] AC4: El cliente no ve notas internas, mensajes con `is_internal`, ni mensajes sin subtipo; el aviso de «presupuesto ya enviado» queda como nota interna.
- [ ] AC5: Una cantidad no numérica, infinita o negativa, o un artículo que no es un entero, da un mensaje de validación y no guarda nada.
- [ ] AC6: Una fecha de evento o de entrega pasada impide enviar, con un mensaje claro.

### Que no se pierda nada

- [ ] AC7: Las fechas de entrega y retirada ajustadas a mano se conservan al guardar líneas, al guardar el comentario, al recargar y al enviar. Cambiar la fecha del evento vuelve a las automáticas y se avisa.
- [ ] AC8: Una cantidad tecleada durante un guardado en curso sigue en pantalla y se guarda en el siguiente.
- [ ] AC9: Dos guardados seguidos de cabecera y líneas conservan las dos cosas; enviar espera al guardado en curso.
- [ ] AC10: El comentario se guarda al salir del campo y sigue ahí al recargar.
- [ ] AC11: «1.000» son 1000, «1.500» son 1500, «12,5» son 12,5.
- [ ] AC12: Al guardar una solicitud devuelta, las líneas que no son material del portal se conservan sin cambios.
- [ ] AC13: Una solicitud reenviada conserva su referencia SOL.
- [ ] AC14: «Repetir pedido» crea o rellena la solicitud del usuario conectado, nunca la de otro contacto.

### Uso del cliente

- [ ] AC15: El cliente ve estados escritos para él: «En preparación», «Enviada», «En revisión», «Tienes una propuesta», «Propuesta aceptada», «Confirmada» y «Cancelada».
- [ ] AC16: Antes de enviar se muestra un repaso (fechas, número de artículos, avisos de envase y de disponibilidad) con «Confirmar envío» y «Seguir editando».
- [ ] AC17: El resumen incluye la lista de artículos y cantidades; en una propuesta se ven primero los cambios, incluidas las fechas, y el resto queda plegado.
- [ ] AC18: Con el semáforo activo, el color se recalcula al cambiar la cantidad y ninguna fila visible se queda sin consultar.
- [ ] AC19: «Verlas» muestra todas las líneas con cantidad, sea cual sea el filtro activo.
- [ ] AC20: En una pantalla de 390 px se puede buscar, teclear una cantidad y enviar sin desplazamiento horizontal; el comentario no forma parte de la banda fija.
- [ ] AC21: Con «Mostrar importes» apagado, ninguna página ni respuesta de la solicitud contiene precios; encendido, el importe es el de la línea de alquiler calculada por Odoo, no `lst_price`.
- [ ] AC22: El aviso de envase es un aviso, no un error: propone cantidades y, si la inferior es 0, el botón dice «Quitar».

### Uso del comercial

- [ ] AC23: «Devolver al cliente» pide un motivo obligatorio, que llega al cliente en la conversación y en el correo.
- [ ] AC24: Si la confirmación devuelve un diálogo y el pedido sigue en presupuesto, la solicitud sigue en la bandeja con su estado.
- [ ] AC25: Si el cliente firma y el pedido no queda confirmado por falta de material, el comercial recibe una actividad.
- [ ] AC26: La bandeja muestra evento, entrega, días que faltan, aviso de falta de material y marca «Aceptada por el cliente», ordenada por urgencia, con filtros «Sin asignar» y «Aceptadas».
- [ ] AC27: Tomar, confirmar o cancelar una solicitud cierra las actividades que creó el portal; varios mensajes del cliente no acumulan actividades repetidas.
- [ ] AC28: El comercial ve en el pedido qué ha cambiado respecto a lo que pidió el cliente.
- [ ] AC29: Los correos al cliente y al comercial llevan un botón a la solicitud y las fechas en hora local.
- [ ] AC30: En la ficha del cliente se avisa si el acceso al portal está activado sin almacén habitual o sin comercial posible.

### Calidad

- [ ] AC31: Instalación limpia y pruebas del módulo ejecutadas en la instancia de pruebas con 0 fallos y 0 errores.
- [ ] AC32: Guardar un cesto de 100 líneas nuevas crea las líneas en un solo lote.

## Constraints

- No se instala `website` ni `website_sale`; no se modifica `rental_custom` ni ningún otro módulo.
- La disponibilidad sigue delegada en el motor nativo. El semáforo sigue apagado por defecto: las existencias de Odoo no son fiables todavía.
- El cliente nunca recibe la cantidad libre, solo el color.
- `sudo()` solo después de comprobar la propiedad de la solicitud.
- El valor de `action_confirm` se devuelve tal cual.
- `models/sale_order.py` (951 líneas) se divide por responsabilidad: máximo 500 líneas por fichero y 50 por función.
- Fuera de alcance: ampliaciones y congelación (spec 010), modificar una solicitud ya enviada sin pasar por el comercial, y pago en línea.
- No se toca producción. Desplegar allí requiere una confirmación aparte.

## Target Odoo Version

19.0 Enterprise. Versión de entrega del módulo: 19.0.3.0.0.
