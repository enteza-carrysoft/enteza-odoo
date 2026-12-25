"""Conversación, avisos y cambios (PRP v2 §8; spec 011, AC4, AC17, AC23, AC27, AC28 y AC29)."""
from odoo.exceptions import UserError
from odoo.tests.common import Form, TransactionCase, tagged

from .common import PortalPedidosMixin


@tagged('post_install', '-at_install')
class TestDialogo(PortalPedidosMixin, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preparar_portal()

    def _textos(self, pedido):
        return ' '.join(str(m['body']) for m in pedido._enteza_portal_mensajes())

    def _correos(self, pedido):
        return self.env['mail.mail'].search(
            [('model', '=', 'sale.order'), ('res_id', '=', pedido.id)], order='id desc')

    def test_lo_interno_no_llega_al_cliente(self):
        """🔴 CRÍTICO: nada de lo que escriba el comercial para uso interno puede verse."""
        pedido = self.enviada()
        pedido.message_post(body='NOTA-INTERNA', subtype_xmlid='mail.mt_note')
        marcado = pedido.message_post(
            body='MARCADO-INTERNO', message_type='comment', subtype_xmlid='mail.mt_comment')
        marcado.is_internal = True
        sin_subtipo = pedido.message_post(
            body='SIN-SUBTIPO', message_type='comment', subtype_xmlid='mail.mt_comment')
        sin_subtipo.subtype_id = False
        pedido.message_post(
            body='VISIBLE', message_type='comment', subtype_xmlid='mail.mt_comment')
        textos = self._textos(pedido)
        self.assertIn('VISIBLE', textos)
        for interno in ('NOTA-INTERNA', 'MARCADO-INTERNO', 'SIN-SUBTIPO'):
            self.assertNotIn(interno, textos)

    def test_con_importes_apagados_solo_la_conversacion(self):
        """Spec 011, AC21: el envío del presupuesto y los correos pueden llevar el total."""
        pedido = self.enviada()
        como_comercial = pedido.with_user(self.comercial)
        como_comercial.message_post(
            body='REDACTOR-TOTAL', message_type='comment',
            subtype_id=self.env.ref('mail.mt_comment').id)
        como_comercial.with_context(mark_so_as_sent=True).message_post(
            body='PRESUPUESTO-TOTAL', message_type='comment', subtype_xmlid='mail.mt_comment')
        pedido.message_post(
            body='CORREO-TOTAL', message_type='email', subtype_xmlid='mail.mt_comment',
            author_id=self.cliente.id)
        como_comercial.message_post(
            body='DEL-COMERCIAL', message_type='comment', subtype_xmlid='mail.mt_comment')
        pedido.action_enteza_portal_mensaje('DEL-CLIENTE')
        del_cliente = pedido.message_ids.filtered(lambda m: 'DEL-CLIENTE' in (m.body or ''))
        self.assertFalse(del_cliente.notification_ids)

        textos = self._textos(pedido)
        for visible in ('DEL-COMERCIAL', 'DEL-CLIENTE'):
            self.assertIn(visible, textos)
        for oculto in ('REDACTOR-TOTAL', 'PRESUPUESTO-TOTAL', 'CORREO-TOTAL'):
            self.assertNotIn(oculto, textos)

        self.company.enteza_portal_mostrar_importes = True
        textos = self._textos(pedido)
        for visible in ('DEL-COMERCIAL', 'REDACTOR-TOTAL', 'PRESUPUESTO-TOTAL'):
            self.assertIn(visible, textos)

    def test_sin_importes_ni_correos_los_avisos_siguen_llegando(self):
        """Sin correo nativo (lleva el total), la plantilla es el único aviso al cliente."""
        self.company.enteza_portal_mostrar_importes = False
        self.company.enteza_portal_aviso_email = False
        pedido = self.propuesta()
        self.assertIn(self.cliente, self._correos(pedido).recipient_ids)
        antes = self._correos(pedido)
        pedido.action_enteza_portal_devolver('Revisa las mesas')
        self.assertIn(self.cliente, (self._correos(pedido) - antes).recipient_ids)
        pedido.action_enteza_portal_mensaje('Tengo una duda')
        self.assertIn('duda', self.actividades(pedido).note)

    def test_correo_nativo_sin_total(self):
        """Lo que escribe el comercial sale por el correo nativo, que no debe llevar importes."""
        pedido = self.enviada()
        self.assertTrue(pedido.amount_total)

        def subtitulos(**contexto):
            registro = pedido.with_context(**contexto)
            mensaje = registro.message_post(body='Hola', subtype_xmlid='mail.mt_note')
            return registro._notify_by_email_prepare_rendering_context(mensaje)['subtitles']

        self.company.enteza_portal_mostrar_importes = False
        self.assertEqual(len(subtitulos()), 1)
        self.assertEqual(len(subtitulos(mark_so_as_sent=True)), 2)
        self.company.enteza_portal_mostrar_importes = True
        self.assertEqual(len(subtitulos()), 2)

    def test_aviso_de_presupuesto_enviado_es_interno(self):
        pedido = self.propuesta()
        pedido.state = 'sent'
        pedido.action_enteza_portal_devolver('Revisa las mesas')
        self.assertNotIn('presupuesto ya se había enviado', self._textos(pedido))
        self.assertTrue(pedido.message_ids.filtered(
            lambda m: 'presupuesto ya se había enviado' in (m.body or '')))

    def test_devolver_exige_motivo_y_lo_cuenta(self):
        pedido = self.enviada()
        with self.assertRaises(UserError):
            pedido.action_enteza_portal_devolver('  ')
        asistente = self.env['enteza.portal.devolver'].with_user(self.comercial)
        formulario = Form(asistente.with_context(default_order_id=pedido.id))
        with self.assertRaises(AssertionError):
            formulario.save()
        formulario.motivo = 'Faltan mesas para 200 personas'
        formulario.save().action_devolver()

        self.assertEqual(pedido.enteza_portal_state, 'composing')
        self.assertIn('Faltan mesas para 200', self._textos(pedido))
        self.assertIn('Faltan mesas para 200', str(pedido._enteza_portal_motivo_devolucion()))
        correo = self._correos(pedido)[:1]
        self.assertIn('Faltan mesas para 200', correo.body_html)
        self.assertIn('/my/solicitud/%d/resumen' % pedido.id, correo.body_html)

    def test_devolver_con_otra_en_curso(self):
        pedido = self.enviada()
        self.solicitud()
        with self.assertRaises(UserError):
            pedido.action_enteza_portal_devolver('Revisa')

    def test_correos_con_enlace_y_hora_local(self):
        pedido = self.enviada()
        # Al comercial le llega UN correo, el del portal, y al cliente ninguno.
        correo = self._correos(pedido)
        self.assertEqual(len(correo), 1, correo.mapped('subject'))
        self.assertEqual(correo.recipient_ids, self.comercial.partner_id)
        self.assertIn('/mail/view?model=sale.order', correo.body_html)
        self.assertIn('08:00', correo.body_html)
        self.assertIn(self.cliente.display_name, correo.body_html)
        pedido.action_enteza_portal_tomar()
        pedido.action_enteza_portal_marcar_contrapropuesta()
        correo = self._correos(pedido)[:1]
        self.assertEqual(correo.recipient_ids, self.cliente)
        self.assertIn('/my/solicitud/%d/resumen' % pedido.id, correo.body_html)

    def test_un_solo_correo_por_aviso(self):
        pedido = self.propuesta()
        mensaje = pedido.message_ids.filtered(lambda m: 'tienes una propuesta' in (m.body or ''))
        self.assertTrue(mensaje)
        self.assertNotIn(self.cliente, mensaje.notification_ids.res_partner_id)

    def test_actividades_no_se_acumulan_y_se_cierran(self):
        pedido = self.enviada()
        ajena = pedido.activity_schedule('mail.mail_activity_data_call', user_id=self.env.uid)
        pedido.action_enteza_portal_mensaje('Hola')
        pedido.action_enteza_portal_mensaje('¿Hay novedades?')
        self.assertEqual(len(self.actividades(pedido)), 1)
        self.assertIn('novedades', self.actividades(pedido).note)
        pedido.with_user(self.comercial).action_enteza_portal_tomar()
        self.assertFalse(self.actividades(pedido))
        self.assertTrue(ajena.exists())

    def test_confirmar_y_cancelar_cierran_actividades(self):
        for accion in ('action_confirm', 'action_cancel'):
            with self.subTest(accion=accion):
                pedido = self.propuesta()
                pedido.action_enteza_portal_aceptar()
                self.assertEqual(len(self.actividades(pedido)), 1)
                getattr(pedido.with_context(
                    enteza_prestamo_aceptado=True, disable_cancel_warning=True), accion)()
                self.assertEqual(pedido.enteza_portal_state, 'closed')
                self.assertFalse(self.actividades(pedido))

    def test_mensaje_vacio(self):
        with self.assertRaises(UserError):
            self.enviada().action_enteza_portal_mensaje('   ')

    def test_pedir_cambios(self):
        pedido = self.enviada()
        with self.assertRaises(UserError):
            pedido.action_enteza_portal_pedir_cambios('Todavía no hay propuesta')
        pedido.action_enteza_portal_tomar()
        pedido.action_enteza_portal_marcar_contrapropuesta()
        with self.assertRaises(UserError):
            pedido.action_enteza_portal_pedir_cambios('')
        pedido.action_enteza_portal_aceptar()
        pedido.action_enteza_portal_pedir_cambios('Necesito 10 sillas más')
        self.assertEqual(pedido.enteza_portal_state, 'reviewing')
        self.assertFalse(pedido.enteza_portal_aceptada_el)

    def test_aceptar_no_confirma(self):
        pedido = self.enviada()
        with self.assertRaises(UserError):
            pedido.action_enteza_portal_aceptar()
        pedido.action_enteza_portal_tomar()
        pedido.action_enteza_portal_marcar_contrapropuesta()
        pedido.action_enteza_portal_aceptar()
        self.assertTrue(pedido.enteza_portal_aceptada_el)
        self.assertEqual(pedido.state, 'draft')

    def test_cambios_para_el_comercial_y_el_cliente(self):
        pedido = self.enviada(cesto={self.silla: 10, self.mesa: 2})
        self.assertFalse(pedido.enteza_portal_cambios)
        pedido.order_line.filtered(lambda l: l.product_id == self.mesa).product_uom_qty = 1
        diff = pedido._enteza_portal_diff_contrapropuesta()
        self.assertEqual([fila['state'] for fila in diff], ['changed', 'same'])
        self.assertIn('Mesa portal', pedido.enteza_portal_cambios)
        self.assertNotIn('Silla portal', pedido.enteza_portal_cambios)

        pedido._enteza_portal_escribir_fechas(
            pedido.event_date, pedido.event_date, pedido.event_date, True)
        self.assertEqual(len(pedido._enteza_portal_diff_fechas()), 2)
        self.assertIn('Entrega', pedido.enteza_portal_cambios)
