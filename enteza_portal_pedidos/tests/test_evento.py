"""Datos del evento en la solicitud (spec 015, AC1-AC6)."""
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged

from .common import PortalPedidosMixin, dia


@tagged('post_install', '-at_install')
class TestEvento(PortalPedidosMixin, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preparar_portal()

    def _guardar(self, pedido, **evento):
        return pedido._enteza_portal_guardar(evento=evento)['order']

    def _enviar(self, pedido, **kw):
        kw.setdefault('header', {'event_date': dia(60)})
        kw.setdefault('lines', self.cesto({self.silla: 10}))
        return pedido.action_enteza_portal_submit(**kw)

    def _numero_lugares(self):
        return self.env['enteza.lugar'].with_context(active_test=False).search_count([])

    # ---- AC1 ----

    def test_ac1_hora_por_defecto_y_solo_tipos_activos(self):
        archivado = self.env['enteza.tipo.evento'].create(
            {'name': 'Tipo archivado (test)', 'active': False})
        pedido = self.solicitud()
        catalogo = pedido._enteza_portal_payload_catalogo()
        ids = [tipo['id'] for tipo in catalogo['event_types']]
        self.assertIn(self.tipo_evento.id, ids)
        self.assertNotIn(archivado.id, ids)
        self.assertEqual(catalogo['order']['hora_evento'], '14:00')
        with self.assertRaises(UserError):
            self._guardar(pedido, tipo_id=archivado.id)

    def test_ac1_se_guarda_en_el_pedido_campo_a_campo(self):
        pedido = self.solicitud()
        pedido._enteza_portal_guardar(header={'event_date': dia(60)})
        self._guardar(pedido, **self.evento_completo(
            hora_evento='20:30', hora_entrega='9:00', hora_recogida='11:15'))
        self.assertEqual(pedido.place_number, 150)
        self.assertEqual(pedido.enteza_tipo_evento_id, self.tipo_evento)
        self.assertEqual(pedido.enteza_lugar_id, self.lugar)
        self.assertEqual(
            (pedido.enteza_hora_evento, pedido.enteza_hora_entrega, pedido.enteza_hora_recogida),
            ('20:30', '09:00', '11:15'))

        self._guardar(pedido, comensales=180)
        self.assertEqual(pedido.place_number, 180)
        self.assertEqual(pedido.enteza_lugar_id, self.lugar)
        self.assertEqual(pedido.enteza_hora_evento, '20:30')
        self.assertEqual(str(pedido.event_date), dia(60))

    # ---- AC2 ----

    def test_ac2_no_se_envia_sin_los_datos_y_dice_que_falta(self):
        pedido = self.solicitud()
        casos = (
            ('tipo de evento', {'tipo_id': None}),
            ('comensales', {'comensales': None}),
            ('lugar del evento', {'lugar_id': None}),
            ('nombre y la localidad', {
                'lugar_id': None, 'lugar_libre': {'nombre': 'Finca', 'localidad': ''}}),
        )
        for texto, cambios in casos:
            with self.subTest(texto=texto), self.assertRaisesRegex(UserError, texto):
                self._enviar(pedido, evento=self.evento_completo(**cambios))
        # `assertRaisesRegex` no deshace lo guardado por los casos anteriores: se borra la fecha.
        with self.assertRaisesRegex(UserError, 'fecha del evento'):
            self._enviar(pedido, header={'event_date': False}, evento=self.evento_completo())
        self.assertEqual(pedido.enteza_portal_state, 'composing')
        self.assertFalse(pedido.enteza_portal_ref)

    def test_ac2_comensales_y_valores_mal_formados(self):
        pedido = self.solicitud()
        for valor in (0, -1, 100001, 1.5, '10', True):
            with self.subTest(comensales=valor), self.assertRaises(UserError):
                self._guardar(pedido, comensales=valor)
        for valor in (1, 100000):
            self._guardar(pedido, comensales=valor)
            self.assertEqual(pedido.place_number, valor)
        for evento in (
            {'hora_evento': '25:00'}, {'hora_entrega': 9}, {'tipo_id': 'x'}, {'lugar_id': True},
            {'lugar_libre': 'Finca'}, {'lugar_libre': {'nombre': 'a' * 121}}, {'otra': 1},
        ):
            with self.subTest(evento=evento), self.assertRaises(UserError):
                pedido._enteza_portal_guardar(evento=evento)

    def test_ac2_borrador_incompleto_se_guarda(self):
        pedido = self.solicitud()
        cabecera = self._guardar(pedido, comensales=40)
        self.assertEqual(cabecera['comensales'], 40)
        self.assertEqual(len(cabecera['faltan']), 3)  # tipo, fecha y lugar

    # ---- AC3 ----

    def test_ac3_busqueda_y_archivados(self):
        pedido = self.solicitud()
        for texto in ('lugar portal', 'jerez', 'Portal Jerez'):
            with self.subTest(texto=texto):
                ids = [f['id'] for f in pedido._enteza_portal_buscar_lugares(texto)]
                self.assertIn(self.lugar.id, ids)
        self.assertEqual(pedido._enteza_portal_buscar_lugares('j'), [])
        ficha = self.lugar._enteza_portal_ficha()
        self.assertEqual(set(ficha), {
            'id', 'nombre', 'localidad', 'direccion', 'mapa', 'entrega', 'recogida', 'vehiculo'})
        self.assertFalse(ficha['mapa'])
        self.assertFalse(ficha['vehiculo'])
        self.lugar.write({'latitud': 36.68, 'longitud': -6.13})
        self.assertIn('36.6800000', self.lugar._enteza_portal_ficha()['mapa'])

        self._guardar(pedido, lugar_id=self.lugar.id)
        self.lugar.active = False
        ids = [f['id'] for f in pedido._enteza_portal_buscar_lugares('lugar portal')]
        self.assertNotIn(self.lugar.id, ids)
        cabecera = pedido._enteza_portal_payload_cabecera()
        self.assertFalse(cabecera['lugar'])
        self.assertFalse(cabecera['lugar_texto'])
        self.assertIn('el lugar del evento', cabecera['faltan'])

    # ---- AC4 ----

    def test_ac4_lugar_libre_no_crea_lugares_y_avisa(self):
        antes = self._numero_lugares()
        pedido = self.solicitud()
        libre = {'nombre': '  Finca   Nueva ', 'localidad': 'Arcos'}
        self._enviar(pedido, evento=self.evento_completo(lugar_id=None, lugar_libre=libre))
        self.assertEqual(pedido.enteza_portal_state, 'submitted')
        self.assertEqual(self._numero_lugares(), antes)
        self.assertEqual(pedido.enteza_portal_lugar_nombre, 'Finca Nueva')
        self.assertTrue(pedido.enteza_portal_lugar_pendiente)
        vista = self.env['sale.order'].get_view(self.env.ref('sale.view_order_form').id, 'form')
        self.assertIn('Lugar por dar de alta', vista['arch'])
        pedido.enteza_lugar_id = self.lugar
        self.assertFalse(pedido.enteza_portal_lugar_pendiente)

    def test_ac4_catalogo_y_libre_se_excluyen(self):
        pedido = self.solicitud()
        libre = {'nombre': 'Finca', 'localidad': 'Arcos'}
        self._guardar(pedido, lugar_id=self.lugar.id)
        self._guardar(pedido, lugar_libre=libre)
        self.assertFalse(pedido.enteza_lugar_id)
        self._guardar(pedido, lugar_id=self.lugar.id)
        self.assertFalse(pedido.enteza_portal_lugar_nombre)
        self.assertFalse(pedido.enteza_portal_lugar_localidad)

    # ---- AC5 ----

    def test_ac5_avisos_de_horario_no_impiden_enviar(self):
        self.lugar.write({
            'entrega_desde': '10:00', 'entrega_hasta': '13:00', 'antelacion_max_horas': 1})
        pedido = self.solicitud()
        evento = self.evento_completo(hora_entrega='08:00')
        cabecera = pedido._enteza_portal_guardar(
            header={'event_date': dia(60)}, evento=evento)['order']
        self.assertEqual(len(cabecera['avisos_evento']), 2)
        self._enviar(pedido, evento=evento)
        self.assertEqual(pedido.enteza_portal_state, 'submitted')

    # ---- AC6 ----

    def test_ac6_solicitud_anterior_se_guarda_y_exige_al_enviar(self):
        pedido = self.enviada()
        pedido.write({
            'enteza_tipo_evento_id': False, 'place_number': 0, 'enteza_lugar_id': False,
            'enteza_hora_evento': False})
        pedido.action_enteza_portal_devolver('Revisa las mesas')
        pedido._enteza_portal_guardar(lines=self.cesto({self.silla: 12}))
        with self.assertRaisesRegex(UserError, 'Faltan datos del evento'):
            pedido.action_enteza_portal_submit()
        pedido.action_enteza_portal_submit(evento=self.evento_completo())
        self.assertEqual(pedido.enteza_portal_state, 'submitted')

    def test_ac6_repetir_copia_tipo_comensales_y_lugar(self):
        origen = self.enviada(evento=self.evento_completo(
            hora_evento='20:00', hora_entrega='09:00'))
        nueva = origen.action_enteza_portal_repetir(self.cliente)
        self.assertNotEqual(nueva, origen)
        self.assertEqual(nueva.enteza_tipo_evento_id, self.tipo_evento)
        self.assertEqual(nueva.place_number, 150)
        self.assertEqual(nueva.enteza_lugar_id, self.lugar)
        self.assertFalse(nueva.event_date)
        self.assertFalse(nueva.enteza_hora_entrega)
        self.assertEqual(nueva.enteza_hora_evento, '14:00')

    def test_ac6_repetir_con_lugar_libre_y_archivado(self):
        libre = {'nombre': 'Finca', 'localidad': 'Arcos'}
        con_libre = self.enviada(evento=self.evento_completo(lugar_id=None, lugar_libre=libre))
        nueva = con_libre.action_enteza_portal_repetir(self.cliente)
        self.assertEqual(nueva.enteza_portal_lugar_nombre, 'Finca')
        self.assertEqual(nueva.enteza_portal_lugar_localidad, 'Arcos')
        nueva.action_enteza_portal_cancel()

        archivado = self.enviada()
        self.lugar.active = False
        nueva = archivado.action_enteza_portal_repetir(self.cliente)
        self.assertFalse(nueva.enteza_lugar_id)
        self.assertEqual(nueva.place_number, 150)
