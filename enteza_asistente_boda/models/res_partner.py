"""Precio por plaza acordado con cada cliente, por compañía (spec 008, AC18)."""
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # company_dependent: Vimaple y Stileum acuerdan cada una su precio (AC18). En la ficha solo
    # lo ve el responsable (groups en la vista); a nivel de modelo no se protege porque el
    # asistente lo lee para el comercial (lo acepta la spec).
    enteza_precio_plaza = fields.Float(
        'Precio por plaza acordado', company_dependent=True, digits='Product Price',
        help='Precio que paga este cliente por cada plaza en los pedidos de boda de esta '
             'compañía. Lo propone el asistente de boda.')
