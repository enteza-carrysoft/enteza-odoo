from odoo import fields, models


class EntezaLogisticaCambiarFecha(models.TransientModel):
    _name = 'enteza.logistica.cambiar.fecha'
    _description = 'Cambiar la fecha prevista de liberación'

    lavado_id = fields.Many2one(
        'enteza.logistica.lavado', string="Registro", required=True, readonly=True)
    fecha_actual = fields.Datetime(string="Fecha actual", related='lavado_id.fecha_liberacion')
    fecha_nueva = fields.Datetime(string="Nueva fecha prevista", required=True)
    motivo = fields.Text(string="Motivo", required=True)

    def action_confirmar(self):
        self.ensure_one()
        self.lavado_id._enteza_cambiar_fecha(self.fecha_nueva, self.motivo)
        return {'type': 'ir.actions.act_window_close'}
