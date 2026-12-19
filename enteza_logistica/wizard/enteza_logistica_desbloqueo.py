from odoo import fields, models


class EntezaLogisticaDesbloqueo(models.TransientModel):
    _name = 'enteza.logistica.desbloqueo'
    _description = 'Desbloquear o volver a congelar un pedido'

    order_id = fields.Many2one('sale.order', string="Pedido", required=True, readonly=True)
    accion = fields.Selection(
        [('desbloquear', "Desbloquear"), ('congelar', "Volver a congelar")],
        string="Acción", required=True, readonly=True)
    motivo = fields.Text(string="Motivo", required=True)
    congelado_desde = fields.Datetime(
        string="Congelado desde", related='order_id.enteza_congelado_desde')

    def action_confirmar(self):
        """Las comprobaciones (grupos, compañía, estado, motivo) viven en `sale.order`."""
        self.ensure_one()
        if self.accion == 'desbloquear':
            self.order_id._enteza_desbloquear(self.motivo)
        else:
            self.order_id._enteza_volver_a_congelar(self.motivo)
        return {'type': 'ir.actions.act_window_close'}
