"""Ajustes del asistente de boda: un registro por compañía (spec 008, AC22 y AC23)."""
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .config import dominio_material

MARGENES = [('0', '0 %'), ('5', '5 %'), ('10', '10 %'), ('15', '15 %')]


class Ajustes(models.Model):
    _name = 'enteza.boda.ajustes'
    _description = 'Asistente de boda: ajustes de la compañía'
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', 'Compañía', required=True,
                                 default=lambda self: self.env.company)
    servilleta_defecto_id = fields.Many2one(
        'product.product', 'Servilleta por defecto',
        domain=lambda self: dominio_material(self.env),
        help='Se propone si el mantel no tiene servilleta a juego.')
    servilleta_coctel_id = fields.Many2one(
        'product.product', 'Servilleta de cóctel', domain=lambda self: dominio_material(self.env))
    servilleta_coctel_factor = fields.Float('Servilletas de cóctel por plaza', default=1.0,
                                            digits=(16, 3))
    producto_plaza_id = fields.Many2one(
        'product.product', 'Artículo de precio por plaza',
        help='Servicio que lleva el precio por plaza en el cobro por plaza.')
    margen_defecto = fields.Selection(MARGENES, 'Margen por defecto', required=True,
                                      default='10')
    duracion_corta = fields.Float('Factor de barra corta', default=0.7, digits=(16, 2))
    duracion_larga = fields.Float('Factor de barra larga', default=1.3, digits=(16, 2))
    plazas_por_camarero = fields.Integer('Plazas por camarero', default=10)
    colores = fields.Char(
        'Colores', help='Palabras de color separadas por comas. Sirven para filtrar los manteles '
                        'y para casar la servilleta con el mantel.')

    _compania_unica = models.Constraint('UNIQUE (company_id)',
                                        'Cada compañía tiene un solo registro de ajustes.')

    @api.constrains('servilleta_coctel_factor', 'duracion_corta', 'duracion_larga',
                    'plazas_por_camarero')
    def _check_positivos(self):
        for ajustes in self:
            if min(ajustes.servilleta_coctel_factor, ajustes.duracion_corta,
                   ajustes.duracion_larga, ajustes.plazas_por_camarero) <= 0:
                raise ValidationError(self.env._(
                    'Los factores y las plazas por camarero deben ser más de cero.'))

    @api.model
    def _de_compania(self, company):
        """Los ajustes de `company`. AC23: una compañía sin ajustes no puede usar el asistente."""
        ajustes = self.search([('company_id', '=', company.id)], limit=1)
        if not ajustes:
            raise UserError(self.env._(
                'La compañía %(compania)s no tiene ajustes del asistente de boda; pide a un '
                'responsable que los cree.', compania=company.name))
        return ajustes

    def _lista_colores(self):
        """Conjunto de colores en mayúsculas, para `tools.medidas`."""
        self.ensure_one()
        return {c.strip().upper() for c in (self.colores or '').split(',') if c.strip()}
