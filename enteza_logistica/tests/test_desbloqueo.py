"""AC8-AC10: desbloquear y volver a congelar (escritas, NO ejecutadas)."""
from odoo.exceptions import AccessError, UserError
from odoo.tests import freeze_time, tagged

from .common_congelacion import ANTES, DENTRO, DESPUES, CongelacionCommon


@tagged('post_install', '-at_install')
class TestDesbloqueo(CongelacionCommon):

    def setUp(self):
        super().setUp()
        self.pedido = self._alquiler()

    def test_desbloquear_y_cambiar(self):
        """AC8 y AC9: con motivo; después el comercial cambia y queda traza."""
        with freeze_time(DENTRO):
            self.pedido.with_user(self.user_resp_ventas)._enteza_desbloquear('Boda ampliada')
            self.assertEqual(self.pedido.enteza_estado_congelacion, 'desbloqueado')
            linea = self.pedido.order_line.with_user(self.user_comercial)
            linea.write({'product_uom_qty': 12})
            self.pedido.with_user(self.user_comercial).write({'event_date': '2027-02-21'})
            cuerpos = ' '.join(self.pedido.message_ids.mapped('body'))
            self.assertIn('Boda ampliada', cuerpos)
            self.assertIn('Pedido desbloqueado', cuerpos)
            self.assertIn('Línea cambiada con el pedido desbloqueado', cuerpos)
            self.assertIn('Cambio con el pedido desbloqueado', cuerpos)
            linea.unlink()
            self.assertIn('Línea borrada', ' '.join(self.pedido.message_ids.mapped('body')))

    def test_motivo_obligatorio(self):
        with freeze_time(DENTRO):
            for motivo in ('', '   ', False):
                with self.assertRaises(UserError):
                    self.pedido.with_user(self.user_resp_ventas)._enteza_desbloquear(motivo)

    def test_solo_congelados(self):
        presupuesto = self._alquiler(confirmar=False)
        for momento, pedido in ((ANTES, self.pedido), (DESPUES, self.pedido),
                                (DENTRO, presupuesto)):
            with freeze_time(momento), self.assertRaises(UserError):
                pedido.with_user(self.user_resp_ventas)._enteza_desbloquear('Motivo')

    def test_escritura_directa_denegada(self):
        with freeze_time(DENTRO), self.assertRaises(AccessError):
            self.pedido.with_user(self.user_resp_ventas).write({'enteza_desbloqueado': True})
        with freeze_time(DENTRO), self.assertRaises(AccessError):
            self.pedido.with_user(self.user_resp_ventas).with_context(
                enteza_desbloqueo='enteza-marca-desbloqueo').write({'enteza_desbloqueado': True})

    def test_volver_a_congelar(self):
        with freeze_time(DENTRO):
            pedido = self.pedido.with_user(self.user_resp_ventas)
            pedido._enteza_desbloquear('Primero')
            for motivo in ('', '  '):
                with self.assertRaises(UserError):
                    pedido._enteza_volver_a_congelar(motivo)
            pedido._enteza_volver_a_congelar('Ya está')
            self.assertEqual(self.pedido.enteza_estado_congelacion, 'congelado')
            with self.assertRaises(UserError):
                self.pedido.order_line.with_user(self.user_comercial).write(
                    {'product_uom_qty': 12})
            self.assertIn('Pedido congelado de nuevo',
                          ' '.join(self.pedido.message_ids.mapped('body')))

    def test_sigue_desbloqueado_hasta_la_devolucion(self):
        with freeze_time(DENTRO):
            self.pedido.with_user(self.user_resp_ventas)._enteza_desbloquear('Motivo')
        with freeze_time(DENTRO.replace(hour=23)):
            self.assertEqual(self.pedido.enteza_estado_congelacion, 'desbloqueado')
        with freeze_time(DESPUES):
            self.assertEqual(self.pedido.enteza_estado_congelacion, 'terminado')

    def test_acceso_denegado(self):
        """AC10: comercial, Puesto, Responsable sin Ventas y Responsable de otra compañía."""
        with freeze_time(DENTRO):
            for usuario in (self.user_comercial, self.user_puesto, self.user_responsable,
                            self.user_resp_stileum):
                pedido = self.pedido.with_user(usuario)
                with self.subTest(usuario=usuario.login):
                    with self.assertRaises(AccessError):
                        pedido._enteza_desbloquear('Motivo')
                    with self.assertRaises(AccessError):
                        pedido.action_enteza_abrir_desbloqueo()
            with self.assertRaises(AccessError):
                self.env['enteza.logistica.desbloqueo'].with_user(self.user_comercial).create({
                    'order_id': self.pedido.id, 'accion': 'desbloquear', 'motivo': 'x'})

    def test_almacenes_no_limitan(self):
        """AC10: los almacenes asignados (spec 009) no limitan al Responsable."""
        self.user_resp_ventas.enteza_warehouse_ids = self.almacen_b
        with freeze_time(DENTRO):
            self.pedido.with_user(self.user_resp_ventas)._enteza_desbloquear('Motivo')

    def test_asistente(self):
        with freeze_time(DENTRO):
            accion = self.pedido.with_user(self.user_resp_ventas).action_enteza_abrir_desbloqueo()
            asistente = self.env['enteza.logistica.desbloqueo'].with_user(
                self.user_resp_ventas).with_context(accion['context']).create({'motivo': 'Sí'})
            asistente.action_confirmar()
            self.assertTrue(self.pedido.enteza_desbloqueado)
