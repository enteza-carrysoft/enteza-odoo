"""AC1 y AC5: momento de congelación y estado al instalar (escritas, NO ejecutadas)."""
from datetime import date

from odoo.tests import tagged

from .common import local_a_utc
from .common_congelacion import CongelacionCommon


@tagged('post_install', '-at_install')
class TestCongelacionFecha(CongelacionCommon):

    def test_tabla_de_la_spec(self):
        """AC1: martes 09:00, febrero de 2027."""
        casos = [
            (date(2027, 2, 20), (2027, 2, 16)),  # sábado
            (date(2027, 2, 19), (2027, 2, 16)),  # viernes
            (date(2027, 2, 21), (2027, 2, 16)),  # domingo
            (date(2027, 2, 17), (2027, 2, 16)),  # miércoles
            (date(2027, 2, 16), (2027, 2, 9)),   # martes
            (date(2027, 2, 15), (2027, 2, 9)),   # lunes
        ]
        for base, esperado in casos:
            with self.subTest(base=base):
                self.assertEqual(self.company._enteza_momento_congelacion(base),
                                 local_a_utc(*esperado, 9))

    def test_hora_cero(self):
        self.company.enteza_congelacion_hora = 0.0
        self.assertEqual(self.company._enteza_momento_congelacion(date(2027, 2, 16)),
                         local_a_utc(2027, 2, 9, 0))

    def test_cambio_de_hora(self):
        """Marzo (CET→CEST) y octubre (CEST→CET): siempre las 09:00 locales."""
        self.assertEqual(self.company._enteza_momento_congelacion(date(2027, 3, 31)),
                         local_a_utc(2027, 3, 30, 9))
        self.assertEqual(self.company._enteza_momento_congelacion(date(2027, 11, 2)),
                         local_a_utc(2027, 10, 26, 9))

    def test_fecha_base_es_la_anterior(self):
        """Evento el sábado 20 con entrega el lunes 15 → martes 9."""
        pedido = self._alquiler(confirmar=False, desde=local_a_utc(2027, 2, 15, 8))
        self.assertEqual(pedido.enteza_congelado_desde, local_a_utc(2027, 2, 9, 9))

    def test_recalculo(self):
        pedido = self._alquiler(confirmar=False)
        self.assertEqual(pedido.enteza_congelado_desde, local_a_utc(2027, 2, 16, 9))
        pedido.event_date = date(2027, 2, 27)  # la entrega (20) pasa a ser la anterior
        self.assertEqual(pedido.enteza_congelado_desde, local_a_utc(2027, 2, 16, 9))
        pedido.write({'rental_start_date': local_a_utc(2027, 2, 27, 8),
                      'rental_return_date': local_a_utc(2027, 3, 1, 20)})
        self.assertEqual(pedido.enteza_congelado_desde, local_a_utc(2027, 2, 23, 9))
        self.company.enteza_congelacion_dia = '2'  # miércoles
        self.assertEqual(pedido.enteza_congelado_desde, local_a_utc(2027, 2, 24, 9))
        self.company.enteza_congelacion_hora = 13.5
        self.assertEqual(pedido.enteza_congelado_desde, local_a_utc(2027, 2, 24, 13, 30))
        self.company.partner_id.tz = 'UTC'
        self.assertEqual(pedido.enteza_congelado_desde.hour, 13)

    def test_no_alquiler_sin_momento(self):
        venta = self.env['sale.order'].create({'partner_id': self.cliente.id})
        self.assertFalse(venta.enteza_congelado_desde)

    def test_compania_nueva_desactivada(self):
        """AC5: al instalar, y en una compañía nueva, la congelación está apagada."""
        nueva = self.env['res.company'].create({'name': 'Compañía nueva (test)'})
        self.assertFalse(nueva.enteza_congelacion_activa)
        self.assertEqual(nueva.enteza_congelacion_dia, '1')
        self.assertEqual(nueva.enteza_congelacion_hora, 9.0)

    def test_recalculo_no_escribe_otros_campos(self):
        """AC5: recalcular el campo almacenado no pasa por `write()`."""
        pedido = self._alquiler()
        antes = pedido.read(['write_date', 'state', 'amount_total', 'rental_status'])[0]
        self.env.add_to_compute(pedido._fields['enteza_congelado_desde'], pedido)
        pedido.flush_recordset()
        self.assertEqual(pedido.read(['write_date', 'state', 'amount_total',
                                      'rental_status'])[0], antes)

    def test_hora_fuera_de_rango(self):
        from odoo.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            self.company.enteza_congelacion_hora = 24.0
