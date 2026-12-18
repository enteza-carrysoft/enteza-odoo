# Architecture — 009 `enteza_logistica` (19.0.1.0.0)

Fuentes y nivel de verificación (regla del proyecto: decir qué fuente verificó cada cosa):

- **EE 18** (clon de lectura en el scratchpad, aceptado como válido para la 19 por la decisión #3 del
  registro): `sale_stock_renting/models/sale_order_line.py` (`_get_rented_quantities` l.454-486,
  `_write_rental_lines`/`_move_qty` l.201-319), `product_product.py` (`_get_unavailable_qty` l.72-95,
  `_get_active_rental_lines` l.97-121, `_get_virtual_unavailable_qty_in_rent` l.123-145),
  `stock_move.py` (`_action_done` l.61-75), `sale_renting/models/sale_order_line.py` (`return_date` =
  `related='order_id.rental_return_date'`, no almacenado; `qty_returned` Float almacenado).
- **Community 19.0** (GitHub, 2026-12-18): `odoo/fields/__init__.py` exporta `Domain`;
  `ir.actions.report.group_ids` y `_get_rendering_context` → `report_model._get_report_values`, docs sin
  `sudo()`; `stock_picking_batch` tiene `is_wave`, `picking_ids`, `move_ids`, `move_line_ids`,
  `picking_type_id`, `warehouse_id` (related); `sale_stock`: `stock.rule._get_custom_move_fields` arrastra
  `sale_line_id` a los movimientos encadenados y `stock.picking.sale_id` se calcula de
  `move_ids.sale_line_id.order_id` (almacenado).
- **Repositorio**: `rental_custom/models/product_envase.py` (`_enteza_envase_uom`, `_enteza_a_unidad_base`),
  `rental_custom/models/sale.py` (`qty_lost`, incluido en `qty_returned`), `rental_custom/models/stock_picking.py`
  (`_mark_rental_line_lost`: las faltas suben `qty_returned` sin movimiento), `enteza_prestamo_intercompania`
  (`_prestado_a_terceros`, patrón de `sudo()` acotado; `security/prestamo_security.xml`, patrón de privilegio).
- **Sin RPC** (no hay instancia en esta fase). `stock_picking_batch` instalado: según el desarrollador, RPC del
  2026-12-02 (registro #4) y `Odoo19_Logistica_Plan_Solucion.md` l.88; **reconfirmar antes de desplegar**.
- Respuestas del desarrollador a Q1–Q8: registro del spec, entrada #4 (2026-12-18).

## Models

### Ficheros (`models/`, todos < 500 líneas, funciones < 50)

| Fichero | Contenido |
|---|---|
| `enteza_logistica_nave.py` | modelo `enteza.logistica.nave` |
| `product_category.py` | campos de nave/familia en `product.category` y sus efectivos heredados |
| `res_company.py` | día/hora de liberación y la regla `_enteza_fecha_liberacion` |
| `res_users.py` | `enteza_warehouse_ids` y la comprobación de almacenes `_enteza_comprobar_almacenes` |
| `enteza_logistica_lavado.py` | modelo `enteza.logistica.lavado`, creación validada, Terminar / Liberar parte / Cambiar fecha |
| `sale_order_line.py` | `enteza_liberacion_*`, `enteza_lavado_ids`, `_get_rented_quantities`, gancho `_search` |
| `product_product.py` | `_get_active_rental_lines` |
| `stock_move.py` | `_action_done` (disparador del registro) |

### `enteza.logistica.nave` (nuevo)

`_description = 'Nave de almacén'`, `_order = 'warehouse_id, codigo'`.

| Campo | Tipo | Notas |
|---|---|---|
| `name` | Char, required | «Sillas y mesas», «Mantelería», «Principal»… |
| `codigo` | Char, required | |
| `warehouse_id` | Many2one `stock.warehouse`, required, `ondelete='restrict'`, index | |
| `company_id` | Many2one `res.company`, `related='warehouse_id.company_id'`, `store=True`, index | almacenado: lo usa la regla multicompañía |
| `por_defecto` | Boolean «Por defecto del almacén», default False | nave que recibe el material de una categoría cuya nave es de otro almacén (Q5) |
| `active` | Boolean, default True | archivar en vez de borrar |

`_codigo_unico = models.Constraint('UNIQUE(warehouse_id, codigo)', 'El código de nave ya existe en ese almacén.')`.
`_por_defecto_unica = models.UniqueIndex('(warehouse_id) WHERE por_defecto IS TRUE AND active IS TRUE',
'Solo puede haber una nave por defecto activa en cada almacén.')` (índice único parcial; `UniqueIndex` con
`WHERE` verificado en Community 19 `odoo/orm/table_objects.py` y ya usado en el repo por
`enteza_venta_intercompania`).

**Nave efectiva de un artículo en un documento** — `enteza.logistica.nave._enteza_nave_para(product, warehouse)`
(`@api.model`, una sola definición para registros e informes):
1. `n = product.categ_id.enteza_nave_efectiva_id`; si `n` y `n.warehouse_id == warehouse` → `n`.
2. Si no, la nave `por_defecto` activa de `warehouse` (búsqueda `[('warehouse_id','=',warehouse.id),
   ('por_defecto','=',True)]`, `limit=1`), si existe.
3. Si no, vacío → «Sin nave».
Dato del desarrollador (2026-12-18, registro #4): Stileum tiene la nave de Jerez y Vimaple las de Sevilla; así una
categoría configurada con una nave de Sevilla cae en la nave por defecto de Jerez en los documentos de JER.
La lectura se hace con el entorno del usuario: la regla multicompañía de naves solo deja ver las de sus compañías,
y la nave por defecto buscada es siempre del almacén del documento, de su misma compañía. En `_action_done` la
ejecuta el Puesto, que tiene lectura de naves.

### `product.category` (herencia)

Valores propios (los que se editan):

| Campo | Tipo |
|---|---|
| `enteza_nave_id` | Many2one `enteza.logistica.nave`, `ondelete='restrict'` |
| `enteza_lavado_tipo` | Selection `[('lavado','Lavado'),('revision','Revisión'),('ninguno','Ninguno')]`, vacío = heredar |
| `enteza_horas_minimas` | Float, default 0 |

Valores efectivos — **calculados, almacenados, `recursive=True`** (mismo idioma que `complete_name`):

| Campo | Cálculo | `@api.depends` |
|---|---|---|
| `enteza_nave_efectiva_id` | propia, o la efectiva del padre | `enteza_nave_id`, `parent_id.enteza_nave_efectiva_id` |
| `enteza_lavado_tipo_efectivo` | `enteza_lavado_tipo` propio si está informado; si no, el efectivo del padre; sin ninguno en la cadena → `'ninguno'` | `enteza_lavado_tipo`, `parent_id.enteza_lavado_tipo_efectivo` |
| `enteza_horas_minimas_efectivas` | **par indivisible con el tipo**: las horas de la categoría más cercana que tenga `enteza_lavado_tipo` informado (la propia si lo tiene) | `enteza_lavado_tipo`, `enteza_horas_minimas`, `parent_id.enteza_horas_minimas_efectivas` |
| `enteza_lavado_configurado` | Boolean: hay `enteza_lavado_tipo` en la categoría o en algún ancestro | `enteza_lavado_tipo`, `parent_id.enteza_lavado_configurado` |
| `enteza_sin_configurar` | Boolean: `not enteza_nave_efectiva_id or not enteza_lavado_configurado` | los dos anteriores |

Decisión D-CAT: las horas se heredan **con** el tipo (un `0` en un Float no distingue «sin valor» de «cero
horas»). Los efectivos almacenados permiten el filtro «Sin configurar» y que la línea de venta dependa de
ellos sin recorrer la jerarquía en cada cálculo.

### `res.company` (herencia)

| Campo | Tipo | Notas |
|---|---|---|
| `enteza_dia_liberacion` | Selection `'0'`..`'6'` (lunes..domingo, `weekday()` de Python), default `'2'` (miércoles), required, **`prefetch=False`** | |
| `enteza_hora_liberacion` | Float (widget `float_time`), default `0.0`, **`prefetch=False`** | `@api.constrains`: `0 <= h < 24` |

`prefetch=False` por el fallo conocido de columnas nuevas en `res.company` (patrón de `rental_custom/models/res_company.py`).

**Regla de liberación** — `res.company._enteza_fecha_liberacion(fecha, horas)` (`ensure_one`, pura,
sin escribir nada):

1. `tz = pytz.timezone(self.partner_id.tz or 'Europe/Madrid')` (zona del contacto de la compañía).
2. `local = pytz.utc.localize(fecha).astimezone(tz)` (`fecha` es UTC naive, como todos los Datetime de Odoo).
3. `h, m = divmod(round(enteza_hora_liberacion * 60), 60)`; `dia = int(enteza_dia_liberacion)`.
4. `base = local.date() + timedelta(days=(dia - local.weekday()) % 7)`;
   `cand = tz.localize(datetime.combine(base, time(h, m)))`; si `cand <= local` (tiene que ser
   **estrictamente posterior**): `cand = tz.localize(datetime.combine(base + timedelta(days=7), time(h, m)))`
   (se vuelve a localizar el naive, así el cambio de hora no desplaza la hora local).
5. `cand_utc = cand.astimezone(pytz.utc).replace(tzinfo=None)`.
6. Devuelve `max(cand_utc, fecha + timedelta(hours=horas or 0.0))` — UTC naive, lista para guardar.

Comprobación con AC9 (miércoles 00:00, 24 h): dom 20:00 → mié 00:00; lun 12:00 → mié 00:00; mar 18:00 →
max(mié 00:00, mié 18:00) = mié 18:00; mié 01:00 → mié siguiente 00:00.

Cambio de ajustes: los **registros ya creados no se recalculan** (su `fecha_liberacion` es un dato; para
moverla está «Cambiar fecha prevista»). La proyección de las líneas **sí**, por dependencias (ver abajo).

### `res.users` (herencia)

- `enteza_warehouse_ids`: Many2many `stock.warehouse`, tabla `enteza_logistica_users_warehouse_rel`
  (`user_id`, `warehouse_id`), string «Almacenes de logística». **Sin `groups=`**: lo lee la regla de
  registro con `user.enteza_warehouse_ids`. Solo lo escribe quien puede escribir usuarios (no está en
  `SELF_WRITEABLE_FIELDS`).
- `_enteza_comprobar_almacenes(warehouses)`: lanza `AccessError` si (a) alguna compañía de `warehouses`
  no está en `self.company_ids`, o (b) el usuario **no** es Responsable, tiene `enteza_warehouse_ids` y
  algún almacén no está en ellos. Lo usan los informes y las acciones de liberación (una sola definición
  de «puede ver este almacén»).

### `enteza.logistica.lavado` (nuevo)

`_description = 'Material en lavado'`, `_order = 'fecha_liberacion, id'`. Sin `mail.thread` (la traza
va al chatter del pedido, AC18). `_compute_display_name`: «PEDIDO · producto».

| Campo | Tipo | Notas |
|---|---|---|
| `company_id` | Many2one `res.company`, required, index | = `sale_line_id.order_id.company_id` |
| `warehouse_id` | Many2one `stock.warehouse`, required, index | = `sale_line_id.order_id.warehouse_id` |
| `sale_line_id` | Many2one `sale.order.line`, required, `ondelete='restrict'`, index | |
| `order_id` | Many2one `sale.order`, `related='sale_line_id.order_id'`, `store=True`, index | para agrupar/filtrar |
| `product_id` | Many2one `product.product`, required, index, `context="{'active_test': False}"` | |
| `product_uom_id` | Many2one `uom.uom`, `related='sale_line_id.product_uom_id'` | unidad de `cantidad` |
| `nave_id` | Many2one `enteza.logistica.nave` | `_enteza_nave_para(product, warehouse)` al crear: nave de la categoría si es del almacén del registro; si no, la nave por defecto del almacén; si no, vacío («Sin nave») |
| `tipo_lavado` | Selection `[('lavado','Lavado'),('revision','Revisión')]`, required | foto del tipo efectivo al crear |
| `cantidad` | Float, `digits='Product Unit'`, required | en la unidad de la línea |
| `fecha_devolucion` | Datetime, required | = `move.date` |
| `fecha_liberacion_original` | Datetime, required, readonly | la regla al crear; no cambia nunca |
| `fecha_liberacion` | Datetime, required, index | prevista vigente |
| `estado` | Selection `[('abierto','Abierto'),('liberado','Liberado')]`, default `'abierto'`, required, index | |
| `urgente` | Boolean | |
| `move_id` | Many2one `stock.move`, `ondelete='restrict'`, index | vacío solo en las partes nacidas de una división |
| `origen_id` | Many2one `enteza.logistica.lavado`, `ondelete='restrict'` | registro del que se separó |
| `motivo` | Text | último motivo de una acción manual |
| `liberado_por_id` | Many2one `res.users` | quién terminó/liberó |
| `vencido` | Boolean, no almacenado, `search='_search_vencido'` | `estado='abierto' and fecha_liberacion <= now`; la búsqueda calcula `now` en el servidor |

Restricciones (idioma de la 19):
`_move_unico = models.Constraint('UNIQUE(move_id)', ...)` (los NULL de las divisiones no chocan),
`_cantidad_positiva = models.Constraint('CHECK(cantidad > 0)', ...)`,
`_fechas_coherentes = models.Constraint('CHECK(fecha_liberacion >= fecha_devolucion)', ...)`,
`_linea_estado_idx = models.Index('(sale_line_id, estado)')`.

**`create` validado** (`@api.model_create_multi`): si **no** es `env.su`, cada `vals` tiene que traer
`move_id` y el resto de valores **se reconstruye desde el movimiento** (`_enteza_vals_desde_movimiento`)
ignorando lo que venga; si el movimiento no cumple las condiciones de AC7 → `ValidationError`. Así el
permiso de creación que necesita el Puesto (ver Security) no permite inventarse retenciones por RPC. En
`env.su` (solo la división de «Liberar parte») se aceptan los valores tal cual.

**Comprobación común** `_enteza_comprobar_permiso(responsable)`: `AccessError` si el usuario no tiene
Puesto; si `responsable` y no tiene Responsable; `self.check_access('read')` (reglas de compañía y almacén);
`self.env.user._enteza_comprobar_almacenes(self.warehouse_id)`.

**Bloqueo**: `_enteza_bloquear()` = `SELECT id FROM enteza_logistica_lavado WHERE id IN %s FOR UPDATE`
(`odoo.tools.SQL`) + `invalidate_recordset()`; después se relee `estado`, `cantidad`, `fecha_liberacion`.

**Escritura privilegiada (sudo nº 2)** — único punto: `_enteza_escribir(vals, vals_parte=None)`:
`self.sudo().write(vals)` y, si hay `vals_parte`, `self.sudo().create(vals_parte)`. Solo se llama desde los
tres métodos de abajo, **después** de `_enteza_comprobar_permiso` y de `_enteza_bloquear`.

**Mensaje (sudo nº 3)** — `_enteza_mensaje_pedido(accion, cantidad, fecha_antes, fecha_despues, motivo)`:
`self.order_id.sudo().message_post(body=..., author_id=self.env.user.partner_id.id,
message_type='comment', subtype_xmlid='mail.mt_note')`. Cuerpo (Markup con valores escapados): usuario real,
artículo, cantidad + unidad, fechas en hora local de la compañía, motivo.

Acciones:

- `action_terminar()` (pública, botón; Puesto o Responsable — AC15): `_enteza_comprobar_permiso(False)`,
  bloquear, por registro: si no `abierto` → `UserError`; `ahora = fields.Datetime.now()`;
  `nueva = min(fecha_liberacion, ahora)`; `adelantado = ahora < fecha_liberacion`;
  `_enteza_escribir({'estado': 'liberado', 'fecha_liberacion': nueva, 'urgente': urgente or adelantado,
  'liberado_por_id': uid})`; si `adelantado` → mensaje.
- `_enteza_liberar_parte(cantidad, motivo)` (privada; la llama el asistente — AC16):
  comprobar permiso Responsable; `motivo.strip()` vacío → `UserError`; bloquear; releer; no `abierto` →
  `UserError`; con `float_compare(..., precision_rounding=product_uom_id.rounding)`: `cantidad <= 0` o
  `> abierta` → `UserError`. Si `== abierta`: el registro entero pasa a `liberado`, `fecha_liberacion =
  min(prevista, ahora)`, `urgente=True`, `motivo`. Si `<`: el registro **original** (conserva `move_id`) queda
  `abierto` con `cantidad = abierta − cantidad` y su fecha; se crea la **parte** con `origen_id`, `move_id`
  vacío, `cantidad`, `estado='liberado'`, `fecha_liberacion = min(prevista, ahora)`, `urgente=True`, `motivo`.
  Mensaje siempre.
- `_enteza_cambiar_fecha(nueva, motivo)` (privada; asistente — AC17): Responsable; motivo; bloquear;
  solo `abierto`; `nueva >= fecha_devolucion` o `UserError`; escribir `fecha_liberacion`, `motivo`; mensaje
  con fecha anterior y nueva. `urgente` no cambia.
- `action_abrir_liberar_parte()` / `action_abrir_cambiar_fecha()`: devuelven la acción del asistente
  (`target='new'`, `default_lavado_id`). No escriben nada; la comprobación está en el asistente y en el método.

### Asistentes (transitorios, `wizard/`)

- `enteza.logistica.liberar.parte`: `lavado_id` (required), `cantidad_abierta` (related, readonly),
  `product_uom_id` (related), `cantidad` (Float), `motivo` (Text, required). `action_confirmar()` →
  `lavado_id._enteza_liberar_parte(cantidad, motivo)`.
- `enteza.logistica.cambiar.fecha`: `lavado_id`, `fecha_actual` (related), `fecha_nueva` (Datetime,
  required), `motivo` (Text, required). `action_confirmar()` → `lavado_id._enteza_cambiar_fecha(...)`.

### `sale.order.line` (herencia)

| Campo | Tipo | Notas |
|---|---|---|
| `enteza_lavado_ids` | One2many `enteza.logistica.lavado` / `sale_line_id`, `groups='enteza_logistica.group_logistica_puesto'` | solo para dependencias |
| `enteza_liberacion_proyectada` | Datetime, `compute='_compute_enteza_liberacion'`, `store=True` | término (a) de la spec |
| `enteza_liberacion_hasta` | Datetime, mismo compute, `store=True`, `index='btree_not_null'`, **sin `groups`** (lo busca cualquier usuario en el motor) | máx(a, b) |

`_compute_enteza_liberacion` (un solo método para los dos campos; se ejecuta con `compute_sudo`, que es
el valor por defecto de los almacenados — no es un `sudo()` del código):

```
retiene = is_rental and product_id.type == 'consu' and product_id.rent_ok
          and product_id.categ_id.enteza_lavado_tipo_efectivo != 'ninguno'
pendiente = product_uom_qty - qty_returned  (float_compare con product_uom_id.rounding > 0)
(a) = company._enteza_fecha_liberacion(return_date, categ.enteza_horas_minimas_efectivas)
      si retiene and pendiente > 0 and return_date; si no, False
(b) = max(fecha_liberacion de enteza_lavado_ids con estado == 'abierto'), o False
enteza_liberacion_proyectada = (a)
enteza_liberacion_hasta      = max de los no vacíos, o False
```

`company = order_id.company_id`. `@api.depends`: `is_rental`, `product_uom_qty`, `qty_returned`,
`product_uom_id`, `product_id.type`, `product_id.rent_ok`,
`product_id.categ_id.enteza_lavado_tipo_efectivo`, `product_id.categ_id.enteza_horas_minimas_efectivas`,
`order_id.rental_return_date`, `order_id.company_id.enteza_dia_liberacion`,
`order_id.company_id.enteza_hora_liberacion`, `order_id.company_id.partner_id.tz`,
`enteza_lavado_ids.estado`, `enteza_lavado_ids.fecha_liberacion`.

**Paso del tiempo**: el valor **no depende de `now`** — es función de la fecha de devolución, de la
configuración y de los registros. Por eso no hace falta cron: el tiempo lo resuelven la búsqueda
(`enteza_liberacion_hasta > from_date`) y el barrido del motor. Un registro abierto vencido sigue en (b) con
una fecha pasada y deja de cumplir `> from_date` solo (AC19).
**Cambios de registros**: Terminar/Liberar/Cambiar fecha escriben `estado`/`fecha_liberacion`/`cantidad`
→ recálculo por dependencias. Devolución hecha → `qty_returned` (nativo) y alta de registro → recálculo.
**Cambios de configuración**: categoría (efectivos almacenados) o ajustes de compañía → el ORM marca y
recalcula las líneas afectadas por dependencias, sin `sudo()` del código. Coste asumido: cambiar el día/hora
de la compañía recalcula todas sus líneas (operación rara, de una vez); el cálculo de una línea que no
retiene es inmediato. Al instalar se calcula para todas las líneas: sin categorías configuradas, todo `False`.

**`_get_rented_quantities(mandatory_dates)`** (sobrescritura; siempre `super()` primero):

```
rented, key_dates = super()._get_rented_quantities(mandatory_dates)
si not self o self.product_id.tracking == 'serial': devolver tal cual   # serie: fuera de alcance
lineas = self.filtered(lambda l: l.is_rental and l.enteza_liberacion_hasta)
si not lineas: devolver tal cual
ahora = fields.Datetime.now()                       # mismo reloj que el nativo
abiertos = lineas._enteza_registros_abiertos()      # sudo nº 1 (AC5), ver abajo
para cada linea en lineas:
    # (1) Proyección de lo pendiente: se retiene de return_date a la liberación proyectada
    fin = linea.enteza_liberacion_proyectada
    pend = max(product_uom_qty - qty_returned, 0)  (float_compare con la unidad de la línea)
    si fin and linea.return_date and fin > linea.return_date and pend > 0:
        rented[linea.return_date] += pend
        rented[fin]               -= pend
    # (2) Registros abiertos: se retienen desde donde el nativo deja de contarlos
    inicio = min(linea.return_date, ahora)
    para (cantidad, fecha_lib) en abiertos[linea.id]:
        si fecha_lib > inicio:
            rented[inicio]   += cantidad
            rented[fecha_lib] -= cantidad
key_dates = sorted(set(rented) | set(mandatory_dates))
return rented, key_dates
```

Por qué `inicio = min(return_date, ahora)` (interacción con los ajustes nativos):
- Devolución normal/tardía (`return_date <= ahora`): el nativo deja de contar en `return_date`; el
  registro continúa desde ahí hasta `fecha_liberacion` (AC11: 400 abiertas hasta el miércoles; las 3.800
  terminadas no están en `abiertos`).
- Devolución temprana (`return_date > ahora`): el nativo resta `qty_returned` en `ahora` y lo vuelve a sumar
  en `return_date`; el registro suma su cantidad en `ahora` → entre `ahora` y `return_date` la parte devuelta
  cuenta **una vez** (la del registro) y sigue hasta `fecha_liberacion`; nunca antes de hoy (AC12).
- `qty_returned` incluye lo terminado, lo liberado y las faltas (`qty_lost`): nada de eso se reañade.
- Si `fecha_liberacion <= inicio` el registro no aporta nada: o ya está libre (AC19) o su ventana cae dentro
  de la que ya cuenta el nativo.
- Instante exacto: el `-cantidad` está en la clave `fecha_lib`; el barrido nativo la suma en esa misma
  clave, así que en `fecha_lib` el material ya está libre (AC13), coherente con el `>` estricto de la búsqueda.

Unidades: todo en la **unidad de la línea** (`product_uom_qty`, `qty_returned`, `cantidad`), igual que el
nativo, que tampoco convierte. Con envases, las líneas van en unidad base (regla de `rental_custom`).

`_enteza_registros_abiertos()` — **sudo nº 1** (AC5), acotado a producto, compañía y almacén:
`self.env['enteza.logistica.lavado'].sudo().search_read([('sale_line_id','in',ids), ('estado','=','abierto'),
('product_id','=',producto.id), ('company_id','in',self.company_id.ids),
('warehouse_id','in',self.order_id.warehouse_id.ids)], ['sale_line_id','cantidad','fecha_liberacion'])` →
`{line_id: [(cantidad, fecha_liberacion)]}`. Devuelve valores, nunca registros con `su`.
Nota: las **líneas** sí se buscan como el usuario (búsqueda nativa); ver pregunta abierta Q4.

**Gancho de búsqueda única** — `_search(domain, *args, **kwargs)` (`@api.model`): si el contexto trae
`enteza_lavado_or_domain`, sustituye el dominio por `Domain(domain) | Domain(extra)` y llama a
`super(SaleOrderLine, self.with_context(enteza_lavado_or_domain=None))._search(...)` (contexto limpio **antes**
del `super()`, por la regla de recursión del repo). Sin la clave, no toca nada.

### `product.product` (herencia) — `_get_active_rental_lines`

```
def _get_active_rental_lines(self, from_date, to_date, ignored_soline_id=False,
                             warehouse_id=False, **kwargs):
    self.ensure_one()
    if kwargs.get('rental_pivot_date') or self.tracking == 'serial':
        return super()._get_active_rental_lines(from_date, to_date, ignored_soline_id=...,
                                                warehouse_id=..., **kwargs)
    extra = [('is_rental','=',True), ('product_id','=',self.id), ('state','=','sale')]
            + ([('id','!=',ignored_soline_id)] if ignored_soline_id else [])
            + ([('order_id.warehouse_id','=',warehouse_id)] if warehouse_id else [])
            + [('enteza_liberacion_hasta','>',from_date),
               ('reservation_begin', '<=' if from_date == to_date else '<', to_date)]
    lineas = super(ProductProduct, self.with_context(enteza_lavado_or_domain=extra))
                 ._get_active_rental_lines(from_date, to_date, ignored_soline_id=...,
                                           warehouse_id=..., **kwargs)
    return lineas.with_context(enteza_lavado_or_domain=None)
```

El nativo construye su dominio D y hace **una** `search`; el gancho la convierte en `D OR extra` en la misma
consulta SQL (sin duplicados por construcción). `extra` repite los filtros comunes del nativo (alquiler,
producto, `state='sale'`, `ignored_soline_id`, `order_id.warehouse_id`), así que el resultado es
`comunes AND (tiempo_nativo OR tiempo_lavado)`. Con `rental_pivot_date` no se amplía nada →
`_get_virtual_unavailable_qty_in_rent` idéntico al nativo (AC13). `_get_unavailable_lots` (serie) no cambia.

No se tocan `_get_unavailable_qty`, `_compute_qty_at_date`, `_get_virtual_unavailable_qty_in_rent` ni
`enteza.disponibilidad` (AC14): `disponible()` llama a `_get_unavailable_qty` y recoge el lavado solo.

### `stock.move` (herencia) — `_action_done(cancel_backorder=False)`

```
candidatos = self._enteza_candidatos_lavado()          # ANTES de super, solo movimientos no hechos
si candidatos and not env.user.has_group('enteza_logistica.group_logistica_puesto'):
    raise UserError('Para validar devoluciones de alquiler con lavado hace falta el grupo
                     «Logística: Puesto de almacén».')
res = super()._action_done(cancel_backorder=cancel_backorder)   # el nativo sube qty_returned aquí
hechos = candidatos.exists().filtered(lambda m: m.state == 'done')
vals = [m._enteza_vals_lavado() for m in hechos], descartando cantidad <= 0
si vals: env['enteza.logistica.lavado'].create(vals)            # sin sudo: ACL de creación del Puesto
return res
```

`_enteza_candidatos_lavado()`: vacío si `not env.user.has_group('sale_stock_renting.group_rental_stock_picking')`
(**la misma comprobación que el nativo** para subir `qty_returned`, así registro ⇔ devolución contada); si no,
los de `self` con `state not in ('done','cancel')`, `picking_id`, `company_id.rental_loc_id` y
`location_id == company_id.rental_loc_id`, `sale_line_id.is_rental`, `product_id == sale_line_id.product_id`,
`product_id.type == 'consu' and product_id.rent_ok`, `categ_id.enteza_lavado_tipo_efectivo != 'ninguno'`.

`_enteza_vals_lavado()` (también lo usa el `create` validado): `cantidad =
move.product_uom._compute_quantity(move.quantity, sale_line.product_uom_id, rounding_method='HALF-UP')`
(igual que el nativo; en la 19 `stock.move.product_uom` conserva el nombre), `fecha_devolucion = move.date`,
`fecha_liberacion = fecha_liberacion_original = company._enteza_fecha_liberacion(move.date, horas efectivas)`,
compañía y almacén del pedido, nave (`_enteza_nave_para`), `tipo_lavado`, `move_id`.

Mensaje de error documentado (decisión Q1 del desarrollador, registro #4), `UserError` lanzado **antes** de
`super()` cuando hay candidatos y el usuario no tiene el grupo Puesto:

> «Para validar la devolución de %(articulos)s hace falta el grupo «Logística: Puesto de almacén»: este material
> pasa a lavado y queda retenido hasta su fecha de liberación. Pide a un responsable que te asigne el grupo o
> que valide él la devolución.»

(`%(articulos)s` = nombres de los productos candidatos, separados por comas, máximo 5 y «…».)

Idempotencia: un movimiento ya `done` nunca es candidato (filtro previo) y `UNIQUE(move_id)` lo garantiza en
base de datos. Con devolución parcial y pedido pendiente, el movimiento original queda hecho con lo recibido
y la parte pendiente nace como movimiento nuevo, que tendrá su registro cuando se valide.
Faltas: no pasan por un movimiento `rental_loc → stock` hecho → no hay registro (AC7). Grupo desactivado:
`_move_qty` crea movimientos sin albarán y el usuario no tiene el grupo → no hay candidatos (AC8, AC26).

## Views

Todas en `views/` y `wizard/`, sin `attrs`, `<list>`, sin `@string` en xpath, `<group>` de búsqueda sin
`string`/`expand`. Se pasan por `validar_vistas.py` y `validar_modulo.py` antes de entregar.

| XML id | Modelo | Tipo | Notas |
|---|---|---|---|
| `view_enteza_logistica_lavado_list` | lavado | list (`create="0" edit="0" delete="0"`) | pedido, artículo, nave, tipo, almacén, cantidad, unidad, devolución, prevista, urgente (badge), estado; `decoration-danger="vencido"`; botón de fila «Terminar» (`groups` Puesto, `invisible="estado != 'abierto'"`) |
| `view_enteza_logistica_lavado_form` | lavado | form (solo lectura) | cabecera: «Terminar» (Puesto), «Liberar parte» y «Cambiar fecha prevista» (Responsable), todos `type="object"` e invisibles si no `abierto`; trazas `origen_id`, `move_id`, `motivo`, `liberado_por_id`, `fecha_liberacion_original` |
| `view_enteza_logistica_lavado_pivot` | lavado | pivot | filas `product_id`, `nave_id`; columnas `tipo_lavado`; medida `cantidad` |
| `view_enteza_logistica_lavado_search` | lavado | search | filtros `abiertos` (por defecto), `liberados`, `urgentes`, `vencidos` («Vencidos sin terminar», `[('vencido','=',True)]`); agrupar por artículo, nave, tipo, almacén, pedido |
| `action_enteza_logistica_lavado` | lavado | acción `list,pivot,form` | `context={'search_default_abiertos': 1}`; `help` para la lista vacía |
| `view_enteza_logistica_nave_list` | nave | list `editable="bottom"` | name, código, almacén, compañía, por defecto del almacén (`widget="boolean_toggle"`), activo |
| `action_enteza_logistica_nave` | nave | acción `list` | |
| `view_product_category_logistica_list` | product.category | list **primaria propia** `editable="bottom"` | `complete_name` (solo lectura), nave, tipo, horas (propios) y los tres efectivos (solo lectura) |
| `view_product_category_logistica_search` | product.category | search **primaria propia** | filtro `sin_configurar` (`[('enteza_sin_configurar','=',True)]`) |
| `action_product_category_logistica` | product.category | acción `list` con las dos vistas propias | no hereda ni toca las vistas nativas de categoría |
| `view_company_form_enteza_logistica` | res.company | herencia de `base.view_company_form` | `//page[@name='general_info']` inside, grupo «Logística: liberación de lavado» (ancla ya probada por `rental_custom`) |
| `view_users_form_enteza_logistica` | res.users | herencia de `base.view_users_form` | `//notebook` inside → página «Logística» con `enteza_warehouse_ids` (`widget="many2many_tags"`), `groups="base.group_erp_manager"` |
| `view_enteza_logistica_liberar_parte_form` | asistente | form | |
| `view_enteza_logistica_cambiar_fecha_form` | asistente | form | |

Por modelo: lavado = list + form + **pivot** (lo pide AC20) + **search** (filtros de AC19/AC20). Nave = list
editable solamente (configuración de pocas filas). Categoría = list + search propias. Asistentes = form.
Sin kanban, graph, calendar ni activity: nadie los ha pedido.

Menús (`views/enteza_logistica_menus.xml`, último del manifiesto; `group_ids` en la 19):
- `menu_enteza_logistica_root` «Logística de alquiler» bajo `stock.menu_stock_root` — Puesto.
  - `menu_enteza_logistica_lavado` «Material en lavado» → `action_enteza_logistica_lavado` — Puesto.
  - `menu_enteza_logistica_config` «Configuración» — Responsable.
    - `menu_enteza_logistica_naves` «Naves» → `action_enteza_logistica_nave`.
    - `menu_enteza_logistica_categorias` «Categorías: nave y lavado» → `action_product_category_logistica`.

Ningún campo de precio, importe ni impuesto en ninguna vista nueva (AC4).

## Security

### Grupos (`security/enteza_logistica_security.xml`, patrón de privilegio de la 19)

- `privilege_enteza_logistica` (`res.groups.privilege`, «Logística de alquiler»,
  `category_id = base.module_category_supply_chain`).
- `group_logistica_puesto` «Logística: Puesto de almacén» — `privilege_id`; `implied_ids` = `stock.group_stock_user`
  (tiene que leer y validar albaranes y oleadas).
- `group_logistica_responsable` «Logística: Responsable» — `implied_ids` = `group_logistica_puesto`.

### `ir.model.access.csv`

| id | modelo | grupo | R | W | C | U |
|---|---|---|---|---|---|---|
| `access_nave_puesto` | `enteza.logistica.nave` | Puesto | 1 | 0 | 0 | 0 |
| `access_nave_responsable` | `enteza.logistica.nave` | Responsable | 1 | 1 | 1 | 1 |
| `access_lavado_puesto` | `enteza.logistica.lavado` | Puesto | 1 | 0 | 1 | 0 |
| `access_lavado_responsable` | `enteza.logistica.lavado` | Responsable | 1 | 0 | 1 | 0 |
| `access_liberar_parte_responsable` | `enteza.logistica.liberar.parte` | Responsable | 1 | 1 | 1 | 1 |
| `access_cambiar_fecha_responsable` | `enteza.logistica.cambiar.fecha` | Responsable | 1 | 1 | 1 | 1 |

- Nadie escribe ni borra registros de lavado directamente: toda modificación pasa por los métodos con
  comprobación (sudo nº 2). La creación (C) existe solo para `_action_done`, y el `create` validado reconstruye
  los valores desde el movimiento.
- Sin fila para usuarios sin grupo logístico → no acceden a nada nuevo (AC2).
- `product.category`: sin filas nuevas. Los campos nuevos los edita quien ya puede escribir categorías
  (gestor de inventario/ventas, administrador). Decisión Q3 del desarrollador (registro #4): no se amplía al
  Responsable (evita darle escritura sobre las cuentas contables de la categoría). El Responsable sin ese permiso
  ve la lista de categorías en solo lectura.

### Reglas de registro

| id | modelo | grupos | dominio |
|---|---|---|---|
| `rule_nave_multicompania` | nave | global | `[('company_id', 'in', company_ids)]` |
| `rule_lavado_multicompania` | lavado | global | `[('company_id', 'in', company_ids)]` |
| `rule_lavado_almacen_puesto` | lavado | Puesto | `[('warehouse_id', 'in', user.enteza_warehouse_ids.ids)] if user.enteza_warehouse_ids else [(1, '=', 1)]` |
| `rule_lavado_almacen_responsable` | lavado | Responsable | `[(1, '=', 1)]` |

Las globales se combinan con AND; las de grupo con OR entre sí → el Responsable ve todos los almacenes de
sus compañías, el Puesto con almacenes solo los suyos (AC3). Decisión Q6 del desarrollador (registro #4): el
Responsable **no** queda limitado por `enteza_warehouse_ids`, solo por compañía; `_enteza_comprobar_almacenes`
aplica el mismo criterio (para el Responsable solo comprueba la compañía). Sin `global` escrito (campo calculado en la 19).
Un Stileum no ve Vimaple ni por id: `check_access`/lectura fallan por la regla global.

### Informes

`ir.actions.report.group_ids = [Puesto]` oculta el botón, pero **no protege** la ruta `/report/...` (el
servidor busca la acción con `sudo`), así que cada modelo de informe, en `_get_report_values`, (1) lanza
`AccessError` sin el grupo Puesto, (2) lee los documentos con el entorno del usuario (sin `sudo`: las reglas
de `stock.picking`/`stock.picking.batch`/`sale.order` cortan otra compañía) y (3) llama a
`_enteza_comprobar_almacenes` con el almacén del documento (`picking_type_id.warehouse_id`,
`batch.picking_type_id.warehouse_id`, `order.warehouse_id`).

### `sudo()` — exactamente tres sitios (AC6)

1. `sale.order.line._enteza_registros_abiertos`: lectura acotada a producto + compañía + almacén + líneas.
   Motivo: la disponibilidad no puede depender de las reglas del usuario (precedente `_prestado_a_terceros`).
2. `enteza.logistica.lavado._enteza_escribir`: write/create del registro al Terminar, Liberar parte o Cambiar
   fecha, después de `_enteza_comprobar_permiso` (grupo, compañía, almacén) y del bloqueo.
3. `enteza.logistica.lavado._enteza_mensaje_pedido`: `message_post` en el pedido con `author_id =
   env.user.partner_id`. Motivo: el Puesto no tiene por qué poder escribir en ventas.

No es `sudo()` del código, pero se documenta: los campos almacenados de la línea se recalculan con
`compute_sudo` (defecto del ORM). La creación en `_action_done` va **sin** `sudo` (ver Q1).
Sin rutas HTTP, sin escritura en `stock.quant`.

## Manifest

```
enteza_logistica/
├── __init__.py                 (models, wizard, report)
├── __manifest__.py
├── models/  (8 ficheros + __init__.py, ver Models)
├── wizard/  enteza_logistica_liberar_parte.py, enteza_logistica_cambiar_fecha.py,
│            enteza_logistica_liberar_parte_views.xml, enteza_logistica_cambiar_fecha_views.xml
├── report/  __init__.py, enteza_logistica_informe_comun.py (agregación compartida + envases),
│            hoja_zona.py, consolidacion_evento.py, devolucion.py,
│            hoja_zona_templates.xml, consolidacion_evento_templates.xml, devolucion_templates.xml,
│            enteza_logistica_reports.xml
├── security/ enteza_logistica_security.xml, ir.model.access.csv
├── views/   enteza_logistica_lavado_views.xml, enteza_logistica_nave_views.xml,
│            product_category_views.xml, res_company_views.xml, res_users_views.xml,
│            enteza_logistica_menus.xml
├── tests/   (ver test-plan.md)
└── readme/  DESCRIPTION.md, CONFIGURE.md, USAGE.md, CONTRIBUTORS.md, HISTORY.md
```

```python
{
    'name': 'Enteza - Logística de alquiler: lavado y hojas de almacén',
    'version': '19.0.1.0.0',
    'category': 'Inventory/Inventory',
    'author': 'Enteza',
    'license': 'OPL-1',          # depende de módulos Enterprise
    'depends': [
        'stock',
        'stock_picking_batch',            # oleadas: «Hoja por zona» y «Consolidación» (Q2)
        'sale_stock_renting',             # motor de disponibilidad, rental_loc_id, grupo de albaranes
        'rental_custom',                  # >= 19.0.1.21.0: envases y qty_lost
        'enteza_prestamo_intercompania',  # enteza.disponibilidad debe reflejar el lavado (AC14)
    ],
    'data': [
        'security/enteza_logistica_security.xml',
        'security/ir.model.access.csv',
        'wizard/enteza_logistica_liberar_parte_views.xml',
        'wizard/enteza_logistica_cambiar_fecha_views.xml',
        'views/enteza_logistica_lavado_views.xml',
        'views/enteza_logistica_nave_views.xml',
        'views/product_category_views.xml',
        'views/res_company_views.xml',
        'views/res_users_views.xml',
        'report/hoja_zona_templates.xml',
        'report/consolidacion_evento_templates.xml',
        'report/devolucion_templates.xml',
        'report/enteza_logistica_reports.xml',
        'views/enteza_logistica_menus.xml',
    ],
    'installable': True, 'application': False, 'auto_install': False,
}
```

Sin `demo`, sin `post_init_hook`, sin `migrations/`, sin `assets`. Ningún fichero de datos crea ni modifica
`stock.location`, `stock.rule`, `stock.picking.type`, `stock.quant`, `stock.picking` ni activa
`group_rental_stock_picking`; no depende de `rental_multi_warehouse` ni de `sale_stock_renting_extension`
(AC25). `rental_custom` no admite versión mínima en `depends`: el requisito ≥ 19.0.1.21.0 se documenta en
`readme/CONFIGURE.md` y en el orden de despliegue (se instala antes).

## Reports

QWeb PDF, `paperformat` por defecto de la compañía, sin precios ni importes. Lógica en `report/*.py`
(`AbstractModel` `report.enteza_logistica.<nombre>`), plantillas solo pintan. Agregación y envases en
`enteza_logistica_informe_comun.py` (AbstractModel `enteza.logistica.informe`), para no repetirlos.

**Envases (AC22)**, por fila: `envase = product._enteza_envase_uom()`; si hay:
`base = float_round(product._enteza_a_unidad_base(qty, uom), precision_rounding=product.uom_id.rounding)`,
`envases = floor((base + rounding/2) / factor)` (tolerancia de media unidad de redondeo para no perder un
envase por coma flotante), `sueltas = float_round(base − envases·factor, precision_rounding=rounding)`.
263 / 25 → 10 envases + 13 sueltas. Sin envase: solo la cantidad.

| Informe (XML id de la acción) | Modelo(s) enlazados | Origen de datos | Disparo |
|---|---|---|---|
| **Hoja por zona** `action_report_hoja_zona_picking` / `action_report_hoja_zona_batch` | `stock.picking`, `stock.picking.batch` | `picking.move_ids` / `batch.move_ids` no cancelados; cantidad = `product_uom_qty` en `move.product_uom` → unidad base; nave = `_enteza_nave_para(product, almacén del documento)` (categoría → por defecto del almacén → «Sin nave»); pedido = `move.sale_line_id.order_id`, si vacío `move.picking_id.sale_id`, si vacío «Sin pedido» | Imprimir desde el albarán de preparación o la oleada |
| **Consolidación por evento** `action_report_consolidacion_sale` / `action_report_consolidacion_batch` | `sale.order`, `stock.picking.batch` (pedidos = `batch.move_ids.sale_line_id.order_id`) | Una sección por pedido (salto de página, nunca mezcla). Líneas `is_rental` de material físico agrupadas por nave (`_enteza_nave_para(product, order.warehouse_id)`); pedida = suma de `product_uom_qty` (unidad de la línea); hecha = movimientos `done` del albarán de preparación convertidos a la unidad de la línea. Preparación = `warehouse.pick_type_id` si `delivery_steps != 'ship_only'`, si no `out_type_id`. Destino = `location_dest_id` de esos albaranes + `partner_shipping_id` (nombre y dirección) | Desde el pedido o la oleada |
| **Devolución** `action_report_devolucion` | `sale.order` | Líneas `is_rental` de material físico: entregado = movimientos `done` con albarán y `location_dest_id == rental_loc_id`; recibido = `done` con albarán y `location_id == rental_loc_id` (unidad de la línea, `HALF-UP`); diferencia = entregado − recibido; faltas = `qty_lost`; fila resaltada (`table-warning`) si `float_compare(diferencia, qty_lost) != 0`. Sin «roto». Si ningún movimiento no cancelado de esas líneas tiene albarán: «Este pedido no tiene albaranes de alquiler» | Desde el pedido |

Hoja por zona (AC21): por nave → por artículo, fila total y debajo una fila por pedido de origen (suma por
pedido, nunca por albarán; dos albaranes del mismo pedido = una fila). En la oleada se toma `batch.move_ids`,
que en la 19 son los movimientos de los albaranes de la oleada (las oleadas dividen los albaranes).

## Tours

no tours needed

(Las vistas son nativas, sin componentes OWL ni JS propio, y no hay entorno para ejecutar un HttpCase.)

## Demo data

no demo data

## Documentation

Castellano. Fragmentos OCA en `readme/` (sin `README.rst` generado a mano):
- `DESCRIPTION.md`: qué resuelve (material devuelto que aún no puede alquilarse; hojas de almacén), qué no
  (stock físico, previsión, rutas), y la advertencia de que configurar una familia **cambia la disponibilidad
  que ve el comercial**.
- `CONFIGURE.md`: requisito `rental_custom` ≥ 19.0.1.21.0; crear naves y marcar una «por defecto» por almacén
  (cómo se elige la nave de un artículo: categoría → por defecto del almacén → «Sin nave»); familia y nave por categoría
  (filtro «Sin configurar»); día/hora en la ficha de la compañía; grupos y almacenes por usuario; que los
  registros solo nacen con «Transferencias de alquiler» activo (otro spec) y que con él desactivado solo actúa
  la proyección.
- `USAGE.md`: Material en lavado, Terminar, Liberar parte, Cambiar fecha, vencidos, los tres informes.
- `CONTRIBUTORS.md`: Enteza. `HISTORY.md`: 19.0.1.0.0 — primera versión; fuente del motor = EE 18 aceptada
  para la 19 (decisión #3), pruebas escritas y **no ejecutadas**.
- Docstring de cabecera en `sale_order_line.py` con el algoritmo del barrido y el porqué de `inicio`, como hace
  `enteza_disponibilidad.py`.

## Despliegue (cuando exista la copia; nada se instala en producción con este spec)

1. Confirmar por RPC que `rental_custom` está en ≥ 19.0.1.21.0 instalada (`latest_version`).
2. **Reconfirmar por RPC que `stock_picking_batch` está `installed`** (lo estaba según el RPC del 2026-12-02);
   si no, instalar este módulo lo arrastraría.
3. `validar_modulo.py` + `validar_vistas.py` + `odoo_validate` en verde.
4. Commit → push → `invoke git-aggregate` → Actualizar lista → Instalar → comprobar `state` por RPC.
5. Crear naves (una por defecto por almacén: Jerez para Stileum, la que se decida en Sevilla para Vimaple)
   antes de configurar familias.

## NOTE (alcance, sin tocar ningún AC)

- **N1 — validar devoluciones exige el grupo Puesto (aceptado, Q1, registro #4).** AC6 no deja `sudo()` para
  crear el registro, así que quien valide una devolución de una familia que retiene necesita «Logística: Puesto
  de almacén» (permiso C). Sin él, `_action_done` se para antes de tocar nada con el mensaje documentado en
  Models › `stock.move`. Con el grupo de albaranes desactivado (hoy) no afecta a nadie.
- **N2 — dependencia añadida `stock_picking_batch` (aceptada, Q2).** La spec nombra tres dependencias; las
  oleadas de AC21 la necesitan. Reconfirmar antes de desplegar (paso 2 de Despliegue).
- **N3 — AC5 y la regla «solo mis documentos» de ventas (Q4: nota para la prueba en copia).** El motor nativo
  busca las líneas como el usuario; un comercial con la regla de ventas «solo sus documentos» ya ve otra cifra
  **en el nativo**, sin este módulo. Este módulo no añade dependencia del usuario (lectura de registros en
  `sudo`). La prueba [T] de AC5 usa un comercial con «Todos los documentos»; en la copia hay que comprobar
  además qué comerciales reales tienen «solo mis documentos» y dejar anotada la diferencia como nativa.
- **N4 — nave por defecto del almacén (Q5, registro #4).** Campo y restricción nuevos en
  `enteza.logistica.nave`, añadidos a petición del desarrollador; no cambian ningún AC. Aplicados en registros
  de lavado e informes mediante `_enteza_nave_para`.
- Decisiones Q7 (urgente siempre en «Liberar parte»; «hecha» = movimientos validados) y Q8 (una sola búsqueda
  con el gancho en `_search`): aceptadas tal cual.
