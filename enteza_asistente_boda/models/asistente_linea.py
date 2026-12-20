"""Líneas de la propuesta del asistente: el resumen editable (spec 008, AC13-AC15 y AC20).

La fase D2 define los campos; el cálculo y la disponibilidad los rellena la fase D3.
"""
from odoo import api, fields, models
from odoo.tools import float_compare, float_round

from .config import MOMENTOS, dominio_material

ORDEN_MOMENTO = {clave: orden for orden, (clave, _nombre) in enumerate(MOMENTOS, start=1)}


class AsistenteLinea(models.Model):
    _name = 'enteza.boda.asistente.linea'
    _description = 'Asistente de boda: línea de la propuesta'
    _order = 'momento_orden, sequence, id'

    asistente_id = fields.Many2one('enteza.boda.asistente', required=True, ondelete='cascade',
                                   index=True)
    momento = fields.Selection(MOMENTOS, required=True)
    momento_orden = fields.Integer(compute='_compute_momento_orden', store=True)
    sequence = fields.Integer(default=10)
    product_id = fields.Many2one('product.product', 'Artículo', required=True,
                                 domain=lambda self: dominio_material(self.env))
    product_origen_id = fields.Many2one('product.product', 'Artículo propuesto', readonly=True)
    product_uom_qty = fields.Float('Cantidad', digits='Product Unit')
    envase = fields.Integer('Envase', compute='_compute_envases')
    envases = fields.Float('Envases', compute='_compute_envases', digits=(16, 2))
    no_multiplo = fields.Boolean('No es múltiplo del envase', compute='_compute_envases',
                                 help='Cantidad editada a mano que no llena envases enteros '
                                      '(AC15, como en la spec 007).')
    categ_origen_id = fields.Many2one(related='product_origen_id.categ_id')
    company_id = fields.Many2one(related='asistente_id.company_id')
    uom_unidad_id = fields.Many2one('uom.uom', compute='_compute_uom_unidad_id')
    disponible = fields.Float('Disponible', readonly=True, digits='Product Unit')
    prestable = fields.Float('Prestable', readonly=True, digits='Product Unit')
    falta = fields.Float('Falta', readonly=True, digits='Product Unit')
    sin_control = fields.Boolean('Sin control de stock', readonly=True)
    estado = fields.Selection([('ok', 'Hay'), ('falta', 'Falta')], compute='_compute_estado')
    linea_existente_id = fields.Many2one('sale.order.line', 'Ya en el pedido', readonly=True)
    accion_existente = fields.Selection(
        [('dejar', 'Dejar la del pedido'), ('sumar', 'Sumar'), ('sustituir', 'Sustituir')],
        'Si ya está en el pedido', default='dejar', required=True)
    origen = fields.Char('De dónde sale', readonly=True)

    @api.depends('momento')
    def _compute_momento_orden(self):
        for linea in self:
            linea.momento_orden = ORDEN_MOMENTO.get(linea.momento, 99)

    @api.depends('product_id', 'product_uom_qty')
    def _compute_envases(self):
        for linea in self:
            envase = linea.product_id and linea.product_id._enteza_envase_uom()
            tamano = int(envase.relative_factor) if envase else 1
            linea.envase = tamano
            linea.envases = linea.product_uom_qty / tamano if tamano else 0.0
            resto = float_round(linea.envases, precision_digits=6) % 1
            linea.no_multiplo = tamano > 1 and float_compare(resto, 0.0, precision_digits=6) != 0

    def _compute_uom_unidad_id(self):
        self.uom_unidad_id = self.env.ref('uom.product_uom_unit')

    @api.depends('falta', 'sin_control')
    def _compute_estado(self):
        for linea in self:
            hay_falta = not linea.sin_control and float_compare(
                linea.falta, 0.0, precision_digits=2) > 0
            linea.estado = 'falta' if hay_falta else 'ok'
