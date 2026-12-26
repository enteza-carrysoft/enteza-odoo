"""Datos del evento por las rutas del portal (spec 015, AC2 y AC3)."""
import json

from odoo.tests.common import HttpCase, tagged

from .common import PortalHttpMixin, dia

PRIVADOS = {
    'contacto': 'Ana Privada', 'metre': 'Luis Privado', 'email': 'privado@lugar.example.com',
    'telefono_fijo': '956000111', 'telefono_movil': '600999888',
    'observaciones_acceso': 'Puerta secreta', 'excepciones_horario': 'Lunes cerrado privado',
}


@tagged('post_install', '-at_install')
class TestEventoHttp(PortalHttpMixin, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preparar_portal()
        cls.lugar.write(dict(PRIVADOS, direccion='Camino Viejo 3'))

    def _ruta(self, ruta, **params):
        respuesta = self.url_open(
            '/enteza_portal/solicitud/%s' % ruta,
            data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params}),
            headers={'Content-Type': 'application/json'})
        return respuesta.text, respuesta.json().get('result', {})

    def _sin_privados(self, texto):
        for valor in PRIVADOS.values():
            self.assertNotIn(valor, texto)

    def test_ac3_ninguna_respuesta_lleva_datos_privados(self):
        pedido = self.solicitud()
        self._entrar()
        texto, resultado = self._ruta('lugares', order_id=pedido.id, texto='lugar portal')
        self.assertIn('Camino Viejo 3', texto)
        self.assertEqual(set(resultado['lugares'][0]), {
            'id', 'nombre', 'localidad', 'direccion', 'mapa', 'entrega', 'recogida', 'vehiculo'})
        self._sin_privados(texto)

        datos = {
            'order_id': pedido.id, 'header': {'event_date': dia(60)},
            'evento': self.evento_completo(),
            'lines': self.cesto({self.silla: 3})}
        texto, resultado = self._ruta('guardar', **datos)
        self.assertNotIn('error', resultado)
        self._sin_privados(texto)
        texto, resultado = self._ruta('catalogo', order_id=pedido.id)
        self.assertEqual(resultado['order']['lugar']['id'], self.lugar.id)
        self._sin_privados(texto)
        _texto, resultado = self._ruta('enviar', **datos)
        resumen = self._ver(resultado['redirect'])
        self.assertIn('Lugar portal (test)', resumen)
        self._sin_privados(resumen)

        _texto, resultado = self._ruta('lugares', order_id=pedido.id, texto='lugar portal')
        self.assertIn('error', resultado)

    def test_ac2_el_servidor_rechaza_un_envio_incompleto(self):
        pedido = self.solicitud()
        self._entrar()
        _texto, resultado = self._ruta(
            'enviar', order_id=pedido.id, header={'event_date': dia(60)},
            lines=self.cesto({self.silla: 3}))
        self.assertEqual(resultado['error_code'], 'validacion')
        for texto in ('tipo de evento', 'comensales', 'lugar del evento'):
            self.assertIn(texto, resultado['error'])
        pedido.invalidate_recordset()
        self.assertEqual(pedido.enteza_portal_state, 'composing')
