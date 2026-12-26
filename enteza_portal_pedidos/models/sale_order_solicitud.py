"""Vida de la solicitud en manos del cliente: crear, repetir, enviar y cancelar."""
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # ------------------------------------------------------------------
    # Crear o recuperar
    # ------------------------------------------------------------------

    @api.model
    def _enteza_portal_get_or_create(self, partner):
        """La solicitud en composición de `partner`, o una nueva. Solo hay una a la vez."""
        # El usuario de portal no puede leer almacenes ni compañías.
        partner = partner.sudo()
        existente = self.sudo().search([
            ('partner_id', '=', partner.id),
            ('enteza_portal_state', '=', 'composing'),
        ], limit=1, order='id desc')
        if existente:
            return existente
        # Sin correo de «asignado»: la solicitud aún no se ha enviado.
        return self.sudo().with_context(in_rental_app=True, mail_auto_subscribe_no_notify=True).create(
            self._enteza_portal_vals_nueva_solicitud(partner))

    def _enteza_portal_vals_nueva_solicitud(self, partner):
        """El almacén es el de la ficha y decide la compañía: elegir uno cualquiera cambiaría
        de sociedad (Vimaple o Stileum) sin que nadie lo haya decidido."""
        almacen = partner._enteza_portal_almacen()
        if not almacen:
            raise UserError(_(
                "No tienes un almacén asignado para servirte. Contacta con tu comercial."))
        vals = {
            'partner_id': partner.id,
            'company_id': almacen.company_id.id,
            'warehouse_id': almacen.id,
            'enteza_portal_state': 'composing',
        }
        comercial = partner._enteza_portal_comercial()
        if comercial:
            vals['user_id'] = comercial.id
        return vals

    # ------------------------------------------------------------------
    # Repetir un pedido anterior
    # ------------------------------------------------------------------

    def action_enteza_portal_repetir(self, partner, omitidas=None, avisos=None):
        """Vuelca el material de este pedido en la solicitud en curso de `partner`.

        `partner` es el usuario conectado, no el contacto del pedido: con dos contactos de la
        misma empresa, usar el del pedido pisaría la solicitud del compañero (AC14).
        """
        self.ensure_one()
        omitidas = [] if omitidas is None else omitidas
        avisos = [] if avisos is None else avisos
        destino = self._enteza_portal_get_or_create(partner)
        lineas = self.order_line.filtered(
            lambda l: l.product_id.rent_ok and l.product_id.type == 'consu')
        servidos = self._enteza_portal_productos_servidos(lineas.product_id.ids)

        cesto = {}
        for linea in lineas:
            producto = linea.product_id
            motivo = producto._enteza_envase_error_unidad(linea.product_uom_id)
            if producto not in servidos:
                motivo = _("%s: ya no está disponible en el portal.", producto.display_name)
            if motivo:
                omitidas.append(motivo)
                continue
            cesto[producto.id] = cesto.get(producto.id, 0.0) + self._enteza_portal_unidades(linea)
        destino._enteza_portal_reconciliar_lineas(
            [{'product_id': pid, 'qty': qty} for pid, qty in cesto.items()], avisos)
        destino._enteza_portal_copiar_evento(self)
        return destino

    # ------------------------------------------------------------------
    # Enviar
    # ------------------------------------------------------------------

    def action_enteza_portal_submit(self, header=None, lines=None, customer_note=None,
                                    evento=None):
        """Guarda y envía en una transacción. Idempotente: si ya se envió, no hace nada."""
        self.ensure_one()
        if self.enteza_portal_state != 'composing':
            return self._enteza_portal_payload_cabecera()

        self._enteza_portal_guardar(
            header=header, lines=lines, customer_note=customer_note, evento=evento)
        self._enteza_portal_exigir_evento()
        self._enteza_portal_exigir_fechas()
        if not self._enteza_portal_lineas_cesto():
            raise UserError(_(
                "La solicitud está vacía: indica alguna cantidad antes de enviarla."))

        rojas = self._enteza_portal_guardar_semaforo()
        vals = {
            'enteza_portal_snapshot': self._enteza_portal_foto(),
            'enteza_portal_submitted_on': fields.Datetime.now(),
            'enteza_portal_state': 'submitted',
            'enteza_portal_aceptada_el': False,
        }
        if not self.enteza_portal_ref:
            vals['enteza_portal_ref'] = self.env['ir.sequence'].sudo().next_by_code(
                'enteza.portal.pedido')
        if not self.user_id:
            vals['user_id'] = self.partner_id._enteza_portal_comercial().id
        self.with_context(mail_auto_subscribe_no_notify=True).write(vals)
        # Sin seguir el pedido, al cliente no le llegarían las respuestas.
        self.message_subscribe(partner_ids=self.partner_id.ids)
        self._enteza_portal_avisar_envio(rojas)
        return self._enteza_portal_payload_cabecera()

    def _enteza_portal_avisar_envio(self, rojas):
        fechas = self._enteza_portal_textos_fechas()
        resumen = _(
            "Solicitud %(ref)s enviada desde el portal: %(n)s artículos, evento %(evento)s, "
            "entrega %(entrega)s y retirada %(retirada)s.",
            ref=self.enteza_portal_ref, n=self.enteza_portal_line_count, **fechas)
        # Texto plano: el chatter y la nota de la actividad lo escapan (lleva texto del cliente).
        resumen += ' ' + _(
            "Tipo: %(tipo)s. Comensales: %(comensales)s. Lugar: %(lugar)s.",
            tipo=self.enteza_tipo_evento_id.name, comensales=self.place_number,
            lugar=self._enteza_portal_texto_lugar())
        self._enteza_portal_publicar(
            resumen, plantilla='mail_template_portal_solicitud_comercial',
            destinatario=self.user_id.partner_id, autor=self.partner_id)
        if rojas:
            self.message_post(
                body=_("Sin disponibilidad al enviarla: %s",
                       ', '.join(rojas.product_id.mapped('display_name'))),
                subtype_xmlid='mail.mt_note')
        self._enteza_portal_actividad(
            _("Revisar la solicitud %s", self.enteza_portal_ref), resumen)

    def action_enteza_portal_cancel(self):
        """El cliente descarta la solicitud que está montando."""
        self.ensure_one()
        self._enteza_portal_check_composing()
        self.action_cancel()
        return {'ok': True}
