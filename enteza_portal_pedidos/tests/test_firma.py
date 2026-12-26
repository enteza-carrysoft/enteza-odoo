"""Quién puede confirmar un pedido y cuándo (spec 011, AC1, AC2, AC24 y AC25)."""
import json
from unittest.mock import patch

from odoo.addons.sale.models.sale_order import SaleOrder as SaleOrderNativo
from odoo.tests.common import HttpCase, tagged

from .common import PortalPedidosMixin

# PNG de 1x1.
FIRMA = ('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5'
         'ErkJggg==')


@tagged('post_install', '-at_install')
class TestFirma(PortalPedidosMixin, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preparar_portal()
        cls.company.write({'portal_confirmation_sign': True, 'portal_confirmation_pay': False})

    def _firmar(self, pedido):
        respuesta = self.url_open(
            '/my/orders/%d/accept' % pedido.id,
            data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': {
                'name': 'Cliente', 'signature': FIRMA}}),
            headers={'Content-Type': 'application/json'})
        return respuesta.json().get('result', {})

    def test_solo_se_firma_con_propuesta(self):
        pedido = self.solicitud()
        pedido.require_signature = True
        self.assertFalse(pedido._has_to_be_signed())
        pedido.action_enteza_portal_submit(
            header={'event_date': '2099-05-15'}, lines=self.cesto({self.silla: 1}),
            evento=self.evento_completo())
        self.assertFalse(pedido._has_to_be_signed())
        pedido.require_payment = True
        self.assertFalse(pedido._has_to_be_paid())
        pedido.require_payment = False
        pedido.action_enteza_portal_tomar()
        self.assertFalse(pedido._has_to_be_signed())
        pedido.action_enteza_portal_marcar_contrapropuesta()
        self.assertTrue(pedido._has_to_be_signed())

    def test_pedido_normal_se_sigue_firmando(self):
        pedido = self.env['sale.order'].create({
            'partner_id': self.cliente.id, 'require_signature': True,
            'order_line': [(0, 0, {'product_id': self.silla.id})]})
        self.assertTrue(pedido._has_to_be_signed())

    def test_ruta_nativa_rechaza_un_borrador(self):
        pedido = self.enviada()
        pedido.require_signature = True
        self.authenticate('enteza_test_cliente', 'enteza_test_cliente')
        self.assertIn('error', self._firmar(pedido))
        self.assertEqual(pedido.state, 'draft')

    def test_firmar_la_propuesta_confirma(self):
        pedido = self.propuesta()
        pedido.require_signature = True
        self.authenticate('enteza_test_cliente', 'enteza_test_cliente')
        self.assertNotIn('error', self._firmar(pedido))
        pedido.invalidate_recordset()
        self.assertEqual(pedido.state, 'sale')
        self.assertEqual(pedido.enteza_portal_state, 'closed')
        self.assertFalse(self.actividades(pedido))

    def test_enlaces_antes_y_despues_de_la_propuesta(self):
        pedido = self.enviada()
        self.assertEqual(pedido.access_url, '/my/solicitud/%d/resumen' % pedido.id)
        self.authenticate('enteza_test_cliente', 'enteza_test_cliente')
        html = self.url_open(pedido.access_url).text
        self.assertNotIn('/my/orders/%d' % pedido.id, html)
        nativa = self.url_open('/my/orders/%d' % pedido.id, allow_redirects=False)
        self.assertIn(nativa.status_code, (302, 303))
        self.assertIn('/my/solicitud/%d/resumen' % pedido.id, nativa.headers['Location'])

        pedido.action_enteza_portal_tomar()
        pedido.action_enteza_portal_marcar_contrapropuesta()
        pedido.invalidate_recordset(['access_url'])
        self.assertEqual(pedido.access_url, '/my/orders/%d' % pedido.id)
        html = self.url_open('/my/solicitud/%d/resumen' % pedido.id).text
        self.assertIn('/my/orders/%d' % pedido.id, html)

    def test_dialogo_al_confirmar_no_cierra(self):
        """`action_confirm` puede devolver el diálogo de falta de material sin confirmar."""
        pedido = self.propuesta()
        dialogo = {'type': 'ir.actions.act_window', 'res_model': 'x'}
        with patch.object(SaleOrderNativo, 'action_confirm', lambda self: dialogo):
            # Se salta el resto de módulos: aquí importa solo qué hace el portal con el valor.
            resultado = pedido.with_context(enteza_prestamo_aceptado=True).action_confirm()
        self.assertEqual(resultado, dialogo)
        self.assertEqual(pedido.enteza_portal_state, 'counter')

    def test_firma_sin_confirmar_avisa(self):
        pedido = self.propuesta()
        pedido.write({'signature': FIRMA, 'signed_by': 'Cliente'})
        with patch.object(SaleOrderNativo, 'action_confirm', lambda self: {}):
            pedido.with_user(self.user_cliente).sudo().with_context(
                enteza_prestamo_aceptado=True).action_confirm()
        self.assertTrue(pedido.enteza_portal_aceptada_el)
        actividad = self.actividades(pedido)
        self.assertEqual(len(actividad), 1)
        self.assertEqual(actividad.user_id, self.comercial)
