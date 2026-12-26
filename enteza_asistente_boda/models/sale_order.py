"""Entrada al asistente desde el pedido y protección del cobro por plaza (spec 008, AC1, AC17,
AC17b, AC19, AC21 y AC23; arquitectura §5.3).
"""
from odoo import api, fields, models

COBRO = [('plaza', 'Precio por plaza'), ('material', 'Material incluido en la plaza')]


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # Solo usuarios internos: el portal lee su pedido y no debe ver nada del asistente (spec 015).
    enteza_boda_asistente_ids = fields.One2many('enteza.boda.asistente', 'order_id',
                                                'Asistentes de boda', groups='base.group_user')
    enteza_boda_visible = fields.Boolean(compute='_compute_enteza_boda_visible',
                                         groups='base.group_user')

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

    def _recompute_prices(self):
        """«Actualizar precios» pone el descuento a 0 por asignación directa: las líneas del cobro
        por plaza recuperan el suyo. El precio del material sigue a la tarifa (informativo)."""
        marcadas = self.order_line.filtered('enteza_boda_cobro')
        descuentos = {linea: linea.discount for linea in marcadas}
        result = super()._recompute_prices()
        for linea, descuento in descuentos.items():
            if linea.discount != descuento:
                linea.discount = descuento
        return result


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    enteza_boda_asistente_id = fields.Many2one(
        'enteza.boda.asistente', 'Creada por el asistente', copy=False, index=True,
        ondelete='set null', readonly=True)
    enteza_boda_cobro = fields.Selection(
        COBRO, 'Cobro del asistente de boda', copy=False, readonly=True,
        help='Solo la escribe el asistente con cobro por plaza. Las líneas marcadas conservan '
             'su descuento, y la de precio por plaza su precio.')
    enteza_boda_huella = fields.Char(
        copy=False, readonly=True,
        help='«cantidad|precio|descuento» al terminar la última pasada del asistente (AC20).')

    def _compute_price_unit(self):
        return super(SaleOrderLine, self.filtered(
            lambda l: l.enteza_boda_cobro != 'plaza'))._compute_price_unit()

    def _compute_discount(self):
        return super(SaleOrderLine, self.filtered(
            lambda l: not l.enteza_boda_cobro))._compute_discount()

    def _enteza_huella_actual(self):
        self.ensure_one()
        return '%s|%s|%s' % (self.product_uom_qty, self.price_unit, self.discount)
