from odoo import _, api, fields, models
from odoo.exceptions import UserError


class EntezaPortalAtender(models.TransientModel):
    """Respuesta al cliente que pidió un cambio (spec 013, AC17)."""
    _name = 'enteza.portal.atender'
    _description = "Atender un cambio pedido desde el portal"

    order_id = fields.Many2one('sale.order', string="Pedido", required=True, readonly=True)
    cambio_el = fields.Datetime(string="Petición que se contesta", required=True, readonly=True)
    respuesta = fields.Text(string="Respuesta para el cliente", required=True)
    sin_correo = fields.Boolean(compute='_compute_sin_correo')

    @api.depends('order_id')
    def _compute_sin_correo(self):
        for asistente in self:
            contacto = asistente.order_id.enteza_portal_cambio_partner_id
            asistente.sin_correo = bool(contacto) and not contacto.email

    def action_atender(self):
        self.ensure_one()
        pendiente = self.order_id.enteza_portal_cambio_el
        if pendiente and pendiente != self.cambio_el:
            raise UserError(_(
                "El cliente ha enviado otra petición mientras contestabas. Léela en la "
                "conversación y vuelve a abrir «Cambio atendido»."))
        self.order_id._enteza_portal_atender_cambio(self.respuesta)
        return {'type': 'ir.actions.act_window_close'}
