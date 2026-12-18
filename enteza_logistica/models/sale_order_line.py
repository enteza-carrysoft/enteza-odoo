"""Lavado en el motor de disponibilidad de alquiler.

Algoritmo del barrido (`_get_rented_quantities`)
-----------------------------------------------
El motor nativo (`sale_stock_renting`) construye, por línea, un mapa `{fecha: delta}`: suma la
cantidad en `reservation_begin` y la resta en `return_date`; después lo recorre ordenado y la
mayor suma acumulada dentro del intervalo es lo no disponible. Este módulo añade, siempre tras
llamar a `super()`:

1. **Proyección de lo pendiente** (lo que aún no ha vuelto): se retiene de `return_date` a
   `enteza_liberacion_proyectada` (+pendiente en `return_date`, -pendiente en la liberación).
2. **Registros abiertos** (lo devuelto y aún sin lavar): se retienen desde `inicio` hasta su
   `fecha_liberacion`, con `inicio = min(return_date, ahora)`:
   * devolución normal o tardía (`return_date <= ahora`): el nativo deja de contar en
     `return_date`; el registro continúa desde ahí;
   * devolución temprana (`return_date > ahora`): el nativo resta `qty_returned` en `ahora` y lo
     devuelve a la cuenta en `return_date`; el registro suma en `ahora`, así que entre `ahora`
     y `return_date` la parte devuelta cuenta UNA vez (la del registro) y nunca antes de hoy.
   * si `fecha_liberacion <= inicio` no aporta nada (ya libre, o ya cubierto por el nativo).

`qty_returned` ya incluye lo terminado, lo liberado y las faltas (`qty_lost`): nada de eso se
vuelve a añadir. En el instante exacto `fecha_liberacion` el material ya está libre: el `-cantidad`
va en esa clave y el barrido nativo la suma en la misma clave.

El valor almacenado NO depende de `now`, por eso no hace falta cron: el paso del tiempo lo
resuelven la búsqueda (`enteza_liberacion_hasta > from_date`) y el barrido.
Todo va en la unidad de la línea, como el nativo.
"""
from collections import defaultdict

from odoo import api, fields, models
from odoo.fields import Domain
from odoo.tools import float_compare


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    enteza_lavado_ids = fields.One2many(
        'enteza.logistica.lavado', 'sale_line_id', string="Registros de lavado",
        groups='enteza_logistica.group_logistica_puesto')  # solo para dependencias
    enteza_liberacion_proyectada = fields.Datetime(
        string="Liberación proyectada", compute='_compute_enteza_liberacion', store=True)
    # Sin `groups`: lo busca cualquier usuario dentro del motor de disponibilidad.
    enteza_liberacion_hasta = fields.Datetime(
        string="Retenida hasta", compute='_compute_enteza_liberacion', store=True,
        index='btree_not_null')

    @api.depends(
        'is_rental', 'product_uom_qty', 'qty_returned', 'product_uom_id',
        'product_id.type', 'product_id.rent_ok',
        'product_id.categ_id.enteza_lavado_tipo_efectivo',
        'product_id.categ_id.enteza_horas_minimas_efectivas',
        'order_id.rental_return_date',
        'order_id.company_id.enteza_dia_liberacion',
        'order_id.company_id.enteza_hora_liberacion',
        'order_id.company_id.partner_id.tz',
        'enteza_lavado_ids.estado', 'enteza_lavado_ids.fecha_liberacion')
    def _compute_enteza_liberacion(self):
        for line in self:
            producto = line.product_id
            categoria = producto.categ_id
            proyectada = False
            retiene = (
                line.is_rental and producto.type == 'consu' and producto.rent_ok
                and categoria.enteza_lavado_tipo_efectivo not in (False, 'ninguno'))
            if retiene and line.return_date:
                rounding = line.product_uom_id.rounding or 0.01
                if float_compare(line.product_uom_qty, line.qty_returned,
                                 precision_rounding=rounding) > 0:
                    proyectada = line.order_id.company_id._enteza_fecha_liberacion(
                        line.return_date, categoria.enteza_horas_minimas_efectivas)
            abiertas = line.enteza_lavado_ids.filtered(lambda r: r.estado == 'abierto')
            candidatas = [f for f in [proyectada] + abiertas.mapped('fecha_liberacion') if f]
            line.enteza_liberacion_proyectada = proyectada
            line.enteza_liberacion_hasta = max(candidatas) if candidatas else False

    def _enteza_registros_abiertos(self):
        """`{line_id: [(cantidad, fecha_liberacion)]}` de los registros abiertos.

        Lectura privilegiada (AC5): la disponibilidad no puede depender de las reglas del
        usuario. Acotada a producto, compañía, almacén y líneas; devuelve valores, no registros.
        """
        # sudo: la cifra de disponibilidad es la misma para cualquier usuario
        filas = self.env['enteza.logistica.lavado'].sudo().search_read([
            ('sale_line_id', 'in', self.ids),
            ('estado', '=', 'abierto'),
            ('product_id', 'in', self.product_id.ids),
            ('company_id', 'in', self.order_id.company_id.ids),
            ('warehouse_id', 'in', self.order_id.warehouse_id.ids),
        ], ['sale_line_id', 'cantidad', 'fecha_liberacion'])
        resultado = defaultdict(list)
        for fila in filas:
            resultado[fila['sale_line_id'][0]].append((fila['cantidad'], fila['fecha_liberacion']))
        return resultado

    def _get_rented_quantities(self, mandatory_dates):
        rented, key_dates = super()._get_rented_quantities(mandatory_dates)
        if not self or 'serial' in self.product_id.mapped('tracking'):
            return rented, key_dates  # números de serie: fuera de alcance
        lineas = self.filtered(lambda l: l.is_rental and l.enteza_liberacion_hasta)
        if not lineas:
            return rented, key_dates
        ahora = fields.Datetime.now()  # mismo reloj que el nativo
        abiertos = lineas._enteza_registros_abiertos()
        for linea in lineas:
            if not linea.return_date:
                continue
            rounding = linea.product_uom_id.rounding or 0.01
            # (1) Proyección de lo pendiente de devolver.
            fin = linea.enteza_liberacion_proyectada
            pendiente = max(linea.product_uom_qty - linea.qty_returned, 0.0)
            if (fin and fin > linea.return_date
                    and float_compare(pendiente, 0.0, precision_rounding=rounding) > 0):
                rented[linea.return_date] += pendiente
                rented[fin] -= pendiente
            # (2) Registros abiertos, desde donde el nativo deja de contarlos.
            inicio = min(linea.return_date, ahora)
            for cantidad, fecha_lib in abiertos.get(linea.id, []):
                if fecha_lib > inicio:
                    rented[inicio] += cantidad
                    rented[fecha_lib] -= cantidad
        return rented, sorted(set(rented) | set(mandatory_dates))

    @api.model
    def _search(self, domain, *args, **kwargs):
        """Gancho de búsqueda única: `dominio OR extra` en la misma consulta SQL.

        Lo activa `product.product._get_active_rental_lines` por contexto. El contexto se limpia
        ANTES del `super()` (regla de recursión del repositorio, convenciones-modulo.md).
        """
        extra = self.env.context.get('enteza_lavado_or_domain')
        if extra:
            domain = Domain(domain) | Domain(extra)
            self = self.with_context(enteza_lavado_or_domain=None)
        return super(SaleOrderLine, self)._search(domain, *args, **kwargs)
