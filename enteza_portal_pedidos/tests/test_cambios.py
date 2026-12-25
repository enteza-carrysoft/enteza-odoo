"""Pedir y atender un cambio (spec 013, AC12 a AC18)."""
from ast import literal_eval

from freezegun import freeze_time
from lxml import etree

from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase, new_test_user, tagged

from .common import PortalPedidosMixin


@tagged('post_install', '-at_install')
class TestCambios(PortalPedidosMixin, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preparar_portal()

    def _pedir(self, pedido, texto='Añadid 10 sillas', autor=None):
        pedido._enteza_portal_pedir_cambio(texto, autor or self.cliente)

    def _atender(self, pedido, respuesta='Hecho'):
        pedido.with_user(self.comercial)._enteza_portal_atender_cambio(respuesta)

    def _correos(self, pedido):
        return self.env['mail.mail'].search(
            [('model', '=', 'sale.order'), ('res_id', '=', pedido.id)], order='id desc')

    def _foto(self, pedido):
        return (pedido.order_line.mapped('product_uom_qty'), pedido.event_date,
                pedido.rental_start_date, pedido.rental_return_date, pedido.state,
                pedido.enteza_portal_state, pedido.user_id, pedido.amount_total,
                pedido.picking_ids)

    def test_quien_admite_un_cambio(self):
        for estado, se_puede in (('submitted', True), ('reviewing', True),
                                 ('composing', False), ('counter', False)):
            with self.subTest(estado=estado):
                self.assertEqual(
                    self.solicitud_en(estado)._enteza_portal_puede_pedir_cambio(), se_puede)
        self.assertTrue(self.pedido_confirmado(evento=0)._enteza_portal_puede_pedir_cambio())
        for evento in (-1, None):
            with self.subTest(evento=evento):
                pedido = self.pedido_confirmado(evento=evento)
                with self.assertRaises(UserError):
                    self._pedir(pedido)
                self.assertFalse(pedido.enteza_portal_cambio_el)
                self.assertFalse(self.cambios(pedido))

    def test_texto(self):
        pedido = self.solicitud_en()
        for texto in ('', '   \r\n ', 'x' * 5001, None):
            with self.subTest(texto=str(texto)[:10]), self.assertRaises(UserError):
                self._pedir(pedido, texto)
        self.assertFalse(pedido.enteza_portal_cambio_el)
        # 5.000 caracteres contando cada salto como uno, aunque lleguen como dos.
        largo = '\r\n'.join(['x' * 99] * 49 + ['y' * 100])
        self.assertEqual(len(pedido._enteza_portal_texto_cambio(largo)), 5000)

    def test_aviso_de_plazo(self):
        pedido = self.solicitud_en()
        casos = (
            # evento, hoy, aviso
            ('2030-03-16', '2030-03-11', False),  # sábado; lunes
            ('2030-03-16', '2030-03-12', True),
            ('2030-03-16', '2030-03-15', True),
            ('2030-03-12', '2030-03-04', False),  # martes: cuenta el de la semana anterior
            ('2030-03-12', '2030-03-05', True),
            ('2030-03-12', '2030-03-11', True),
            ('2030-03-13', '2030-03-11', False),  # miércoles: desde la víspera
            ('2030-03-13', '2030-03-12', True),
        )
        for evento, hoy, aviso in casos:
            with self.subTest(evento=evento, hoy=hoy), freeze_time(hoy + ' 10:00:00'):
                pedido.event_date = evento
                self.assertEqual(pedido._enteza_portal_aviso_plazo(), aviso)
        with freeze_time('2030-03-15 10:00:00'):
            pedido.event_date = '2030-03-16'
            self._pedir(pedido)
            self.assertTrue(pedido.enteza_portal_cambio_el)

    def test_peticion(self):
        pedido = self.pedido_confirmado()
        pedido.message_subscribe(partner_ids=self.cliente.ids)
        companero = self.crear_usuario_portal('enteza_test_companero14', self.empresa).partner_id
        revision = pedido.activity_schedule(
            'enteza_portal_pedidos.mail_activity_solicitud', user_id=self.comercial.id)
        antes = self._foto(pedido)

        self._pedir(pedido, 'PRIMERA')
        self._pedir(pedido, 'SEGUNDA', companero)

        self.assertEqual(self._foto(pedido), antes)
        self.assertEqual(pedido.enteza_portal_cambio_partner_id, companero)
        self.assertEqual(len(self.cambios(pedido)), 1)
        self.assertIn('SEGUNDA', self.cambios(pedido).note)
        self.assertEqual(self.cambios(pedido).user_id, self.comercial)
        self.assertTrue(revision.exists())
        textos = ' '.join(
            str(m['body']) for m in pedido._enteza_portal_mensajes(solo_cambios=True))
        self.assertIn('PRIMERA', textos)
        self.assertIn('SEGUNDA', textos)
        correos = self._correos(pedido).filtered(lambda c: 'Cambio solicitado' in c.subject)
        self.assertEqual(len(correos), 2)
        for correo in self._correos(pedido):
            self.assertNotIn(self.cliente, correo.recipient_ids)
            self.assertNotIn(companero, correo.recipient_ids)

    def test_destinatario(self):
        compania = self.env['res.company'].create({'name': 'Otra sociedad (test)'})
        archivado = new_test_user(self.env, login='enteza_test_archivado')
        ajeno = new_test_user(
            self.env, login='enteza_test_ajeno', company_id=compania.id,
            company_ids=[(6, 0, compania.ids)])
        otros = [new_test_user(self.env, login='enteza_test_nivel%d' % n) for n in range(2)]
        por_defecto = new_test_user(self.env, login='enteza_test_defecto')
        pedido = self.solicitud_en(user_id=otros[0].id)
        self.cliente.user_id = otros[1]
        self.empresa.user_id = self.comercial
        self.company.enteza_portal_user_id = por_defecto

        for usuario, quitar in (
                (otros[0], lambda: pedido.write({'user_id': archivado.id})),
                (otros[1], lambda: self.cliente.write({'user_id': ajeno.id})),
                (self.comercial, lambda: self.empresa.write({'user_id': self.user_cliente.id})),
                (por_defecto, lambda: self.company.write({'enteza_portal_user_id': False}))):
            self.assertEqual(pedido._enteza_portal_destinatario(), usuario)
            quitar()
            archivado.active = False

        self.assertFalse(pedido._enteza_portal_destinatario())
        with self.assertRaisesRegex(UserError, 'Enteza'):
            self._pedir(pedido)
        with self.assertRaisesRegex(UserError, 'Enteza'):
            pedido.action_enteza_portal_mensaje('Hola')
        self.assertFalse(pedido.enteza_portal_cambio_el)
        self.assertNotIn('Hola', ' '.join(str(m.body) for m in pedido.message_ids))
        self.assertEqual(pedido.user_id, archivado)

    def test_escribir_no_marca_y_en_pedido_no_existe(self):
        solicitud = self.solicitud_en()
        solicitud.action_enteza_portal_mensaje('¿Hola?')
        self.assertFalse(solicitud.enteza_portal_cambio_el)
        with self.assertRaises(UserError):
            self.pedido_confirmado().action_enteza_portal_mensaje('Hola')

    def test_atender(self):
        pedido = self.pedido_confirmado()
        with self.assertRaises(UserError):
            self._atender(pedido)
        ajena = pedido.activity_schedule('mail.mail_activity_data_call', user_id=self.env.uid)
        self._pedir(pedido)
        dominio = self.env.ref('enteza_portal_pedidos.action_enteza_portal_cambios').domain
        self.assertIn('enteza_portal_cambio_el', dominio)
        with self.assertRaises(UserError):
            self._atender(pedido, '  ')
        interno = new_test_user(self.env, login='enteza_test_interno', groups='base.group_user')
        otro = new_test_user(
            self.env, login='enteza_test_otro_comercial',
            groups='sales_team.group_sale_salesman')
        for usuario in (interno, otro):
            with self.subTest(usuario=usuario.login), self.assertRaises(AccessError):
                pedido.with_user(usuario)._enteza_portal_atender_cambio('No')

        antes = self._correos(pedido)
        self._atender(pedido, 'Añadidas las 10 sillas')
        correo = self._correos(pedido) - antes
        self.assertEqual(len(correo), 1)
        self.assertEqual(correo.recipient_ids, self.cliente)
        self.assertIn('Añadidas las 10 sillas', correo.body_html)
        self.assertIn('/my/pedido/%d' % pedido.id, correo.body_html)
        self.assertNotIn('€', correo.body_html)
        self.assertIn(
            'Añadidas', str(pedido._enteza_portal_mensajes(solo_cambios=True)[0]['body']))
        self.assertFalse(pedido.enteza_portal_cambio_el)
        self.assertFalse(pedido.enteza_portal_cambio_partner_id)
        self.assertFalse(self.cambios(pedido))
        self.assertTrue(ajena.exists())

    def test_asistente_con_una_peticion_mas_nueva(self):
        pedido = self.pedido_confirmado()
        with freeze_time('2030-01-01 10:00:00'):
            pedido.event_date = '2030-02-01'
            self._pedir(pedido, 'PRIMERA')
        accion = pedido.action_enteza_portal_abrir_atender()
        asistente = self.env['enteza.portal.atender'].with_user(self.comercial).with_context(
            **accion['context']).create({'respuesta': 'Hecho'})
        with freeze_time('2030-01-01 11:00:00'):
            self._pedir(pedido, 'SEGUNDA')
        with self.assertRaises(UserError):
            asistente.action_atender()
        self.assertTrue(pedido.enteza_portal_cambio_el)

    def test_que_quita_la_marca(self):
        pedido = self.enviada()
        self._pedir(pedido)
        pedido.action_enteza_portal_tomar()
        self.assertTrue(pedido.enteza_portal_cambio_el)
        pedido.action_enteza_portal_marcar_contrapropuesta()
        self.assertFalse(pedido.enteza_portal_cambio_el)
        self.assertFalse(self.cambios(pedido))

        for accion in ('devolver', 'cancelar', 'confirmar'):
            with self.subTest(accion=accion):
                pedido = self.solicitud_en(productos=[self.silla])
                self._pedir(pedido)
                if accion == 'devolver':
                    pedido.action_enteza_portal_devolver('Revisa')
                elif accion == 'cancelar':
                    pedido.with_context(disable_cancel_warning=True).action_cancel()
                else:
                    pedido.write({
                        'rental_start_date': '2099-01-01 06:00:00',
                        'rental_return_date': '2099-01-03 18:00:00',
                        'event_date': '2099-01-02'})
                    pedido.with_context(enteza_prestamo_aceptado=True).action_confirm()
                self.assertEqual(bool(pedido.enteza_portal_cambio_el), accion == 'confirmar')
                self.assertEqual(bool(self.cambios(pedido)), accion == 'confirmar')

    def test_filtro_cambio_solicitado_de_la_lista(self):
        marcado, sin_marca = self.pedido_confirmado(), self.pedido_confirmado()
        solicitud = self.solicitud_en()
        self._pedir(marcado)
        self._pedir(solicitud)
        arch = etree.fromstring(
            self.env.ref('enteza_portal_pedidos.sale_order_view_search_portal').arch)
        accion = self.env.ref('enteza_portal_pedidos.action_enteza_portal_cambios')
        filtro, = arch.xpath("//filter[@name='filter_change']")
        propios = [('id', 'in', (marcado + sin_marca + solicitud).ids)]
        for dominio in (filtro.get('domain'), accion.domain):
            with self.subTest(dominio=dominio):
                self.assertEqual(
                    self.env['sale.order'].search(literal_eval(dominio) + propios),
                    (marcado + solicitud).sorted('id', reverse=True))

    def test_el_texto_es_literal(self):
        pedido = self.solicitud_en()
        texto = '<b>x</b>\n<script>alert(1)</script>'
        self._pedir(pedido, texto)
        nota = str(self.cambios(pedido).note)
        pedido.action_enteza_portal_mensaje(texto)
        mensajes = [str(m['body']) for m in pedido._enteza_portal_mensajes()]
        comercial = self._correos(pedido).filtered(lambda c: 'Cambio solicitado' in c.subject)
        antes = self._correos(pedido)
        self._atender(pedido, texto)
        respuesta = self._correos(pedido) - antes
        for html in (nota, *mensajes, str(comercial.body_html), str(respuesta.body_html)):
            self.assertIn('&lt;b&gt;x&lt;/b&gt;', html)
            self.assertNotIn('<b>x</b>', html)
            self.assertNotIn('<script>', html)
