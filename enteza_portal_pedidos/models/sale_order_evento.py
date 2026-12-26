"""Datos del evento en la solicitud del portal (spec 015, AC1-AC6).

Los comensales van a `place_number` y el resto a los campos de la spec 014 (`rental_custom`).
El lugar libre (nombre y localidad escritos por el cliente) solo se guarda en el pedido: el
portal nunca crea lugares en el catálogo.

Como el resto de `_enteza_portal_*`, esperan un pedido ya `sudo()`-ado por el controlador. Sin
reglas que filtren, cada búsqueda pide explícitamente los registros activos.
"""
from odoo import _, api, fields, models
from odoo.exceptions import UserError

from odoo.addons.rental_custom.models import enteza_horas

INTERNO = 'base.group_user'
MAX_COMENSALES = 100000
MAX_TEXTO_LUGAR = 120
MAX_LUGARES = 20
CLAVES_EVENTO = {
    'tipo_id', 'comensales', 'hora_evento', 'hora_entrega', 'hora_recogida', 'lugar_id',
    'lugar_libre',
}


def _vacio(valor):
    """Sin indicar. El 0 no lo es: es una cantidad mal puesta."""
    return valor is None or valor is False or valor == ''


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # `prefetch=False`: entre que llega el código y se actualiza el módulo las columnas no existen.
    enteza_portal_lugar_nombre = fields.Char(
        string="Lugar escrito por el cliente", copy=False, prefetch=False, groups=INTERNO)
    enteza_portal_lugar_localidad = fields.Char(
        string="Localidad escrita por el cliente", copy=False, prefetch=False, groups=INTERNO)
    enteza_portal_lugar_pendiente = fields.Boolean(
        string="Lugar por dar de alta", compute='_compute_enteza_portal_lugar_pendiente',
        copy=False, prefetch=False, groups=INTERNO)

    @api.depends('enteza_portal_lugar_nombre', 'enteza_lugar_id')
    def _compute_enteza_portal_lugar_pendiente(self):
        for pedido in self:
            pedido.enteza_portal_lugar_pendiente = bool(
                pedido.enteza_portal_lugar_nombre and not pedido.enteza_lugar_id)

    # ------------------------------------------------------------------
    # Escritura: lista blanca; vacío se admite (borrador), mal formado no
    # ------------------------------------------------------------------

    def _enteza_portal_escribir_evento(self, evento):
        """Escribe solo las claves de `evento` que llegan."""
        self.ensure_one()
        if not isinstance(evento, dict) or set(evento) - CLAVES_EVENTO:
            raise UserError(_("Los datos del evento no son válidos."))
        vals = {}
        if 'tipo_id' in evento:
            vals['enteza_tipo_evento_id'] = self._enteza_portal_leer_activo(
                'enteza.tipo.evento', evento['tipo_id'], _("El tipo de evento no está disponible."))
        if 'comensales' in evento:
            vals['place_number'] = self._enteza_portal_leer_comensales(evento['comensales'])
        for clave in ('hora_evento', 'hora_entrega', 'hora_recogida'):
            if clave in evento:
                vals['enteza_' + clave] = self._enteza_portal_leer_hora(evento[clave])
        vals.update(self._enteza_portal_leer_lugar(evento))
        if vals:
            self.write(vals)

    def _enteza_portal_leer_activo(self, modelo, valor, error):
        """Id de un registro activo de `modelo`, o `False` si no se indica."""
        if _vacio(valor):
            return False
        if (not isinstance(valor, int) or isinstance(valor, bool)
                or not self.env[modelo].search_count(
                    [('id', '=', valor), ('active', '=', True)])):
            raise UserError(error)
        return valor

    def _enteza_portal_leer_comensales(self, valor):
        if _vacio(valor):
            return 0
        if (not isinstance(valor, int) or isinstance(valor, bool)
                or not 1 <= valor <= MAX_COMENSALES):
            raise UserError(_(
                "El número de comensales tiene que ser un número entero entre 1 y %s.",
                MAX_COMENSALES))
        return valor

    def _enteza_portal_leer_hora(self, valor):
        if _vacio(valor):
            return False
        if not isinstance(valor, str) or enteza_horas.a_minutos(valor) is None:
            raise UserError(_("Hay una hora que no es válida. Revísala."))
        return valor

    def _enteza_portal_leer_texto_lugar(self, valor):
        if _vacio(valor):
            return False
        if not isinstance(valor, str):
            raise UserError(_("El lugar no es válido."))
        texto = ' '.join(valor.split())
        if len(texto) > MAX_TEXTO_LUGAR:
            raise UserError(_(
                "El nombre y la localidad del lugar admiten %s caracteres como máximo.",
                MAX_TEXTO_LUGAR))
        return texto or False

    def _enteza_portal_leer_lugar(self, evento):
        """Valores del lugar. Elegir uno del catálogo vacía el libre, y al revés."""
        vals = {}
        lugar_id = False
        if 'lugar_id' in evento:
            lugar_id = self._enteza_portal_leer_activo(
                'enteza.lugar', evento['lugar_id'], _("Ese lugar ya no está disponible."))
            vals['enteza_lugar_id'] = lugar_id
        if 'lugar_libre' in evento:
            libre = evento['lugar_libre'] or {}
            if not isinstance(libre, dict) or set(libre) - {'nombre', 'localidad'}:
                raise UserError(_("El lugar no es válido."))
            nombre = self._enteza_portal_leer_texto_lugar(libre.get('nombre'))
            localidad = self._enteza_portal_leer_texto_lugar(libre.get('localidad'))
            if lugar_id and (nombre or localidad):
                raise UserError(_("Elige un lugar de la lista o escríbelo, pero no las dos cosas."))
            if nombre or localidad:
                vals['enteza_lugar_id'] = False
            if not lugar_id:
                vals['enteza_portal_lugar_nombre'] = nombre
                vals['enteza_portal_lugar_localidad'] = localidad
        if lugar_id:
            vals['enteza_portal_lugar_nombre'] = False
            vals['enteza_portal_lugar_localidad'] = False
        return vals

    # ------------------------------------------------------------------
    # Lectura
    # ------------------------------------------------------------------

    def _enteza_portal_payload_evento(self):
        """Un lugar o un tipo archivados después se tratan como no indicados."""
        self.ensure_one()
        tipo = self.enteza_tipo_evento_id.filtered('active')
        lugar = self.enteza_lugar_id
        libre = False
        if not lugar and (self.enteza_portal_lugar_nombre or self.enteza_portal_lugar_localidad):
            libre = {
                'nombre': self.enteza_portal_lugar_nombre or '',
                'localidad': self.enteza_portal_lugar_localidad or '',
            }
        avisos = [] if lugar and not lugar.active else (
            self.enteza_avisos_evento or '').splitlines()
        return {
            'tipo_id': tipo.id or False,
            'tipo_nombre': tipo.name or False,
            'comensales': self.place_number or False,
            'hora_evento': self.enteza_hora_evento or False,
            'hora_entrega': self.enteza_hora_entrega or False,
            'hora_recogida': self.enteza_hora_recogida or False,
            'lugar': lugar._enteza_portal_ficha() if lugar.filtered('active') else False,
            'lugar_libre': libre,
            'lugar_texto': self._enteza_portal_texto_lugar(),
            'avisos_evento': avisos,
            'faltan': self._enteza_portal_faltan_evento(),
        }

    def _enteza_portal_texto_lugar(self):
        self.ensure_one()
        lugar = self.enteza_lugar_id
        if lugar:
            return lugar.display_name if lugar.active else ''
        return ' · '.join(t for t in (
            self.enteza_portal_lugar_nombre, self.enteza_portal_lugar_localidad) if t)

    def _enteza_portal_faltan_evento(self):
        """Lo que impide enviar (AC2), dicho para el cliente."""
        self.ensure_one()
        faltan = []
        if not self.enteza_tipo_evento_id.filtered('active'):
            faltan.append(_("el tipo de evento"))
        if not 1 <= self.place_number <= MAX_COMENSALES:
            faltan.append(_("el número de comensales (entre 1 y %s)", MAX_COMENSALES))
        if not self.event_date:
            faltan.append(_("la fecha del evento"))
        lugar = self.enteza_lugar_id
        nombre = self.enteza_portal_lugar_nombre
        localidad = self.enteza_portal_lugar_localidad
        if not lugar and (nombre or localidad):
            if not (nombre and localidad):
                faltan.append(_("el nombre y la localidad del lugar"))
        elif not lugar.filtered('active'):
            faltan.append(_("el lugar del evento"))
        return faltan

    def _enteza_portal_exigir_evento(self):
        faltan = self._enteza_portal_faltan_evento()
        if faltan:
            raise UserError(_(
                "Faltan datos del evento: %s. Complétalos antes de enviar la solicitud.",
                ', '.join(faltan)))

    def _enteza_portal_tipos_evento(self):
        return [
            {'id': tipo.id, 'name': tipo.name}
            for tipo in self.env['enteza.tipo.evento'].search([('active', '=', True)])
        ]

    def _enteza_portal_buscar_lugares(self, texto):
        """Fichas públicas de lugares activos cuyo nombre o localidad tengan cada palabra."""
        self.ensure_one()
        palabras = texto[:100].split() if isinstance(texto, str) else []
        if len(''.join(palabras)) < 2:
            return []
        dominio = [('active', '=', True)]
        for palabra in palabras:
            # `%` y `_` se buscan como letras, no como comodines.
            valor = palabra.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
            dominio += ['|', ('name', 'ilike', valor), ('localidad', 'ilike', valor)]
        lugares = self.env['enteza.lugar'].search(dominio, limit=MAX_LUGARES)
        return [lugar._enteza_portal_ficha() for lugar in lugares]

    # ------------------------------------------------------------------
    # Repetir
    # ------------------------------------------------------------------

    def _enteza_portal_copiar_evento(self, origen):
        """Tipo, comensales y lugar de `origen`, si los tiene. Ni fecha ni horas."""
        self.ensure_one()
        # sudo: en una ampliación los datos son los del pedido principal.
        origen = origen._enteza_pedido_evento().sudo()
        vals = {}
        tipo = origen.enteza_tipo_evento_id.filtered('active')
        if tipo:
            vals['enteza_tipo_evento_id'] = tipo.id
        if origen.place_number:
            vals['place_number'] = origen.place_number
        lugar = origen.enteza_lugar_id
        nombre = origen.enteza_portal_lugar_nombre
        localidad = origen.enteza_portal_lugar_localidad
        if lugar.filtered('active') or (not lugar and (nombre or localidad)):
            vals.update({
                'enteza_lugar_id': lugar.id,
                'enteza_portal_lugar_nombre': False if lugar else nombre,
                'enteza_portal_lugar_localidad': False if lugar else localidad,
            })
        if vals:
            self.write(vals)
