"""Spec 014, AC12: el panel y el parte del día muestran el lugar del evento."""
from odoo.tests import tagged

from odoo.addons.rental_custom.tests.common_lugar import LugarCommon


@tagged('post_install', '-at_install', 'enteza_014')
class TestPanelLugar(LugarCommon):

    def test_ac12_panel_y_parte_del_dia(self):
        pedido = self._alquiler(partner_shipping_id=self.entrega.id)

        def parte():
            return self.env['ir.actions.report']._render_qweb_html(
                'enteza_panel_eventos.parte_dia', pedido.ids,
                data={'dia': '2027-06-19', 'modo': 'evento'})[0].decode()

        self.assertEqual(pedido._enteza_panel_datos_pedidos()[0]['lugar'],
                         self.entrega.display_name)
        self.assertIn('Entrega distinta (test)', parte())
        pedido.enteza_lugar_id = self._lugar('Hacienda (test)', localidad='Jerez')
        self.assertEqual(pedido._enteza_panel_datos_pedidos()[0]['lugar'],
                         'Hacienda (test) · Jerez')
        html = parte()
        self.assertIn('Hacienda (test) · Jerez', html)
        self.assertNotIn('Entrega distinta (test)', html)
