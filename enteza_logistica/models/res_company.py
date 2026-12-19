from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    # `prefetch=False`: entre que el servidor carga el código y que la actualización crea la
    # columna, un campo de `res.company` sin él rompe cualquier lectura de la compañía
    # (patrón de rental_custom/models/res_company.py).
    enteza_dia_liberacion = fields.Selection(
        [('0', "Lunes"), ('1', "Martes"), ('2', "Miércoles"), ('3', "Jueves"),
         ('4', "Viernes"), ('5', "Sábado"), ('6', "Domingo")],
        string="Día de liberación del lavado", default='2', required=True, prefetch=False,
        help="Día de la semana en que se libera el material devuelto que está en lavado.")
    enteza_hora_liberacion = fields.Float(
        string="Hora de liberación del lavado", default=0.0, prefetch=False,
        help="Hora local (de 0 a 24) a la que se libera ese día.")

    enteza_congelacion_activa = fields.Boolean(
        string="Congelar pedidos de alquiler", default=False, prefetch=False,
        help="Un pedido de alquiler confirmado no se puede cambiar desde el día y la hora "
             "indicados antes del evento: los cambios van como ampliación.")
    enteza_congelacion_dia = fields.Selection(
        [('0', "Lunes"), ('1', "Martes"), ('2', "Miércoles"), ('3', "Jueves"),
         ('4', "Viernes"), ('5', "Sábado"), ('6', "Domingo")],
        string="Día de congelación", default='1', required=True, prefetch=False,
        help="Último día de la semana, anterior a la fecha del evento, en que empieza la "
             "preparación del pedido.")
    enteza_congelacion_hora = fields.Float(
        string="Hora de congelación", default=9.0, prefetch=False,
        help="Hora local (de 0 a 24) a la que se congela ese día.")

    @api.constrains('enteza_congelacion_hora')
    def _check_enteza_congelacion_hora(self):
        for company in self:
            if not 0.0 <= company.enteza_congelacion_hora < 24.0:
                raise ValidationError(
                    self.env._("La hora de congelación tiene que estar entre 00:00 y 23:59."))

    def _enteza_tz(self):
        self.ensure_one()
        return pytz.timezone(self.partner_id.tz or 'Europe/Madrid')

    def _enteza_fecha_local(self, momento):
        """Fecha local (date) de un datetime UTC naive; False si `momento` está vacío."""
        self.ensure_one()
        if not momento:
            return False
        return pytz.utc.localize(momento).astimezone(self._enteza_tz()).date()

    def _enteza_momento_congelacion(self, fecha_base):
        """Momento (UTC naive) en que se congela un pedido cuya fecha base es `fecha_base`.

        Es el último «día/hora de congelación» local estrictamente anterior a las 00:00 de
        `fecha_base` (un `date`). Pura: no escribe nada. Devuelve False sin fecha base.
        """
        self.ensure_one()
        if not fecha_base:
            return False
        tz = self._enteza_tz()
        hora, minuto = divmod(int(round(self.enteza_congelacion_hora * 60)), 60)
        dia = int(self.enteza_congelacion_dia)
        vispera = fecha_base - timedelta(days=1)
        dia_congelacion = vispera - timedelta(days=(vispera.weekday() - dia) % 7)
        # Se localiza la hora local: el cambio de hora no la desplaza.
        local = tz.localize(datetime.combine(dia_congelacion, time(hora, minuto)))
        return local.astimezone(pytz.utc).replace(tzinfo=None)

    @api.constrains('enteza_hora_liberacion')
    def _check_enteza_hora_liberacion(self):
        for company in self:
            if not 0.0 <= company.enteza_hora_liberacion < 24.0:
                raise ValidationError(
                    self.env._("La hora de liberación tiene que estar entre 00:00 y 23:59."))

    def _enteza_fecha_liberacion(self, fecha, horas):
        """Fecha de liberación del material devuelto en `fecha` (UTC naive).

        `max(primer «día/hora de liberación» local estrictamente posterior a `fecha`,
        fecha + horas)`. Pura: no escribe nada. Devuelve UTC naive.
        """
        self.ensure_one()
        tz = pytz.timezone(self.partner_id.tz or 'Europe/Madrid')
        local = pytz.utc.localize(fecha).astimezone(tz)
        hora, minuto = divmod(int(round(self.enteza_hora_liberacion * 60)), 60)
        dia = int(self.enteza_dia_liberacion)
        base = local.date() + timedelta(days=(dia - local.weekday()) % 7)
        candidata = tz.localize(datetime.combine(base, time(hora, minuto)))
        if candidata <= local:
            # Se vuelve a localizar el naive: el cambio de hora no desplaza la hora local.
            candidata = tz.localize(
                datetime.combine(base + timedelta(days=7), time(hora, minuto)))
        candidata_utc = candidata.astimezone(pytz.utc).replace(tzinfo=None)
        return max(candidata_utc, fecha + timedelta(hours=horas or 0.0))
