from odoo import models
from odoo.exceptions import UserError

GRUPO_ALBARANES = 'sale_stock_renting.group_rental_stock_picking'
GRUPO_PUESTO = 'enteza_logistica.group_logistica_puesto'


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _enteza_cumple_lavado(self, hecho=False):
        """¿Este movimiento genera un registro de lavado? (condiciones de AC7)

        `hecho=False`: antes de validar (estado no hecho ni cancelado); `hecho=True`: ya hecho.
        """
        self.ensure_one()
        if not self.env.user.has_group(GRUPO_ALBARANES):
            return False  # la misma comprobación que el nativo para subir `qty_returned`
        if hecho:
            if self.state != 'done':
                return False
        elif self.state in ('done', 'cancel'):
            return False
        linea = self.sale_line_id
        rental_loc = self.company_id.rental_loc_id
        producto = self.product_id
        return bool(
            self.picking_id and rental_loc and self.location_id == rental_loc
            and linea.is_rental and producto == linea.product_id
            and producto.type == 'consu' and producto.rent_ok
            and producto.categ_id.enteza_lavado_tipo_efectivo not in (False, 'ninguno'))

    def _enteza_candidatos_lavado(self):
        return self.filtered(lambda m: m._enteza_cumple_lavado(hecho=False))

    def _enteza_vals_lavado(self):
        """Valores del registro de lavado de un movimiento hecho."""
        self.ensure_one()
        linea = self.sale_line_id
        pedido = linea.order_id
        producto = self.product_id
        categoria = producto.categ_id
        cantidad = self.product_uom._compute_quantity(
            self.quantity, linea.product_uom_id, rounding_method='HALF-UP')
        liberacion = pedido.company_id._enteza_fecha_liberacion(
            self.date, categoria.enteza_horas_minimas_efectivas)
        nave = self.env['enteza.logistica.nave']._enteza_nave_para(producto, pedido.warehouse_id)
        return {
            'company_id': pedido.company_id.id,
            'warehouse_id': pedido.warehouse_id.id,
            'sale_line_id': linea.id,
            'product_id': producto.id,
            'nave_id': nave.id,
            'tipo_lavado': categoria.enteza_lavado_tipo_efectivo,
            'cantidad': cantidad,
            'fecha_devolucion': self.date,
            'fecha_liberacion_original': liberacion,
            'fecha_liberacion': liberacion,
            'move_id': self.id,
        }

    def _action_done(self, cancel_backorder=False):
        candidatos = self._enteza_candidatos_lavado()  # ANTES de super: solo no hechos
        if candidatos and not self.env.user.has_group(GRUPO_PUESTO):
            nombres = candidatos.product_id.mapped('display_name')
            articulos = ', '.join(nombres[:5]) + ('…' if len(nombres) > 5 else '')
            raise UserError(self.env._(
                "Para validar la devolución de %(articulos)s hace falta el grupo «Logística: "
                "Puesto de almacén»: este material pasa a lavado y queda retenido hasta su "
                "fecha de liberación. Pide a un responsable que te asigne el grupo o que "
                "valide él la devolución.", articulos=articulos))
        res = super()._action_done(cancel_backorder=cancel_backorder)  # sube qty_returned
        hechos = candidatos.exists().filtered(lambda m: m.state == 'done')
        vals = [m._enteza_vals_lavado() for m in hechos]
        vals = [v for v in vals if v['cantidad'] > 0]
        if vals:
            self.env['enteza.logistica.lavado'].create(vals)  # sin privilegios: ACL del Puesto
        return res
