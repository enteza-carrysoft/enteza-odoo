"""Filas de mesas del banquete del asistente (spec 008, P5.1 y P5.4; AC5, AC7 y AC8b)."""
import math

from odoo import api, fields, models

from ..tools.medidas import normalizar_medida


class AsistenteMesa(models.Model):
    _name = 'enteza.boda.asistente.mesa'
    _description = 'Asistente de boda: fila de mesas del banquete'
    _order = 'sequence, id'

    asistente_id = fields.Many2one('enteza.boda.asistente', required=True, ondelete='cascade',
                                   index=True)
    company_id = fields.Many2one(related='asistente_id.company_id')
    sequence = fields.Integer(default=10)
    formato_id = fields.Many2one('enteza.boda.formato.mesa', 'Formato')
    comensales = fields.Integer('Comensales por mesa')
    plazas = fields.Integer('Plazas')
    presidencial = fields.Boolean('Presidencial')
    numero = fields.Integer('Mesas', compute='_compute_numero', store=True, readonly=False)
    sin_mantel = fields.Boolean(related='formato_id.sin_mantel')
    mantel_id = fields.Many2one('product.product', 'Mantel')
    muleton_id = fields.Many2one('product.product', 'Muletón')
    mantel_dominio_ids = fields.Many2many('product.product', compute='_compute_dominios')
    mantel_orden_ids = fields.Json(compute='_compute_dominios')
    muleton_dominio_ids = fields.Many2many('product.product', compute='_compute_dominios')

    @api.depends('plazas', 'comensales')
    def _compute_numero(self):
        for fila in self:
            fila.numero = (math.ceil(fila.plazas / fila.comensales)
                           if fila.plazas > 0 and fila.comensales > 0 else 0)

    @api.depends('formato_id', 'asistente_id.color_filtro', 'asistente_id.company_id')
    def _compute_dominios(self):
        for fila in self:
            asistente = fila.asistente_id
            manteles = asistente._manteles_de(fila.formato_id) if asistente else fila.mantel_id
            fila.mantel_dominio_ids = manteles
            fila.mantel_orden_ids = asistente._ordenar_por_uso(manteles) if asistente else []
            fila.muleton_dominio_ids = fila.formato_id.muleton_ids.product_id

    @api.onchange('formato_id')
    def _onchange_formato_id(self):
        """AC7: comensales del formato, mantel fuera si su medida no encaja, primer muletón."""
        self.comensales = self.formato_id.comensales
        self._ajustar_al_formato()

    def _ajustar_al_formato(self):
        """También al salir del paso, en el servidor (AC7). Solo cuenta la medida: el filtro de
        color no borra un mantel ya elegido."""
        for fila in self:
            formato = fila.formato_id
            medidas = set(formato.medida_ids.mapped('medida'))
            if fila.mantel_id and (formato.sin_mantel
                                   or normalizar_medida(fila.mantel_id.name) not in medidas):
                fila.mantel_id = False
            muletones = formato.muleton_ids.product_id
            if not fila.muleton_id or fila.muleton_id not in muletones:
                fila.muleton_id = muletones[:1]
