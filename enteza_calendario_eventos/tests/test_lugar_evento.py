"""Spec 014, AC12: el calendario muestra el lugar en vez de la dirección de entrega."""
from lxml import etree

from odoo.tests import tagged

from odoo.addons.rental_custom.tests.common_lugar import LugarCommon


@tagged('post_install', '-at_install', 'enteza_014')
class TestCalendarioLugar(LugarCommon):

    def test_ac12_etiqueta_y_ventana(self):
        pedido = self._alquiler(partner_shipping_id=self.entrega.id)
        hoy = pedido.event_calendar_label
        self.assertEqual(hoy, '%s · %s' % (
            self.cliente.display_name, self.entrega.display_name))
        pedido.enteza_lugar_id = self._lugar('Hacienda (test)', localidad='Jerez')
        self.assertEqual(pedido.event_calendar_label,
                         '%s · Hacienda (test) · Jerez' % self.cliente.display_name)

        arch = etree.fromstring(self.env.ref(
            'enteza_calendario_eventos.view_sale_order_calendar_evento').get_combined_arch())
        lugar = arch.xpath("//field[@name='enteza_lugar_evento']")[0]
        self.assertEqual(lugar.get('string'), 'Lugar del evento')
        self.assertEqual(lugar.get('invisible'), 'not enteza_lugar_evento')
        entrega = arch.xpath("//field[@name='partner_shipping_id']")[0]
        self.assertEqual(entrega.get('invisible'), 'enteza_lugar_evento')
