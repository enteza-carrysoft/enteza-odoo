"""Qué sale en cada pestaña y con qué filtros (spec 013, AC1, AC2 y AC6 a AC10)."""
from freezegun import freeze_time

from odoo.tests.common import TransactionCase, tagged

from .common import PortalPedidosMixin, dia


@tagged('post_install', '-at_install')
class TestPortada(PortalPedidosMixin, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preparar_portal()

    def test_cada_registro_en_una_sola_pestana(self):
        estados = ('composing', 'submitted', 'reviewing', 'counter')
        solicitudes = self.env['sale.order']
        for estado in estados:
            solicitudes |= self.solicitud_en(estado)
        pedido = self.pedido_confirmado()
        self.assertEqual(self.en_pestana('solicitudes'), solicitudes.sorted('id', reverse=True))
        self.assertEqual(self.en_pestana('pedidos'), pedido)

        confirmada = solicitudes[1]
        confirmada.write({
            'rental_start_date': dia(29) + ' 06:00:00',
            'rental_return_date': dia(31) + ' 18:00:00'})
        confirmada.order_line = [(0, 0, {'product_id': self.silla.id, 'is_rental': True})]
        confirmada.with_context(enteza_prestamo_aceptado=True).action_confirm()
        self.assertNotIn(confirmada, self.en_pestana('solicitudes'))
        self.assertIn(confirmada, self.en_pestana('pedidos'))

        cancelada = solicitudes[2]
        cancelada.with_context(disable_cancel_warning=True).action_cancel()
        self.assertIn(cancelada, self.en_pestana('solicitudes'))
        self.assertIn(cancelada, self.en_pestana('solicitudes', estado='cancelada'))
        cancelada.action_draft()
        self.assertEqual(cancelada.enteza_portal_state, 'reviewing')
        self.assertEqual(cancelada._enteza_portal_etiqueta(), 'En revisión')
        self.assertIn(cancelada, self.en_pestana('solicitudes', estado='reviewing'))

    def test_que_entra_en_pedidos(self):
        companero = self.crear_usuario_portal('enteza_test_companero13', self.empresa).partner_id
        del_comercial = self.pedido_confirmado()
        del_companero = self.pedido_confirmado(partner=companero)
        presupuesto = self.solicitud_en('none', productos=[self.silla])
        cancelado = self.pedido_confirmado()
        cancelado.with_context(disable_cancel_warning=True).action_cancel()
        venta = self.env['sale.order'].create({'partner_id': self.cliente.id})
        venta.state = 'sale'
        # `rental_custom` obliga a que un pedido de faltas no sea de alquiler.
        faltas = self.env['sale.order'].create({
            'partner_id': self.cliente.id, 'rental_order_id': del_comercial.id,
            'order_line': [(0, 0, {'product_id': self.silla.id, 'is_rental': False})]})
        faltas.state = 'sale'
        ajeno = self.pedido_confirmado(partner=self.otra_empresa())

        pedidos = self.en_pestana('pedidos')
        self.assertEqual(set(pedidos.ids), {del_comercial.id, del_companero.id})
        for fuera in (presupuesto, cancelado, venta, faltas, ajeno):
            self.assertNotIn(fuera, pedidos)
        self.assertEqual(set(self.en_pestana('pedidos', partner=companero).ids), set(pedidos.ids))

    def test_periodo_y_orden(self):
        for pestana, crear in (
                ('solicitudes', lambda d: self.solicitud_en(evento=d)),
                ('pedidos', lambda d: self.pedido_confirmado(evento=d))):
            with self.subTest(pestana=pestana):
                ayer, hoy, manana, empate, lejano = [
                    crear(d) for d in (-1, 0, 1, 1, 90)]
                sin_fecha = crear(None)
                proximos = [hoy.id, empate.id, manana.id, lejano.id]
                todos = [lejano.id, empate.id, manana.id, hoy.id, ayer.id, sin_fecha.id]
                if pestana == 'solicitudes':
                    proximos.append(sin_fecha.id)
                self.assertEqual(self.en_pestana(pestana).ids, proximos)
                self.assertEqual(self.en_pestana(pestana, periodo='pasados').ids, [ayer.id])
                self.assertEqual(self.en_pestana(pestana, periodo='todos').ids, todos)

    def test_hoy_es_el_de_espana(self):
        with freeze_time('2030-03-10 23:30:00'):
            self.assertEqual(str(self.env['sale.order']._enteza_portal_hoy()), '2030-03-11')

    def test_filtro_por_fecha(self):
        pasada, media, futura = [self.solicitud_en(evento=d) for d in (-10, 10, 40)]
        sin_fecha = self.solicitud_en(evento=None)
        self.assertEqual(self.en_pestana('solicitudes', desde=dia(10)), futura + media)
        self.assertEqual(self.en_pestana('solicitudes', hasta=dia(10)), media + pasada)
        self.assertEqual(
            self.en_pestana('solicitudes', desde=dia(-10), hasta=dia(10)), media + pasada)
        self.assertEqual(
            self.en_pestana('solicitudes', desde=dia(-10), periodo='proximos'), media + futura)
        for mala in ('2026-13-40', 'abc', '0202-01-01'):
            with self.subTest(fecha=mala):
                filtros = self.env['sale.order']._enteza_portal_leer_filtros(
                    'solicitudes', {'desde': mala, 'hasta': mala})
                self.assertFalse(filtros['desde'] or filtros['hasta'])
                self.assertEqual(filtros['periodo'], 'proximos')
                self.assertIn(sin_fecha, self.en_pestana('solicitudes', desde=mala))

    def test_filtro_de_estado_y_cambio(self):
        por_estado = {
            estado: self.solicitud_en(estado)
            for estado in ('composing', 'submitted', 'reviewing', 'counter')}
        por_estado['aceptada'] = self.solicitud_en(
            'counter', enteza_portal_aceptada_el='2026-01-01 10:00:00')
        por_estado['cancelada'] = self.solicitud_en('closed', state='cancel')
        for estado, pedido in por_estado.items():
            with self.subTest(estado=estado):
                self.assertEqual(self.en_pestana('solicitudes', estado=estado), pedido)

        enviada, revision = por_estado['submitted'], por_estado['reviewing']
        (enviada + revision).write({'enteza_portal_cambio_el': '2026-01-01 10:00:00'})
        self.assertEqual(self.en_pestana('solicitudes', cambio='1'), revision + enviada)
        self.assertEqual(
            self.en_pestana('solicitudes', cambio='1', estado='submitted'), enviada)
        self.assertEqual(enviada._enteza_portal_etiqueta(), 'Enviada')

        pedido = self.pedido_confirmado()
        marcado = self.pedido_confirmado()
        marcado.enteza_portal_cambio_el = '2026-01-01 10:00:00'
        self.assertEqual(self.en_pestana('pedidos', estado='confirmado'), pedido)
        self.assertEqual(self.en_pestana('pedidos', cambio='1'), marcado)

    def test_pendiente_de_mi(self):
        pendientes = self.env['sale.order']
        for estado in ('composing', 'counter'):
            for evento in (-5, 5, None):
                pendientes |= self.solicitud_en(estado, evento)
        self.solicitud_en('submitted')
        self.solicitud_en('counter', enteza_portal_aceptada_el='2026-01-01 10:00:00')
        self.assertEqual(
            set(self.en_pestana('solicitudes', pendiente='1').ids), set(pendientes.ids))
        acotado = self.en_pestana('solicitudes', pendiente='1', periodo='proximos')
        self.assertEqual(len(acotado), 4)
        pedido = self.pedido_confirmado()
        self.assertEqual(self.en_pestana('pedidos', pendiente='1'), pedido)

    def test_buscador(self):
        carpa = self.crear_producto('Carpa Ñandú (test)', default_code='CRP-77')
        rara = self.crear_producto(r'Mantel 100% _fino\ (test)')
        porte = self.crear_producto('Porte Carpa (test)', type='service')
        con_carpa = self.solicitud_en(productos=[carpa], enteza_portal_ref='SOL/BUSCA/001')
        con_rara = self.solicitud_en(productos=[rara])
        solo_porte = self.solicitud_en(productos=[porte])
        solo_porte.order_line = [(0, 0, {'display_type': 'line_note', 'name': 'carpa en nota'})]
        carpa.active = False

        for texto in ('busca/001', con_carpa.name.lower(), 'carpa ñan', 'crp-7'):
            with self.subTest(texto=texto):
                self.assertEqual(self.en_pestana('solicitudes', q=texto), con_carpa)
        for texto in ('%', '_', '\\'):
            with self.subTest(texto=texto):
                self.assertEqual(self.en_pestana('solicitudes', q=texto), con_rara)
