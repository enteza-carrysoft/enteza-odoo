"""Navegación del asistente en el portal (spec 015, AC8 y AC9).

Reutiliza los pasos, las validaciones y las dependencias de la spec 008. No se preguntan plazas,
cobro ni margen (`p1`, `p2`, `p9`), y no se mira ni se cambia el cobro del registro.
"""
from odoo import _, fields, models
from odoo.exceptions import UserError

PASOS_OCULTOS = ('p1', 'p2', 'p9', 'resumen')


class Asistente(models.Model):
    _inherit = 'enteza.boda.asistente'

    # Solo se puede añadir desde el portal lo que el propio portal calculó: una propuesta hecha
    # dentro de Odoo puede salir de una boda anterior, que el cliente no debe ver (AC9).
    enteza_portal_calculada = fields.Boolean(readonly=True, copy=False)

    def _rehacer_propuesta(self):
        self.write({'enteza_portal_calculada': False})
        return super()._rehacer_propuesta()

    def _enteza_portal_pasos(self):
        return [paso for paso in self._pasos_activos() if paso not in PASOS_OCULTOS]

    def _enteza_portal_abrir(self):
        """Relee el pedido y empieza por el primer paso, con las respuestas guardadas."""
        self.ensure_one()
        plazas = self.plazas
        self._cargar_desde_pedido()
        self.write({'origen': 'nuevo', 'color_filtro': False})
        if self.plazas != plazas:
            self._al_salir('p1')
        self.paso = self._enteza_portal_pasos()[0]
        return self._enteza_portal_payload_paso()

    def _enteza_portal_mover(self, paso, sentido, respuestas=None):
        """El paso siguiente o anterior o, tras el último, la propuesta."""
        self.ensure_one()
        if sentido not in ('siguiente', 'atras') or paso != self.paso:
            raise UserError(_("Vuelve a abrir el asistente."))
        if paso == 'resumen':
            if sentido != 'atras':
                raise UserError(_("Vuelve a abrir el asistente."))
            self.paso = self._enteza_portal_pasos()[-1]
            return self._enteza_portal_payload_paso()
        if paso not in self._enteza_portal_pasos():
            raise UserError(_("Vuelve a abrir el asistente."))
        self._enteza_portal_responder(paso, {} if respuestas is None else respuestas)
        if sentido == 'atras':
            pasos = self._enteza_portal_pasos()
            self.paso = pasos[max(pasos.index(paso) - 1, 0)]
            return self._enteza_portal_payload_paso()
        return self._enteza_portal_avanzar(paso)

    def _enteza_portal_avanzar(self, paso):
        self._validar_paso()
        self._al_salir(paso)
        pasos = self._enteza_portal_pasos()
        siguientes = pasos[pasos.index(paso) + 1:]
        if not siguientes:
            self.paso = 'resumen'
            self._rehacer_propuesta()
            self.enteza_portal_calculada = True
            return {'paso': 'resumen', 'propuesta': self._enteza_portal_propuesta()}
        self._al_entrar(siguientes[0])
        self.paso = siguientes[0]
        return self._enteza_portal_payload_paso()
