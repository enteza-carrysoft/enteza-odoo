"""Albarán único de principal y ampliaciones (spec 010, AC17-AC22)."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from .enteza_marcas import CLAVE_VALIDACION, MARCA_VALIDACION


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    enteza_reimprimir = fields.Boolean(
        string="Ampliado: volver a imprimir", copy=False, readonly=True, prefetch=False,
        help="Se ha añadido o quitado material de una ampliación después de imprimir el "
             "albarán. La marca se quita al imprimirlo de nuevo.")

    @api.depends('move_ids.sale_line_id.order_id.enteza_pedido_principal_id')
    def _compute_sale_id(self):
        """El albarán compartido es del principal, no del pedido que toque primero.

        `sale_stock` toma el primer pedido de los movimientos (depende del orden), y
        `sale.order._action_cancel` cancela enteros sus `picking_ids`: sin esto, cancelar la
        ampliación podría cancelar el albarán del principal (AC22).
        """
        res = super()._compute_sale_id()
        for albaran in self:
            pedidos = albaran.move_ids.sale_line_id.order_id
            principales = pedidos.filtered(lambda p: not p.enteza_pedido_principal_id)
            if (len(pedidos) > 1 and len(principales) == 1
                    and all(p == principales or p.enteza_pedido_principal_id == principales
                            for p in pedidos)):
                albaran.sale_id = principales
        return res

    def do_print_picking(self):
        """Imprimir de nuevo el albarán quita la marca «volver a imprimir» (AC19, D8)."""
        self.filtered('enteza_reimprimir').write({'enteza_reimprimir': False})
        return super().do_print_picking()

    def _action_done(self, *args, **kwargs):
        """Marca de la línea que `sale_stock` añade al validar un artículo de más (AC3)."""
        return super(StockPicking, self.with_context(
            **{CLAVE_VALIDACION: MARCA_VALIDACION}))._action_done(*args, **kwargs)

    def _create_missing_sale_order(self):
        """AC20: «Facturar las Faltas» no sirve en un albarán con material de varios pedidos."""
        pedidos = self.move_ids.sale_line_id.order_id
        if len(pedidos) > 1:
            raise UserError(self.env._(
                "Este albarán tiene material de varios pedidos (%(pedidos)s). Valídalo sin dejar "
                "nada pendiente y registra después las faltas con «Registrar faltas» en cada "
                "pedido.", pedidos=', '.join(pedidos.mapped('name'))))
        return super()._create_missing_sale_order()
