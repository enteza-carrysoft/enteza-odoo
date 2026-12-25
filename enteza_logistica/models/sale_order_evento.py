"""Datos del evento en las ampliaciones (spec 014, AC16).

La ampliación no guarda copia: muestra los datos del principal, no deja cambiar los suyos y no
tiene avisos propios. `CAMPOS_CABECERA` y `CAMPOS_COPIADOS` no cambian a propósito: así estos
datos se editan en un pedido congelado o con ampliaciones confirmadas.
"""
from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.rental_custom.models import enteza_horas

DATOS_EVENTO = ('enteza_lugar_id', 'enteza_tipo_evento_id', 'enteza_hora_evento',
                'enteza_hora_entrega', 'enteza_hora_recogida')
PRINCIPAL = 'enteza_pedido_principal_id.'


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    enteza_principal_lugar_id = fields.Many2one(
        related=PRINCIPAL + 'enteza_lugar_id', string="Lugar del evento (principal)",
        groups='base.group_user')
    enteza_principal_tipo_evento_id = fields.Many2one(
        related=PRINCIPAL + 'enteza_tipo_evento_id', string="Tipo de evento (principal)",
        groups='base.group_user')
    enteza_principal_hora_evento = fields.Char(
        related=PRINCIPAL + 'enteza_hora_evento', string="Hora del evento (principal)")
    enteza_principal_hora_entrega = fields.Char(
        related=PRINCIPAL + 'enteza_hora_entrega', string="Hora de entrega (principal)")
    enteza_principal_hora_recogida = fields.Char(
        related=PRINCIPAL + 'enteza_hora_recogida', string="Hora de recogida (principal)")

    def _enteza_pedido_evento(self):
        self.ensure_one()
        # sudo: quien ve la ampliación puede no ver el pedido principal
        return self.sudo().enteza_pedido_principal_id or super()._enteza_pedido_evento()

    @api.model
    def _enteza_dominio_traspaso(self):
        return super()._enteza_dominio_traspaso() + [('enteza_pedido_principal_id', '=', False)]

    # Los `depends` se suman a los del módulo base.
    @api.depends(PRINCIPAL + 'enteza_lugar_id.name', PRINCIPAL + 'enteza_lugar_id.localidad')
    def _compute_enteza_lugar_evento(self):
        super()._compute_enteza_lugar_evento()

    @api.depends(PRINCIPAL + 'enteza_lugar_id.name')
    def _compute_enteza_lugar_resumen(self):
        super()._compute_enteza_lugar_resumen()

    @api.depends('enteza_pedido_principal_id')
    def _compute_enteza_avisos_evento(self):
        ampliaciones = self.filtered('enteza_pedido_principal_id')
        super(SaleOrder, self - ampliaciones)._compute_enteza_avisos_evento()
        ampliaciones.enteza_avisos_evento = False

    def write(self, vals):
        campos = [c for c in DATOS_EVENTO if c in vals]
        if campos:
            self._enteza_exigir_datos_de_principal(vals, campos)
        return super().write(vals)

    def _enteza_exigir_datos_de_principal(self, vals, campos):
        """En una ampliación los datos del evento propios no se cambian, tampoco por RPC."""
        # sudo: la guarda compara con el valor guardado aunque el usuario no lea el principal
        for pedido in self.sudo().filtered('enteza_pedido_principal_id'):
            for campo in campos:
                actual = pedido[campo]
                if isinstance(actual, models.BaseModel):
                    cambia = (vals[campo] or False) != (actual.id or False)
                else:
                    nuevo = enteza_horas.normalizar(vals[campo]) or vals[campo] or False
                    cambia = nuevo != (actual or False)
                if cambia:
                    raise UserError(self.env._(
                        "En una ampliación, %(campo)s viene del pedido principal "
                        "%(principal)s y no se puede cambiar.",
                        campo=pedido._fields[campo].string,
                        principal=pedido.enteza_pedido_principal_id.name))
