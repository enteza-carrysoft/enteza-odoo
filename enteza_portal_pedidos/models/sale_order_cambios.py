"""Pedir y atender un cambio sobre una solicitud enviada o un pedido (spec 013, AC12 a AC18).

El pedido no cambia solo: el comercial lee el mensaje, lo aplica a mano y contesta. Los métodos
llevan `_` delante para que nadie los llame por RPC saltándose el controlador o el asistente.
"""
from datetime import timedelta

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

ACTIVIDAD_CAMBIO = 'enteza_portal_pedidos.mail_activity_cambio'
SUBTIPO_CAMBIO = 'enteza_portal_pedidos.mt_cambio'
MAX_CAMBIO = 5000
MARTES = 1  # `date.weekday()`


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # ------------------------------------------------------------------
    # Cuándo se puede
    # ------------------------------------------------------------------

    def _enteza_portal_puede_pedir_cambio(self, hoy=None):
        self.ensure_one()
        hoy = hoy or self.browse()._enteza_portal_hoy()
        if not self.event_date or self.event_date < hoy:
            return False
        if self._enteza_portal_es_pedido():
            return True
        return (self.state not in ('sale', 'cancel')
                and self.enteza_portal_state in ('submitted', 'reviewing'))

    def _enteza_portal_aviso_plazo(self, hoy=None):
        """Desde el martes anterior al evento el cambio puede tener recargo o no ser posible.
        Con el evento en martes cuenta el de la semana anterior. Solo avisa, no bloquea."""
        self.ensure_one()
        if not self.event_date:
            return False
        hoy = hoy or self.browse()._enteza_portal_hoy()
        dias = (self.event_date.weekday() - MARTES) % 7 or 7
        return hoy >= self.event_date - timedelta(days=dias)

    # ------------------------------------------------------------------
    # A quién
    # ------------------------------------------------------------------

    def _enteza_portal_destinatario(self):
        """Comercial del pedido, del contacto, de su empresa o el de la compañía del pedido.
        Se salta a archivados, usuarios de portal y a quien no tiene acceso a esa compañía.
        No escribe `user_id`."""
        self.ensure_one()
        # sudo: el portal no lee otros usuarios; solo se usa el resultado, no se muestra.
        pedido = self.sudo()
        cliente = pedido.partner_id
        candidatos = (
            pedido.user_id, cliente.user_id, cliente.commercial_partner_id.user_id,
            pedido.company_id.enteza_portal_user_id)
        for usuario in candidatos:
            if (usuario and usuario.active and not usuario.share
                    and pedido.company_id in usuario.company_ids):
                return usuario
        return self.env['res.users']

    def _enteza_portal_exigir_destinatario(self):
        destinatario = self._enteza_portal_destinatario()
        if not destinatario:
            raise UserError(_(
                "No podemos recibir tu mensaje desde aquí porque no hay ningún comercial "
                "asignado. Contacta con Enteza."))
        return destinatario

    # ------------------------------------------------------------------
    # Texto
    # ------------------------------------------------------------------

    @api.model
    def _enteza_portal_html(self, texto):
        """Texto del cliente a HTML literal: se escapa todo y solo se añaden los saltos."""
        return Markup('<br/>').join(texto.split('\n'))

    @api.model
    def _enteza_portal_texto_cambio(self, texto):
        """El navegador manda cada salto de línea como dos caracteres: se normaliza antes de
        contar. Lo que se pasa se rechaza, no se recorta."""
        if not isinstance(texto, str):
            texto = ''
        texto = texto.replace('\r\n', '\n').replace('\r', '\n').replace('\x00', '').strip()
        if not texto:
            raise UserError(_("Escribe qué quieres cambiar antes de enviarlo."))
        if len(texto) > MAX_CAMBIO:
            raise UserError(_(
                "El mensaje es demasiado largo: el máximo son 5.000 caracteres."))
        return texto

    # ------------------------------------------------------------------
    # Pedir y atender
    # ------------------------------------------------------------------

    def _enteza_portal_pedir_cambio(self, texto, autor):
        """Publica la petición, marca el pedido y deja una actividad al comercial. No toca
        líneas, fechas, estado, comercial ni importes."""
        self.ensure_one()
        if not self._enteza_portal_puede_pedir_cambio():
            raise UserError(_(
                "Ya no se puede pedir un cambio desde aquí. Contacta con tu comercial."))
        texto = self._enteza_portal_texto_cambio(texto)
        destinatario = self._enteza_portal_exigir_destinatario()
        self.write({
            'enteza_portal_cambio_el': fields.Datetime.now(),
            'enteza_portal_cambio_partner_id': autor.id})
        cuerpo = self._enteza_portal_html(texto)
        self._enteza_portal_publicar(
            cuerpo, plantilla='mail_template_portal_cambio_comercial',
            destinatario=destinatario.partner_id, autor=autor, subtipo=SUBTIPO_CAMBIO)
        self._enteza_portal_actividad(
            _("Cambio solicitado en %s", self.enteza_portal_ref or self.name), texto,
            tipo=ACTIVIDAD_CAMBIO)

    def _enteza_portal_atender_cambio(self, respuesta):
        """Contesta al cliente y quita la marca. La plantilla lee el contacto guardado, así que
        se limpia después de enviar."""
        self.ensure_one()
        # Comprobado con el usuario real, antes de cualquier `sudo()`.
        if not self.env.user.has_group('sales_team.group_sale_salesman'):
            raise AccessError(_("Solo el equipo de ventas puede atender cambios."))
        self.check_access('write')
        if not self.enteza_portal_cambio_el:
            raise UserError(_("Este pedido no tiene ningún cambio pendiente."))
        respuesta = (respuesta or '').strip()
        if not respuesta:
            raise UserError(_("Escribe la respuesta para el cliente."))
        self._enteza_portal_publicar(
            self._enteza_portal_html(respuesta),
            plantilla='mail_template_portal_cambio_atendido',
            destinatario=self.enteza_portal_cambio_partner_id, subtipo=SUBTIPO_CAMBIO,
            siempre=True)
        self._enteza_portal_limpiar_cambio()

    def _enteza_portal_limpiar_cambio(self):
        """Quita la marca y cierra solo la actividad de cambio."""
        marcados = self.filtered('enteza_portal_cambio_el')
        if not marcados:
            return
        marcados.write({
            'enteza_portal_cambio_el': False, 'enteza_portal_cambio_partner_id': False})
        # sudo: quien atiende puede no ser a quien se asignó la actividad.
        marcados.sudo().activity_unlink([ACTIVIDAD_CAMBIO])

    def action_enteza_portal_abrir_atender(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Cambio atendido"),
            'res_model': 'enteza.portal.atender',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_order_id': self.id,
                'default_cambio_el': fields.Datetime.to_string(self.enteza_portal_cambio_el),
            },
        }
