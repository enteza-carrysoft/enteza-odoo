from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import LogisticaCommon


@tagged('post_install', '-at_install')
class TestLiberacion(LogisticaCommon):
    """AC15-AC18."""

    def setUp(self):
        super().setUp()
        self._dar_stock(1000)
        self.pedido = self._pedido(100, self._ahora_mas(days=-5), self._ahora_mas(days=-4))
        self.linea = self.pedido.order_line
        self.linea.qty_returned = 100
        self.devolucion = self._ahora_mas(days=-4)
        self.futura = self._ahora_mas(days=3)

    def _registro(self, liberacion=None, cantidad=100):
        return self._lavado(self.linea, cantidad, self.devolucion, liberacion or self.futura)

    def _mensajes(self):
        return self.env['mail.message'].search([
            ('model', '=', 'sale.order'), ('res_id', '=', self.pedido.id),
            ('message_type', '=', 'comment')])

    def test_terminar_antes_de_fecha_libera_y_marca_urgente(self):
        registro = self._registro()
        registro.with_user(self.user_puesto).action_terminar()
        self.assertEqual(registro.estado, 'liberado')
        self.assertTrue(registro.urgente)
        self.assertLess(registro.fecha_liberacion, self.futura)
        mensaje = self._mensajes()[:1]
        self.assertEqual(mensaje.author_id, self.user_puesto.partner_id)
        self.assertIn(self.producto.name, mensaje.body)

    def test_terminar_despues_de_fecha_conserva_la_prevista(self):
        pasada = self._ahora_mas(days=-1)
        registro = self._registro(liberacion=pasada)
        mensajes_antes = len(self._mensajes())
        registro.with_user(self.user_puesto).action_terminar()
        self.assertEqual(registro.fecha_liberacion, pasada)
        self.assertFalse(registro.urgente)
        self.assertEqual(len(self._mensajes()), mensajes_antes)

    def test_terminar_sin_grupo_o_ya_liberado(self):
        registro = self._registro()
        with self.assertRaises(AccessError):
            registro.with_user(self.user_comercial).action_terminar()
        registro.with_user(self.user_puesto).action_terminar()
        with self.assertRaises(UserError):
            registro.with_user(self.user_puesto).action_terminar()

    def test_terminar_puesto_de_otro_almacen(self):
        self.user_puesto.enteza_warehouse_ids = self.almacen_b
        with self.assertRaises(AccessError):
            self._registro().with_user(self.user_puesto).action_terminar()

    def test_liberar_parte_divide(self):
        registro = self._registro(cantidad=100)
        registro.with_user(self.user_responsable)._enteza_liberar_parte(30, 'Cliente urgente')
        self.assertEqual(registro.estado, 'abierto')
        self.assertEqual(registro.cantidad, 70)
        self.assertEqual(registro.fecha_liberacion, self.futura)
        parte = self.env['enteza.logistica.lavado'].search([('origen_id', '=', registro.id)])
        self.assertEqual(parte.cantidad, 30)
        self.assertEqual(parte.estado, 'liberado')
        self.assertTrue(parte.urgente)
        self.assertFalse(parte.move_id)
        self.assertTrue(self._mensajes())

    def test_liberar_parte_entera(self):
        registro = self._registro(cantidad=100)
        registro.with_user(self.user_responsable)._enteza_liberar_parte(100, 'Todo')
        self.assertEqual(registro.estado, 'liberado')
        self.assertTrue(registro.urgente)

    def test_liberar_parte_rechazos(self):
        registro = self._registro(cantidad=100)
        resp = registro.with_user(self.user_responsable)
        for cantidad, motivo in ((0, 'x'), (-1, 'x'), (101, 'x'), (10, ''), (10, '   ')):
            with self.assertRaises(UserError):
                resp._enteza_liberar_parte(cantidad, motivo)
        with self.assertRaises(AccessError):
            registro.with_user(self.user_puesto)._enteza_liberar_parte(10, 'x')

    def test_dos_liberaciones_seguidas_no_superan_lo_abierto(self):
        registro = self._registro(cantidad=100)
        resp = registro.with_user(self.user_responsable)
        resp._enteza_liberar_parte(70, 'Primera')
        with self.assertRaises(UserError):
            resp._enteza_liberar_parte(70, 'Segunda')

    def test_liberar_parte_en_registro_no_abierto(self):
        registro = self._registro()
        registro.with_user(self.user_puesto).action_terminar()
        with self.assertRaises(UserError):
            registro.with_user(self.user_responsable)._enteza_liberar_parte(1, 'x')

    def test_cambiar_fecha(self):
        registro = self._registro()
        nueva = self._ahora_mas(days=6)
        registro.with_user(self.user_responsable)._enteza_cambiar_fecha(nueva, 'Falta jabón')
        self.assertEqual(registro.fecha_liberacion, nueva)
        self.assertEqual(self.linea.enteza_liberacion_hasta, nueva)
        self.assertTrue(self._mensajes())
        self.assertFalse(registro.urgente)

    def test_cambiar_fecha_rechazos(self):
        registro = self._registro()
        resp = registro.with_user(self.user_responsable)
        with self.assertRaises(UserError):
            resp._enteza_cambiar_fecha(self.devolucion.replace(year=2000), 'x')
        with self.assertRaises(UserError):
            resp._enteza_cambiar_fecha(self.futura, ' ')
        registro.with_user(self.user_puesto).action_terminar()
        with self.assertRaises(UserError):
            resp._enteza_cambiar_fecha(self.futura, 'x')
