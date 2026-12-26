"""Las rutas del asistente y quién puede usarlas (spec 015, AC9 y AC15)."""
import json

from odoo.tests.common import HttpCase, tagged

from odoo.addons.enteza_portal_pedidos.tests.common import PortalHttpMixin

from .common import PortalBodaCase
from .test_boda_escribir import PROHIBIDAS, claves

RUTAS = (
    ('lugares', {'texto': 'lugar portal'}),
    ('guardar', {'evento': {'comensales': 99}}),
    ('boda/abrir', {}),
    ('boda/paso', {'paso': 'resumen', 'sentido': 'atras', 'respuestas': {}}),
    ('boda/aplicar', {}),
)


@tagged('post_install', '-at_install')
class TestBodaHttp(PortalHttpMixin, PortalBodaCase, HttpCase):

    def _ruta(self, ruta, **params):
        self.env.flush_all()
        respuesta = self.url_open(
            '/enteza_portal/solicitud/%s' % ruta,
            data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params}),
            headers={'Content-Type': 'application/json'}).json()
        self.env.invalidate_all()
        return respuesta

    def _foto(self, pedido):
        pedido.invalidate_recordset()
        return (pedido.place_number, pedido.enteza_portal_state, self.en_solicitud(pedido),
                pedido.enteza_boda_asistente_ids.mapped('paso'))

    def test_ac9_recorrido_por_las_rutas(self):
        pedido = self.solicitud_boda()
        self._entrar()
        respuestas = [self._ruta('boda/abrir', order_id=pedido.id)['result']]
        while respuestas[-1]['paso'] != 'resumen':
            actual = respuestas[-1]
            respuestas.append(self._ruta(
                'boda/paso', order_id=pedido.id, paso=actual['paso'], sentido='siguiente',
                respuestas=self.respuestas(actual))['result'])
            self.assertNotIn('error', respuestas[-1])
        respuestas.append(self._ruta('boda/aplicar', order_id=pedido.id)['result'])
        self.assertNotIn('error', respuestas[-1])
        for clave in claves(respuestas):
            self.assertFalse([p for p in PROHIBIDAS if p in clave.lower()], clave)
        pedido.invalidate_recordset()
        self.assertEqual(self.en_solicitud(pedido)[self.silla_bambu_p], 150)

    def test_ac15_ajena_no_existe(self):
        ajena = self.solicitud_boda(partner=self.crear_usuario_portal(
            'enteza_test_ajeno', self.otra_empresa()).partner_id)
        antes = self._foto(ajena)
        self._entrar()
        for ruta, params in RUTAS:
            resultado = self._ruta(ruta, order_id=ajena.id, **params)['result']
            self.assertEqual(resultado['error_code'], 'no_encontrado', ruta)
        self.assertEqual(self._foto(ajena), antes)

    def test_ac15_solo_en_preparacion(self):
        pedido = self.solicitud_boda()
        self.recorrer(pedido)
        self._entrar()
        for estado in ('submitted', 'reviewing', 'counter', 'closed'):
            pedido.enteza_portal_state = estado
            antes = self._foto(pedido)
            for ruta, params in RUTAS:
                resultado = self._ruta(ruta, order_id=pedido.id, **params)['result']
                self.assertIn('error', resultado, (estado, ruta))
            self.assertEqual(self._foto(pedido), antes)
        # Devuelta por el comercial: vuelve a estar en preparación.
        pedido.enteza_portal_state = 'composing'
        self.assertNotIn('error', self._ruta('boda/abrir', order_id=pedido.id)['result'])

    def test_ac15_companero_si_y_anonimo_no(self):
        pedido = self.solicitud_boda()
        self.crear_usuario_portal('enteza_test_companero', self.empresa)
        for ruta, params in RUTAS:
            respuesta = self._ruta(ruta, order_id=pedido.id, **params)
            self.assertNotIn('result', respuesta, ruta)
        self._entrar('enteza_test_companero')
        self.assertNotIn('error', self._ruta('boda/abrir', order_id=pedido.id)['result'])
