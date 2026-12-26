"""Cuándo ofrece el portal el asistente de boda, y entrada a sus tres llamadas (spec 015, AC7,
AC9, AC13 y AC15).

Como el resto de `_enteza_portal_*`, esperan un pedido ya `sudo()`-ado por el controlador. Sin
reglas que filtren, cada búsqueda pide explícitamente la compañía del pedido.
"""
from odoo import _, models
from odoo.exceptions import UserError

from odoo.addons.enteza_portal_pedidos.models.sale_order_evento import MAX_COMENSALES


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # ------------------------------------------------------------------ disponibilidad
    def _enteza_portal_boda_es_boda(self):
        """D1: «Boda» es el registro, se llame como se llame."""
        tipo = self.env.ref('rental_custom.tipo_evento_boda', raise_if_not_found=False)
        return bool(tipo and tipo.active and self.enteza_tipo_evento_id == tipo)

    def _enteza_portal_boda_cobro_plaza(self):
        ajustes = self.env['enteza.boda.ajustes'].search(
            [('company_id', '=', self.company_id.id)], limit=1)
        plaza = ajustes.producto_plaza_id
        return any(linea.enteza_boda_cobro or (plaza and linea.product_id == plaza)
                   for linea in self.order_line)

    def _enteza_portal_boda_disponible(self):
        self.ensure_one()
        return bool(
            self._enteza_portal_boda_es_boda() and self.event_date
            and 1 <= self.place_number <= MAX_COMENSALES and self.enteza_boda_visible
            and not self._enteza_portal_boda_cobro_plaza())

    def _enteza_portal_boda_exigir(self):
        self._enteza_portal_check_composing()
        if not self._enteza_portal_boda_disponible():
            raise UserError(_(
                "El asistente de boda no está disponible en esta solicitud. Para usarlo, el tipo "
                "de evento tiene que ser Boda, con fecha y número de comensales."))

    # ------------------------------------------------------------------ cabecera (AC13)
    def _enteza_portal_boda_calculado_para(self):
        """Comensales de la última pasada del asistente, o `False`."""
        for asistente in self.enteza_boda_asistente_ids.sorted('id', reverse=True):
            if asistente.enteza_portal_aplicado:
                return asistente.enteza_portal_aplicado.get('plazas') or False
        return False

    def _enteza_portal_payload_cabecera(self):
        cabecera = super()._enteza_portal_payload_cabecera()
        para = self._enteza_portal_boda_calculado_para()
        cabecera['boda'] = {
            'disponible': self._enteza_portal_boda_disponible(),
            'calculado_para': para,
            'desfasado': bool(para and (
                para != self.place_number or not self._enteza_portal_boda_es_boda())),
        }
        return cabecera

    # ------------------------------------------------------------------ repetir
    def action_enteza_portal_repetir(self, partner, omitidas=None, avisos=None):
        """Lo copiado cuenta como puesto a mano: fuera marcas y foto del asistente."""
        destino = super().action_enteza_portal_repetir(partner, omitidas, avisos)
        destino.order_line.filtered('enteza_boda_asistente_id').write(
            {'enteza_boda_asistente_id': False, 'enteza_boda_huella': False})
        destino.enteza_boda_asistente_ids.write({'enteza_portal_aplicado': False})
        return destino

    # ------------------------------------------------------------------ las tres llamadas
    def _enteza_portal_boda_asistente(self):
        """El último del pedido, el mismo que abre el comercial (AC14)."""
        self.ensure_one()
        asistente = self.env['enteza.boda.asistente'].search(
            [('order_id', '=', self.id)], order='id desc', limit=1)
        return asistente.with_company(self.company_id)

    def _enteza_portal_boda_abrir(self):
        self._enteza_portal_boda_exigir()
        asistente = self._enteza_portal_boda_asistente()
        if not asistente:
            asistente = self.env['enteza.boda.asistente'].with_company(self.company_id).create(
                {'order_id': self.id})
        return asistente._enteza_portal_abrir()

    def _enteza_portal_boda_paso(self, paso, sentido, respuestas=None):
        self._enteza_portal_boda_exigir()
        return self._enteza_portal_boda_abierto()._enteza_portal_mover(
            paso, sentido, respuestas)

    def _enteza_portal_boda_aplicar(self):
        self._enteza_portal_boda_exigir()
        return self._enteza_portal_boda_abierto()._enteza_portal_aplicar()

    def _enteza_portal_boda_abierto(self):
        asistente = self._enteza_portal_boda_asistente()
        if not asistente:
            raise UserError(_("Vuelve a abrir el asistente."))
        return asistente
