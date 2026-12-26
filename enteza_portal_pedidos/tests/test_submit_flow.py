"""Enviar, reenviar y repetir (PRP §4.1; spec 011, AC6, AC13, AC14, AC15, AC26 y AC30)."""
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged

from .common import PortalPedidosMixin, dia


@tagged('post_install', '-at_install')
class TestSubmitFlow(PortalPedidosMixin, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preparar_portal()

    def test_una_sola_solicitud_en_preparacion(self):
        self.assertEqual(self.solicitud(), self.solicitud())

    def test_almacen_y_comercial_de_la_empresa(self):
        pedido = self.solicitud()
        self.assertEqual(pedido.warehouse_id, self.warehouse)
        self.assertEqual(pedido.user_id, self.comercial)

    def test_sin_fechas_o_sin_lineas_no_se_envia(self):
        pedido = self.solicitud()
        with self.assertRaisesRegex(UserError, 'fecha del evento'):
            pedido.action_enteza_portal_submit(
                lines=self.cesto({self.silla: 10}), evento=self.evento_completo())
        with self.assertRaisesRegex(UserError, 'vacía'):
            pedido.action_enteza_portal_submit(
                header={'event_date': dia(60)}, lines=[], evento=self.evento_completo())
        self.assertEqual(pedido.enteza_portal_state, 'composing')
        self.assertFalse(pedido.enteza_portal_ref)

    def test_fechas_pasadas_no_se_envian(self):
        pedido = self.solicitud()
        for evento in (dia(-1), dia(0)):  # con el evento hoy, la entrega era ayer
            with self.subTest(evento=evento), self.assertRaisesRegex(UserError, 'ya ha pasado'):
                pedido.action_enteza_portal_submit(
                    header={'event_date': evento}, lines=self.cesto({self.silla: 1}),
                    evento=self.evento_completo())
        self.assertEqual(pedido.enteza_portal_state, 'composing')

    def test_envio(self):
        pedido = self.enviada(customer_note='Para la boda')
        self.assertEqual(pedido.enteza_portal_state, 'submitted')
        self.assertTrue(pedido.enteza_portal_ref.startswith('SOL/'))
        self.assertEqual(len(pedido.enteza_portal_snapshot['lines']), 1)
        self.assertEqual(pedido.enteza_portal_customer_note, 'Para la boda')
        self.assertIn(self.cliente, pedido.message_partner_ids)
        self.assertEqual(self.actividades(pedido).user_id, self.comercial)

    def test_segundo_envio_no_hace_nada(self):
        pedido = self.enviada()
        referencia = pedido.enteza_portal_ref
        pedido.action_enteza_portal_submit(lines=self.cesto({self.silla: 77}))
        self.assertEqual(pedido.enteza_portal_ref, referencia)
        self.assertEqual(pedido.order_line.product_uom_qty, 10)

    def test_reenvio_conserva_la_referencia(self):
        pedido = self.enviada()
        referencia = pedido.enteza_portal_ref
        secuencia = self.env['ir.sequence'].search([('code', '=', 'enteza.portal.pedido')], limit=1)
        siguiente = secuencia.number_next_actual
        pedido.action_enteza_portal_devolver('Faltan mesas')
        pedido.action_enteza_portal_submit(lines=self.cesto({self.silla: 10, self.mesa: 2}))
        self.assertEqual(pedido.enteza_portal_ref, referencia)
        secuencia.invalidate_recordset()
        self.assertEqual(secuencia.number_next_actual, siguiente)
        self.assertEqual(len(pedido.enteza_portal_snapshot['lines']), 2)

    def test_repetir_usa_al_usuario_conectado(self):
        companero = self.crear_usuario_portal('enteza_test_companero', self.empresa).partner_id
        origen = self.enviada(cesto={self.mesa: 4})
        en_curso = self.solicitud()
        en_curso._enteza_portal_guardar(lines=self.cesto({self.silla: 1}))

        nueva = origen.action_enteza_portal_repetir(companero)
        self.assertEqual(nueva.partner_id, companero)
        self.assertEqual(nueva.order_line.product_id, self.mesa)
        self.assertEqual(en_curso.order_line.product_id, self.silla)

        # Repetir para uno mismo reutiliza la que está en curso.
        self.assertEqual(origen.action_enteza_portal_repetir(self.cliente), en_curso)
        self.assertEqual(en_curso.order_line.product_uom_qty, 4)

    def test_etiquetas_del_cliente(self):
        pedido = self.solicitud()
        self.assertEqual(pedido._enteza_portal_etiqueta(), 'En preparación')
        pedido = self.enviada()
        self.assertEqual(pedido._enteza_portal_etiqueta(), 'Enviada')
        pedido.action_enteza_portal_tomar()
        self.assertEqual(pedido._enteza_portal_etiqueta(), 'En revisión')
        pedido.action_enteza_portal_marcar_contrapropuesta()
        self.assertEqual(pedido._enteza_portal_etiqueta(), 'Tienes una propuesta')
        pedido.action_enteza_portal_aceptar()
        self.assertEqual(pedido._enteza_portal_etiqueta(), 'Propuesta aceptada')
        pedido.with_context(enteza_prestamo_aceptado=True).action_confirm()
        self.assertEqual(pedido._enteza_portal_etiqueta(), 'Confirmada')
        cancelada = self.solicitud()
        cancelada.action_enteza_portal_cancel()
        self.assertEqual(cancelada._enteza_portal_etiqueta(), 'Cancelada')

    def test_datos_de_la_bandeja(self):
        pedido = self.enviada()
        self.assertEqual(pedido.enteza_portal_dias_restantes, 59)
        self.assertFalse(pedido.enteza_portal_falta_material)
        pedido.order_line.enteza_portal_availability = 'red'
        self.assertTrue(pedido.enteza_portal_falta_material)
        vista = self.env.ref('enteza_portal_pedidos.action_enteza_portal_solicitudes', False)
        if vista:
            self.assertEqual(vista.res_model, 'sale.order')

    def test_aviso_de_configuracion(self):
        self.assertFalse(self.cliente.enteza_portal_aviso_config)
        suelto = self.env['res.partner'].create({
            'name': 'Suelto (test)', 'enteza_portal_pedidos_ok': True})
        self.assertIn('almacén', suelto.enteza_portal_aviso_config)
        self.company.enteza_portal_user_id = False
        suelto.enteza_portal_warehouse_id = self.warehouse
        self.assertIn('comercial', suelto.enteza_portal_aviso_config)
        suelto.user_id = self.comercial
        self.assertFalse(suelto.enteza_portal_aviso_config)
        with self.assertRaises(UserError):
            self.solicitud(self.env['res.partner'].create({'name': 'Sin almacén (test)'}))
