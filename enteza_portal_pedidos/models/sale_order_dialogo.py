"""Conversación entre el cliente y el comercial (PRP v2 §8; spec 011, AC4 y AC23-AC29)."""
from odoo import _, fields, models
from odoo.exceptions import UserError

ACTIVIDAD = 'enteza_portal_pedidos.mail_activity_solicitud'
SUBTIPO_DIALOGO = 'enteza_portal_pedidos.mt_dialogo'


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # ------------------------------------------------------------------
    # Subtipo de la conversación (spec 011, D1 y AC21)
    # ------------------------------------------------------------------

    def _enteza_portal_subtipo_dialogo(self):
        """El correo nativo de un comentario lleva el importe total. Con los importes apagados
        se usa el subtipo propio, al que nadie está suscrito."""
        self.ensure_one()
        return ('mail.mt_comment' if self.company_id.enteza_portal_mostrar_importes
                else SUBTIPO_DIALOGO)

    def message_post(self, **kwargs):
        """Marca como conversación lo que un usuario interno escribe en «Enviar mensaje» de una
        solicitud. Se marca después de publicar: el aviso nativo sale igual que siempre. El
        redactor completo y el envío del presupuesto pasan `subtype_id` o plantilla de correo:
        no se marcan."""
        mensaje = super().message_post(**kwargs)
        if (kwargs.get('subtype_xmlid') == 'mail.mt_comment'
                and not kwargs.get('email_layout_xmlid')
                and not self.env.context.get('mark_so_as_sent')
                and not self.env.user.share and self.enteza_portal_state != 'none'
                and mensaje.message_type == 'comment' and not mensaje.is_internal):
            # sudo: solo se reetiqueta el mensaje que se acaba de publicar.
            mensaje.sudo().subtype_id = self.env.ref(SUBTIPO_DIALOGO)
        return mensaje

    # ------------------------------------------------------------------
    # Avisos
    # ------------------------------------------------------------------

    def _enteza_portal_publicar(self, cuerpo, plantilla, destinatario, autor=None,
                                subtipo=None, siempre=False):
        """Publica un mensaje visible para el cliente y manda la plantilla a `destinatario`.

        `siempre` envía la plantilla aunque los correos del portal estén desactivados.
        Quien recibe la plantilla no recibe además el correo nativo del mensaje. Si los correos
        del portal están desactivados, o no tiene dirección, le llega el nativo.
        """
        self.ensure_one()
        con_plantilla = bool(
            (siempre or self.company_id.enteza_portal_aviso_email) and destinatario.email)
        pedido = self
        if con_plantilla:
            pedido = self.with_context(enteza_portal_ya_avisado=destinatario.ids)
        kwargs = {'author_id': autor.id} if autor else {}
        pedido.message_post(
            body=cuerpo, message_type='comment',
            subtype_xmlid=subtipo or self._enteza_portal_subtipo_dialogo(), **kwargs)
        if con_plantilla:
            self.env.ref('enteza_portal_pedidos.' + plantilla).sudo().send_mail(
                self.id, force_send=False)

    def _notify_get_recipients(self, message, msg_vals=False, **kwargs):
        datos = super()._notify_get_recipients(message, msg_vals=msg_vals, **kwargs)
        avisados = self.env.context.get('enteza_portal_ya_avisado')
        return [d for d in datos if d['id'] not in avisados] if avisados else datos

    def _enteza_portal_actividad(self, resumen, nota='', tipo=ACTIVIDAD, sin_plantilla=False):
        """Una sola actividad abierta por pedido y tipo: si ya la hay, se actualiza.

        `sin_plantilla`: el mensaje no ha salido con correo del portal. Si además los importes
        están apagados tampoco hay correo nativo, así que se deja el de «actividad asignada».
        """
        self.ensure_one()
        responsable = self._enteza_portal_destinatario()
        if not responsable:
            return
        # La nota es HTML y puede llevar texto del cliente: se escapa.
        nota = self._enteza_portal_html(nota) if nota else ''

        pedido = self.sudo()
        # Con los correos del portal activos ya recibe el suyo: sobra el de «actividad asignada».
        if self.company_id.enteza_portal_aviso_email and not (
                sin_plantilla and self._enteza_portal_subtipo_dialogo() == SUBTIPO_DIALOGO):
            pedido = pedido.with_context(mail_activity_quick_update=True)
        abierta = pedido.activity_search([tipo])[:1]
        if abierta:
            abierta.write({
                'summary': resumen, 'note': nota, 'user_id': responsable.id,
                'date_deadline': fields.Date.context_today(self)})
        else:
            pedido.activity_schedule(
                tipo, summary=resumen, note=nota, user_id=responsable.id)

    def _enteza_portal_cerrar_actividades(self):
        # `sudo()`: quien atiende la solicitud puede no ser a quien se le asignó.
        self.sudo().activity_unlink([ACTIVIDAD])

    # ------------------------------------------------------------------
    # Comercial
    # ------------------------------------------------------------------

    def action_enteza_portal_tomar(self):
        """«Tomar la solicitud»: pasa a revisión y se asigna si no tenía comercial."""
        self.ensure_one()
        if self.enteza_portal_state != 'submitted':
            raise UserError(_("Solo se puede tomar una solicitud recién enviada."))
        vals = {'enteza_portal_state': 'reviewing'}
        if not self.user_id:
            vals['user_id'] = self.env.user.id
        self.write(vals)
        self._enteza_portal_cerrar_actividades()

    def action_enteza_portal_marcar_contrapropuesta(self):
        """«Enviar propuesta»: desde aquí el cliente puede ver los cambios y firmar."""
        self.ensure_one()
        if self.enteza_portal_state != 'reviewing':
            raise UserError(_("Solo se puede proponer sobre una solicitud en revisión."))
        # Una firma anterior era de otra propuesta.
        self.write({
            'enteza_portal_state': 'counter', 'enteza_portal_aceptada_el': False,
            'signature': False, 'signed_by': False, 'signed_on': False})
        self._enteza_portal_cerrar_actividades()
        self._enteza_portal_limpiar_cambio()
        self._enteza_portal_publicar(
            _("Hemos revisado tu solicitud y tienes una propuesta."),
            plantilla='mail_template_portal_contrapropuesta', destinatario=self.partner_id,
            siempre=True)

    def action_enteza_portal_abrir_devolver(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Devolver al cliente"),
            'res_model': 'enteza.portal.devolver',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_order_id': self.id},
        }

    def action_enteza_portal_devolver(self, motivo):
        """Vuelve a dejar la solicitud en manos del cliente, diciéndole por qué."""
        self.ensure_one()
        if self.enteza_portal_state not in ('submitted', 'reviewing', 'counter'):
            raise UserError(_(
                "Solo se puede devolver una solicitud enviada, en revisión o con propuesta."))
        motivo = self._enteza_portal_texto(motivo, _("Explica al cliente qué tiene que revisar."))
        otra = self.sudo().search_count([
            ('partner_id', '=', self.partner_id.id), ('id', '!=', self.id),
            ('enteza_portal_state', '=', 'composing')], limit=1)
        if otra:
            raise UserError(_(
                "El cliente ya está montando otra solicitud. Pídele que la envíe o la cancele "
                "antes de devolverle esta."))
        self.write({'enteza_portal_state': 'composing', 'enteza_portal_aceptada_el': False})
        self._enteza_portal_cerrar_actividades()
        self._enteza_portal_limpiar_cambio()
        if self.state == 'sent':
            self.message_post(
                body=_("Ojo: el presupuesto ya se había enviado al cliente y puede tener una "
                       "versión distinta de la que ahora vuelve a editar."),
                subtype_xmlid='mail.mt_note')
        self._enteza_portal_publicar(
            motivo, plantilla='mail_template_portal_devuelta', destinatario=self.partner_id,
            siempre=True)

    def _enteza_portal_avisar_firma_sin_confirmar(self):
        """El cliente ha firmado, pero falta material y el pedido no se ha confirmado (AC25)."""
        self.ensure_one()
        self.enteza_portal_aceptada_el = self.enteza_portal_aceptada_el or fields.Datetime.now()
        self._enteza_portal_actividad(
            _("Firmada sin confirmar: %s", self.enteza_portal_ref or self.name),
            _("El cliente ha firmado la propuesta, pero el pedido no se ha confirmado. Revisa "
              "la disponibilidad y confírmalo."))

    # ------------------------------------------------------------------
    # Cliente
    # ------------------------------------------------------------------

    def _enteza_portal_texto(self, texto, error):
        texto = texto.strip()[:5000] if isinstance(texto, str) else ''
        if not texto:
            raise UserError(error)
        return texto

    def _enteza_portal_mensajes(self, solo_cambios=False):
        """Mensajes que puede ver el cliente. Con `solo_cambios`, solo peticiones y respuestas
        (lo único que se enseña en un pedido). Mismo criterio que el portal nativo
        (`mail.message._get_search_domain_share`): nada interno ni sin subtipo. Con los importes
        apagados, además, solo la conversación del portal y lo que ha escrito el propio cliente:
        el resto (presupuesto enviado, correos) puede llevar el total."""
        self.ensure_one()
        mensajes = self.message_ids.filtered(
            lambda m: m.message_type in ('comment', 'email') and not m.is_internal
            and m.subtype_id and not m.subtype_id.internal
        ).sorted(key=lambda m: (m.date, m.id), reverse=True)
        cambio = self.env.ref('enteza_portal_pedidos.mt_cambio')
        if solo_cambios:
            mensajes = mensajes.filtered(lambda m: m.subtype_id == cambio)
        elif not self.company_id.enteza_portal_mostrar_importes:
            propios = cambio + self.env.ref(SUBTIPO_DIALOGO)
            cliente = self.partner_id.commercial_partner_id
            mensajes = mensajes.filtered(
                lambda m: m.subtype_id in propios or (
                    m.message_type == 'comment'
                    and m.author_id.commercial_partner_id == cliente))
        return [{
            'id': mensaje.id,
            'author': mensaje.author_id.name or mensaje.email_from or self.company_id.name,
            'date': self._enteza_portal_texto_fecha(mensaje.date),
            'body': mensaje.body,
            'is_customer': (mensaje.author_id.commercial_partner_id
                            == self.partner_id.commercial_partner_id),
        } for mensaje in mensajes]

    def _enteza_portal_motivo_devolucion(self):
        """Lo último que ha escrito Enteza en una solicitud devuelta, para verlo al editarla."""
        self.ensure_one()
        if self.enteza_portal_state != 'composing' or not self.enteza_portal_submitted_on:
            return False
        return next(
            (m['body'] for m in self._enteza_portal_mensajes() if not m['is_customer']), False)

    def action_enteza_portal_mensaje(self, body, autor=None):
        self.ensure_one()
        if self.state == 'sale':
            raise UserError(_("En un pedido confirmado usa «Pedir un cambio»."))
        body = self._enteza_portal_texto(body, _("Escribe algo antes de enviarlo."))
        self._enteza_portal_exigir_destinatario()
        self.message_post(
            body=body, message_type='comment',
            subtype_xmlid=self._enteza_portal_subtipo_dialogo(),
            author_id=(autor or self.partner_id).id)
        # Una solicitud devuelta está otra vez en preparación, pero el comercial la espera.
        if self.enteza_portal_state != 'composing' or self.enteza_portal_submitted_on:
            self._enteza_portal_actividad(
                _("Mensaje del cliente en %s", self.enteza_portal_ref or self.name), body,
                sin_plantilla=True)

    def action_enteza_portal_pedir_cambios(self, body, autor=None):
        """El cliente no acepta la propuesta: vuelve a revisión."""
        self.ensure_one()
        if self.enteza_portal_state != 'counter':
            raise UserError(_("Solo se pueden pedir cambios sobre una propuesta."))
        body = self._enteza_portal_texto(
            body, _("Cuéntanos qué quieres cambiar antes de enviarlo."))
        self.message_post(
            body=body, message_type='comment',
            subtype_xmlid=self._enteza_portal_subtipo_dialogo(),
            author_id=(autor or self.partner_id).id)
        self.write({'enteza_portal_state': 'reviewing', 'enteza_portal_aceptada_el': False})
        self._enteza_portal_actividad(
            _("El cliente pide cambios en %s", self.enteza_portal_ref or self.name), body,
            sin_plantilla=True)

    def action_enteza_portal_aceptar(self, autor=None):
        """Acepta la propuesta sin firmar. No confirma el pedido: eso lo hace la firma o el
        comercial. Idempotente."""
        self.ensure_one()
        if self.enteza_portal_state != 'counter':
            raise UserError(_("Solo se puede aceptar una propuesta."))
        if self.enteza_portal_aceptada_el:
            return
        self.enteza_portal_aceptada_el = fields.Datetime.now()
        self.message_post(
            body=_("Acepto la propuesta."), message_type='comment',
            subtype_xmlid=self._enteza_portal_subtipo_dialogo(),
            author_id=(autor or self.partner_id).id)
        self._enteza_portal_actividad(
            _("Propuesta aceptada: %s", self.enteza_portal_ref or self.name),
            sin_plantilla=True)
