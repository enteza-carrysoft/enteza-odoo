# Architecture — 010 `enteza_logistica` 19.0.2.0.0: congelación y ampliaciones

Sucesora de la arquitectura del 009 (`specs/009-logistica-alquiler-albaranes/architecture.md`): todo lo
de allí se mantiene. Aquí solo va lo nuevo o lo que cambia.

Fuentes y nivel de verificación (regla del proyecto: decir qué fuente verificó cada cosa):

- **Community 19.0, leído literalmente** (registro #1 y #3): `stock/models/stock_move.py`
  (`_key_assign_picking` l.1541, `_search_picking_for_assignation_domain` l.1550, que **devuelve una lista**
  con `('printed', '=', False)`, `_search_picking_for_assignation` l.1562 y `_assign_picking` l.1570, que llama a
  `_assign_picking_post_process(new=...)`); `sale_stock/models/sale_order.py` (`stock_reference_ids` l.50,
  `picking_ids` One2many por `sale_id` l.31, `write` l.165, `_action_confirm` l.224, `_action_cancel` l.263,
  que cancela **enteros** los `picking_ids` no hechos, `_add_reference` l.338); `sale_stock/models/sale_order_line.py`
  (`_prepare_procurement_values` l.299, `_action_launch_stock_rule` l.390-429); `stock/models/stock_picking.py`
  (`printed` solo lo escribe `do_print_picking`; `reference_ids` related de `move_ids.reference_ids`;
  `_order = "priority desc, scheduled_date asc, id desc"`); `sale_stock/models/stock.py` (`sale_id` almacenado =
  `move_ids.sale_line_id.order_id[0]`; la línea añadida al validar va a `picking.reference_ids.sale_ids[0]`).
- **EE 18** (clon de lectura; válido para la 19 salvo la capa de stock, decisión del usuario):
  `sale_renting/models/sale_order_line.py` `_generate_delay_line` l.110-150 (escribe
  `order_id.write({'order_line': [Command.create(...)]})` con `product_id = company.extra_product`);
  `sale_renting/wizard/rental_processing.py` `RentalProcessingLine._apply` l.87-111 (la recogida sube
  `product_uom_qty` si se recoge más de lo pedido; la devolución llama a `_generate_delay_line` si `is_late`);
  `sale_renting/models/sale_order.py` `_compute_is_late` l.143-152 (también es tardío un pedido con
  `rental_status='pickup'`, así que la línea de retraso **puede nacer antes de `rental_return_date`**);
  `sale_stock_renting/models/stock_move.py` (`_search_picking_for_assignation_domain` trata el dominio como lista;
  `_action_done` sube `qty_returned` y llama a `_generate_delay_line`); `sale_stock_renting/models/sale_order_line.py`
  l.376-405 (con los albaranes de alquiler desactivados las líneas de alquiler no lanzan reglas → no hay
  `stock.reference`); `sale_renting/views/sale_order_views.xml` (vistas y anclas).
- **Repositorio**: `rental_custom/models/sale.py` (`rental_order_id`, `missing_from_order_allowed`,
  `_mark_rental_returned`, `action_confirm`), `rental_custom/models/stock_picking.py`
  (`action_create_sale_order` → `_create_missing_sale_order`), código actual de `enteza_logistica`.
- **Sin RPC**: no hay credenciales en esta fase. Las comprobaciones pendientes de instancia están en
  «Verificaciones antes de desplegar».

## Models

### Ficheros nuevos o tocados (todos < 500 líneas, funciones < 50)

| Fichero | Contenido |
|---|---|
| `models/enteza_marcas.py` (nuevo, Python puro) | marcas de exención (objetos centinela) y la lista `CAMPOS_CABECERA` |
| `models/res_company.py` | + 3 ajustes de congelación y `_enteza_momento_congelacion` |
| `models/sale_order_congelacion.py` (nuevo) | campos de congelación, cálculo, `_search`, comprobación, desbloqueo, traza, `write` y `_action_cancel` |
| `models/sale_order_ampliacion.py` (nuevo) | enlace con el principal, botón, restricciones, confirmación, referencia de stock y faltas |
| `models/sale_order_line_congelacion.py` (nuevo) | `create`/`write`/`unlink` de las líneas y `_generate_delay_line` |
| `models/stock_move.py` | + excepción de `printed` y `_assign_picking_post_process` |
| `models/stock_picking.py` (nuevo) | `enteza_reimprimir`, `_compute_sale_id`, `do_print_picking`, `_action_done`, `_create_missing_sale_order` |
| `wizard/rental_order_wizard.py` (nuevo) | marca de exención en la recogida o devolución nativa |
| `wizard/enteza_logistica_desbloqueo.py` (nuevo) | asistente para desbloquear o volver a congelar |
| `report/*.py` | filas de ampliación (AC23) |

### Marcas de exención — `models/enteza_marcas.py`

```
class _Marca:  # objeto centinela: su identidad no se puede fabricar por RPC/JSON
    __slots__ = ('nombre',)
MARCA_RETRASO    = _Marca('retraso')      # clave de contexto 'enteza_exento_retraso'
MARCA_VALIDACION = _Marca('validacion')   # clave 'enteza_exento_validacion'
MARCA_RECOGIDA   = _Marca('recogida')     # clave 'enteza_exento_recogida'
MARCA_DESBLOQUEO = _Marca('desbloqueo')   # clave 'enteza_desbloqueo'
CAMPOS_CABECERA = ('partner_id', 'rental_start_date', 'rental_return_date', 'event_date',
                   'warehouse_id', 'partner_shipping_id', 'company_id')
CAMPOS_LINEA = ('product_id', 'product_uom_qty', 'product_uom_id')
```

Por qué un centinela y no una clave de contexto normal: el cliente RPC/JSON-2 puede mandar **cualquier**
clave de contexto con valores JSON (texto, número, lista, dict), pero nunca un objeto Python. La comprobación es
de identidad (`ctx.get('enteza_exento_retraso') is MARCA_RETRASO`), así que una marca solo existe si la ha
puesto este módulo dentro del flujo nativo. Las cuatro marcas tienen claves distintas para que una no pise a
otra (la línea de retraso nace dentro de una validación de albarán). Además, cada exención **comprueba el
contenido** de lo que exime: la marca sola no basta.

### `res.company` (herencia)

| Campo | Tipo | Notas |
|---|---|---|
| `enteza_congelacion_activa` | Boolean «Congelar pedidos de alquiler», default False, `prefetch=False` | al instalar, False en todas (AC5) |
| `enteza_congelacion_dia` | Selection `'0'`..`'6'` (lunes..domingo, `weekday()`), default `'1'` (martes), required, `prefetch=False` | |
| `enteza_congelacion_hora` | Float (`float_time`), default 9.0, `prefetch=False` | `@api.constrains`: `0 <= h < 24` |

`prefetch=False`: es el mismo fallo de columnas nuevas en `res.company` que ya tienen en cuenta el 009 y `rental_custom`.

**`_enteza_momento_congelacion(fecha_base)`** (`ensure_one`, pura; `fecha_base` es `date`; devuelve UTC naive o False):

1. `tz = pytz.timezone(self.partner_id.tz or 'Europe/Madrid')`.
2. `h, m = divmod(int(round(enteza_congelacion_hora * 60)), 60)`; `dia = int(enteza_congelacion_dia)`.
3. `vispera = fecha_base - 1 día`; `d = vispera - timedelta(days=(vispera.weekday() - dia) % 7)` (el último
   `dia` que es ≤ víspera; con `h < 24`, `d h:m` queda siempre **estrictamente antes** de las 00:00 de la fecha base).
4. `tz.localize(datetime.combine(d, time(h, m)))` → UTC → sin tzinfo. (Se localiza la hora local, así que el
   cambio de hora no la desplaza.)

Comprobación con la tabla de la spec (martes 09:00): sáb 20 → víspera vie 19 → (4−1)%7=3 → mar 16 ✓; vie 19 →
jue 18 → 2 → mar 16 ✓; dom 21 → sáb 20 → 4 → mar 16 ✓; mié 17 → mar 16 → 0 → mar 16 ✓; mar 16 → lun 15 → 6 → mar
9 ✓; lun 15 → dom 14 → 5 → mar 9 ✓; evento sáb 20 con entrega lun 15 → base lun 15 → mar 9 ✓; hora 00:00 con
evento mar 16 → mar 9 00:00 ✓.

`_enteza_fecha_local(dt)`: fecha local de un datetime UTC naive con la misma `tz`. La usan el cálculo y el
texto de los errores.

### `sale.order` — congelación (`sale_order_congelacion.py`)

| Campo | Tipo | Notas |
|---|---|---|
| `enteza_congelado_desde` | Datetime «Congelado desde», `compute`, `store=True`, `prefetch=False`, `index='btree_not_null'` | momento de congelación |
| `enteza_desbloqueado` | Boolean, `copy=False`, `readonly=True`, `prefetch=False` | solo lo escribe el desbloqueo (guardado con marca) |
| `enteza_estado_congelacion` | Selection no almacenada: `no_aplica`, `pendiente`, `congelado`, `desbloqueado`, `terminado` | depende de `now`; para la vista y los mensajes |
| `enteza_congelado` | Boolean no almacenado, `compute` = estado `congelado`, `search='_search_enteza_congelado'` | filtro «Congelados» (AC7) |

**`_compute_enteza_congelado_desde`**: para `is_rental_order`, `fecha_base = min` de las disponibles entre
`event_date` y `company._enteza_fecha_local(rental_start_date)`; con ninguna, False. Valor =
`company._enteza_momento_congelacion(fecha_base)`. Para los que no son de alquiler, False.
`@api.depends('is_rental_order', 'event_date', 'rental_start_date', 'company_id',
'company_id.enteza_congelacion_dia', 'company_id.enteza_congelacion_hora', 'company_id.partner_id.tz')`.
No depende de `enteza_congelacion_activa` (activarla no recalcula nada) ni de `now`.

**Instalación (AC5)**: la columna es un campo calculado almacenado nuevo. El ORM lo calcula para todos los
pedidos existentes y escribe solo esa columna (recálculo, no `write()`). Sin `post_init_hook` ni `migrations/`.
No hay ningún fichero de datos que escriba en `sale.order` ni en `res.company`.

**Pedido principal** — `_enteza_es_principal()` (por registro): `is_rental_order and state == 'sale' and not
rental_order_id and not enteza_pedido_principal_id`.

**`_compute_enteza_estado_congelacion`** (`now = fields.Datetime.now()`):

```
no_aplica    si no _enteza_es_principal() o no company.enteza_congelacion_activa
             o no enteza_congelado_desde o no rental_return_date
terminado    si now >= rental_return_date                       (AC4)
pendiente    si now <  enteza_congelado_desde
desbloqueado si enteza_desbloqueado
congelado    en otro caso
```

**`_search_enteza_congelado(operator, value)`**: acepta `=`/`in` con True y devuelve el dominio. Con False,
`!=` o `not in`, devuelve la negación del mismo dominio. Con cualquier otro operador, `NotImplemented`. `now` se calcula en el
servidor:
`[('is_rental_order','=',True), ('state','=','sale'), ('rental_order_id','=',False),
('enteza_pedido_principal_id','=',False), ('company_id.enteza_congelacion_activa','=',True),
('enteza_congelado_desde','<=',now), ('rental_return_date','>',now), ('enteza_desbloqueado','=',False)]`.
Es la definición literal de la spec, sin los desbloqueados (AC7).

**Comprobación central** — `_enteza_exigir_no_congelado()`: si `self.env.uid == SUPERUSER_ID` → no hace nada
(**solo el `__system__`**: `sudo()` conserva el `uid`, así que no exime). Si algún pedido de `self` está en
`congelado` → `UserError`:

> «El pedido %(pedido)s está congelado desde el %(fecha)s (preparación en marcha): ya no se puede cambiar su
> material. Crea una ampliación desde el pedido con «Crear ampliación».»

(`fecha` con `odoo.tools.format_datetime` en la zona de la compañía.) Siempre se lanza **antes** de escribir.
Si en una sola llamada se mezclan cambios de material con otros, la llamada entera se rechaza (AC2).

**Comparación de valores** — `_enteza_cambia(registro, campo, valor_vals)`: convierte el valor de `vals` con
`registro._fields[campo].convert_to_cache(...)` y `convert_to_record(...)` y lo compara con `registro[campo]`.
Los Many2one se comparan por id, las fechas ya convertidas y los Float con `float_compare` y el redondeo de la
unidad de la línea. Escribir el mismo valor que ya tiene **no** es un cambio (hay flujos nativos que reescriben
valores iguales).

**`write(vals)`** (un único override; lo de las ampliaciones son ayudas de `sale_order_ampliacion.py`):

1. *Guardas*: `enteza_desbloqueado` en `vals` sin `MARCA_DESBLOQUEO` y con uid distinto de `SUPERUSER_ID` →
   `AccessError`. `enteza_pedido_principal_id` en `vals`, distinto del actual, en un pedido con `state == 'sale'`
   → `UserError` (AC16).
2. `cambios[pedido]` = campos de `CAMPOS_CABECERA` que están en `vals` y cambian. Además, «cancelar» si
   `vals.get('state') == 'cancel'`.
3. Congelación: `pedidos_con_cambios._enteza_exigir_no_congelado()` (AC2).
4. AC15: `_enteza_exigir_sin_ampliaciones_confirmadas(cambios)`.
5. AC14: `_enteza_exigir_cabecera_de_principal(vals, cambios)`.
6. Foto previa de los siete campos de los pedidos con estado `congelado` o `desbloqueado` y de los principales
   con ampliaciones.
7. `res = super().write(vals)`.
8. *Comprobación posterior* (valores que Odoo recalcula, por ejemplo `partner_shipping_id` al cambiar `partner_id`):
   si un pedido que estaba `congelado`, o un principal con ampliaciones confirmadas, tiene ahora distinto
   alguno de los siete campos → el mismo `UserError`. La transacción entera se revierte, así que no queda nada guardado.
9. AC15: los cambios se propagan a las ampliaciones en presupuesto (`_enteza_propagar_cabecera`).
10. AC9: traza de los cambios de cabecera de los pedidos `desbloqueado`.

**`_action_cancel()`** (cubre `action_cancel` y el asistente nativo de cancelación): antes de `super()`,
`_enteza_exigir_no_congelado()` (cancelar es un cambio de material) → `_enteza_exigir_sin_ampliaciones_confirmadas`
para los principales (AC15) → `_enteza_quitar_de_albaranes_comunes()` para las ampliaciones confirmadas (AC22);
después, `super()`.

**Desbloqueo (AC8–AC10)**, sin `sudo()`:

- `_enteza_exigir_responsable()`: `AccessError` si el usuario no tiene
  `enteza_logistica.group_logistica_responsable` **y** `sales_team.group_sale_salesman`, o si algún
  `company_id` del pedido no está en `self.env.user.company_ids`. Los almacenes `enteza_warehouse_ids` no
  intervienen (AC10).
- `action_enteza_abrir_desbloqueo()` / `action_enteza_abrir_recongelar()` (públicos, botones):
  `ensure_one`, `_enteza_exigir_responsable()` y devuelven el asistente (`target='new'`, `default_order_id`,
  `default_accion`).
- `_enteza_desbloquear(motivo)`: exige responsable; `motivo.strip()` vacío → `UserError`; el estado tiene que
  ser `congelado` o da `UserError` («Solo se puede desbloquear un pedido congelado»); escribe
  `with_context(enteza_desbloqueo=MARCA_DESBLOQUEO).write({'enteza_desbloqueado': True})` (escritura normal: el
  ORM aplica las ACL y las reglas de ventas); mensaje.
- `_enteza_volver_a_congelar(motivo)`: exige responsable; motivo obligatorio, ni vacío ni solo espacios, con el
  mismo asistente (decisión D1, registro #4);
  `enteza_desbloqueado` tiene que estar a True y el pedido tiene que ser principal; escribe False; mensaje.
- Mensaje: `message_post(body=Markup escapado, subtype_xmlid='mail.mt_note')` con acción, usuario, hora local y
  motivo (AC9).

**Traza mientras está desbloqueado (AC9)**: si el estado es `desbloqueado`, se anotan como nota en el
historial el alta, la baja y el cambio de producto, cantidad y unidad de cada línea (con los valores anterior y
nuevo) y los cambios de los siete campos de cabecera. La escribe el usuario que hace el cambio.

### `sale.order` — ampliaciones (`sale_order_ampliacion.py`)

| Campo | Tipo | Notas |
|---|---|---|
| `enteza_pedido_principal_id` | Many2one `sale.order` «Pedido principal», `copy=False`, `index='btree_not_null'`, `ondelete='restrict'`, `prefetch=False`, `check_company=True` | |
| `enteza_ampliacion_ids` | One2many `sale.order` / `enteza_pedido_principal_id` | |
| `enteza_ampliacion_count` | Integer, compute | botón «Ampliaciones (n)» |

**Restricción AC16** — `@api.constrains('enteza_pedido_principal_id', 'company_id', 'partner_id')`, para los
pedidos con principal `p`: da `ValidationError` si `p == self`, si `p` no cumple `_enteza_es_principal()` (es
ampliación, es de faltas, no es alquiler o no está confirmado), si `p.company_id != company_id`, si
`p.partner_id.commercial_partner_id != partner_id.commercial_partner_id` o si `self.enteza_ampliacion_ids`
existe (un pedido con ampliaciones no puede ser ampliación). El cambio después de confirmar lo para la guarda 1
de `write`. `copy=False` en el enlace y en `enteza_desbloqueado` hace que duplicar dé un pedido normal y sin
desbloquear. El duplicado nativo nace en `draft`, así que no está congelado.

**`action_enteza_crear_ampliacion()`** (AC11–AC13): `ensure_one`; sin `sales_team.group_sale_salesman` →
`AccessError`; si no `_enteza_es_principal()` → `UserError`. Crea con el entorno del usuario y
`with_company(company_id)`:
`{'is_rental_order': True, 'partner_id', 'partner_invoice_id', 'partner_shipping_id', 'company_id',
'warehouse_id', 'pricelist_id', 'fiscal_position_id', 'payment_term_id', 'rental_start_date',
'rental_return_date', 'event_date', 'rental_billable_days' (decisión D4, registro #4), 'user_id', 'team_id',
'origin': self.name,
'enteza_pedido_principal_id': self.id}`, sin líneas ni precios. Los valores explícitos de `create` prevalecen
sobre los calculados. Deja un mensaje en los dos pedidos («Ampliación X creada desde Y» y «Ampliación de Y») y
devuelve la acción del formulario de la nueva.
`action_enteza_ver_ampliaciones()`: acción `list,form` con `domain=[('enteza_pedido_principal_id','=',id)]`.

**AC14** — `_enteza_exigir_cabecera_de_principal(vals, cambios)`: en las ampliaciones, cada campo cambiado
tiene que ser igual al del principal o da `UserError` («En una ampliación, %(campo)s viene del pedido principal
%(principal)s y no se puede cambiar»). La propagación de AC15 escribe justo los valores del principal, así que
pasa sin necesidad de marca.
**`action_confirm()`** (antes de `super()`; no toca lo que devuelve, regla de `rental_custom`): por cada ampliación,
el principal tiene que estar `sale` y cumplir `_enteza_es_principal()`, y los siete campos tienen que coincidir. Si no,
`UserError` con el nombre del campo que falla (`_fields[c].string`).

**AC15** — `_enteza_exigir_sin_ampliaciones_confirmadas(cambios)`: los principales con cambios o que se
cancelan y tienen `enteza_ampliacion_ids` en `sale` → `UserError` que lista sus nombres («Cancela antes las
ampliaciones: …»). Vale también desbloqueado y para cualquier usuario: es integridad de datos, no congelación.
`_enteza_propagar_cabecera()`: `ampliaciones.filtered(state in draft/sent).write({c: valor del principal
convertido para escribir})` con el mismo entorno y el mismo usuario, en la misma operación.

**Albarán único: la referencia antes de lanzar las reglas** — `_action_confirm()` (va antes del
`_action_confirm` de `sale_stock`, que es quien llama a `order_line._action_launch_stock_rule()`; este módulo
depende de él, así que su override va por fuera): para cada ampliación sin `stock_reference_ids` cuyo principal
tiene `stock_reference_ids` → `ampliacion._add_reference(principal.stock_reference_ids)`. Después, `super()`.
Así `_action_launch_stock_rule` no crea una referencia nueva (l.408-410) y `_prepare_procurement_values` pasa la
del principal a los movimientos (l.299). Escribir `stock_reference_ids` no es un cambio de material. Si el
principal no tiene referencia (albaranes de alquiler desactivados, AC24) no se hace nada.
Las líneas que se añaden a una ampliación **ya confirmada** usan la misma referencia, porque ya la tiene.

**Quitar la ampliación del albarán común (AC22)** — `_enteza_quitar_de_albaranes_comunes()`:
`moves = order_line.move_ids` no hechos ni cancelados, con `picking_id` y `picking_id.sale_id !=` la propia
ampliación (es decir, en un albarán del principal). Se apuntan los albaranes impresos, se llama a
`moves._action_cancel()`, después `moves.write({'picking_id': False})` (salen del albarán común; decisión
D9, registro #4) y, en los impresos, la marca y los mensajes de AC19. Los movimientos hechos no se tocan: el resto
sigue el `_action_cancel` nativo, que cancela solo los albaranes propios de la ampliación (`picking_ids`, ver
`_compute_sale_id`). Se ejecuta con el usuario que cancela, sin `sudo()`: es el mismo permiso que ya usa el
nativo para `picking.action_cancel()`.

**Faltas con albarán compartido** — `_compute_missing_from_order_allowed()` (override de `rental_custom`):
después de `super()`, pasa a False si algún movimiento de las líneas del pedido está en un albarán no hecho ni
cancelado (`order_line.move_ids.picking_id`). Depends añadido: `order_line.move_ids.picking_id.state`. Sin esto,
la ampliación (cuyo albarán compartido es del principal) permitiría «Registrar faltas» antes de validar la
devolución y `qty_returned` se contaría dos veces. Es el orden de AC20: primero se valida y después se registran
las faltas.

### `sale.order.line` (`sale_order_line_congelacion.py`)

Es material la línea con `display_type` vacío. Las secciones y notas nunca cuentan.

- **`create(vals_list)`**: agrupa por `order_id` los `vals` sin `display_type` y quita los exentos (ver abajo);
  llama a `pedidos._enteza_exigir_no_congelado()` **antes** de `super()`; después anota la traza de AC9.
- **`write(vals)`**: es cambio de material si `_enteza_cambia` en `product_id`, `product_uom_qty` o
  `product_uom_id` de una línea que no es sección ni nota, o si cambia `order_id` (la línea se va de un pedido a
  otro: se comprueban los dos). Se descuenta la exención de la recogida. Comprobación **antes** de `super()`;
  después, traza.
- **`unlink()`**: las líneas de material de pedidos congelados dan error antes de borrar, con traza si está
  desbloqueado. Un `Command.delete`/`unlink` desde `sale.order.write` acaba aquí.
- No son cambios de material: `qty_delivered`, `qty_returned`, `qty_lost`, `is_rental`, precios, descuentos,
  nombre, impuestos ni ningún calculado. El recálculo del ORM no pasa por `write()`.

**Exenciones (sin `sudo()`):**

| Línea | Marca (la pone este módulo en el flujo nativo) | Contenido que se comprueba además |
|---|---|---|
| Retraso (`sale_renting`) | override de `sale.order.line._generate_delay_line(qty)` → `super(..., self.with_context(enteza_exento_retraso=MARCA_RETRASO))` | `create` con `product_id == order.company_id.extra_product` |
| Añadida al validar (`sale_stock`) | override de `stock.picking._action_done()` → `super(..., self.with_context(enteza_exento_validacion=MARCA_VALIDACION))` | `create` con `product_uom_qty == 0` y `move_ids` en `vals` (literal de `sale_stock`) |
| Recogida con más de lo pedido (`sale_renting`) | override de `rental.order.wizard.line._apply()` con `enteza_exento_recogida=MARCA_RECOGIDA` | `write` cuyo único campo de material es `product_uom_qty` y es igual a `vals.get('qty_delivered', line.qty_delivered)` (el nativo hace `update`, que puede llegar campo a campo) |

La línea de retraso no es solo teórica: `is_late` también es True en `rental_status='pickup'` (EE18 l.143-152), así que
una devolución con parte aún sin recoger puede crearla dentro de la ventana congelada. La exención de la
recogida la pide AC3 («la recogida … nativa funciona igual») y la confirmó el usuario: en un pedido congelado se
pueden recoger más unidades de las pedidas (decisión D2, registro #4).

### `stock.move` (`stock_move.py`, añadido)

- `_enteza_es_de_ampliacion()`: `pedido = sale_line_id.order_id`; True si `pedido.enteza_pedido_principal_id`
  y `reference_ids & pedido.enteza_pedido_principal_id.stock_reference_ids`. Es un campo del pedido, no un contexto: nadie
  lo falsea por RPC.
- **`_search_picking_for_assignation_domain()`**: `domain = super()`. Si el movimiento es de ampliación y el
  dominio es una lista (literal en Community 19 y tratado como lista por `sale_stock_renting` EE18), quita el
  término `('printed', '=', False)`. Todo lo demás sigue igual: misma referencia, ubicaciones, tipo, `partner_id`
  y estado no hecho ni cancelado. Si no fuera una lista, se deja el nativo y la prueba de AC17 lo detecta.
  Para los demás movimientos no cambia nada (AC18). Con varios albaranes elige el nativo `search(..., limit=1)` con
  el `_order` de `stock.picking` (AC17).
- **`_assign_picking_post_process(new=False)`**: `super()`; después, para los movimientos de ampliación de `self`:
  - `not new` y `picking.printed` → `picking.write({'enteza_reimprimir': True})`, y en el albarán y en los dos
    pedidos el mensaje «Material de la ampliación X añadido al albarán Y, que ya estaba impreso: hay que volver a
    imprimirlo» (AC19);
  - `new` → en los dos pedidos, «Material de ampliación en albarán aparte: Y» (AC21).

  Se ejecuta **dentro del `_assign_picking` nativo y con el entorno que trae** (`stock.rule._run_pull` crea y
  confirma los movimientos con su propio entorno). Este módulo no añade ningún `sudo()` (AC25). Consecuencia: el
  autor de esos mensajes es el usuario del sistema y el texto nombra el pedido (R5).

### `stock.picking` (`stock_picking.py`, nuevo)

- `enteza_reimprimir`: Boolean «Ampliado: volver a imprimir», `copy=False`, `readonly=True`, `prefetch=False`.
- **`_compute_sale_id()`**: `super()`. Después, en los albaranes cuyos pedidos (`move_ids.sale_line_id.order_id`)
  son un principal y ampliaciones suyas, `sale_id = principal`. Depends añadido:
  `move_ids.sale_line_id.order_id.enteza_pedido_principal_id`. Motivo (Community literal): `sale_id` toma el
  `[0]` de los pedidos de los movimientos, que dependen del orden (`sequence, id`), y
  `sale.order._action_cancel` cancela **enteros** los `picking_ids` del pedido (One2many por `sale_id`). Sin esto,
  cancelar una ampliación podría cancelar el albarán del principal, y el principal podría «perder» su albarán
  en `picking_ids`, la entrega y «Registrar faltas».
- **`do_print_picking()`**: `self.filtered('enteza_reimprimir').write({'enteza_reimprimir': False})` y `super()`. Es
  el botón «Imprimir», el único sitio donde Odoo 19 escribe `printed`, así que la marca se quita al imprimir de nuevo
  con el informe estándar (AC19; decisión D8, registro #4).
- **`_action_done()`**: `super(StockPicking, self.with_context(enteza_exento_validacion=MARCA_VALIDACION))._action_done()`
  (exención de la línea de `sale_stock`).
- **`_create_missing_sale_order()`** (lo usan «Facturar las Faltas» y `enteza_venta_intercompania`): si
  `self.move_ids.sale_line_id.order_id` tiene más de un pedido → `UserError` (AC20):
  > «Este albarán tiene material de varios pedidos (%(pedidos)s). Valídalo sin dejar nada pendiente y registra
  > después las faltas con «Registrar faltas» en cada pedido.»

### `rental.order.wizard.line` (`wizard/rental_order_wizard.py`)

`_apply()`: `return super(RentalProcessingLine, self.with_context(enteza_exento_recogida=MARCA_RECOGIDA))._apply()`.
El `_generate_delay_line` que se llama dentro pone su propia marca.

### Asistente `enteza.logistica.desbloqueo` (transitorio)

`order_id` (Many2one `sale.order`, required), `accion` (Selection `desbloquear`/`congelar`, required), `motivo`
(Text, required), `congelado_desde` (related, solo lectura). `action_confirmar()` → `order_id._enteza_desbloquear(motivo)`
o `_enteza_volver_a_congelar(motivo)`. Las comprobaciones viven en `sale.order`, no en el asistente.

## Views

Todas con la sintaxis de la 19 (sin `attrs`, `<list>`, sin `@string` en xpath). Se pasan por `validar_vistas.py`
y `validar_modulo.py`.

| XML id | Hereda de | Contenido |
|---|---|---|
| `view_order_form_enteza_congelacion` | `sale.view_order_form` (la extienden el formulario de alquiler `sale_renting.rental_order_form_view` y su primario) | `//header` inside: «Crear ampliación» (`groups="sales_team.group_sale_salesman"`, `invisible="not is_rental_order or state != 'sale' or rental_order_id or enteza_pedido_principal_id"`), «Desbloquear» (`groups` Responsable, `invisible="enteza_estado_congelacion != 'congelado'"`), «Volver a congelar» (Responsable, `invisible="enteza_estado_congelacion != 'desbloqueado'"`). `//div[@name='button_box']` inside: botón «Ampliaciones» con `enteza_ampliacion_count` (`invisible="not enteza_ampliacion_count"`). `//div[@name='button_box']` before: avisos `alert-warning` «Congelado desde …: los cambios van como ampliación» (`congelado`), `alert-info` «Se congelará el …» (`pendiente`), `alert-secondary` «Desbloqueado por el Responsable: los cambios quedan en el historial» (`desbloqueado`); con `no_aplica`/`terminado` no se ve nada (AC7). `//field[@name='payment_term_id']` after: `enteza_pedido_principal_id` (solo lectura, `invisible="not enteza_pedido_principal_id"`) |
| `view_sales_order_filter_enteza_congelacion` | `sale.view_sales_order_filter` | filtro `enteza_congelados` «Congelados», `[('enteza_congelado','=',True)]` |
| `rental_order_view_search_enteza_congelacion` | `sale_renting.rental_order_view_search` (búsqueda primaria propia del alquiler, sin herencia de la de ventas: EE18) | `//filter[@name='rental_late_orders']` after: el mismo filtro |
| `view_picking_form_enteza_reimprimir` | `stock.view_picking_form` | aviso `alert-warning` «Ampliado: volver a imprimir» (`invisible="not enteza_reimprimir"`) arriba del `sheet` |
| `vpicktree_enteza_reimprimir` | `stock.vpicktree` | columna `enteza_reimprimir` como `widget="boolean"` con `optional="show"` y `decoration-warning` en la fila |
| `view_company_form_enteza_logistica` (existente) | `base.view_company_form` | nuevo grupo «Logística: congelación de pedidos» con los tres ajustes, junto al del lavado (decisión D7) |
| `view_enteza_logistica_desbloqueo_form` | — | asistente: pedido, congelado desde, motivo; botón Confirmar/Cancelar |
| `action_enteza_logistica_desbloqueo` | — | acción `target='new'` |

Por modelo: `sale.order` usa sus vistas nativas (form + list + búsquedas heredadas, sin tipos nuevos). En
`stock.picking`, form + list heredados. El asistente solo tiene form. Sin kanban, pivot, calendar ni actividad:
nadie los ha pedido. Sin menús nuevos.

## Security

### Grupos

Sin grupos nuevos. Se usan los del 009 (`group_logistica_puesto` y `group_logistica_responsable`) y
`sales_team.group_sale_salesman`. Desbloquear y volver a congelar exigen **los dos**: Responsable y Ventas: Usuario.

### `ir.model.access.csv` (fila nueva; las del 009 no cambian)

| id | modelo | grupo | R | W | C | U |
|---|---|---|---|---|---|---|
| `access_desbloqueo_responsable` | `enteza.logistica.desbloqueo` | Responsable | 1 | 1 | 1 | 1 |

Un comercial o un Puesto no pueden ni crear el asistente por RPC. Además, los métodos de `sale.order`
comprueban grupos y compañía (AC10).

### Reglas de registro

Ninguna nueva. Motivo: los datos nuevos son campos de `sale.order` y `stock.picking`, a los que ya se
aplican las reglas nativas de compañía y de ventas. El asistente es transitorio y solo lo ve quien lo crea. La
compañía se comprueba de forma explícita (`order.company_id in env.user.company_ids`), así que un Responsable de
Stileum recibe `AccessError` sobre un pedido de Vimaple aunque lo llame con el id.

### Escrituras protegidas sin `sudo()`

- `enteza_desbloqueado`: solo con `MARCA_DESBLOQUEO` (o con el uid del sistema).
- `enteza_pedido_principal_id`: no cambia una vez confirmado; la restricción de AC16 se aplica siempre.
- La congelación se comprueba en el servidor: en `create`, `write` y `unlink` de las líneas y en `write` y
  `_action_cancel` del pedido (AC26). La única exención es `env.uid == SUPERUSER_ID`, y `sudo()` no exime.

### `sudo()`

**Ninguno nuevo.** Siguen los tres del 009 (lectura de lavado, escritura de lavado y mensaje del lavado). La
marca y los mensajes de AC19 se escriben dentro de `_assign_picking` con el entorno nativo. La cancelación de
AC22, el desbloqueo, la propagación de AC15 y los mensajes de los pedidos se ejecutan con el usuario real. Sin
rutas HTTP.
NOTA R6: sin `sudo()`, el Responsable necesita permiso de escritura en el pedido según las reglas de ventas. Con
«Ventas: Usuario: solo sus documentos» no podría desbloquear pedidos de otros comerciales. Resuelto por
configuración, no por código (decisión D3, registro #4): los Responsables logísticos tendrán «Ventas: Todos los
documentos» (`sales_team.group_sale_salesman_all_leads`). La comprobación del código sigue exigiendo
`group_sale_salesman`, que ese grupo implica.

## Manifest

Versión `19.0.2.0.0`. `depends` sin cambios (`stock`, `stock_picking_batch`, `sale_stock_renting`, que arrastra
`sale_renting` y `sale_stock`, `rental_custom` y `enteza_prestamo_intercompania`). Sin `migrations/` ni hooks: el
009 no se ha instalado en ningún sitio y las columnas nuevas se crean con su valor por defecto o calculado.

```
'data': [
    'security/enteza_logistica_security.xml',
    'security/ir.model.access.csv',
    'wizard/enteza_logistica_liberar_parte_views.xml',
    'wizard/enteza_logistica_cambiar_fecha_views.xml',
    'wizard/enteza_logistica_desbloqueo_views.xml',      # nuevo
    'views/enteza_logistica_lavado_views.xml',
    'views/enteza_logistica_nave_views.xml',
    'views/product_category_views.xml',
    'views/res_company_views.xml',
    'views/res_users_views.xml',
    'views/sale_order_views.xml',                         # nuevo
    'views/stock_picking_views.xml',                      # nuevo
    'report/hoja_zona_templates.xml',
    'report/consolidacion_evento_templates.xml',
    'report/devolucion_templates.xml',
    'report/enteza_logistica_reports.xml',
    'views/enteza_logistica_menus.xml',
],
```

`models/__init__.py` añade `enteza_marcas` (primero), `sale_order_congelacion`, `sale_order_ampliacion`,
`sale_order_line_congelacion` y `stock_picking`. `wizard/__init__.py` añade `rental_order_wizard` y
`enteza_logistica_desbloqueo`. Ningún fichero de datos crea ni modifica ubicaciones, reglas, tipos de operación,
quants ni `group_rental_stock_picking` (AC25).

## Reports

Los tres informes del 009 (QWeb PDF, mismos XML ids y la misma seguridad en `_get_report_values`). Lo que cambia
es el desglose, a propósito (AC23):

- Común (`enteza_logistica_informe_comun.py`): `_enteza_etiqueta_pedido(p)` = «Ampliación <nombre>» si
  `p.enteza_pedido_principal_id`, si no `p.name`; `_enteza_clave_pedido(p)` = `(principal_o_propio.name,
  0 si principal/1 si ampliación, p.name)` para que las ampliaciones vayan justo debajo de su principal.
- **Hoja por zona**: las filas por pedido de origen se ordenan con esa clave y llevan la etiqueta. Como antes, se
  suma por pedido y no por albarán.
- **Consolidación por evento**: desde un principal, su sección incluye las líneas de sus ampliaciones en `sale`.
  En cada nave van primero las del principal y después las de cada ampliación con su etiqueta (decisión D6). Los
  destinos se toman de los albaranes de todas. Desde una oleada, las ampliaciones se agrupan en la sección de su
  principal, sin repetirla. Desde una ampliación, solo su sección, titulada «Ampliación X (de Y)».
- **Devolución**: desde un principal, filas del principal y debajo las de cada ampliación confirmada, con
  etiqueta. Clave de fila `(pedido, producto, unidad)`. «Sin albaranes» se evalúa sobre todos.
- Lectura con el entorno del usuario y `_enteza_comprobar_almacenes` del almacén, como en el 009.

## Tours

no tours needed

(Vistas nativas heredadas sin JS propio, y no hay entorno para ejecutar un HttpCase.)

## Demo data

no demo data

## Documentation

En castellano, fragmentos OCA en `readme/`:
- `DESCRIPTION.md`: + congelación de pedidos, ampliaciones y albarán único. Qué no hace: no calcula el recargo
  ni factura principal y ampliación juntos.
- `CONFIGURE.md`: activar la congelación por compañía, día y hora en la ficha de la compañía (desactivada al
  instalar); grupos; que el albarán único solo actúa con «Transferencias de alquiler» activo.
- `USAGE.md`: **los Responsables logísticos necesitan «Ventas: Todos los documentos»** para desbloquear y volver a
  congelar pedidos de cualquier comercial (D3); avisos del formulario, filtro «Congelados», Desbloquear y Volver a
  congelar (las dos con motivo obligatorio), Crear ampliación (copia también los días facturables),
  «Ampliaciones (n)», «Ampliado: volver a imprimir», faltas en un albarán con varios pedidos (validar y después
  «Registrar faltas» en cada pedido).
- `HISTORY.md`: `19.0.2.0.0`, spec 010. Pruebas escritas y **no ejecutadas**; los [P] quedan pendientes de la
  copia de pruebas.
- Docstring de cabecera en `sale_order_line_congelacion.py` con la tabla de exenciones y el porqué del centinela.

## Verificaciones antes de desplegar (con la copia de pruebas, solo lectura)

1. Los ids de vista `sale.view_sales_order_filter`, `sale_renting.rental_order_view_search`,
   `stock.view_picking_form` y `stock.vpicktree`, y las anclas `payment_term_id`, `button_box` y
   `rental_late_orders`, en la 19.
2. `sale_renting` 19 conserva `_generate_delay_line` y `rental.order.wizard.line._apply` (EE18 → 19 no legible).
   Si cambian de nombre, la prueba de AC3 falla.
3. `sale_stock` 19 `_prepare_merge_moves_distinct_fields` incluye `sale_line_id` (AC17: cada movimiento conserva
   su línea). Lo cubre la prueba de AC17.
4. ACL de `sale_stock` 19: el comercial tiene escritura en `stock.move`/`stock.picking` (la usa ya el
   `_action_cancel` nativo y la usa AC22).
5. Que `enteza_prestamo_intercompania` y `enteza_portal_pedidos` no escriban líneas en pedidos confirmados como
   parte de un flujo legítimo. Si lo hacen, dentro de la ventana recibirán el error de AC2.

## Decisiones resueltas (registro #4, 2026-12-19)

No queda ninguna pregunta abierta. Las nueve de la primera versión de esta arquitectura están resueltas así:

| # | Pregunta | Decisión | Quién | Dónde se refleja |
|---|---|---|---|---|
| D1 | ¿Motivo al volver a congelar? | Obligatorio (ni vacío ni solo espacios), con el mismo asistente | usuario | `_enteza_volver_a_congelar`; prueba AC9 |
| D2 | Recogida de más unidades en un pedido congelado | Se permite: exención con marca sobre `rental.order.wizard.line._apply` | usuario | tabla de exenciones; prueba AC3 |
| D3 | Responsable y la regla de ventas «solo sus documentos» | Los Responsables logísticos tendrán «Ventas: Todos los documentos». Es configuración de usuarios, no código | usuario | Security (R6); `USAGE.md` |
| D4 | ¿Copiar los días facturables? | Sí: la ampliación copia `rental_billable_days` | orquestador | `action_enteza_crear_ampliacion`; prueba AC12 |
| D5 | Línea que añade `sale_stock` en un albarán común | Comportamiento nativo: va al pedido más reciente de la referencia (normalmente la ampliación) | usuario | R3, sin código |
| D6 | ¿La Consolidación desde el principal incluye las ampliaciones? | Sí, las confirmadas | orquestador | Reports; prueba AC23 |
| D7 | ¿Dónde van los ajustes de congelación? | En la ficha de la compañía, como los del 009 | orquestador | Views |
| D8 | ¿Qué es «volver a imprimir»? | `do_print_picking` (botón Imprimir del albarán) | orquestador | `stock.picking`; prueba AC19 |
| D9 | Movimientos cancelados de la ampliación | Se cancelan y salen del albarán común (`picking_id` vacío) | orquestador | AC22 |

## NOTE (alcance, sin tocar ningún AC)

- **N1 — `missing_from_order_allowed` ampliado** (AC20): es necesario para que el camino de faltas de la
  spec no cuente dos veces lo devuelto. No cambia el comportamiento de los pedidos sin albarán compartido.
- **N2 — `_compute_sale_id` del albarán compartido = principal**: es necesario para AC22 y para que el principal
  no pierda su albarán. Consecuencia visible: el botón de entregas de la ampliación no muestra el albarán
  compartido (R8).
- **N3 — cambiar `display_type` u `order_id` de una línea** cuenta como cambio de material (alta o baja
  encubierta). Está dentro de la definición de la spec («crear o borrar una línea que no sea sección ni nota»).
