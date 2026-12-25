"""Tipos de evento (spec 014, AC7 y AC10). Solo los gestiona el responsable de ventas."""
from odoo import api, fields, models
from odoo.exceptions import UserError


class EntezaTipoEvento(models.Model):
    _name = 'enteza.tipo.evento'
    _description = 'Tipo de evento'
    _order = 'sequence, name, id'

    name = fields.Char(string="Nombre", required=True)
    sequence = fields.Integer(string="Orden", default=10)
    active = fields.Boolean(string="Activo", default=True)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_usado(self):
        # sudo: hay que contar pedidos de todas las compañías y estados
        if self.env['sale.order'].sudo().search_count(
                [('enteza_tipo_evento_id', 'in', self.ids)], limit=1):
            raise UserError(self.env._(
                "No se puede borrar un tipo de evento usado en algún pedido. Archívalo."))
