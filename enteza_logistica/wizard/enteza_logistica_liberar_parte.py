from odoo import api, fields, models


class EntezaLogisticaLiberarParte(models.TransientModel):
    _name = 'enteza.logistica.liberar.parte'
    _description = 'Liberar parte del material en lavado'

    lavado_id = fields.Many2one(
        'enteza.logistica.lavado', string="Registro", required=True, readonly=True)
    cantidad_abierta = fields.Float(
        string="Abierta", related='lavado_id.cantidad', digits='Product Unit')
    product_uom_id = fields.Many2one(
        'uom.uom', string="Unidad", related='lavado_id.product_uom_id')
    cantidad = fields.Float(string="Cantidad a liberar", digits='Product Unit', required=True)
    motivo = fields.Text(string="Motivo", required=True)

    @api.model
    def default_get(self, fields_list):
        valores = super().default_get(fields_list)
        lavado = self.env['enteza.logistica.lavado'].browse(valores.get('lavado_id'))
        if lavado and 'cantidad' in fields_list:
            valores['cantidad'] = lavado.cantidad
        return valores

    def action_confirmar(self):
        self.ensure_one()
        self.lavado_id._enteza_liberar_parte(self.cantidad, self.motivo)
        return {'type': 'ir.actions.act_window_close'}
