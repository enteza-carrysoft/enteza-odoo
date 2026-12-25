"""Lo que se ve y se puede hacer en cada página del portal (spec 013, AC1 a AC5 y AC11 a AC14)."""
import json
import re
from urllib.parse import parse_qs, urlsplit

from lxml import html as lxml_html

from odoo.tests.common import HttpCase, tagged

from .common import PortalHttpMixin, dia

AVISO = 'el cambio puede tener recargo o no ser posible'
BOTONES = {'Nueva solicitud', 'Repetir', 'Buscar', 'Aplicar filtros', 'Enviar petición'}
ENLACES_BOTON = {'Próximos', 'Pasados', 'Todos'}


@tagged('post_install', '-at_install')
class TestPortadaPaginas(PortalHttpMixin, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preparar_portal()

    # ------------------------------------------------------------------
    # Lectura del HTML
    # ------------------------------------------------------------------

    def _main(self, html):
        main, = lxml_html.fromstring(html).xpath('//main')
        return main

    def _contadores(self, html):
        return tuple(
            int(re.search(
                r'%s\s*<span class="badge text-bg-secondary">(\d+)</span>' % nombre,
                html).group(1))
            for nombre in ('Solicitudes', 'Pedidos'))

    def _acciones_post(self, main):
        return {f.get('action') for f in main.xpath('.//form[@method="post"]')}

    def _comprobar_botones(self, main):
        botones = {
            ' '.join(b.text_content().split())
            for b in main.xpath('.//button[not(ancestor::nav)]')}
        self.assertLessEqual(botones, BOTONES)
        enlaces = {
            ' '.join(a.text_content().split())
            for a in main.xpath('.//a[contains(concat(" ", @class, " "), " btn ")]')}
        self.assertLessEqual(enlaces, ENLACES_BOTON)
        self.assertFalse(main.xpath(
            './/a[contains(@href, "/my/orders") or contains(@href, "/my/invoices")]'))

    def _comprobar_solo_lectura(self, pedido, html):
        main = self._main(html)
        self.assertEqual(self._acciones_post(main), {'/my/pedido/%d/cambio' % pedido.id})
        self.assertEqual(len(main.xpath('.//form')), 1)
        self.assertEqual(
            {c.get('name') for c in main.xpath('.//input|.//select|.//textarea')},
            {'csrf_token', 'body'})
        self.assertFalse(main.xpath('.//owl-component'))
        self._comprobar_botones(main)

    # ------------------------------------------------------------------
    # AC1 a AC3
    # ------------------------------------------------------------------

    def test_contadores_de_las_pestanas(self):
        self.solicitud_en('composing')
        confirmable = self.solicitud_en('submitted', productos=[self.silla])
        cancelada = self.solicitud_en('submitted')
        cancelada.with_context(disable_cancel_warning=True).action_cancel()
        self.pedido_confirmado()
        self._entrar()
        urls = ('/my/solicitudes', '/my/solicitudes?tab=pedidos',
                '/my/solicitudes?q=nada-de-nada', '/my/solicitudes?tab=pedidos&periodo=pasados')
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self._contadores(self._ver(url)), (3, 1))

        confirmable.write({
            'rental_start_date': dia(29) + ' 06:00:00',
            'rental_return_date': dia(31) + ' 18:00:00'})
        confirmable.with_context(enteza_prestamo_aceptado=True).action_confirm()
        self.assertEqual(self._contadores(self._ver('/my/solicitudes')), (2, 2))

    def test_cancelado_y_faltas_no_son_pedidos(self):
        bueno = self.pedido_confirmado()
        cancelado = self.pedido_confirmado()
        cancelado.with_context(disable_cancel_warning=True).action_cancel()
        faltas = self.env['sale.order'].create({
            'partner_id': self.cliente.id, 'rental_order_id': bueno.id,
            'order_line': [(0, 0, {'product_id': self.silla.id, 'is_rental': False})]})
        faltas.state = 'sale'
        self.assertFalse(faltas.is_rental_order)
        self._entrar()
        html = self._ver('/my/solicitudes?tab=pedidos&periodo=todos')
        self.assertEqual(self._contadores(html)[1], 1)
        for pedido in (cancelado, faltas):
            with self.subTest(pedido=pedido.name):
                self.assertNotIn('/my/pedido/%d"' % pedido.id, html)
                self.assertEqual(self.url_open('/my/pedido/%d' % pedido.id).status_code, 404)
                for ruta in ('/my/pedido/%d/cambio', '/my/solicitudes/%d/repetir'):
                    self.assertEqual(self._post(ruta % pedido.id, body='x').status_code, 404)
        (cancelado + faltas).invalidate_recordset()
        self.assertFalse(any((cancelado + faltas).mapped('enteza_portal_cambio_el')))

    def test_no_hay_otros_botones(self):
        pedidos = self.pedido_confirmado() + self.pedido_confirmado()
        self.solicitud_en()
        self._entrar()
        repetir = {'/my/solicitudes/%d/repetir' % p.id for p in pedidos}
        for url, esperadas in (
                ('/my/solicitudes', set()), ('/my/solicitudes?tab=pedidos', repetir)):
            with self.subTest(url=url):
                main = self._main(self._ver(url))
                self.assertEqual(
                    self._acciones_post(main), esperadas | {'/my/solicitud/nueva'})
                for formulario in main.xpath('.//form[contains(@action, "/repetir")]'):
                    self.assertIn('return confirm(', formulario.get('onsubmit'))
                self._comprobar_botones(main)
        self._comprobar_solo_lectura(pedidos[0], self._ver('/my/pedido/%d' % pedidos[0].id))

    # ------------------------------------------------------------------
    # AC4 y AC5
    # ------------------------------------------------------------------

    def test_detalle_de_un_pedido_nacido_en_el_portal(self):
        pedido = self.enviada(cesto={self.silla: 1200, self.mesa: 3})
        pedido.with_context(enteza_prestamo_aceptado=True).action_confirm()
        self._entrar()
        html = self._ver('/my/pedido/%d' % pedido.id)
        fechas = pedido._enteza_portal_textos_fechas()
        self.assertIn(
            'Evento: <strong>%s</strong>' % pedido.event_date.strftime('%d/%m/%Y'), html)
        for clave, etiqueta in (('entrega', 'Entrega:'), ('retirada', 'Retirada:')):
            self.assertTrue(fechas[clave])
            self.assertRegex(html, r'%s\s*%s' % (etiqueta, re.escape(fechas[clave])))
        for referencia in (pedido.name, pedido.enteza_portal_ref):
            self.assertIn(referencia, html)
        filas = {
            (tr[0].text_content().strip(), tr[-1].text_content().strip())
            for tr in self._main(html).xpath('.//table//tr')}
        self.assertEqual(
            filas, {('Silla portal (test)', '1.200'), ('Mesa portal (test)', '3')})
        self._comprobar_solo_lectura(pedido, html)

    def test_companero_abre_y_edita(self):
        companero = self.crear_usuario_portal('enteza_test_companero16', self.empresa)
        solicitud = self.solicitud()
        self._entrar(companero.login)
        self.assertIn(
            '{"orderId": %d}' % solicitud.id, self._ver('/my/solicitud/%d' % solicitud.id))
        self.assertIn(self.cliente.name, self._ver('/my/solicitudes'))
        respuesta = self.url_open(
            '/enteza_portal/solicitud/guardar',
            data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': {
                'order_id': solicitud.id, 'header': {'event_date': dia(60)},
                'lines': [{'product_id': self.mesa.id, 'qty': 4}]}}),
            headers={'Content-Type': 'application/json'})
        self.assertNotIn('error', respuesta.json()['result'])
        solicitud.invalidate_recordset()
        self.assertEqual(solicitud.order_line.product_id, self.mesa)
        self.assertEqual(solicitud.order_line.product_uom_qty, 4)
        self.assertEqual(solicitud.partner_id, self.cliente)

    # ------------------------------------------------------------------
    # AC11
    # ------------------------------------------------------------------

    def test_paginas_con_filtros_combinados(self):
        esperadas = {'SOL/PAG/%02d' % n for n in range(25)}
        for referencia in sorted(esperadas):
            self.solicitud_en(enteza_portal_ref=referencia)
        self.solicitud_en(evento=90, enteza_portal_ref='SOL/PAG/90')
        self.solicitud_en(evento=5, enteza_portal_ref='SOL/PAG/91')
        self.solicitud_en('composing', enteza_portal_ref='SOL/PAG/92')
        self.solicitud_en(enteza_portal_ref='SOL/OTRA/93')
        filtros = {'tab': 'solicitudes', 'q': 'SOL/PAG', 'estado': 'submitted',
                   'desde': dia(10), 'hasta': dia(40), 'periodo': 'todos'}
        self._entrar()
        primera = self._ver('/my/solicitudes?' + '&'.join(
            '%s=%s' % par for par in filtros.items()))
        enlaces = self._main(primera).xpath(
            './/ul[contains(@class, "pagination")]//a[contains(@href, "/page/2")]/@href')
        self.assertTrue(enlaces)
        destino = urlsplit(enlaces[0])
        self.assertEqual(destino.path, '/my/solicitudes/page/2')
        self.assertEqual(
            {clave: valor[0] for clave, valor in parse_qs(destino.query).items()}, filtros)
        segunda = self._ver(enlaces[0])
        en_primera, en_segunda = (
            set(re.findall(r'SOL/\w+/\d\d', html)) for html in (primera, segunda))
        self.assertEqual((len(en_primera), len(en_segunda)), (20, 5))
        self.assertEqual(en_primera | en_segunda, esperadas)

    # ------------------------------------------------------------------
    # AC12 a AC14
    # ------------------------------------------------------------------

    def test_cancelada_no_admite_cambios(self):
        solicitud = self.solicitud_en()
        solicitud.with_context(disable_cancel_warning=True).action_cancel()
        self._entrar()
        base = '/my/solicitud/%d' % solicitud.id
        self.assertNotIn('Pedir un cambio', self._ver(base + '/resumen'))
        self.assertEqual(self._post(base + '/cambio', body='x').status_code, 200)
        solicitud.invalidate_recordset()
        self.assertFalse(solicitud.enteza_portal_cambio_el)
        self.assertFalse(self.cambios(solicitud))

    def test_cinco_mil_caracteres(self):
        solicitud = self.solicitud_en()
        lineas = ['x' * 99] * 49 + ['y' * 100]
        self._entrar()
        respuesta = self._post(
            '/my/solicitud/%d/cambio' % solicitud.id, body='\r\n'.join(lineas))
        self.assertIn(respuesta.status_code, (302, 303))
        solicitud.invalidate_recordset()
        mensaje = solicitud.message_ids.filtered(
            lambda m: m.subtype_id == self.env.ref('enteza_portal_pedidos.mt_cambio'))
        guardado = re.sub(r'<br\s*/?>', '\n', str(mensaje.body))
        guardado = re.sub(r'<[^>]+>', '', guardado)
        self.assertEqual(len(guardado), 5000)
        self.assertEqual(guardado, '\n'.join(lineas))

    def test_rechazo_sin_cambio_no_deja_mensaje(self):
        solicitud = self.solicitud_en(evento=-1)
        self._entrar()
        base = '/my/solicitud/%d' % solicitud.id
        self.assertIn('Escribir a tu comercial', self._ver(base + '/resumen'))
        antes = solicitud.message_ids
        self.assertEqual(self._post(base + '/cambio', body='NO').status_code, 200)
        solicitud.invalidate_recordset()
        self.assertEqual(solicitud.message_ids, antes)

    def test_dialogo_rechazado_en_un_pedido(self):
        del_portal = self.solicitud_en(productos=[self.silla])
        del_portal.write({
            'rental_start_date': dia(29) + ' 06:00:00',
            'rental_return_date': dia(31) + ' 18:00:00'})
        del_portal.with_context(enteza_prestamo_aceptado=True).action_confirm()
        del_comercial = self.pedido_confirmado()
        antes = {p: p.message_ids for p in (del_portal, del_comercial)}
        self._entrar()
        for accion in ('mensaje', 'aceptar', 'cambios'):
            with self.subTest(accion=accion):
                respuesta = self._post(
                    '/my/solicitud/%d/%s' % (del_portal.id, accion), body='NO-ENTRA')
                self.assertEqual(respuesta.status_code, 200)
                self.assertIn('alert-danger', respuesta.text)
                self.assertIn('Volver a Pedidos', respuesta.text)
                self.assertNotIn('Escribir a tu comercial', respuesta.text)
                self.assertNotIn('Datos del evento', respuesta.text)
                # Un pedido sin origen en el portal no se abre por las rutas de solicitud.
                self.assertEqual(self._post(
                    '/my/solicitud/%d/%s' % (del_comercial.id, accion),
                    body='NO-ENTRA').status_code, 404)
        for pedido, mensajes in antes.items():
            pedido.invalidate_recordset()
            self.assertEqual(pedido.message_ids, mensajes)

    def test_aviso_de_plazo_en_la_pagina(self):
        # Con el evento mañana el martes anterior ya ha llegado; a 30 días, no.
        for evento, aviso in ((1, True), (30, False)):
            paginas = [
                '/my/pedido/%d' % self.pedido_confirmado(evento=evento).id,
                '/my/solicitud/%d/resumen' % self.solicitud_en('submitted', evento).id,
                '/my/solicitud/%d/resumen' % self.solicitud_en('reviewing', evento).id]
            self._entrar()
            for url in paginas:
                with self.subTest(url=url, evento=evento):
                    html = self._ver(url)
                    self.assertIn('Pedir un cambio', html)
                    self.assertEqual(AVISO in html, aviso)
