from odoo import _, api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    enteza_portal_pedidos_ok = fields.Boolean(
        string="Puede solicitar pedidos por el portal", default=False, tracking=True,
        help="Sin esto marcado, un usuario del portal ve sus documentos de siempre pero no la "
             "pantalla de solicitud de material. Se activa contacto a contacto.")

    enteza_portal_warehouse_id = fields.Many2one(
        'stock.warehouse', string="Almacén habitual",
        help="Almacén desde el que se le sirve. Decide también la sociedad del pedido. Si está "
             "vacío, se usa el de su empresa. El cliente no puede cambiarlo.")

    enteza_portal_aviso_config = fields.Char(
        string="Configuración pendiente del portal",
        compute='_compute_enteza_portal_aviso_config')

    def _enteza_portal_almacen(self):
        self.ensure_one()
        return (self.enteza_portal_warehouse_id
                or self.commercial_partner_id.enteza_portal_warehouse_id)

    def _enteza_portal_comercial(self):
        """Quién atiende sus solicitudes. Nunca el usuario actual: sería el propio cliente."""
        self.ensure_one()
        return (self.user_id or self.commercial_partner_id.user_id
                or self._enteza_portal_almacen().company_id.enteza_portal_user_id)

    @api.depends('enteza_portal_pedidos_ok', 'enteza_portal_warehouse_id', 'user_id',
                 'commercial_partner_id.enteza_portal_warehouse_id',
                 'commercial_partner_id.user_id')
    def _compute_enteza_portal_aviso_config(self):
        for partner in self:
            aviso = False
            if partner.enteza_portal_pedidos_ok:
                if not partner._enteza_portal_almacen():
                    aviso = _("Falta el almacén habitual: no podrá montar solicitudes.")
                elif not partner.sudo()._enteza_portal_comercial():
                    aviso = _("No tiene comercial ni hay uno por defecto en Ajustes: nadie "
                              "recibirá el aviso de sus solicitudes.")
            partner.enteza_portal_aviso_config = aviso
