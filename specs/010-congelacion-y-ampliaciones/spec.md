# Spec 010 — Congelación de pedidos y pedidos de ampliación con albarán único (`enteza_logistica`)

## Context

Regla de gerencia (2026-12-18, contada por el usuario):

- Los eventos **no se pueden modificar desde el martes anterior por la mañana**: en ese momento el pedido
  queda congelado y empieza su preparación.
- Si el martes o el miércoles el cliente necesita más material, se hace un **pedido nuevo (ampliación)**,
  relacionado con el pedido principal y con un **coste superior**.
- La ampliación se entrega junto con el principal, en un **albarán de salida único** que agrupa el
  material de los dos pedidos.

Respuestas del usuario (2026-12-18, registro del spec #2):

1. El momento de congelación es un **ajuste de la compañía**: día de la semana y hora.
2. El recargo lo **pone el comercial a mano**: el sistema no lo calcula.
3. Un pedido congelado solo lo puede tocar el **Responsable logístico**, con motivo.
4. Las ampliaciones **nacen en Odoo**, desde el pedido principal.
5. La ampliación entra en el albarán del principal **aunque ya se haya impreso**, con aviso de volver a
   imprimirlo.
6. La congelación dura **hasta la fecha de devolución** del alquiler.
7. La fecha base es **la anterior de dos**: la del evento o la de la entrega.
8. **No se puede cancelar un principal que tenga ampliaciones confirmadas.**

Datos (RPC de solo lectura, 18-12-2026, pedidos de alquiler confirmados con evento entre el 01-09 y el
15-12-2026):
- Son 774 pedidos. Por día del evento: 535 en sábado, 97 en viernes, 56 en domingo y 86 de lunes a
  jueves.
- Hay 167 casos de mismo cliente y misma fecha de evento con más de un pedido, y 41 pedidos creados 0–5
  días antes del evento.
- Hoy **ningún campo** enlaza la ampliación con su principal. `rental_portal_change_request`
  (`x_parent_order_id`) existe en el repositorio, pero está sin instalar y no se reutiliza.

Técnica (verificado; registro #1):
- En Odoo 19 **no existe `procurement.group`**: los movimientos y albaranes se agrupan con
  `stock.reference` (comprobado por RPC).
- `sale_stock` 19 da a cada pedido una referencia (`stock_reference_ids`, `copy=False`) y la pasa a sus
  movimientos (`_prepare_procurement_values`).
- `stock.move._search_picking_for_assignation_domain` reutiliza un albarán con la misma referencia,
  ubicaciones, tipo y empresa, **solo si `printed=False`** y no está hecho ni cancelado (texto literal de
  Community 19).

Se implementa como versión nueva de `enteza_logistica` (`19.0.2.0.0`), sucesora del spec 009 (aprobado,
bloqueado a la espera de copia de pruebas). Grupos, zona horaria e informes son los del spec 009.

### Definiciones

- **Pedido principal**: pedido de alquiler confirmado (`is_rental_order`, `state='sale'`), sin
  `rental_order_id` (no es de faltas) y sin `enteza_pedido_principal_id` (no es ampliación).
- **Pedido de ampliación**: pedido de alquiler con `enteza_pedido_principal_id` informado.
- **Ajustes de compañía** (`res.company`, en Ajustes, los edita el administrador):
  - `enteza_congelacion_activa`, booleano; **falso por defecto**;
  - `enteza_congelacion_dia`, día de la semana; martes por defecto;
  - `enteza_congelacion_hora`, hora local; 09:00 por defecto.
- **Hora local**: la zona horaria del contacto de la compañía o, si está vacía, `Europe/Madrid`.
- **Fecha base**: la anterior de `event_date` y la fecha local de `rental_start_date`. Si falta una, la
  otra.
- **Momento de congelación** (`enteza_congelado_desde`, datetime almacenado): la última vez que se da el
  día y la hora configurados estrictamente antes de las 00:00 locales de la fecha base. Se recalcula al
  cambiar las fechas del pedido, los ajustes o la zona horaria de la compañía.

  Ejemplos con martes 09:00 (entrega el mismo día del evento salvo que se diga):

  | Fecha base | Momento de congelación |
  |---|---|
  | Sábado 20 | Martes 16, 09:00 |
  | Viernes 19 | Martes 16, 09:00 |
  | Domingo 21 | Martes 16, 09:00 |
  | Miércoles 17 | Martes 16, 09:00 |
  | Martes 16 | Martes 9, 09:00 |
  | Lunes 15 | Martes 9, 09:00 |
  | Evento sábado 20 con entrega lunes 15 | Martes 9, 09:00 |

  Con hora 00:00, un evento el martes 16 se congela el martes 9 a las 00:00. Los cambios de horario de
  verano e invierno se resuelven en hora local.
- **Pedido congelado**: se cumplen las cinco condiciones:
  - pedido principal;
  - la compañía tiene la congelación activa;
  - la hora actual es igual o posterior a `enteza_congelado_desde`;
  - la hora actual es anterior a `rental_return_date`;
  - no está desbloqueado (AC8).

  **Las ampliaciones no se congelan**: son la vía para los cambios tardíos. Los presupuestos y los pedidos
  de faltas tampoco.
- **Cambios de material**:
  - crear, borrar o cambiar `product_id`, `product_uom_qty` o `product_uom_id` en una línea que no sea
    sección ni nota;
  - cambiar en el pedido `partner_id`, `rental_start_date`, `rental_return_date`, `event_date`,
    `warehouse_id`, `partner_shipping_id` o `company_id` (los **siete campos de cabecera**). Cuenta también el
    valor que Odoo recalcula al escribir otro campo (por ejemplo, la dirección de entrega al cambiar el
    cliente);
  - cancelar el pedido.

  **No son cambios de material**:
  - precios, descuentos, notas, el historial, la facturación y los cobros;
  - la recogida y la devolución (`qty_delivered`, `qty_returned`, `qty_lost`) y «Registrar faltas»;
  - los campos calculados;
  - **las líneas que crea Odoo sin que lo pida el usuario**: la línea de retraso por devolución tardía del
    alquiler y la línea que `sale_stock` añade al validar un albarán con un artículo que no estaba en el
    pedido. La arquitectura identifica las dos sin `sudo()` genérico.
- **Superusuario**: solo se salta la comprobación el usuario del sistema (`env.uid == SUPERUSER_ID`, el
  `__system__`): instalación, actualización y crones que corren con ese usuario. **`sudo()` no exime**: una
  escritura con `sudo()` hecha en nombre de un usuario normal se comprueba igual. Ningún otro usuario se salta
  la comprobación: tampoco el administrador, el usuario de API de la herramienta externa ni los crones que
  corren con otro usuario. Las pruebas [T] de bloqueo se ejecutan con `with_user` de un usuario normal.

## Acceptance Criteria

Verificación: **[E]** estática, posible ya · **[T]** prueba de Odoo escrita, no ejecutable hoy · **[P]**
pendiente de copia de pruebas.

### Congelación
- [ ] AC1: [T] `enteza_congelado_desde` cumple todas las filas de la tabla de ejemplos con martes 09:00 y el
  caso de hora 00:00. Se recalcula al cambiar `event_date`, `rental_start_date`, los ajustes de la compañía o
  la zona horaria de su contacto.
- [ ] AC2: [T][P] En un pedido congelado **nadie** (comerciales, administrador, usuario de API, y también el
  Responsable logístico sin desbloquear antes) puede hacer un cambio de material, ni desde la pantalla ni por
  RPC/JSON-2, ni con `sudo()` desde otro módulo en su nombre. Recibe un error que dice desde cuándo está
  congelado y que hay que crear una ampliación. Si una misma llamada mezcla cambios de material y otros, se
  rechaza entera y no se guarda nada.
- [ ] AC3: [T][P] En un pedido congelado sí funcionan, igual que sin congelación: los cambios que no son de
  material, la recogida y la devolución nativas (incluida la línea de retraso), la validación de albaranes
  (incluida la línea que añade `sale_stock`), «Registrar faltas» de `rental_custom`, la facturación y el
  registro de lavado del spec 009.
- [ ] AC4: [T] A partir de `rental_return_date` el pedido deja de estar congelado y vuelve a admitir cambios
  de material, también si el material todavía no ha vuelto (devolución tardía; es intencionado).
- [ ] AC5: [T] Con `enteza_congelacion_activa` desactivada nada se congela y todo se comporta como antes de
  instalar. Tras instalar o actualizar, la congelación está desactivada en todas las compañías. La instalación
  solo calcula `enteza_congelado_desde` en los pedidos existentes: no escribe ningún otro campo.
- [ ] AC6: [T] Los presupuestos (`draft`, `sent`), los pedidos de faltas y las ampliaciones no se congelan
  nunca. Un pedido que se confirma después de su momento de congelación queda congelado al confirmarse
  (comportamiento intencionado: los cambios van como ampliación).
- [ ] AC7: [T][P] El formulario del pedido muestra un aviso con la fecha de congelación si está congelado, y
  desde cuándo lo estará si todavía no lo está. Con la congelación desactivada, en presupuestos, pedidos de
  faltas y ampliaciones, no muestra nada. La lista de pedidos tiene el filtro «Congelados», que devuelve
  exactamente los pedidos que cumplen la definición, sin los desbloqueados.

### Excepción del Responsable
- [ ] AC8: [T][P] El Responsable logístico **desbloquea** un pedido congelado con un asistente que pide un
  motivo obligatorio (ni vacío ni solo espacios). Mientras está desbloqueado admite cambios de material de
  cualquier usuario con permiso para editar el pedido. Solo se puede desbloquear un pedido que está
  congelado.
- [ ] AC9: [T][P] El Responsable puede **volver a congelar** un pedido desbloqueado; si no lo hace, sigue
  desbloqueado hasta su `rental_return_date`. Desbloquear y volver a congelar dejan un mensaje en el
  historial del pedido con usuario, hora y motivo. Mientras está desbloqueado, el historial registra el alta,
  la baja y el cambio de producto, cantidad y unidad de cada línea, y los cambios de los siete campos de
  cabecera de la definición.
- [ ] AC10: [T] Desbloquear y volver a congelar exigen los grupos «Logística: Responsable» **y**
  «Ventas: Usuario» (`sales_team.group_sale_salesman`), y que el pedido sea de una de las compañías del
  usuario. Sin ellos, el servidor deniega el acceso, también por RPC con el id: un comercial, un Puesto de
  almacén, o un Responsable de Stileum sobre un pedido de Vimaple. Basta la compañía: los almacenes asignados
  del spec 009 (`enteza_warehouse_ids`) no limitan al Responsable. No se usa `sudo()`.

### Ampliaciones
- [ ] AC11: [T][P] «Crear ampliación» aparece en los pedidos principales (congelados o no) para los usuarios de
  `sales_team.group_sale_salesman`. No aparece en presupuestos, pedidos de faltas ni ampliaciones. Un usuario
  sin ese grupo no ve el botón y, por RPC, recibe acceso denegado.
- [ ] AC12: [T][P] «Crear ampliación» crea un presupuesto de alquiler (`is_rental_order=True`) sin líneas.
  Copia del principal:
  - el cliente, la dirección de factura y la de entrega;
  - la compañía, el almacén, la tarifa, la posición fiscal y el plazo de pago;
  - `rental_start_date`, `rental_return_date` y `event_date`;
  - el comercial y el equipo de ventas.

  Además, `origin` = nombre del principal y `enteza_pedido_principal_id` = el principal. Abre su formulario.
  No toca precios: el recargo lo pone el comercial a mano.
- [ ] AC13: [T][P] Desde el principal, un botón «Ampliaciones (n)» abre sus ampliaciones. En la ampliación se
  ve el enlace a su principal. Al crearse la ampliación, los dos pedidos dejan un mensaje en el historial.
- [ ] AC14: [T] En una ampliación no se pueden cambiar los siete campos de cabecera: vienen del principal. No se
  puede confirmar una ampliación si alguno no coincide con el principal o si el principal no está confirmado;
  el error dice qué campo falla.
- [ ] AC15: [T] Si un principal tiene ampliaciones confirmadas, no se pueden cambiar en él los siete campos de
  cabecera (ni siquiera desbloqueado) ni cancelarlo. El error lista las ampliaciones que hay que cancelar antes.
  Si solo tiene ampliaciones en presupuesto, al cambiar esos campos en el principal se actualizan también en
  ellas, en la misma operación y con el mismo usuario.
- [ ] AC16: [T] `enteza_pedido_principal_id` solo admite un pedido principal de la misma compañía y del mismo
  cliente comercial (`commercial_partner_id`). No admite una ampliación, el propio pedido ni un pedido que ya
  tenga ampliaciones. No se puede cambiar una vez confirmada la ampliación. Ni él ni el desbloqueo se copian
  al duplicar un pedido: duplicar una ampliación da un pedido normal y duplicar un congelado da un presupuesto
  sin congelar.

### Albarán único
- [ ] AC17: [T][P] Con las transferencias de alquiler activas, al confirmar una ampliación sus movimientos de
  salida entran en el albarán de salida pendiente del principal (no hecho ni cancelado; si hay varios, el
  primero según el orden nativo de `stock.picking`), en cada paso de la entrega, **aunque esté impreso**.
  Cada movimiento conserva su `sale_line_id`. Al validar, `qty_delivered` sube en la línea de cada pedido por
  su cantidad. No se crea un segundo albarán ni se pierde ningún movimiento, tampoco si se confirman dos
  ampliaciones seguidas.
- [ ] AC18: [T][P] La excepción «aunque esté impreso» vale **solo para los movimientos de una ampliación**. Los
  demás (una línea añadida a un principal desbloqueado, la línea que añade `sale_stock`, cualquier otro
  pedido) siguen la regla nativa: si el albarán está impreso, van a uno nuevo. Hay una prueba de cada caso.
- [ ] AC19: [T][P] Si se añaden movimientos de una ampliación a un albarán ya impreso, o se quitan al cancelarla
  (AC22), el albarán queda marcado «Ampliado: volver a imprimir» (visible en el formulario y en la lista), y el
  albarán y los dos pedidos reciben un mensaje en el historial. La marca se quita al imprimir de nuevo el
  albarán con su informe estándar. Vale para la salida y para la devolución.
- [ ] AC20: [T][P] La devolución de la ampliación entra en el albarán de devolución del principal con la misma
  regla, y al validarlo `qty_returned` sube en cada pedido por lo suyo. Con material de más de un pedido en el
  albarán de devolución, el camino de las faltas es este: validar el albarán sin dejar pendiente y después
  «Registrar faltas» en cada pedido. «Facturar las Faltas» sobre ese albarán da un error que dice exactamente
  eso.
- [ ] AC21: [T][P] Si el principal ya no tiene ningún albarán pendiente de ese paso (todo hecho o cancelado), la
  ampliación tiene su propio albarán. Los dos pedidos reciben el mensaje «Material de ampliación en albarán
  aparte».
- [ ] AC22: [T][P] Cancelar una ampliación confirmada quita del albarán común sus movimientos no hechos, sin
  tocar los del principal. Si alguno ya está hecho, la cancelación sigue las reglas estándar de Odoo.
- [ ] AC23: [T][P] En los informes del spec 009 («Hoja por zona», «Consolidación por evento», «Devolución»), el
  material de la ampliación sale en filas propias, rotuladas «Ampliación <nombre>», debajo de las de su
  principal. La «Devolución» sacada desde el principal incluye las filas de sus ampliaciones confirmadas. Es un
  cambio deliberado del desglose aprobado en el spec 009.
- [ ] AC24: [T] Con las transferencias de alquiler desactivadas (estado actual de `enteza`), la congelación y
  las ampliaciones funcionan; el albarán único no hace nada porque no hay albaranes.

### Instalación y alcance
- [ ] AC25: [E] El módulo no crea ni modifica ubicaciones, reglas, tipos de operación ni existencias, y no activa
  las transferencias de alquiler. No añade llamadas `sudo()` propias para escribir: las escrituras en el
  albarán (marca y mensaje de AC19) ocurren dentro del proceso nativo que crea los movimientos, con el
  contexto que ya trae. No hay rutas públicas.
- [ ] AC26: [E] La comprobación de congelación está en el servidor (`create`, `write` y `unlink` de las líneas,
  `write` del pedido y la cancelación), no solo en la vista.

## Constraints

- Mismas restricciones de entorno que el spec 009: `enteza` es producción, no hay copia de pruebas y nada se
  instala ni se ejecuta contra ella. Los [T] se escriben y se validan por sintaxis, y se entregan **no
  ejecutados**. Los [P] quedan pendientes de la copia.
- El código de alquiler de Enterprise 18 se toma como válido para la 19 (decisión del usuario), **salvo la capa
  de stock**: en la 19 los albaranes se agrupan por `stock.reference`. Esa parte se diseña sobre Community 19
  leída literalmente.
- No se calcula ningún recargo ni se toca ningún precio.
- La herramienta externa de pedidos no crea ampliaciones. Sus escrituras sobre pedidos congelados reciben el
  mismo error que la pantalla (AC2).
- Textos en castellano, sin traducciones. Prefijo `enteza_`, ficheros < 500 líneas, funciones < 50.
  Documentación OCA en `readme/`.
- Fuera de alcance: calcular el recargo; ampliaciones desde la herramienta externa; facturar principal y
  ampliación en una sola factura; congelar por otros criterios (franjas, familias); volver a congelar
  automáticamente un pedido desbloqueado.

## Target Odoo Version

Odoo 19.0 Enterprise (`enteza`). Compañías: Vimaple (SEV) y Stileum (JER).
