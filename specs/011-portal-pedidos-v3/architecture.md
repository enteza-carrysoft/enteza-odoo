# Architecture

Fuentes: código de `enteza_portal_pedidos` 19.0.2.2.0 y de Odoo 19 (Community y Enterprise, commit
366653bbe) en el servidor de pruebas de OVH, leído el 2026-12-24.

## Models

`models/sale_order.py` se divide así (todos `_inherit = 'sale.order'`):

| Fichero | Contenido |
|---|---|
| `sale_order.py` | Campos, etiquetas para el cliente, firma, enlace del portal, confirmar y cancelar |
| `sale_order_fechas.py` | Cabecera: fechas automáticas y manuales, zona horaria |
| `sale_order_cesto.py` | Validación y reconciliación del cesto, guardado |
| `sale_order_catalogo.py` | Catálogo, líneas, totales y disponibilidad que se sirven al navegador |
| `sale_order_solicitud.py` | Crear, repetir, enviar y cancelar la solicitud |
| `sale_order_dialogo.py` | Tomar, proponer, devolver, mensajes, aceptar, pedir cambios, actividades |
| `sale_order_diff.py` | Comparación entre lo pedido y lo propuesto, y seguimiento |

**Campos nuevos de `sale.order`** (`copy=False`):
- `enteza_portal_fechas_manuales` (Boolean): entrega o retirada ajustadas por el cliente.
- `enteza_portal_aceptada_el` (Datetime): cuándo aceptó la propuesta. Se vacía al devolver, al pedir
  cambios y al enviar otra propuesta.
- `enteza_portal_falta_material` (Boolean, calculado y almacenado): alguna línea en rojo o ámbar al enviar.
- `enteza_portal_dias_restantes` (Integer, calculado sin almacenar): días hasta la entrega.
- `enteza_portal_cambios` (Html, calculado sin almacenar): tabla de cambios para el comercial.

**Campo nuevo de `res.company`:** `enteza_portal_mostrar_importes` (Boolean, falso, `prefetch=False`), con su
`related` en Ajustes. **De `res.partner`:** `enteza_portal_aviso_config` (Char, calculado).

**Modelo nuevo:** `enteza.portal.devolver` (`TransientModel`): pedido y motivo obligatorio.

Reglas:
1. **Firma (AC1, AC2).** `_has_to_be_signed` y `_has_to_be_paid` devuelven falso en `composing`, `submitted`
   y `reviewing`; en el resto, `super()`. En esos tres estados `access_url` apunta al resumen de la
   solicitud y `portal_order_page` redirige allí a los usuarios de portal. En `counter` no se cambia
   `access_url`, porque la plantilla nativa forma con él la ruta `/accept`.
2. **Confirmar (AC24, AC25).** El valor de `super().action_confirm()` se devuelve tal cual. Solo se cierran
   los pedidos en `state='sale'`. Si un usuario de portal ha firmado y el pedido sigue sin confirmar, se
   marca como aceptado y se avisa al comercial.
3. **Fechas (AC7).** La cabecera sin fechas explícitas y con el mismo evento no toca entrega ni retirada.
   Con otro evento, o con `fechas_auto`, se recalculan y se quita la marca manual. Hora local: la del
   contacto de la compañía o `Europe/Madrid`, no la del usuario.
4. **Precio (AC21).** El catálogo ya no lleva precio. El importe de cada línea es `price_subtotal` tras
   guardar; mientras se teclea se muestra «…». Si cambian las fechas y la solicitud no se ha enviado
   nunca, se recalcula con `_recompute_rental_prices` (nativo). Si es una solicitud devuelta, no, para
   no pisar precios del comercial.
5. **Cesto (AC5, AC12, AC32).** Solo se reconcilian las líneas cuyo artículo sirve el portal. Las demás se
   muestran como «Añadido por tu comercial». Las líneas repetidas de un artículo se suman en unidad base
   y solo se tocan si cambia el total. Las altas van en un único `create`.
6. **Avisos (AC4, AC23, AC29).** Los mensajes al cliente van como comentario y quedan en la conversación.
   Cuando se manda además una plantilla, `_notify_get_recipients` quita al destinatario de esa plantilla
   de la notificación nativa, para que no reciba dos correos. Con los correos desactivados, llega la nativa.
7. **Actividades (AC27).** Tipo propio `mail_activity_solicitud`. Si ya hay una abierta se actualiza; al
   tomar, proponer, devolver, confirmar o cancelar se cierran las de ese tipo.
8. **Comercial.** Pedido, cliente, su empresa o el de por defecto de la compañía. Lo mismo con el almacén:
   cliente o su empresa.

**Navegador** (`static/src`):
- `services/request_service.js`: el guardado en espera se **combina** con el anterior; enviar espera al que
  esté en curso y recoge lo pendiente; las consultas de disponibilidad se acumulan y todas se resuelven.
- `services/parse_qty.js` (nuevo): lectura de cantidades en formato español. Sin dependencias.
- `services/cesto.js` (nuevo): cómo se aplica la respuesta del servidor según haya cambiado o no el cesto.
- `grid/request_grid.*`: la banda fija queda en acciones y filtros; fechas fuera; repaso antes de enviar
  con el comentario.
- `grid/qty_cell.*`: aviso de envase en ámbar y botón «Quitar».

## Views

- Formulario del pedido: botón «Devolver al cliente» que abre el asistente, cambios respecto a lo pedido y
  marca de aceptación. Bandeja: evento, entrega, días, falta de material, aceptada; orden por entrega;
  filtros «Sin asignar», «Aceptadas» y «Falta material».
- Ficha del cliente: aviso de configuración incompleta. Ajustes: «Mostrar importes en el portal».
- Portal: lista y resumen con etiquetas para el cliente, artículos, cambios primero y el resto plegado.

## Security

- `enteza.portal.devolver`: crear, leer y escribir para `sales_team.group_sale_salesman`. Portal, sin acceso.
- `enteza_get_solicitud` exige acceso al portal, misma empresa y estado distinto de `none`.
- Las entradas del navegador se validan en el modelo (tipos, finitud, máximo 500 líneas y 1.000.000 uds).
- Mensajes al portal: el mismo criterio que `mail.message._get_search_domain_share` (no internos, con
  subtipo y subtipo no interno).
- Todas las rutas son `auth='user'`; las de escritura por formulario llevan CSRF. `sudo()` solo tras
  comprobar la propiedad.

## Manifest

Versión `19.0.3.0.0`. Dependencias sin cambios más `sales_team`. Datos nuevos: tipo de actividad y vista del
asistente. Las pruebas de JavaScript en `static/tests` no entran en los assets.

## Reports

Ninguno.

## Tours

Ninguno. Las pantallas se comprueban a mano en la instancia de pruebas.

## Demo data

Ninguno.

## Documentation

`readme/DESCRIPTION.md`, `CONFIGURE.md`, `USAGE.md` y `HISTORY.md`, y `README.md` regenerado a partir de ellos.
