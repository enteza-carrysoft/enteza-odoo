from odoo import fields, models


class EntezaPortalDevolver(models.TransientModel):
    """Pide el motivo antes de devolver una solicitud al cliente (spec 011, AC23)."""
    _name = 'enteza.portal.devolver'
    _description = "Devolver una solicitud del portal al cliente"

    order_id = fields.Many2one('sale.order', string="Solicitud", required=True, readonly=True)
    motivo = fields.Text(string="Qué tiene que revisar", required=True)

    def action_devolver(self):
        self.ensure_one()
        self.order_id.action_enteza_portal_devolver(self.motivo)
        return {'type': 'ir.actions.act_window_close'}
