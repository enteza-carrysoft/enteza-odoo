"""Datos del evento en el pedido de alquiler y sus avisos (spec 014, AC8-AC16).

Los demás módulos solo usan `_enteza_lugar_evento()`. `enteza_logistica` sobrescribe
`_enteza_pedido_evento()` y `_enteza_dominio_traspaso()` para las ampliaciones.
"""
from datetime import datetime, time

import pytz
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from . import enteza_horas

ZONA = pytz.timezone('Europe/Madrid')  # las horas son hora de España, no la del usuario
CAMPOS_HORA_PEDIDO = ('enteza_hora_evento', 'enteza_hora_entrega', 'enteza_hora_recogida')
INTERNO = 'base.group_user'


def _momento(dia, hora):
    """`datetime` con zona de España para que los cambios de hora cuenten bien."""
    return ZONA.localize(datetime.combine(dia, time(*divmod(enteza_horas.a_minutos(hora), 60))))


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # `prefetch=False`: entre que llega el código y se actualiza el módulo las columnas no existen.
    enteza_lugar_id = fields.Many2one(
        'enteza.lugar', string="Lugar del evento", ondelete='restrict', index='btree_not_null',
        prefetch=False, copy=False, groups=INTERNO)
    enteza_tipo_evento_id = fields.Many2one(
        'enteza.tipo.evento', string="Tipo de evento", ondelete='restrict',
        index='btree_not_null', prefetch=False, copy=False, groups=INTERNO)
    enteza_hora_evento = fields.Char(
        string="Hora del evento", default='14:00', prefetch=False, copy=False)
    enteza_hora_entrega = fields.Char(string="Hora de entrega", prefetch=False, copy=False)
    enteza_hora_recogida = fields.Char(string="Hora de recogida", prefetch=False, copy=False)
    enteza_lugar_evento = fields.Char(
        string="Lugar del evento (texto)", compute='_compute_enteza_lugar_evento',
        groups=INTERNO)
    enteza_lugar_resumen = fields.Html(
        string="Datos del lugar", compute='_compute_enteza_lugar_resumen', groups=INTERNO)
    enteza_avisos_evento = fields.Text(
        string="Avisos del evento", compute='_compute_enteza_avisos_evento', groups=INTERNO)

    # ------------------------------------------------------------- enganches
    def _enteza_pedido_evento(self):
        """Pedido del que salen los datos del evento."""
        self.ensure_one()
        return self

    def _enteza_lugar_evento(self):
        """Lugar del evento de este pedido (vacío si no tiene)."""
        self.ensure_one()
        # sudo: informes y calendario los abren usuarios que pueden no ver el pedido principal
        return self._enteza_pedido_evento().sudo().enteza_lugar_id

    @api.model
    def _enteza_dominio_traspaso(self):
        return [('is_rental_order', '=', True), ('state', '!=', 'cancel')]

    # --------------------------------------------------------------- cálculos
    @api.depends('enteza_lugar_id.name', 'enteza_lugar_id.localidad')
    def _compute_enteza_lugar_evento(self):
        for pedido in self:
            pedido.enteza_lugar_evento = pedido._enteza_lugar_evento().display_name or False

    @api.depends(
        'enteza_lugar_id.name', 'enteza_lugar_id.direccion', 'enteza_lugar_id.codigo_postal',
        'enteza_lugar_id.localidad', 'enteza_lugar_id.vehiculo_max',
        'enteza_lugar_id.observaciones_acceso', 'enteza_lugar_id.excepciones_horario',
        'enteza_lugar_id.entrega_desde', 'enteza_lugar_id.entrega_hasta',
        'enteza_lugar_id.recogida_desde', 'enteza_lugar_id.recogida_hasta',
        'enteza_lugar_id.contacto', 'enteza_lugar_id.metre',
        'enteza_lugar_id.telefono_fijo', 'enteza_lugar_id.telefono_movil')
    def _compute_enteza_lugar_resumen(self):
        for pedido in self:
            lugar = pedido._enteza_lugar_evento()
            lineas = pedido._enteza_lineas_resumen(lugar) if lugar else []
            pedido.enteza_lugar_resumen = Markup('<ul class="mb-0">%s</ul>') % Markup('').join(
                Markup('<li><strong>%s:</strong> %s</li>') % (
                    rotulo, Markup('<br/>').join(str(valor).splitlines()))
                for rotulo, valor in lineas) if lineas else False

    def _enteza_lineas_resumen(self, lugar):
        """[(rótulo, texto)] del lugar, solo con lo que tiene dato."""
        vehiculos = dict(lugar._fields['vehiculo_max']._description_selection(self.env))
        franja = {
            tramo: "de %s a %s" % (lugar[tramo + '_desde'], lugar[tramo + '_hasta'])
            if lugar[tramo + '_desde'] and lugar[tramo + '_hasta'] else False
            for tramo in ('entrega', 'recogida')}
        lineas = [
            ("Dirección", lugar._enteza_direccion_texto()),
            ("Vehículo máximo",
             lugar.vehiculo_max != 'sin_definir' and vehiculos.get(lugar.vehiculo_max)),
            ("Observaciones de acceso", lugar.observaciones_acceso),
            ("Franja de entrega", franja['entrega']),
            ("Franja de recogida", franja['recogida']),
            ("Excepciones de horario", lugar.excepciones_horario),
            ("Persona de contacto", lugar.contacto),
            ("Metre principal", lugar.metre),
            ("Teléfono fijo", lugar.telefono_fijo),
            ("Teléfono móvil", lugar.telefono_movil),
        ]
        return [(rotulo, valor) for rotulo, valor in lineas if valor]

    @api.depends(
        'is_rental_order', 'enteza_lugar_id.entrega_desde', 'enteza_lugar_id.entrega_hasta',
        'enteza_lugar_id.recogida_desde', 'enteza_lugar_id.recogida_hasta',
        'enteza_lugar_id.antelacion_max_horas', 'enteza_hora_evento', 'enteza_hora_entrega',
        'enteza_hora_recogida', 'event_date', 'rental_start_date')
    def _compute_enteza_avisos_evento(self):
        for pedido in self:
            lugar = pedido.is_rental_order and pedido._enteza_lugar_evento()
            avisos = [] if not lugar else [
                pedido._enteza_aviso_franja(lugar, 'entrega'),
                pedido._enteza_aviso_franja(lugar, 'recogida'),
                pedido._enteza_aviso_antelacion(lugar),
            ]
            pedido.enteza_avisos_evento = '\n'.join(a for a in avisos if a) or False

    def _enteza_aviso_franja(self, lugar, tramo):
        hora = self['enteza_hora_' + tramo]
        desde, hasta = lugar[tramo + '_desde'], lugar[tramo + '_hasta']
        if enteza_horas.en_franja(hora, desde, hasta) is not False:
            return False
        return self.env._(
            "La hora de %(tramo)s (%(hora)s) está fuera de la franja de %(tramo)s del lugar: "
            "de %(desde)s a %(hasta)s.", tramo=tramo,
            hora=enteza_horas.normalizar(hora), desde=desde, hasta=hasta)

    def _enteza_aviso_antelacion(self, lugar):
        maximo = lugar.antelacion_max_horas
        horas = (self.enteza_hora_evento, self.enteza_hora_entrega)
        if (maximo <= 0 or not self.event_date or not self.rental_start_date
                or any(enteza_horas.a_minutos(h) is None for h in horas)):
            return False
        # Del inicio del alquiler solo cuenta el día en España.
        dia_entrega = pytz.utc.localize(self.rental_start_date).astimezone(ZONA).date()
        diferencia = (_momento(self.event_date, horas[0])
                      - _momento(dia_entrega, horas[1])).total_seconds() / 3600.0
        if diferencia <= maximo + 1e-6:
            return False
        return self.env._(
            "Entre la entrega y el evento hay %(horas)s h; el máximo del lugar es %(maximo)s h.",
            horas='%g' % round(diferencia, 2), maximo='%g' % maximo)

    # ------------------------------------------------------------ escritura
    @api.constrains(*CAMPOS_HORA_PEDIDO)
    def _check_enteza_horas(self):
        for pedido in self:
            for campo in CAMPOS_HORA_PEDIDO:
                if pedido[campo] and enteza_horas.a_minutos(pedido[campo]) is None:
                    raise ValidationError(self.env._(
                        "%(campo)s: «%(valor)s» no es una hora válida (HH:MM).",
                        campo=pedido._fields[campo].string, valor=pedido[campo]))

    @api.model_create_multi
    def create(self, vals_list):
        return super().create(
            [enteza_horas.normalizar_vals(v, CAMPOS_HORA_PEDIDO) for v in vals_list])

    def write(self, vals):
        return super().write(enteza_horas.normalizar_vals(vals, CAMPOS_HORA_PEDIDO))

    def copy_data(self, default=None):
        """Duplicar lleva lugar, tipo y hora del evento; no las horas de entrega y recogida."""
        default = dict(default or {})
        vals_list = super().copy_data(default)
        interno = self.env.su or self.env.user._is_internal()
        for pedido, vals in zip(self, vals_list):
            # sudo: en una ampliación los datos son los del principal
            origen = pedido._enteza_pedido_evento().sudo()
            # La hora se copia también vacía: si no, el valor por defecto la pondría a 14:00.
            nuevos = {'enteza_hora_evento': origen.enteza_hora_evento}
            if interno:
                nuevos['enteza_lugar_id'] = origen.enteza_lugar_id.filtered('active').id
                nuevos['enteza_tipo_evento_id'] = (
                    origen.enteza_tipo_evento_id.filtered('active').id)
            vals.update({c: v for c, v in nuevos.items() if c not in default})
        return vals_list
