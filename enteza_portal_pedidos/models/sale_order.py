"""Solicitud de pedido desde el portal: la solicitud ES un `sale.order` en borrador (PRP §2.2).

Aquí están los campos, los estados y lo que cambia del comportamiento nativo (firma, enlace del
portal, confirmar y cancelar). El resto está repartido por responsabilidad en `sale_order_*.py`.

Los métodos `_enteza_portal_*` esperan un pedido ya `sudo()`-ado por el controlador, DESPUÉS de
comprobar que es del usuario: el grupo Portal no puede leer el catálogo ni escribir pedidos.
"""
from odoo import _, api, fields, models
from odoo.exceptions import UserError

# Estados en los que el comercial todavía no ha hecho una propuesta.
ESTADOS_SIN_PROPUESTA = ('composing', 'submitted', 'reviewing')


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    enteza_portal_ref = fields.Char(
        string="Referencia de solicitud", copy=False, index=True, readonly=True,
        help="Referencia visible para el cliente. Se asigna la primera vez que envía la "
             "solicitud y no cambia. No sustituye al número de presupuesto.")
    enteza_portal_state = fields.Selection(
        selection=[
            ('none', "No es del portal"),
            ('composing', "El cliente la está montando"),
            ('submitted', "Enviada por el cliente"),
            ('reviewing', "En revisión del comercial"),
            ('counter', "Propuesta enviada"),
            ('closed', "Cerrada"),
        ],
        string="Estado en el portal", default='none', copy=False, index=True, tracking=True)
    enteza_portal_snapshot = fields.Json(
        string="Solicitud original del cliente", copy=False, readonly=True,
        help="Foto de lo que envió el cliente, para comparar con la propuesta.")
    enteza_portal_customer_note = fields.Text(
        string="Comentario del cliente", copy=False, tracking=True)
    enteza_portal_submitted_on = fields.Datetime(
        string="Enviada el", copy=False, readonly=True)
    enteza_portal_fechas_manuales = fields.Boolean(
        string="Fechas ajustadas por el cliente", copy=False, readonly=True,
        help="El cliente ha cambiado la entrega o la retirada automáticas.")
    enteza_portal_aceptada_el = fields.Datetime(
        string="Aceptada por el cliente el", copy=False, readonly=True)
    enteza_portal_line_count = fields.Integer(
        string="Artículos", compute='_compute_enteza_portal_line_count', store=True)
    enteza_portal_falta_material = fields.Boolean(
        string="Falta material", compute='_compute_enteza_portal_falta_material', store=True,
        help="Al enviarla, algún artículo no tenía disponibilidad completa.")

    # `prefetch=False`: entre cargar el código y crear la columna, una lectura en bloque de
    # pedidos daría `UndefinedColumn`.
    enteza_portal_cambio_el = fields.Datetime(
        string="Cambio solicitado el", copy=False, readonly=True, index='btree_not_null',
        prefetch=False)
    enteza_portal_cambio_partner_id = fields.Many2one(
        'res.partner', string="Cambio solicitado por", copy=False, readonly=True,
        prefetch=False)

    _enteza_portal_ref_uniq = models.UniqueIndex(
        '(enteza_portal_ref) WHERE enteza_portal_ref IS NOT NULL')

    @api.depends('order_line.product_id')
    def _compute_enteza_portal_line_count(self):
        for pedido in self:
            pedido.enteza_portal_line_count = len(pedido.order_line.filtered('product_id'))

    @api.depends('order_line.enteza_portal_availability')
    def _compute_enteza_portal_falta_material(self):
        for pedido in self:
            pedido.enteza_portal_falta_material = any(
                linea.enteza_portal_availability in ('red', 'amber')
                for linea in pedido.order_line)

    # ------------------------------------------------------------------
    # Estado
    # ------------------------------------------------------------------

    def _enteza_portal_check_composing(self):
        self.ensure_one()
        if self.enteza_portal_state != 'composing':
            raise UserError(_(
                "Esta solicitud ya no se puede editar (estado actual: %s).",
                self._enteza_portal_etiqueta()))

    def _enteza_portal_etiqueta(self):
        """El estado, dicho para el cliente."""
        self.ensure_one()
        if self.enteza_portal_state == 'counter':
            return (_("Propuesta aceptada") if self.enteza_portal_aceptada_el
                    else _("Tienes una propuesta"))
        if self.enteza_portal_state == 'closed':
            return _("Cancelada") if self.state == 'cancel' else _("Confirmada")
        return {
            'composing': _("En preparación"),
            'submitted': _("Enviada"),
            'reviewing': _("En revisión"),
        }.get(self.enteza_portal_state, '')

    # ------------------------------------------------------------------
    # Firma y enlace nativos (spec 011, AC1 y AC2)
    # ------------------------------------------------------------------

    def _enteza_portal_sin_propuesta(self):
        self.ensure_one()
        return self.enteza_portal_state in ESTADOS_SIN_PROPUESTA

    def _has_to_be_signed(self):
        """Odoo deja firmar un borrador, y firmar CONFIRMA el pedido: sin esto el cliente
        podría confirmar su solicitud sin que la revise nadie."""
        return not self._enteza_portal_sin_propuesta() and super()._has_to_be_signed()

    def _has_to_be_paid(self):
        return not self._enteza_portal_sin_propuesta() and super()._has_to_be_paid()

    def _enteza_portal_url(self):
        self.ensure_one()
        if self._enteza_portal_es_pedido():
            return '/my/pedido/%d' % self.id
        return '/my/solicitud/%d/resumen' % self.id

    def _enteza_portal_url_absoluta(self):
        return self.get_base_url() + self._enteza_portal_url()

    def _compute_access_url(self):
        """Hasta que hay propuesta, los enlaces de los correos llevan a la solicitud. Con
        propuesta no se cambia: la plantilla nativa forma con esta URL la ruta de firma."""
        super()._compute_access_url()
        for pedido in self:
            if pedido.id and pedido._enteza_portal_sin_propuesta():
                pedido.access_url = pedido._enteza_portal_url()

    def _notify_by_email_prepare_rendering_context(self, message, msg_vals=False, **kwargs):
        """El correo nativo lleva el total bajo el número de pedido. Con los importes del portal
        apagados se quita, salvo al enviar el presupuesto, que sí los lleva (spec 011, D1)."""
        contexto = super()._notify_by_email_prepare_rendering_context(
            message, msg_vals=msg_vals, **kwargs)
        if (self.enteza_portal_state not in (False, 'none')
                and not self.company_id.enteza_portal_mostrar_importes
                and not self.env.context.get('mark_so_as_sent')):
            contexto['subtitles'] = contexto.get('subtitles', [])[:1]
        return contexto

    # ------------------------------------------------------------------
    # Confirmar y cancelar
    # ------------------------------------------------------------------

    def action_confirm(self):
        """Al confirmarse, la solicitud se cierra.

        El resultado se devuelve TAL CUAL: puede ser el diálogo de falta de material de
        `enteza_prestamo_intercompania`, y entonces el pedido sigue sin confirmar y la
        solicitud tiene que seguir en la bandeja.
        """
        resultado = super().action_confirm()
        self.filtered(lambda o: o.state == 'sale')._enteza_portal_cerrar()
        if self.env.user.share:
            for pedido in self.filtered(
                    lambda o: o.enteza_portal_state == 'counter' and o.signature):
                pedido._enteza_portal_avisar_firma_sin_confirmar()
        return resultado

    def _action_cancel(self):
        resultado = super()._action_cancel()
        cancelados = self.filtered(lambda o: o.state == 'cancel')
        cancelados._enteza_portal_cerrar()
        # La marca de cambio se quita en cualquier pedido, sea o no del portal.
        cancelados._enteza_portal_limpiar_cambio()
        return resultado

    def action_draft(self):
        """Una solicitud cerrada que vuelve a presupuesto queda en revisión: así cuadran la
        etiqueta, los filtros y los botones del comercial."""
        reabiertas = self.filtered(lambda o: o.enteza_portal_state == 'closed')
        resultado = super().action_draft()
        reabiertas.filtered(lambda o: o.state == 'draft').write(
            {'enteza_portal_state': 'reviewing'})
        return resultado

    def _enteza_portal_cerrar(self):
        abiertas = self.filtered(lambda o: o.enteza_portal_state not in ('none', 'closed'))
        abiertas.write({'enteza_portal_state': 'closed'})
        abiertas._enteza_portal_cerrar_actividades()
