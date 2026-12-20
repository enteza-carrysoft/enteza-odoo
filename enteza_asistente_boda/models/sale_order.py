"""Entrada al asistente desde el pedido (spec 008, AC1, AC21 y AC23).

La protección del cobro por plaza (marca `enteza_boda_cobro` y las tres sobrescrituras) llega
con la fase D4.
"""
from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    enteza_boda_asistente_ids = fields.One2many('enteza.boda.asistente', 'order_id',
                                                'Asistentes de boda')
    enteza_boda_visible = fields.Boolean(compute='_compute_enteza_boda_visible')

    @api.depends('is_rental_order', 'state', 'rental_order_id', 'company_id')
    def _compute_enteza_boda_visible(self):
        con_ajustes = set(self.env['enteza.boda.ajustes'].search([]).company_id.ids)
        for order in self:
            order.enteza_boda_visible = bool(
                order.is_rental_order and order.state in ('draft', 'sent')
                and not order.rental_order_id and order.company_id.id in con_ajustes)

    def action_enteza_asistente_boda(self):
        """Abre el último asistente del pedido o uno nuevo. P1 se relee siempre del pedido."""
        self.ensure_one()
        self.check_access('write')
        self.env['enteza.boda.ajustes']._de_compania(self.company_id)
        asistente = self.enteza_boda_asistente_ids.sorted('id')[-1:]
        if asistente:
            asistente._cargar_desde_pedido()
        else:
            asistente = self.env['enteza.boda.asistente'].create({'order_id': self.id})
        asistente.paso = 'p1'
        return asistente._accion_reabrir()


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    enteza_boda_asistente_id = fields.Many2one(
        'enteza.boda.asistente', 'Creada por el asistente', copy=False, index=True,
        ondelete='set null', readonly=True)
