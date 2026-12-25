"""Rutas de la pantalla principal, el pedido y los cambios (spec 013, AC3 a AC5, AC11 a AC13 y
AC18). Las fechas son relativas a hoy: aquí no se congela el reloj."""
import re

from odoo.tests.common import HttpCase, new_test_user, tagged

from .common import PortalHttpMixin


@tagged('post_install', '-at_install')
class TestPortadaHttp(PortalHttpMixin, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preparar_portal()

    def test_portada_y_repetir(self):
        pedido = self.pedido_confirmado(productos=[self.mesa])
        self._entrar()
        solicitudes = self._ver('/my/solicitudes')
        pedidos = self._ver('/my/solicitudes?tab=pedidos')
        self.assertIn('Nueva solicitud', solicitudes)
        self.assertIn('/my/pedido/%d' % pedido.id, pedidos)
        self.assertIn('/my/solicitudes/%d/repetir' % pedido.id, pedidos)
        self.assertIn('return confirm(', pedidos)
        for html in (solicitudes, pedidos):
            self.assertNotIn('Repetir un pedido anterior', html)
        respuesta = self._post('/my/solicitudes/%d/repetir' % pedido.id)
        self.assertIn(respuesta.status_code, (302, 303))
        nueva = self.env['sale.order'].search([
            ('partner_id', '=', self.cliente.id), ('enteza_portal_state', '=', 'composing')])
        self.assertEqual(nueva.order_line.product_id, self.mesa)

    def test_detalle(self):
        porte = self.crear_producto('Porte detalle (test)', type='service')
        pedido = self.pedido_confirmado(productos=[self.silla, porte])
        pedido.order_line.filtered(lambda l: l.product_id == self.silla).price_unit = 1234
        pedido.message_post(
            body='COMENTARIO-NORMAL', message_type='comment', subtype_xmlid='mail.mt_comment')
        pedido._enteza_portal_pedir_cambio('PETICION-CAMBIO', self.cliente)
        self._entrar()
        url = '/my/pedido/%d' % pedido.id
        html = self._ver(url)
        for texto in (pedido.name, 'Silla portal', 'PETICION-CAMBIO', 'Cambio solicitado',
                      'Entrega:', 'Retirada:'):
            self.assertIn(texto, html)
        for texto in ('Porte detalle', 'COMENTARIO-NORMAL', '/my/orders/%d' % pedido.id,
                      'Importe', 'Escribir a tu comercial'):
            self.assertNotIn(texto, html)
        self.assertNotIn('/my/invoices/', html)
        self.company.enteza_portal_mostrar_importes = True
        self.assertIn('Importe (sin IVA)', self._ver(url))
        resumen = self.url_open('/my/solicitud/%d/resumen' % pedido.id, allow_redirects=False)
        self.assertNotIn('Datos del evento', resumen.text)

    def test_resumen_de_una_confirmada_redirige(self):
        pedido = self.pedido_confirmado()
        pedido.enteza_portal_state = 'closed'
        self._entrar()
        respuesta = self.url_open(
            '/my/solicitud/%d/resumen' % pedido.id, allow_redirects=False)
        self.assertIn(respuesta.status_code, (302, 303))
        self.assertIn('/my/pedido/%d' % pedido.id, respuesta.headers['Location'])

    def test_lo_ajeno_no_existe(self):
        ajeno = self.pedido_confirmado(partner=self.otra_empresa())
        presupuesto = self.solicitud_en('none', productos=[self.silla])
        venta = self.env['sale.order'].create({'partner_id': self.cliente.id})
        venta.state = 'sale'
        self._entrar()
        for order_id in (ajeno.id, presupuesto.id, venta.id, 999999999):
            with self.subTest(order_id=order_id):
                self.assertEqual(self.url_open('/my/pedido/%d' % order_id).status_code, 404)
                for ruta in ('/my/pedido/%d/cambio', '/my/solicitudes/%d/repetir'):
                    self.assertEqual(
                        self._post(ruta % order_id, body='x').status_code, 404)
        self.assertFalse(any((ajeno + presupuesto + venta).mapped('enteza_portal_cambio_el')))

    def test_sin_portal_se_redirige(self):
        pedido = self.pedido_confirmado()
        new_test_user(self.env, login='enteza_test_sin_portal13', groups='base.group_portal')
        self._entrar('enteza_test_sin_portal13')
        respuestas = [
            self.url_open(url, allow_redirects=False)
            for url in ('/my/solicitudes', '/my/pedido/%d' % pedido.id)]
        respuestas += [
            self._post(url % pedido.id, body='x')
            for url in ('/my/pedido/%d/cambio', '/my/solicitud/%d/cambio',
                        '/my/solicitudes/%d/repetir')]
        for respuesta in respuestas:
            self.assertIn(respuesta.status_code, (302, 303))
            self.assertTrue(respuesta.headers['Location'].endswith('/my'))

    def test_companero(self):
        companero = self.crear_usuario_portal('enteza_test_companero15', self.empresa)
        solicitud = self.solicitud_en(enteza_portal_ref='SOL/COMP/1')
        self._entrar(companero.login)
        lista = self._ver('/my/solicitudes')
        self.assertIn('SOL/COMP/1', lista)
        self.assertIn(self.cliente.name, lista)
        self._post('/my/solicitud/%d/cambio' % solicitud.id, body='Del compañero')
        solicitud.invalidate_recordset()
        self.assertEqual(solicitud.enteza_portal_cambio_partner_id, companero.partner_id)

    def test_paginas_y_filtros(self):
        for n in range(25):
            self.solicitud_en(enteza_portal_ref='SOL/PAG/%02d' % n)
        self._entrar()
        url = '/my/solicitudes?tab=solicitudes&q=SOL/PAG&estado=submitted'
        primera = self._ver(url)
        self.assertEqual(len(set(re.findall(r'SOL/PAG/\d\d', primera))), 20)
        self.assertIn('/my/solicitudes/page/2?', primera)
        self.assertIn('estado=submitted', primera)
        segunda = self._ver(url.replace('/my/solicitudes?', '/my/solicitudes/page/2?'))
        self.assertEqual(len(set(re.findall(r'SOL/PAG/\d\d', segunda))), 5)
        self.assertIn('Quitar filtros', primera)
        raro = self._ver('/my/solicitudes?tab=zz&periodo=zz&estado=zz')
        self.assertIn('SOL/PAG/24', raro)
        self.assertNotIn('Quitar filtros', raro)
        self.assertIn('No hay resultados', self._ver('/my/solicitudes?q=nada-de-nada'))

    def test_formulario_con_fecha_da_todos(self):
        self.solicitud_en(evento=-20, enteza_portal_ref='SOL/VIEJA/1')
        self._entrar()
        # Tal como lo manda el formulario: campos vacíos y sin periodo.
        html = self._ver(
            '/my/solicitudes?tab=solicitudes&q=&desde=2000-01-01&hasta=&estado=')
        self.assertIn('SOL/VIEJA/1', html)

    def test_pedir_un_cambio(self):
        pedido = self.pedido_confirmado()
        self._entrar()
        url = '/my/pedido/%d/cambio' % pedido.id
        self.assertIn('Pedir un cambio', self._ver('/my/pedido/%d' % pedido.id))
        largo = self._post(url, body='LARGO' + 'x' * 5000)
        self.assertEqual(largo.status_code, 200)
        self.assertIn('demasiado largo', largo.text)
        self.assertIn('LARGO', largo.text)
        pedido.invalidate_recordset()
        self.assertFalse(pedido.enteza_portal_cambio_el)
        respuesta = self._post(url, body='<b>x</b>')
        self.assertIn(respuesta.status_code, (302, 303))
        html = self._ver('/my/pedido/%d' % pedido.id)
        self.assertIn('&lt;b&gt;x&lt;/b&gt;', html)
        self.assertNotIn('<b>x</b>', html)

    def test_sin_formulario_cuando_no_toca(self):
        pasada = self.solicitud_en(evento=-1)
        preparando = self.solicitud_en('composing')
        propuesta = self.solicitud_en('counter')
        self._entrar()
        for solicitud in (pasada, preparando, propuesta):
            with self.subTest(estado=solicitud.enteza_portal_state):
                base = '/my/solicitud/%d' % solicitud.id
                self.assertNotIn('Pedir un cambio', self._ver(base + '/resumen'))
                self.assertEqual(self._post(base + '/cambio', body='x').status_code, 200)
                solicitud.invalidate_recordset()
                self.assertFalse(solicitud.enteza_portal_cambio_el)
                self.assertFalse(self.cambios(solicitud))
