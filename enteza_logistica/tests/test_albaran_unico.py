"""AC17-AC22: albarán único de principal y ampliaciones (escritas, NO ejecutadas).

Necesitan las transferencias de alquiler activas (`_activar_albaranes`), que en `enteza` están
apagadas desde el 2026-10-07: estas pruebas son [P], a repetir en la copia de pruebas.
"""
from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common_congelacion import CongelacionCommon


@tagged('post_install', '-at_install')
class TestAlbaranUnico(CongelacionCommon):

    def setUp(self):
        super().setUp()
        self._activar_albaranes()
        self._dar_stock(500)
        self.principal = self._alquiler(cantidad=10)

    def _salida(self, pedido):
        return pedido.picking_ids.filtered(
            lambda p: p.picking_type_id == self.almacen.out_type_id
            and p.state not in ('done', 'cancel'))

    def _validar(self, albaran):
        for move in albaran.move_ids:
            move.quantity = move.product_uom_qty
        albaran.move_ids.picked = True
        albaran.button_validate()

    def test_mismo_albaran_aunque_impreso(self):
        """AC17 y AC19: dos ampliaciones seguidas al albarán impreso del principal."""
        albaran = self._salida(self.principal)
        self.assertEqual(len(albaran), 1)
        albaran.do_print_picking()
        self.assertTrue(albaran.printed)
        amp1 = self._ampliacion(self.principal, cantidad=5)
        amp2 = self._ampliacion(self.principal, cantidad=3)
        salidas = (amp1 | amp2).order_line.move_ids.filtered(
            lambda m: m.picking_type_id == albaran.picking_type_id)
        self.assertEqual(salidas.picking_id, albaran)
        self.assertEqual(len(albaran.move_ids), 3)
        self.assertEqual(albaran.sale_id, self.principal)
        self.assertTrue(albaran.enteza_reimprimir)
        texto = 'hay que volver a imprimirlo'
        for registro in (albaran, self.principal, amp1):
            self.assertIn(texto, ' '.join(registro.message_ids.mapped('body')))
        albaran.do_print_picking()
        self.assertFalse(albaran.enteza_reimprimir)
        self._validar(albaran)
        for pedido, cantidad in ((self.principal, 10), (amp1, 5), (amp2, 3)):
            self.assertEqual(pedido.order_line.qty_delivered, cantidad)

    def test_dos_pasos(self):
        self.almacen.delivery_steps = 'pick_ship'
        principal = self._alquiler(cantidad=4)
        ampliacion = self._ampliacion(principal, cantidad=2)
        # En la 19 el segundo paso no existe hasta validar el primero (se crea al empujar el
        # material hacia `location_final_id`; visto al ejecutarla, 2026-12-20).
        pedidos = principal | ampliacion
        recogidas = pedidos.picking_ids.filtered(
            lambda p: p.picking_type_id == self.almacen.pick_type_id)
        self.assertEqual(len(recogidas), 1)
        self._validar(recogidas)
        salidas = pedidos.picking_ids.filtered(
            lambda p: p.picking_type_id == self.almacen.out_type_id)
        self.assertEqual(len(salidas), 1)

    def test_otros_movimientos_siguen_la_regla_nativa(self):
        """AC18: una línea nueva del principal (no es de ampliación) va a un albarán nuevo."""
        albaran = self._salida(self.principal)
        albaran.do_print_picking()
        self.principal.write({'order_line': [
            (0, 0, {'product_id': self.producto_ninguno.id, 'product_uom_qty': 1})]})
        nuevo = self.principal.order_line.filtered(
            lambda l: l.product_id == self.producto_ninguno).move_ids.picking_id
        self.assertTrue(nuevo)
        self.assertNotEqual(nuevo, albaran)
        self.assertFalse(albaran.enteza_reimprimir)

    def test_albaran_aparte(self):
        """AC21: el principal ya no tiene salida pendiente."""
        self._validar(self._salida(self.principal))
        ampliacion = self._ampliacion(self.principal, cantidad=2)
        propio = self._salida(ampliacion)
        self.assertTrue(propio)
        self.assertEqual(propio.sale_id, ampliacion)
        for pedido in (self.principal, ampliacion):
            self.assertIn('albarán aparte', ' '.join(pedido.message_ids.mapped('body')))

    def test_cancelar_ampliacion(self):
        """AC22: salen sus movimientos; el albarán y los del principal quedan igual."""
        albaran = self._salida(self.principal)
        albaran.do_print_picking()
        ampliacion = self._ampliacion(self.principal, cantidad=5)
        movimientos_amp = ampliacion.order_line.move_ids
        ampliacion.with_user(self.user_comercial)._action_cancel()
        self.assertEqual(set(movimientos_amp.mapped('state')), {'cancel'})
        self.assertFalse(movimientos_amp.picking_id)
        self.assertNotEqual(albaran.state, 'cancel')
        self.assertEqual(albaran.move_ids.sale_line_id.order_id, self.principal)
        self.assertTrue(albaran.enteza_reimprimir)
        self.assertIn('quitado del albarán', ' '.join(albaran.message_ids.mapped('body')))

    def test_faltas_con_albaran_compartido(self):
        """AC20: «Facturar las Faltas» da error; «Registrar faltas» tras validar."""
        ampliacion = self._ampliacion(self.principal, cantidad=5)
        self._validar(self._salida(self.principal))
        devolucion = (self.principal | ampliacion).picking_ids.filtered(
            lambda p: p.state not in ('done', 'cancel'))
        self.assertEqual(len(devolucion), 1)
        self.assertFalse(ampliacion.missing_from_order_allowed)
        with self.assertRaisesRegex(UserError, 'Registrar faltas'):
            devolucion.action_create_sale_order()
        # Validar la devolución exige el grupo Puesto (spec 009: el material pasa a lavado).
        self.env.user.sudo().write({'group_ids': [Command.link(self.g_puesto.id)]})
        self._validar(devolucion)
        for pedido, cantidad in ((self.principal, 10), (ampliacion, 5)):
            self.assertEqual(pedido.order_line.qty_returned, cantidad)
            self.assertTrue(pedido.missing_from_order_allowed)
