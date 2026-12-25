"""Spec 014: datos del evento en el pedido y parte de recogida (AC8, AC9, AC11 y AC12)."""
from lxml import etree

from odoo.tests import Form, tagged

from .common_lugar import FORMULARIO, LugarCommon

CAMPOS = ('enteza_lugar_id', 'enteza_tipo_evento_id', 'enteza_hora_evento',
          'enteza_hora_entrega', 'enteza_hora_recogida')


@tagged('post_install', '-at_install', 'enteza_014')
class TestEventoPedido(LugarCommon):

    def test_ac8_campos_y_duplicado(self):
        vista = self.env['sale.order'].with_user(self.responsable).get_view(
            self.env.ref(FORMULARIO).id, 'form')
        arch = etree.fromstring(vista['arch'])
        for campo in CAMPOS:
            nodo = arch.xpath("//field[@name='%s']" % campo)[0]
            self.assertIn('not is_rental_order', nodo.get('invisible'), campo)
            self.assertFalse(nodo.get('required'), campo)
            self.assertFalse(self.env['sale.order']._fields[campo].required, campo)

        lugar = self._lugar('Uno (test)')
        pedido = self._alquiler(partner_shipping_id=self.entrega.id)
        pedido.enteza_lugar_id = lugar
        self.assertEqual(pedido.partner_shipping_id, self.entrega)
        pedido.partner_id = self.otro_cliente
        self.assertEqual(pedido.enteza_lugar_id, lugar)

        pedido.write({'enteza_tipo_evento_id': self.tipo_boda.id, 'enteza_hora_evento': '18:30',
                      'enteza_hora_entrega': '10:00', 'enteza_hora_recogida': '12:00'})
        copia = pedido.copy()
        self.assertEqual(copia.enteza_lugar_id, lugar)
        self.assertEqual(copia.enteza_tipo_evento_id, self.tipo_boda)
        self.assertEqual(copia.enteza_hora_evento, '18:30')
        self.assertFalse(copia.enteza_hora_entrega)
        self.assertFalse(copia.enteza_hora_recogida)
        pedido.enteza_hora_evento = False
        self.assertFalse(pedido.copy().enteza_hora_evento)

        tipo = self.env['enteza.tipo.evento'].create({'name': 'Viejo (test)'})
        pedido.enteza_tipo_evento_id = tipo
        lugar.active = False
        tipo.active = False
        copia = pedido.copy()
        self.assertFalse(copia.enteza_lugar_id)
        self.assertFalse(copia.enteza_tipo_evento_id)

    def test_ac9_horas_por_defecto(self):
        pedido = self._alquiler()
        self.assertEqual(pedido.enteza_hora_evento, '14:00')
        self.assertFalse(pedido.enteza_hora_entrega)
        self.assertFalse(pedido.enteza_hora_recogida)
        for vacio in (False, ''):
            pedido.enteza_hora_evento = vacio
            pedido.flush_recordset()
            pedido.invalidate_recordset()
            self.assertIs(pedido.enteza_hora_evento, False)
        pedido.enteza_hora_evento = '0:00'
        pedido.invalidate_recordset()
        self.assertEqual(pedido.enteza_hora_evento, '00:00')
        self.assertFalse(self._alquiler(enteza_hora_evento=False).enteza_hora_evento)
        # Las columnas nuevas de los pedidos existentes se rellenan con el valor por defecto
        # (el recuento tras actualizar se comprueba además por RPC, ver test-plan).
        campo = self.env['sale.order']._fields['enteza_hora_evento']
        self.assertEqual(campo.default(self.env['sale.order']), '14:00')

    def test_ac11_resumen_del_lugar(self):
        lugar = self._lugar_completo(observaciones_acceso='<script>x</script>')
        pedido = self._alquiler(user_id=self.responsable.id)
        self._dar_inventario(self.responsable)
        with Form(pedido.with_user(self.responsable), view=FORMULARIO) as formulario:
            formulario.enteza_lugar_id = lugar
            html = str(formulario.enteza_lugar_resumen)
            for texto in ('Camino Viejo 3', '11400 Jerez', 'Solo furgoneta',
                          '&lt;script&gt;', 'de 10:00 a 13:00', 'de 16:00 a 18:00',
                          'Lunes cerrado', 'Ana Contacto', 'Luis Metre', '956000111',
                          '600999888'):
                self.assertIn(texto, html)
            self.assertNotIn('<script>', html)
        pedido.enteza_lugar_id = self._lugar('Pelado (test)', contacto='Solo contacto')
        html = str(pedido.enteza_lugar_resumen)
        self.assertEqual(html.count('<li>'), 1)
        self.assertIn('Persona de contacto', html)
        pedido.enteza_lugar_id = self._lugar('Vacío (test)')
        self.assertFalse(pedido.enteza_lugar_resumen)

    def test_ac12_parte_de_recogida(self):
        def parte(pedido):
            informes = self.env['ir.actions.report'].with_context(lang='es_ES')
            return informes._render_qweb_html(
                'sale_renting.report_rental_order', pedido.ids)[0].decode()

        # En es_ES el arch llega traducido: los xpath del informe no pueden depender del texto.
        self.env['res.lang']._activate_lang('es_ES')
        self.cliente.lang = 'es_ES'
        factura_a = self.env['res.partner'].create({
            'name': 'Oficina de facturas (test)', 'type': 'invoice',
            'parent_id': self.cliente.id})
        lugar = self._lugar_completo()
        pedido = self._alquiler(partner_shipping_id=self.entrega.id,
                                partner_invoice_id=factura_a.id)
        html = parte(pedido)
        self.assertIn('Entrega distinta (test)', html)
        self.assertNotIn('Lugar del evento', html)
        self.assertIn('>Pedido</th>', html)
        pedido.enteza_lugar_id = lugar
        html = parte(pedido)
        self.assertIn('Lugar del evento', html)
        self.assertIn('Hacienda (test) · Jerez', html)
        self.assertNotIn('Entrega distinta (test)', html)
        self.assertIn('Oficina de facturas (test)', html)
        self.assertNotIn('Ana Contacto', html)
