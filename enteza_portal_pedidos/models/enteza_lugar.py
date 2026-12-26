"""Lo que el portal enseña de un lugar (spec 015, AC3).

Es el ÚNICO sitio del portal que convierte un lugar en datos: las claves son fijas y no hay
contacto, metre, teléfonos, correo, observaciones de acceso ni excepciones de horario.
"""
from odoo import models


class EntezaLugar(models.Model):
    _inherit = 'enteza.lugar'

    def _enteza_portal_ficha(self):
        self.ensure_one()
        vehiculos = dict(self._fields['vehiculo_max']._description_selection(self.env))
        franjas = {
            tramo: "de %s a %s" % (self[tramo + '_desde'], self[tramo + '_hasta'])
            if self[tramo + '_desde'] and self[tramo + '_hasta'] else False
            for tramo in ('entrega', 'recogida')}
        return {
            'id': self.id,
            'nombre': self.name,
            'localidad': self.localidad or False,
            'direccion': self._enteza_direccion_texto() or False,
            'mapa': self._enteza_url_mapa(),
            'entrega': franjas['entrega'],
            'recogida': franjas['recogida'],
            'vehiculo': (self.vehiculo_max != 'sin_definir'
                         and vehiculos.get(self.vehiculo_max)) or False,
        }
