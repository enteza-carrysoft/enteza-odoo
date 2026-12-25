"""AC2-AC6 y AC26: qué bloquea la congelación y qué no (escritas, NO ejecutadas)."""
from datetime import timedelta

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

    def _sin_albaranes(self):
        """Repite el alquiler con «Traslado de alquiler» apagado, como está en `enteza`. Con
        albaranes, Odoo abre el albarán en vez del asistente y bloquea el artículo."""
        self._activar_albaranes(False)
        self.pedido = self._alquiler()
        self.linea = self.pedido.order_line

    def _usuarios_bloqueados(self):
        return [self.user_comercial, self.user_admin_test, self.user_resp_ventas]

    def _cambios_de_material(self, pedido, borrar=True):
        """`borrar=False` cuando no está congelado: Odoo nunca deja borrar una línea de un
        pedido confirmado (pide poner la cantidad a 0), con o sin este módulo."""
        linea = pedido.order_line[:1]
        return [
            lambda: linea.write({'product_uom_qty': 12}),
            lambda: linea.write({'product_id': self.producto_ninguno.id}),
            *([lambda: linea.unlink()] if borrar else []),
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
        """AC3: la línea de retraso nativa entra.

        Visto al ejecutarla (2026-12-20) contra `sale_renting` 19: la línea de retraso solo
        se crea pasada la fecha de devolución (más `min_extra_hour`), y entonces el pedido ya
        está «terminado», no congelado. La exención no estorba, pero nunca llega a hacer falta.
        """
        extra = self.company.extra_product or self.env['product.product'].create({
            'name': 'Retraso (prueba)', 'type': 'service'})
        self.company.extra_product = extra
        self.producto.with_company(self.company).extra_daily = 5.0
        with freeze_time(DESPUES + timedelta(days=1)):
            self.linea.with_user(self.user_comercial)._generate_delay_line(1)
            self.assertIn(extra, self.pedido.order_line.product_id)

    def test_marca_falsa_por_rpc(self):
        """Una clave de contexto con texto (lo que llega por RPC) no es la marca."""
        with freeze_time(DENTRO), self.assertRaises(UserError):
            self.linea.with_user(self.user_comercial).with_context(
                enteza_exento_recogida='enteza-marca-recogida').write({'product_uom_qty': 12})

    def test_recogida_nativa(self):
        """AC3 y D2: recoger más de lo pedido con el asistente nativo sube la cantidad."""
        self._sin_albaranes()
        # El asistente nativo lee lotes: exige «Inventario: Usuario».
        self.user_comercial.sudo().write({
            'group_ids': [Command.link(self.env.ref('stock.group_stock_user').id)]})
        with freeze_time(DENTRO):
            accion = self.pedido.with_user(self.user_comercial).action_open_pickup()
            # Las líneas del asistente las rellena un onchange de la vista; aquí, a mano.
            Linea = self.env['rental.order.wizard.line']
            asistente = self.env['rental.order.wizard'].with_user(
                self.user_comercial).with_context(accion['context']).create({
                    'rental_wizard_line_ids': [Command.create(
                        Linea._default_wizard_line_vals(self.linea, 'pickup'))]})
            asistente.rental_wizard_line_ids.qty_delivered = 12
            asistente.apply()
            self.assertEqual(self.linea.qty_delivered, 12)
            self.assertEqual(self.linea.product_uom_qty, 12)

    def test_registrar_faltas(self):
        """AC3: «Registrar faltas» de rental_custom no es cambio de material."""
        self._sin_albaranes()
        with freeze_time(DENTRO):
            self.assertTrue(self.pedido.missing_from_order_allowed)
            self.linea.with_user(self.user_comercial).write({'qty_lost': 1})

    def test_terminado(self):
        """AC4: desde `rental_return_date` vuelve a admitir cambios."""
        with freeze_time(DESPUES):
            self.assertEqual(self._estado(self.pedido), 'terminado')
            self.linea.with_user(self.user_comercial).write({'product_uom_qty': 12})

    def test_pendiente(self):
        with freeze_time(ANTES):
            self.assertEqual(self._estado(self.pedido), 'pendiente')
            self.linea.with_user(self.user_comercial).write({'product_uom_qty': 12})

    def test_desactivada(self):
        """AC5: con el ajuste apagado nada se congela."""
        self._sin_albaranes()
        self.company.enteza_congelacion_activa = False
        with freeze_time(DENTRO):
            self.assertEqual(self._estado(self.pedido), 'no_aplica')
            for cambio in self._cambios_de_material(self.pedido.with_user(self.user_comercial),
                                                    borrar=False):
                cambio()

    def test_nunca_congelados(self):
        """AC6: presupuesto, pedido de faltas y ampliación."""
        presupuesto = self._alquiler(confirmar=False)
        ampliacion = self._ampliacion(self.pedido)
        with freeze_time(DENTRO):
            for pedido in (presupuesto, ampliacion):
                self.assertEqual(self._estado(pedido), 'no_aplica')
                pedido.order_line[:1].with_user(self.user_comercial).write({'product_uom_qty': 3})
            # Un pedido de faltas nunca es de alquiler (restricción de rental_custom).
            faltas = self.env['sale.order'].create({
                'partner_id': self.cliente.id, 'rental_order_id': self.pedido.id})
            faltas.action_confirm()
            self.assertEqual(self._estado(faltas), 'no_aplica')

    def test_confirmado_tarde_queda_congelado(self):
        presupuesto = self._alquiler(confirmar=False)
        with freeze_time(DENTRO):
            presupuesto.with_user(self.user_comercial).action_confirm()
            self.assertEqual(self._estado(presupuesto), 'congelado')

    def test_comprobacion_en_el_servidor(self):
        """AC26: los métodos sobrescritos existen en el servidor."""
        Linea = type(self.env['sale.order.line'])
        Pedido = type(self.env['sale.order'])
        for clase, metodos in ((Linea, ('create', 'write', 'unlink')),
                               (Pedido, ('write', '_action_cancel'))):
            for metodo in metodos:
                self.assertTrue(any('enteza_logistica' in getattr(c, '__module__', '')
                                    and metodo in vars(c) for c in clase.__mro__), metodo)
