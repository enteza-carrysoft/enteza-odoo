# Spec 009 — Logística de alquiler: albaranes estándar y lavado con fecha de liberación (`enteza_logistica`)

## Context

Enteza alquila material para eventos con tres naves en Sevilla (sillas y mesas / mantelería /
principal con 9 muelles y lavado) y una de apoyo en Jerez. Hoy no hay sistema para entregas,
recogidas ni lavado. El riesgo principal es prometer material que figura como devuelto pero sigue
sin lavar; el segundo, duplicar salidas.

Decisiones del usuario (2026-12-18):

1. **Albaranes estándar de Odoo** para salida y devolución (plan `Odoo19_Logistica_Plan_Solucion.md`), en lugar
   de los modelos propios del diseño técnico v3 (DT1). Se acepta que ya fallaron en octubre (503 sin validar).
2. **El lavado NO se modela con ubicaciones ni reglas de empuje** (H1 del plan, descartada). Evidencias #1 y #2 del
   registro: en EE 18 la devolución va siempre a `lot_stock_id`, y en Community 19 la disponibilidad por almacén
   cuenta todas las ubicaciones bajo `view_location_id`. En su lugar, **fecha de liberación propia**, ampliando el
   punto de extensión del motor nativo (`_get_rented_quantities`), como describe el diseño técnico v3 §10.

Reparto del trabajo:

- **Configuración funcional (otro spec, `odoo-functional-sdd`, solo en copia de pruebas)**: activar «Transferencias
  de alquiler», entrega en 2 pasos y sububicaciones por nave.
- **Este spec (código)**: naves y familias de lavado, proyección de la liberación de lo pendiente de devolver,
  registro de lo devuelto a lavar, extensión del motor de disponibilidad, liberación (total y urgente parcial),
  vista de material en lavado e informes por zona, por evento y de devolución.
- **Spec posterior**: previsión de faltantes por semana, planificador, rutas, conductor y RFID.

Módulo nuevo `enteza_logistica`, versión `19.0.1.0.0`. Depende de `rental_custom` (mínimo 19.0.1.21.0, que trae
`_enteza_envase_uom` y `_enteza_a_unidad_base`; aún sin desplegar: se instala antes), `sale_stock_renting` y
`enteza_prestamo_intercompania`.

### Definiciones

- **Nave**: `enteza.logistica.nave` (nombre, código, almacén, compañía). Categoría de producto →
  `enteza_nave_id`; la nave de un artículo es la de su categoría o, si está vacía, la de la categoría padre más
  cercana que la tenga.
- **Familia de lavado** en la categoría: `enteza_lavado_tipo` (`lavado` | `revision` | `ninguno`) y
  `enteza_horas_minimas`. Se heredan de la categoría padre más cercana que las tenga; sin ninguna, `ninguno`.
  `lavado` y `revision` funcionan igual (solo cambian etiqueta y horas); `ninguno` no retiene nada.
- **Hora local**: la zona horaria del contacto de la compañía (`company.partner_id.tz`), o `Europe/Madrid` si
  está vacía.
- **Regla de liberación** `liberacion(t, categoría)` = `max(primer enteza_dia_liberacion a enteza_hora_liberacion
  local estrictamente posterior a t, t + horas_minimas)`. Ajustes de compañía por defecto: miércoles, 00:00.
- **Registro de lavado** (`enteza.logistica.lavado`): cantidad devuelta que no puede alquilarse hasta su
  `fecha_liberacion`. Campos: `company_id` y `warehouse_id` (del pedido, almacenados), línea de venta, producto,
  nave, `cantidad` (en la unidad de la línea de venta, convertida como el nativo en `_action_done`),
  `fecha_devolucion` (= `date` del movimiento hecho), `fecha_liberacion` (= regla sobre `fecha_devolucion`),
  `estado` (`abierto` | `liberado`), `urgente`, `move_id`.
- **Liberación de la línea** `sale.order.line.enteza_liberacion_hasta` (almacenado): la mayor de (a)
  `liberacion(return_date)` si queda cantidad pendiente de devolver y la familia retiene, y (b) las
  `fecha_liberacion` de sus registros abiertos. Vacío si no retiene nada.
- **Material físico**: `product.type == 'consu'` y `rent_ok`.

## Acceptance Criteria

Verificación: **[E]** estática, posible ya · **[T]** prueba de Odoo escrita, **no ejecutable hoy** · **[P]**
pendiente de copia de pruebas.

### Seguridad
- [ ] AC1: [E] Grupos «Logística: Puesto de almacén» y «Logística: Responsable» (implica el primero). Todo modelo
  nuevo, transitorio incluido, tiene ACL; `enteza.logistica.nave` y `enteza.logistica.lavado` tienen regla
  multicompañía `company_id in company_ids`.
- [ ] AC2: [T][P] La vista de lavado y los informes exigen uno de los dos grupos; liberación parcial y cambio de
  fecha exigen «Responsable». Un Puesto que lo intenta recibe acceso denegado desde el servidor. Un usuario sin
  grupo logístico no accede a nada de lo nuevo.
- [ ] AC3: [E][T] `res.users.enteza_warehouse_ids`: en vistas e informes, un Puesto con almacenes asignados solo ve
  registros de esos almacenes; sin asignar, los de sus compañías. Un usuario solo de Stileum no ve nada de Vimaple,
  tampoco abriendo un registro o informe por id.
- [ ] AC4: [E][T] Ningún informe ni vista nueva muestra precios, importes ni impuestos.
- [ ] AC5: [T][P] **La disponibilidad no depende del usuario.** El motor lee los registros de lavado con una
  lectura `sudo()` acotada a producto, compañía y almacén (precedente: `_prestado_a_terceros` del préstamo). La misma
  consulta de `_get_unavailable_qty` da la misma cifra para un comercial sin grupo logístico, un Puesto con almacén
  asignado y un Responsable, y ninguno recibe AccessError.
- [ ] AC6: [E] Los únicos `sudo()` son: la lectura de AC5; la escritura del registro al liberar o cambiar fecha,
  tras comprobar grupo, compañía y almacén; y el `message_post` en el pedido, con `author_id` = contacto del usuario
  real.

### Registro de lavado
- [ ] AC7: [T][P] Se crea un registro por movimiento que pasa a hecho y cumple todo: tiene `picking_id`; el grupo
  `group_rental_stock_picking` está activo; `location_id == company.rental_loc_id`; `sale_line_id.is_rental`;
  `product_id == sale_line_id.product_id`; material físico; familia distinta de `ninguno`. Repetir `_action_done`
  sobre el mismo movimiento no duplica (único por `move_id`). Las faltas no generan registro: solo se registra lo
  recibido.
- [ ] AC8: [T][P] Con el grupo desactivado (estado actual), escribir `qty_returned` crea movimientos sin albarán
  (`_move_qty` del nativo) y **no** crea registros.
- [ ] AC9: [T] Regla de liberación con miércoles 00:00 y 24 h: domingo 20:00 → miércoles 00:00; lunes 12:00 →
  miércoles 00:00; martes 18:00 → miércoles 18:00; miércoles 01:00 → miércoles siguiente 00:00 (intencionado: para
  lo que vuelve entre semana manda «Terminar», AC15). Con horas o día distintos se recalcula. Se aplica en hora
  local y se guarda en UTC.

### Disponibilidad
- [ ] AC10: [T][P] **Proyección antes de la devolución.** Una línea confirmada de familia `lavado` con
  `return_date` domingo 20:00 y nada devuelto: `_get_unavailable_qty(lunes, martes)` cuenta su cantidad entera;
  `_get_unavailable_qty(miércoles 00:00)` ya no. Con familia `ninguno`, el resultado es igual al de `super()`.
- [ ] AC11: [T][P] **Tras la devolución.** Lo devuelto deja de retenerse por la proyección y pasa a retenerse por su
  registro hasta su `fecha_liberacion`. Ejemplo: 5.000 copas, 4.200 alquiladas y devueltas el domingo; 3.800 ya
  liberadas con «Terminar» y 400 abiertas hasta el miércoles → para el martes hay 4.600 disponibles y para pedir
  4.700 faltan 100.
- [ ] AC12: [T][P] **Devolución temprana.** Una línea con `return_date` futura y parte devuelta hoy con registro
  abierto: la parte devuelta cuenta como no disponible hasta su `fecha_liberacion` y no antes de hoy; la línea no se
  cuenta dos veces.
- [ ] AC13: [E][T] Ampliación de `_get_active_rental_lines`: además de las líneas del nativo, añade en la misma
  búsqueda (OR, sin duplicados) las de `state='sale'`, `is_rental`, mismo producto, mismo filtro
  `order_id.warehouse_id` que el nativo y `ignored_soline_id` respetado, con `enteza_liberacion_hasta > from_date` y
  `reservation_begin < to_date` (`<=` si `from_date == to_date`). En el instante exacto `fecha_liberacion` el
  material ya está libre. **No amplía nada cuando llega `rental_pivot_date`**, así que
  `_get_virtual_unavailable_qty_in_rent` devuelve lo mismo que el nativo.
- [ ] AC14: [E] Del motor de disponibilidad, el módulo solo sobrescribe `sale.order.line._get_rented_quantities` y
  `product.product._get_active_rental_lines`, llamando siempre a `super()`. No toca `_get_unavailable_qty`,
  `_compute_qty_at_date`, `_get_virtual_unavailable_qty_in_rent` ni `enteza.disponibilidad`, y
  `enteza.disponibilidad.disponible()` refleja el lavado sin un segundo término. Artículos con número de serie:
  fuera de alcance, no se tocan.

### Liberación
- [ ] AC15: [T][P] «Terminar» (Puesto de su almacén o Responsable): libera el registro entero con
  `fecha_liberacion = min(prevista, ahora)`, lo pasa a `liberado` y, si se adelantó, lo marca `urgente` y deja
  mensaje en el pedido.
- [ ] AC16: [T][P] «Liberar parte» (Responsable): cantidad en la unidad de la línea y motivo. Si es menor que la
  abierta, divide el registro; la parte liberada queda libre desde ese momento y marcada `urgente`, y el resto sigue
  abierto con su fecha. Rechaza cantidad ≤ 0, mayor que la abierta, registro no abierto y motivo vacío o solo
  espacios. Relee con bloqueo de fila: dos liberaciones simultáneas no superan lo abierto.
- [ ] AC17: [T][P] «Cambiar fecha prevista» (Responsable): solo registros abiertos, nueva fecha ≥
  `fecha_devolucion`, motivo obligatorio; la disponibilidad se recalcula con la nueva fecha.
- [ ] AC18: [T][P] Toda liberación adelantada y todo cambio de fecha deja mensaje en el chatter del pedido con usuario
  real, artículo, cantidad, fechas y motivo.
- [ ] AC19: [T][P] Un registro abierto con `fecha_liberacion` pasada se considera libre por cálculo (decisión: el
  sistema no espera a que alguien lo marque) y sigue `abierto` hasta «Terminar»; la vista lo muestra con el filtro
  «Vencidos sin terminar».

### Vistas e informes
- [ ] AC20: [T][P] «Material en lavado» (lista y pivote): por artículo, nave y familia, cantidad abierta, fecha
  prevista; filtros de urgentes y vencidos. Incluye artículos archivados con registros abiertos; vacía no falla.
  Menú de configuración con naves y la lista de categorías con su nave y familia, con filtro «Sin configurar».
- [ ] AC21: [T][P] «Hoja por zona», sobre una oleada o un albarán de preparación: por nave y artículo, el total y
  debajo el desglose por pedido de origen, que suma por pedido y no por albarán (1.080 sillas = 200 + 150 + 300 + 180 +
  250; dos albaranes del mismo pedido dan una fila).
- [ ] AC22: [T][P] Cada fila de «Hoja por zona» muestra envases completos y sueltas si el artículo tiene envase, con
  `product._enteza_envase_uom()` y `_enteza_a_unidad_base()`: envases = parte entera de (cantidad base / factor),
  sueltas = resto. 263 copas con envase de 25 = 10 + 13.
- [ ] AC23: [T][P] «Consolidación por evento»: por pedido, artículos agrupados por nave, con destino (ubicación de
  destino del albarán y `partner_shipping_id`) y cantidad hecha del albarán de preparación frente a pedida. No mezcla
  pedidos.
- [ ] AC24: [T][P] «Devolución» de un pedido: por artículo, entregado (salidas hechas), recibido (devoluciones hechas),
  diferencia = entregado − recibido y, en columna aparte, faltas registradas (`qty_lost`); si difieren, la fila se
  resalta. No muestra «roto» (no existe el dato). Sin albaranes muestra «Este pedido no tiene albaranes de alquiler».

### Instalación y regresión
- [ ] AC25: [E] Ningún fichero de `data/`, `post_init_hook` ni migración crea o modifica `stock.location`,
  `stock.rule`, `stock.picking.type`, `stock.quant`, `stock.picking` ni activa `group_rental_stock_picking`. El
  manifiesto no depende de `rental_multi_warehouse` ni de `sale_stock_renting_extension`.
- [ ] AC26: [T][P] Con el grupo de albaranes desactivado el módulo se instala; no crea registros; la proyección
  (AC10) sí actúa en las categorías configuradas; vistas e informes devuelven vacío o su aviso; `rental_custom`, el
  panel de eventos y el préstamo siguen funcionando.

## Constraints

- `enteza` es producción y no hay copia de pruebas: **nada de este spec se instala ni se ejecuta contra ella**. El
  plugin SDD no tiene instancia. Los [T] se escriben y validan por sintaxis y se entregan **no ejecutados**; los [P]
  no se cierran como `pass` hasta que exista la copia. Solo se declara verificado lo que tenga evidencia real.
- **El código de alquiler de Enterprise 18 se toma como válido para la 19** (decisión #3 del usuario). Firmas usadas:
  `_get_rented_quantities(mandatory_dates)` y `_get_active_rental_lines(from_date, to_date, ignored_soline_id=False,
  warehouse_id=False, **kwargs)`. Se aplican los renombres generales de la 19 ya verificados en `enteza` (p. ej.
  `sale.order.line.product_uom` → `product_uom_id`). La entrega dice que la fuente es la 18 aceptada por el usuario.
- Instalar este módulo cambia la disponibilidad que ve el comercial en cuanto haya categorías configuradas (AC10).
  Configurar familias en producción es una decisión del usuario, no un efecto de instalar: sin configurar, todo es
  `ninguno` y no cambia nada.
- Fuera de alcance: devolver una devolución ya hecha (stock → alquiler) no ajusta registros; números de serie;
  configuración de ubicaciones y rutas; previsión de faltantes; planificador; rutas; conductor; RFID; indicadores;
  herramienta de pedidos externa; inventario de partida.
- Regresión de «Registrar faltas» y «Facturar las faltas» con albaranes activos: queda para la copia.
- No instalar junto a `rental_multi_warehouse` ni `sale_stock_renting_extension`.
- Sin rutas públicas. Sin escritura directa en `stock.quant`. Prefijo `enteza_`, ficheros < 500 líneas, funciones
  < 50, sin `any`. Castellano, sin traducciones. Documentación OCA en `readme/`.

## Target Odoo Version

Odoo 19.0 Enterprise (`enteza`, `base` 19.0.1.3). El Python de `sale_renting` y `sale_stock_renting` se toma de
Enterprise 18.0, que el usuario da por equivalente en alquiler (decisión #3).
