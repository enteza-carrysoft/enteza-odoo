"""Acceso HTTP del portal (PRP §8.1, §8.2, §15; spec 011, AC3 y AC17).

`HttpCase` en vez de `TransactionCase`: lo que se comprueba aquí es la comprobación de
propiedad del controlador (`controllers/common.py`), no la lógica del modelo -esa ya está
cubierta en `test_submit_flow.py` y compañía.
"""
import json

from odoo import http
from odoo.tests.common import HttpCase, new_test_user, tagged

from .common import crear_tipo_y_lugar, dia


@tagged('post_install', '-at_install')
class TestPortalHttp(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warehouse = cls.env['stock.warehouse'].search(
            [('company_id', '=', cls.env.company.id)], limit=1)

        cls.user_a = new_test_user(cls.env, login='enteza_test_cliente_a',
                                    groups='base.group_portal')
        cls.partner_a = cls.user_a.partner_id
        cls.partner_a.enteza_portal_pedidos_ok = True
        # D3 (PRP v2): `_enteza_portal_get_or_create` exige almacén, ya no elige uno.
        cls.partner_a.enteza_portal_warehouse_id = cls.warehouse.id

        cls.user_b = new_test_user(cls.env, login='enteza_test_cliente_b',
                                    groups='base.group_portal')
        cls.partner_b = cls.user_b.partner_id
        cls.partner_b.enteza_portal_pedidos_ok = True
        cls.partner_b.enteza_portal_warehouse_id = cls.warehouse.id

        cls.user_sin_permiso = new_test_user(cls.env, login='enteza_test_sin_permiso',
                                              groups='base.group_portal')
        # `enteza_portal_pedidos_ok` se queda en su valor por defecto (`False`, PRP §4.5):
        # es la puerta del módulo.

    def _jsonrpc(self, ruta, params):
        return self.url_open(
            ruta,
            data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params}),
            headers={'Content-Type': 'application/json'},
        )

    def test_owner_can_read_own_catalog(self):
        self.authenticate('enteza_test_cliente_a', 'enteza_test_cliente_a')
        pedido = self.env['sale.order'].sudo()._enteza_portal_get_or_create(self.partner_a)

        respuesta = self._jsonrpc(
            '/enteza_portal/solicitud/catalogo', {'order_id': pedido.id})

        self.assertEqual(respuesta.status_code, 200)
        cuerpo = respuesta.json()
        self.assertNotIn('error', cuerpo)
        self.assertIn('products', cuerpo.get('result', {}))

    def test_other_customer_gets_denied(self):
        """Un usuario del portal de OTRO cliente no puede ver esta solicitud (PRP §8.1):
        cinturón y tirantes, aunque la `ir.rule` nativa ya debería bastar.

        🔴 PRP v2 §5.5/F1: `enteza_json_endpoint` atrapa la excepción DENTRO de la ruta y
        la convierte en `{'error': ..., 'error_code': ...}` -un resultado JSON-RPC normal,
        con HTTP 200-, en vez de dejarla escapar como un error de transporte. Es
        precisamente lo que arregla que antes una promesa rechazada no se viera en ningún
        sitio: ahora siempre hay un JSON con forma predecible que el JS puede leer.
        """
        pedido = self.env['sale.order'].sudo()._enteza_portal_get_or_create(self.partner_a)

        self.authenticate('enteza_test_cliente_b', 'enteza_test_cliente_b')
        respuesta = self._jsonrpc(
            '/enteza_portal/solicitud/catalogo', {'order_id': pedido.id})

        self.assertEqual(respuesta.status_code, 200)
        resultado = respuesta.json().get('result', {})
        self.assertIn('error', resultado)
        self.assertEqual(resultado.get('error_code'), 'no_encontrado')

    def test_user_without_flag_is_denied(self):
        """Sin `enteza_portal_pedidos_ok`, ni siquiera puede pedir SU propia solicitud
        -porque no debería tener ninguna, y el helper compartido lo corta antes (PRP
        §12.1)."""
        pedido = self.env['sale.order'].sudo()._enteza_portal_get_or_create(self.partner_a)

        self.authenticate('enteza_test_sin_permiso', 'enteza_test_sin_permiso')
        respuesta = self._jsonrpc(
            '/enteza_portal/solicitud/catalogo', {'order_id': pedido.id})

        self.assertEqual(respuesta.status_code, 200)
        resultado = respuesta.json().get('result', {})
        self.assertIn('error', resultado)
        self.assertEqual(resultado.get('error_code'), 'no_acceso')

    def test_my_solicitudes_page_requires_login(self):
        self.authenticate('enteza_test_cliente_a', 'enteza_test_cliente_a')
        respuesta = self.url_open('/my/solicitudes')
        self.assertEqual(respuesta.status_code, 200)

    def test_pedido_normal_no_se_abre_por_aqui(self):
        """Un pedido que no es del portal (`none`), aunque sea del cliente (AC3)."""
        pedido = self.env['sale.order'].create({'partner_id': self.partner_a.id})
        self.authenticate('enteza_test_cliente_a', 'enteza_test_cliente_a')
        for ruta in ('catalogo', 'guardar', 'enviar', 'cancelar', 'disponibilidad'):
            with self.subTest(ruta=ruta):
                respuesta = self._jsonrpc(
                    '/enteza_portal/solicitud/%s' % ruta, {'order_id': pedido.id})
                self.assertEqual(
                    respuesta.json()['result'].get('error_code'), 'no_encontrado')
        pagina = self.url_open('/my/solicitud/%d/resumen' % pedido.id)
        self.assertNotIn('Datos del evento', pagina.text)

    def test_recorrido_del_cliente(self):
        """Crear, guardar, enviar y ver el resumen, todo por HTTP con el usuario del portal."""
        familia = self.env['product.category'].create({'name': 'Familia sillas (test)'})
        otra = self.env['product.category'].create({'name': 'Familia mesas (test)'})
        producto = self.env['product.product'].create({
            'name': 'Silla HTTP (test)', 'type': 'consu', 'rent_ok': True, 'categ_id': familia.id})
        mesa = self.env['product.product'].create({
            'name': 'Mesa HTTP (test)', 'type': 'consu', 'rent_ok': True, 'categ_id': otra.id})
        self.authenticate('enteza_test_cliente_a', 'enteza_test_cliente_a')
        # Un GET no crea nada: lleva a la lista.
        dominio = [('partner_id', '=', self.partner_a.id)]
        respuesta = self.url_open('/my/solicitud/nueva', allow_redirects=False)
        self.assertTrue(respuesta.headers['Location'].endswith('/my/solicitudes'))
        self.assertFalse(self.env['sale.order'].search_count(dominio))
        respuesta = self.url_open(
            '/my/solicitud/nueva', data={'csrf_token': http.Request.csrf_token(self)})
        self.assertEqual(respuesta.status_code, 200)
        pedido = self.env['sale.order'].search([
            ('partner_id', '=', self.partner_a.id), ('enteza_portal_state', '=', 'composing')])
        self.assertEqual(len(pedido), 1)
        tipo, lugar = crear_tipo_y_lugar(self.env)
        params = {
            'order_id': pedido.id, 'header': {'event_date': dia(60)},
            'evento': {'tipo_id': tipo.id, 'comensales': 150, 'lugar_id': lugar.id},
            'lines': [{'product_id': producto.id, 'qty': 1200},
                      {'product_id': mesa.id, 'qty': 2}]}
        guardado = self._jsonrpc('/enteza_portal/solicitud/guardar', params).json()['result']
        self.assertNotIn('error', guardado)
        enviado = self._jsonrpc('/enteza_portal/solicitud/enviar', params).json()['result']
        self.assertNotIn('error', enviado)
        resumen = self.url_open(enviado['redirect']).text
        self.assertIn('Silla HTTP (test)', resumen)
        self.assertIn('1.200', resumen)
        self.assertNotIn('Importe', resumen)
        self.assertIn('id="enteza_familia"', resumen)
        self.assertIn('data-familia="%d"' % familia.id, resumen)
        self.assertIn('data-familia="%d"' % otra.id, resumen)

        pedido.invalidate_recordset()
        pedido.action_enteza_portal_tomar()
        pedido.order_line.filtered(
            lambda linea: linea.product_id == producto).product_uom_qty = 1000
        pedido.action_enteza_portal_marcar_contrapropuesta()
        resumen = self.url_open(enviado['redirect']).text
        self.assertIn('Te proponemos', resumen)
        self.assertLess(resumen.index('Te proponemos'), resumen.index('Datos del evento'))
        self.assertIn('Tienes una propuesta', self.url_open('/my/solicitudes').text)

    def test_un_error_no_deja_nada_a_medias(self):
        """El endpoint atrapa el error, así que tiene que deshacer lo que ya había escrito."""
        pedido = self.env['sale.order']._enteza_portal_get_or_create(self.partner_a)
        self.authenticate('enteza_test_cliente_a', 'enteza_test_cliente_a')
        resultado = self._jsonrpc('/enteza_portal/solicitud/guardar', {
            'order_id': pedido.id, 'header': {'event_date': dia(60)},
            'lines': [{'product_id': 'x', 'qty': 1}]}).json()['result']
        self.assertEqual(resultado['error_code'], 'validacion')
        pedido.invalidate_recordset()
        self.assertFalse(pedido.event_date)
