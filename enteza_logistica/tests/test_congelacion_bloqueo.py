"""AC2-AC6 y AC26: qué bloquea la congelación y qué no (escritas, NO ejecutadas)."""
from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import freeze_time, tagged

from .common_congelacion import ANTES, DENTRO, DESPUES, CongelacionCommon


@tagged('post_install', '-at_install')
class TestCongelacionBloqueo(CongelacionCommon):

    def setUp(self):
        super().setUp()
        self.pedido = self._alquiler()
        self.linea = self.pedido.order_line

    def _usuarios_bloqueados(self):
        return [self.user_comercial, self.user_admin_test, self.user_resp_ventas]

    def _cambios_de_material(self, pedido):
        linea = pedido.order_line[:1]
        return [
            lambda: linea.write({'product_uom_qty': 12}),
            lambda: linea.write({'product_id': self.producto_ninguno.id}),
            lambda: linea.unlink(),
            lambda: pedido.write({'order_line': [Command.create({
                'product_id': self.producto.id, 'product_uom_qty': 1})]}),
            lambda: pedido.write({'event_date': '2027-02-21'}),
            lambda: pedido.write({'partner_id': self.contacto.id}),
            lambda: pedido.write({'rental_return_date': DESPUES}),
            lambda: pedido._action_cancel(),
        ]

    def test_bloqueo_para_todos(self):
        """AC2: comercial, administrador y Responsable sin desbloquear."""
        with freeze_time(DENTRO):
            for usuario in self._usuarios_bloqueados():
                pedido = self.pedido.with_user(usuario)
                for cambio in self._cambios_de_material(pedido):
                    with self.subTest(usuario=usuario.login), \
                            self.assertRaisesRegex(UserError, 'Crea una ampliación'):
                        cambio()

    def test_sudo_no_exime(self):
        with freeze_time(DENTRO), self.assertRaisesRegex(UserError, 'congelado desde'):
            # sudo: la prueba comprueba precisamente que sudo() NO exime (AC2)
            self.linea.with_user(self.user_comercial).sudo().write({'product_uom_qty': 12})

    def test_llamada_mixta_no_guarda_nada(self):
        with freeze_time(DENTRO):
            with self.assertRaises(UserError):
                self.pedido.with_user(self.user_comercial).write({
                    'note': 'Nota nueva',
                    'order_line': [Command.update(self.linea.id, {'product_uom_qty': 12})]})
            self.assertNotIn('Nota nueva', str(self.pedido.note or ''))
            self.assertEqual(self.linea.product_uom_qty, 10)

    def test_no_material_funciona(self):
        """AC3: precio, descuento, nota y la facturación no son cambios de material."""
        with freeze_time(DENTRO):
            self.linea.with_user(self.user_comercial).write({'price_unit': 7.0, 'discount': 10})
            self.pedido.with_user(self.user_comercial).write({'note': 'Sin cambios de material'})
            self.linea.with_user(self.user_comercial).write({'product_uom_qty': 10})  # igual
            self.pedido.with_user(self.user_comercial).write({'order_line': [Command.create({
                'display_type': 'line_note', 'name': 'Nota'})]})

    def test_linea_de_retraso_exenta(self):
        """AC3: la línea de retraso nativa entra; una igual creada a mano, no."""
        extra = self.company.extra_product
        self.assertTrue(extra, "sale_renting crea el producto de retraso por compañía")
        with freeze_time(DENTRO):
            self.linea.with_user(self.user_comercial)._generate_delay_line(1)
            self.assertIn(extra, self.pedido.order_line.product_id)
            with self.assertRaises(UserError):
                self.env['sale.order.line'].with_user(self.user_comercial).create({
                    'order_id': self.pedido.id, 'product_id': extra.id, 'product_uom_qty': 1})

    def test_marca_falsa_por_rpc(self):
        """Una clave de contexto con texto (lo que llega por RPC) no es la marca."""
        with freeze_time(DENTRO), self.assertRaises(UserError):
            self.linea.with_user(self.user_comercial).with_context(
                enteza_exento_recogida='enteza-marca-recogida').write({'product_uom_qty': 12})

    def test_recogida_nativa(self):
        """AC3 y D2: recoger más de lo pedido con el asistente nativo sube la cantidad."""
        with freeze_time(DENTRO):
            accion = self.pedido.with_user(self.user_comercial).action_open_pickup()
            asistente = self.env['rental.order.wizard'].with_user(
                self.user_comercial).with_context(accion['context']).create({})
            asistente.rental_wizard_line_ids.qty_delivered = 12
            asistente.apply()
            self.assertEqual(self.linea.qty_delivered, 12)
            self.assertEqual(self.linea.product_uom_qty, 12)

    def test_registrar_faltas(self):
        """AC3: «Registrar faltas» de rental_custom no es cambio de material."""
        with freeze_time(DENTRO):
            self.assertTrue(self.pedido.missing_from_order_allowed)
            self.linea.with_user(self.user_comercial).write({'qty_lost': 1})

    def test_terminado(self):
        """AC4: desde `rental_return_date` vuelve a admitir cambios."""
        with freeze_time(DESPUES):
            self.assertEqual(self.pedido.enteza_estado_congelacion, 'terminado')
            self.linea.with_user(self.user_comercial).write({'product_uom_qty': 12})

    def test_pendiente(self):
        with freeze_time(ANTES):
            self.assertEqual(self.pedido.enteza_estado_congelacion, 'pendiente')
            self.linea.with_user(self.user_comercial).write({'product_uom_qty': 12})

    def test_desactivada(self):
        """AC5: con el ajuste apagado nada se congela."""
        self.company.enteza_congelacion_activa = False
        with freeze_time(DENTRO):
            self.assertEqual(self.pedido.enteza_estado_congelacion, 'no_aplica')
            for cambio in self._cambios_de_material(self.pedido.with_user(self.user_comercial)):
                cambio()

    def test_nunca_congelados(self):
        """AC6: presupuesto, pedido de faltas y ampliación."""
        presupuesto = self._alquiler(confirmar=False)
        ampliacion = self._ampliacion(self.pedido)
        with freeze_time(DENTRO):
            for pedido in (presupuesto, ampliacion):
                self.assertEqual(pedido.enteza_estado_congelacion, 'no_aplica')
                pedido.order_line[:1].with_user(self.user_comercial).write({'product_uom_qty': 3})
            # Un pedido de faltas nunca es de alquiler (restricción de rental_custom).
            faltas = self.env['sale.order'].create({
                'partner_id': self.cliente.id, 'rental_order_id': self.pedido.id})
            faltas.action_confirm()
            self.assertEqual(faltas.enteza_estado_congelacion, 'no_aplica')

    def test_confirmado_tarde_queda_congelado(self):
        presupuesto = self._alquiler(confirmar=False)
        with freeze_time(DENTRO):
            presupuesto.with_user(self.user_comercial).action_confirm()
            self.assertEqual(presupuesto.enteza_estado_congelacion, 'congelado')

    def test_comprobacion_en_el_servidor(self):
        """AC26: los métodos sobrescritos existen en el servidor."""
        Linea = type(self.env['sale.order.line'])
        Pedido = type(self.env['sale.order'])
        for clase, metodos in ((Linea, ('create', 'write', 'unlink')),
                               (Pedido, ('write', '_action_cancel'))):
            for metodo in metodos:
                self.assertTrue(any('enteza_logistica' in getattr(c, '__module__', '')
                                    and metodo in vars(c) for c in clase.__mro__), metodo)
