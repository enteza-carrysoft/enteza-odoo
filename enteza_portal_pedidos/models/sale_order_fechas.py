"""Cabecera de la solicitud: fechas automáticas y ajustadas a mano (spec 011, AC6 y AC7).

El cliente indica solo la fecha del evento. Entrega y retirada se derivan (un día antes y un día
después, como en `rental_custom.event_date_change`) salvo que las ajuste. Un ajuste manual se
conserva mientras no cambie la fecha del evento o se pidan expresamente las automáticas: guardar
la cabecera otra vez con el mismo evento no toca nada.
"""
from datetime import datetime, time, timedelta

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import format_date, format_datetime


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    enteza_portal_dias_restantes = fields.Integer(
        string="Días hasta la entrega", compute='_compute_enteza_portal_dias_restantes')

    # Sin hora de negocio, Odoo completaría un día suelto con las 00:00 UTC.
    _ENTEZA_PORTAL_HORA_ENTREGA = time(8, 0)
    _ENTEZA_PORTAL_HORA_RETIRADA = time(20, 0)

    # ------------------------------------------------------------------
    # Hora local
    # ------------------------------------------------------------------

    def _enteza_portal_tz(self):
        """La zona del negocio, no la del usuario: la hora de entrega es la del almacén."""
        return self.company_id.partner_id.tz or 'Europe/Madrid'

    def _enteza_portal_dia_local(self, valor):
        """`Datetime` en UTC → `date` local."""
        if not valor:
            return False
        tz = pytz.timezone(self._enteza_portal_tz())
        return pytz.UTC.localize(valor).astimezone(tz).date()

    def _enteza_portal_fecha_local(self, valor):
        """`Datetime` en UTC → fecha local en ISO, para el navegador."""
        dia = self._enteza_portal_dia_local(valor)
        return dia.isoformat() if dia else False

    def _enteza_portal_fecha_negocio(self, fecha, hora):
        """Día + hora de negocio local → `Datetime` en UTC, listo para escribir."""
        tz = pytz.timezone(self._enteza_portal_tz())
        local = tz.localize(datetime.combine(fecha, hora))
        return local.astimezone(pytz.UTC).replace(tzinfo=None)

    def _enteza_portal_hoy(self):
        return datetime.now(pytz.timezone(self._enteza_portal_tz())).date()

    def _enteza_portal_texto_fecha(self, valor):
        """Texto de un `Date` o `Datetime` en hora local, para páginas, mensajes y correos."""
        self.ensure_one()
        if not valor:
            return ''
        if isinstance(valor, datetime):
            return format_datetime(
                self.env, valor, tz=self._enteza_portal_tz(), dt_format='dd/MM/yyyy HH:mm')
        return format_date(self.env, valor, date_format='dd/MM/yyyy')

    # ------------------------------------------------------------------
    # Escritura de la cabecera
    # ------------------------------------------------------------------

    def _enteza_portal_leer_fecha(self, valor):
        if not valor:
            return False
        try:
            fecha = datetime.strptime(valor, '%Y-%m-%d').date()
        except (TypeError, ValueError):
            fecha = None
        # Un año a medio teclear («0202») es una fecha válida para Python.
        if not fecha or not 2000 <= fecha.year <= 2100:
            raise UserError(_("Hay una fecha que no es válida. Revísala."))
        return fecha

    def _enteza_portal_escribir_header(self, header):
        """Valida y escribe la cabecera. Devuelve los avisos que no bloquean.

        `header` admite `event_date`, `pickup_date`, `return_date` y `fechas_auto` (volver a
        las automáticas).
        """
        self.ensure_one()
        if not isinstance(header, dict):
            raise UserError(_("Los datos del evento no son válidos."))
        if 'event_date' not in header:
            return []

        evento = self._enteza_portal_leer_fecha(header['event_date'])
        if not evento:
            self.write({'event_date': False})
            return []

        avisos = []
        entrega = self._enteza_portal_leer_fecha(header.get('pickup_date'))
        retirada = self._enteza_portal_leer_fecha(header.get('return_date'))
        manual = bool(entrega or retirada)
        completas = self.rental_start_date and self.rental_return_date
        if (not manual and not header.get('fechas_auto')
                and evento == self.event_date and completas):
            return self._enteza_portal_avisos_antelacion()

        if not manual and self.enteza_portal_fechas_manuales and evento != self.event_date:
            avisos.append(_(
                "Has cambiado la fecha del evento: la entrega y la retirada vuelven a ser las "
                "automáticas."))
        entrega = entrega or evento - timedelta(days=1)
        retirada = retirada or evento + timedelta(days=1)
        self._enteza_portal_escribir_fechas(evento, entrega, retirada, manual)
        return avisos + self._enteza_portal_avisos_antelacion()

    def _enteza_portal_escribir_fechas(self, evento, entrega, retirada, manual):
        if entrega > retirada:
            raise UserError(_("La fecha de entrega no puede ser posterior a la de retirada."))
        if not entrega <= evento <= retirada:
            raise UserError(_(
                "La fecha del evento tiene que estar entre la entrega y la retirada."))
        self.write({
            'event_date': evento,
            'rental_start_date': self._enteza_portal_fecha_negocio(
                entrega, self._ENTEZA_PORTAL_HORA_ENTREGA),
            'rental_return_date': self._enteza_portal_fecha_negocio(
                retirada, self._ENTEZA_PORTAL_HORA_RETIRADA),
            'enteza_portal_fechas_manuales': manual,
        })
        # Escribir las fechas no recalcula los precios de alquiler (en el backend lo hace un
        # botón). En una solicitud devuelta no se toca: pisaría los precios del comercial.
        if self.order_line and not self.enteza_portal_submitted_on:
            self._recompute_rental_prices()

    def _enteza_portal_avisos_antelacion(self):
        """Avisos sobre el plazo. No bloquean el guardado; enviar sí comprueba el pasado."""
        minimos = self.company_id.enteza_portal_dias_minimos
        entrega = self._enteza_portal_dia_local(self.rental_start_date)
        if not entrega:
            return []
        antelacion = (entrega - self._enteza_portal_hoy()).days
        if antelacion < 0:
            return [_("La fecha de entrega ya ha pasado. Cámbiala antes de enviar.")]
        if minimos and antelacion < minimos:
            return [_(
                "Pides el material con %(dias)s día(s) de antelación; lo habitual son al menos "
                "%(minimos)s. Puede que no dé tiempo a prepararlo — el comercial lo revisará "
                "igualmente.", dias=antelacion, minimos=minimos)]
        return []

    def _enteza_portal_exigir_fechas(self):
        """Comprobaciones de fechas que sí impiden enviar."""
        if not (self.event_date and self.rental_start_date and self.rental_return_date):
            raise UserError(_(
                "Faltan datos del evento: indica la fecha del evento antes de enviar la "
                "solicitud."))
        hoy = self._enteza_portal_hoy()
        if self.event_date < hoy:
            raise UserError(_("La fecha del evento ya ha pasado. Indica una fecha futura."))
        if self._enteza_portal_dia_local(self.rental_start_date) < hoy:
            raise UserError(_(
                "La fecha de entrega ya ha pasado. Ajústala o contacta con tu comercial."))

    @api.depends('rental_start_date')
    def _compute_enteza_portal_dias_restantes(self):
        for pedido in self:
            entrega = pedido._enteza_portal_dia_local(pedido.rental_start_date)
            pedido.enteza_portal_dias_restantes = (
                (entrega - pedido._enteza_portal_hoy()).days if entrega else 0)

    def _enteza_portal_textos_fechas(self):
        self.ensure_one()
        return {
            'evento': self._enteza_portal_texto_fecha(self.event_date),
            'entrega': self._enteza_portal_texto_fecha(self.rental_start_date),
            'retirada': self._enteza_portal_texto_fecha(self.rental_return_date),
        }
