"""Spec 014: ampliaciones y consolidación (AC12, AC16 y AC17)."""
from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import freeze_time, tagged

from .common_congelacion import DENTRO, CongelacionCommon

PROPIOS = ('enteza_lugar_id', 'enteza_tipo_evento_id', 'enteza_hora_evento',
           'enteza_hora_entrega', 'enteza_hora_recogida')


@tagged('post_install', '-at_install', 'enteza_014')
class TestLugarEventoAmpliacion(CongelacionCommon):

    def setUp(self):
        super().setUp()
        self.lugar = self.env['enteza.lugar'].create({
            'name': 'Hacienda (test)', 'localidad': 'Jerez', 'direccion': 'Camino Viejo 3',
            'entrega_desde': '10:00', 'entrega_hasta': '13:00'})
        self.tipo = self.env.ref('rental_custom.tipo_evento_boda')
        self.principal = self._alquiler()

    def test_ac16_congelado_y_ampliacion(self):
        ampliacion = self._ampliacion(self.principal)
        lineas = [(l.id, l.price_unit, l.product_uom_qty)
                  for l in self.principal.order_line]
        with freeze_time(DENTRO):
            self.assertEqual(self._estado(self.principal), 'congelado')
            self.principal.with_user(self.user_comercial).write({
                'enteza_lugar_id': self.lugar.id, 'enteza_tipo_evento_id': self.tipo.id,
                'enteza_hora_evento': '20:00', 'enteza_hora_entrega': '09:00',
                'enteza_hora_recogida': '23:00'})
        self.assertEqual([(l.id, l.price_unit, l.product_uom_qty)
                          for l in self.principal.order_line], lineas)
        self.assertTrue(self.principal.enteza_avisos_evento)

        for campo in PROPIOS:
            visto = campo.replace('enteza_', 'enteza_principal_')
            self.assertEqual(ampliacion[visto], self.principal[campo], campo)
        self.assertFalse(ampliacion.enteza_avisos_evento)
        self.assertEqual(ampliacion._enteza_lugar_evento(), self.lugar)
        self.principal.enteza_hora_evento = '21:00'
        self.assertEqual(ampliacion.enteza_principal_hora_evento, '21:00')

        otro = self.env['enteza.lugar'].create({'name': 'Otro (test)'})
        for campo, valor in (('enteza_lugar_id', otro.id),
                             ('enteza_tipo_evento_id', self.tipo.id),
                             ('enteza_hora_evento', '10:00'),
                             ('enteza_hora_entrega', '10:00'),
                             ('enteza_hora_recogida', '10:00')):
            with self.subTest(campo=campo), self.assertRaisesRegex(UserError, 'viene del'):
                ampliacion.with_user(self.user_comercial).write({campo: valor})

        copia = ampliacion.copy()
        self.assertEqual(copia.enteza_lugar_id, self.lugar)
        self.assertEqual(copia.enteza_tipo_evento_id, self.tipo)
        self.assertEqual(copia.enteza_hora_evento, '21:00')
        self.assertFalse(copia.enteza_hora_entrega)

        arch = self.env['sale.order'].get_view(
            self.env.ref('sale_renting.rental_order_primary_form_view').id, 'form')['arch']
        for campo in PROPIOS:
            self.assertIn('name="%s"' % campo, arch)
        self.assertIn('enteza_principal_hora_evento', arch)

    def test_ac12_consolidacion(self):
        entrega = self.env['res.partner'].create({
            'name': 'Entrega distinta (test)', 'type': 'delivery',
            'parent_id': self.cliente.id})
        pedido = self._alquiler(partner_shipping_id=entrega.id)
        informe = self.env['report.enteza_logistica.consolidacion_sale'].with_user(
            self.user_puesto)

        def seccion(doc):
            return informe._get_report_values(doc.ids)['datos'][doc.id][0]

        def html(doc):
            return self.env['ir.actions.report'].with_user(self.user_puesto)._render_qweb_html(
                'enteza_logistica.consolidacion_sale', doc.ids)[0].decode()

        datos = seccion(pedido)
        self.assertFalse(datos['lugar_nombre'])
        self.assertTrue(datos['muestra_entrega'])
        self.assertNotIn('Lugar del evento', html(pedido))
        pedido.enteza_lugar_id = self.lugar
        datos = seccion(pedido)
        self.assertEqual(datos['lugar_nombre'], 'Hacienda (test) · Jerez')
        self.assertIn('Camino Viejo 3', datos['lugar_direccion'])
        texto = html(pedido)
        for parte in ('Lugar del evento:', 'Hacienda (test)', 'Camino Viejo 3', 'Entrega:',
                      'Entrega distinta (test)'):
            self.assertIn(parte, texto)
        self.principal.enteza_lugar_id = self.lugar
        texto = html(self.principal)
        self.assertIn('Lugar del evento:', texto)
        self.assertNotIn('Entrega:', texto)

    def test_ac17_el_traspaso_excluye_ampliaciones(self):
        entrega = self.env['res.partner'].create({'name': 'Sitio (test)'})
        principal = self._alquiler(partner_shipping_id=entrega.id)
        ampliacion = self._ampliacion(principal)
        responsable = self.user_admin_test
        responsable.company_ids = [Command.set(self.env['res.company'].search([]).ids)]
        traspaso = self.env['enteza.lugar.traspaso'].with_user(responsable).create({})
        with freeze_time(DENTRO):
            self.assertEqual(self._estado(principal), 'congelado')
            # AC17: el congelado cuenta y la ampliación no.
            traspaso.action_simular()
            linea = traspaso.linea_ids.filtered(lambda l: l.contacto_id == entrega)
            self.assertEqual(linea.num_pedidos, 1)
            # AC18: aplicar asigna el principal y no toca la ampliación.
            linea.es_lugar = True
            traspaso.action_aplicar()
        self.assertTrue(principal.enteza_lugar_id)
        self.assertFalse(ampliacion.enteza_lugar_id)
        self.assertEqual(traspaso.asignacion_ids.pedido_id, principal)
