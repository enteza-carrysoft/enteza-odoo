"""Fechas de la solicitud (PRP v2 §7; spec 011, AC7)."""
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged

from .common import PortalPedidosMixin, dia


@tagged('post_install', '-at_install')
class TestFechas(PortalPedidosMixin, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preparar_portal()

    def _fechas(self, pedido):
        cabecera = pedido._enteza_portal_payload_cabecera()
        return cabecera['pickup_date'], cabecera['return_date']

    def _ajustada(self):
        pedido = self.solicitud()
        pedido._enteza_portal_guardar(header={
            'event_date': dia(60), 'pickup_date': dia(55), 'return_date': dia(65)})
        return pedido

    def test_automaticas(self):
        pedido = self.solicitud()
        pedido._enteza_portal_guardar(header={'event_date': dia(60)})
        self.assertEqual(self._fechas(pedido), (dia(59), dia(61)))
        self.assertFalse(pedido.enteza_portal_fechas_manuales)

    def test_las_manuales_se_conservan(self):
        pedido = self._ajustada()
        self.assertTrue(pedido.enteza_portal_fechas_manuales)
        pedido._enteza_portal_guardar(header={'event_date': dia(60)})
        pedido._enteza_portal_guardar(lines=self.cesto({self.silla: 1}))
        pedido._enteza_portal_guardar(customer_note='Hola')
        self.assertEqual(self._fechas(pedido), (dia(55), dia(65)))
        pedido.action_enteza_portal_submit(
            header={'event_date': dia(60)}, evento=self.evento_completo())
        self.assertEqual(self._fechas(pedido), (dia(55), dia(65)))

    def test_cambiar_el_evento_vuelve_a_automaticas(self):
        pedido = self._ajustada()
        resultado = pedido._enteza_portal_guardar(header={'event_date': dia(70)})
        self.assertEqual(self._fechas(pedido), (dia(69), dia(71)))
        self.assertTrue(resultado['date_warnings'])
        self.assertFalse(pedido.enteza_portal_fechas_manuales)

    def test_pedir_las_automaticas(self):
        pedido = self._ajustada()
        pedido._enteza_portal_guardar(header={'event_date': dia(60), 'fechas_auto': True})
        self.assertEqual(self._fechas(pedido), (dia(59), dia(61)))

    def test_fechas_incoherentes_o_invalidas(self):
        pedido = self.solicitud()
        for header in (
            {'event_date': dia(60), 'pickup_date': dia(61), 'return_date': dia(65)},
            {'event_date': dia(60), 'pickup_date': dia(65), 'return_date': dia(55)},
            {'event_date': '0202-05-15'}, {'event_date': 'mañana'}, {'event_date': 20270515},
            'x',
        ):
            with self.subTest(header=header), self.assertRaises(UserError):
                pedido._enteza_portal_guardar(header=header)
        self.assertFalse(pedido.event_date)

    def test_poca_antelacion_avisa_sin_bloquear(self):
        self.company.enteza_portal_dias_minimos = 5
        pedido = self.solicitud()
        resultado = pedido._enteza_portal_guardar(header={'event_date': dia(3)})
        self.assertTrue(resultado['date_warnings'])
        self.assertEqual(pedido.enteza_portal_state, 'composing')

    def test_hora_del_negocio_no_la_del_usuario(self):
        self.env.user.tz = 'America/New_York'
        pedido = self.solicitud()
        # 08:00 en Madrid: 06:00 UTC en verano y 07:00 en invierno.
        for evento, hora in (('2035-07-15', '06:00'), ('2035-01-15', '07:00')):
            pedido._enteza_portal_guardar(header={'event_date': evento})
            self.assertEqual(str(pedido.rental_start_date)[11:16], hora)
            self.assertIn('08:00', pedido._enteza_portal_textos_fechas()['entrega'])
