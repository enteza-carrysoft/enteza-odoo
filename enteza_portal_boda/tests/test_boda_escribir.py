"""La propuesta y su escritura en la solicitud (spec 015, AC9-AC12 y AC14)."""
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import PortalBodaCase

PROHIBIDAS = ('cobro', 'precio', 'price', 'importe', 'margen', 'anterior', 'stock', 'existencia',
              'prestable', 'subtotal', 'amount', 'untaxed', 'discount', 'currency')


def claves(valor):
    if isinstance(valor, dict):
        for clave, dentro in valor.items():
            yield str(clave)
            yield from claves(dentro)
    elif isinstance(valor, list):
        for dentro in valor:
            yield from claves(dentro)


@tagged('post_install', '-at_install')
class TestBodaEscribir(PortalBodaCase):

    def _esperado(self, pedido):
        servilleta = self.asistente_de(pedido).servilleta_id
        return {
            self.mesa_banquete: 15, self.mantel_paris: 15, self.muleton: 15,
            self.silla_bambu_p: 150, self.cojin: 150, servilleta: 165, self.plato: 330,
            self.copa: 175, self.vaso: 700}

    def test_ac10_propone_sin_escribir_y_deja_una_linea_por_articulo(self):
        pedido = self.solicitud_boda()
        propuesta = self.recorrer(pedido)[-1]['propuesta']
        self.assertFalse(pedido.order_line)
        esperado = self._esperado(pedido)
        self.assertEqual({f['product_id']: f['cantidad'] for f in propuesta['filas']},
                         {p.id: qty for p, qty in esperado.items()})
        respuesta = pedido._enteza_portal_boda_aplicar()
        self.assertEqual(self.en_solicitud(pedido), esperado)
        self.assertEqual(len(pedido.order_line), len(esperado))
        self.assertFalse(pedido.order_line.filtered('display_type'))
        cesto = {self.env['product.product'].browse(l['product_id']): l['qty']
                 for l in respuesta['lines']}
        self.guardar_cesto(pedido, cesto)
        self.assertEqual(self.en_solicitud(pedido), esperado)
        self.guardar_cesto(pedido, {**cesto, self.vaso: 725})
        self.assertEqual(self.en_solicitud(pedido)[self.vaso], 725)

    def test_ac11_solo_lo_que_sirve_el_portal(self):
        self.cojin.enteza_portal_ok = False
        pedido = self.solicitud_boda()
        propuesta = self.recorrer(pedido)[-1]['propuesta']
        self.assertEqual(len(propuesta['omitidos']), 1)
        self.assertIn('COJIN', propuesta['omitidos'][0])
        self.vaso.enteza_portal_ok = False
        respuesta = pedido._enteza_portal_boda_aplicar()
        self.assertEqual(len(respuesta['omitidos']), 2)
        self.assertNotIn(self.cojin, self.en_solicitud(pedido))
        self.assertNotIn(self.vaso, self.en_solicitud(pedido))
        nota = pedido.message_ids.filtered(lambda m: 'Asistente de boda' in (m.body or ''))
        self.assertIn('COJIN', nota.body)
        self.assertEqual(nota.subtype_id, self.env.ref('mail.mt_note'))

    def test_ac12_respeta_lo_puesto_a_mano(self):
        pedido = self.solicitud_boda()
        self.guardar_cesto(pedido, {self.silla_bambu_p: 10})
        propuesta = self.recorrer(pedido)[-1]['propuesta']
        fila = next(f for f in propuesta['filas'] if f['product_id'] == self.silla_bambu_p.id)
        self.assertEqual((fila['cantidad'], fila['conservada']), (150, 10))
        pedido._enteza_portal_boda_aplicar()
        primera = self.en_solicitud(pedido)
        self.assertEqual(primera[self.silla_bambu_p], 10)
        pedido._enteza_portal_boda_aplicar()
        self.assertEqual(self.en_solicitud(pedido), primera)
        self.assertEqual(len(pedido.order_line), len(primera))

        pedido._enteza_portal_guardar(evento={'comensales': 180})
        self.calcular_y_aplicar(pedido)
        segunda = self.en_solicitud(pedido)
        self.assertEqual(segunda[self.silla_bambu_p], 10)
        self.assertEqual((segunda[self.cojin], segunda[self.vaso]), (180, 850))

    def test_ac12_avisa_de_lo_que_se_perdera(self):
        pedido = self.solicitud_boda()
        self.calcular_y_aplicar(pedido)
        cesto = self.en_solicitud(pedido)
        del cesto[self.cojin]
        self.guardar_cesto(pedido, {**cesto, self.vaso: 800})
        propuesta = self.recorrer(pedido)[-1]['propuesta']
        self.assertEqual({f['product_id']: f['actual'] for f in propuesta['se_perderan']},
                         {self.cojin.id: 0, self.vaso.id: 800})

    def test_ac9_sin_cobro_ni_importes(self):
        self.company.enteza_portal_mostrar_importes = True
        pedido = self.solicitud_boda()
        payloads = self.recorrer(pedido)
        payloads.append(pedido._enteza_portal_boda_aplicar())
        for clave in claves(payloads):
            self.assertFalse([p for p in PROHIBIDAS if p in clave.lower()], clave)
        self.assertNotIn(self.plaza, pedido.order_line.product_id)
        self.assertFalse(pedido.order_line.filtered(lambda l: l.discount == 100))
        self.assertFalse(pedido.order_line.filtered('enteza_boda_cobro'))

        linea = pedido.order_line.filtered(lambda l: l.product_id == self.silla_bambu_p)
        linea.write({'price_unit': 9.0, 'discount': 10.0})
        pedido._enteza_portal_guardar(evento={'comensales': 180})
        self.calcular_y_aplicar(pedido)
        self.assertEqual(
            (linea.product_uom_qty, linea.price_unit, linea.discount), (180, 9.0, 10.0))

    def test_ac9_con_cobro_por_plaza_no_se_ofrece(self):
        pedido = self.solicitud_boda()
        linea = self.env['sale.order.line'].create({
            'order_id': pedido.id, 'product_id': self.plaza.id, 'product_uom_qty': 150})
        for vals in ({}, {'product_id': self.silla_bambu_p.id, 'enteza_boda_cobro': 'material'}):
            linea.write(vals)
            self.assertFalse(
                pedido._enteza_portal_payload_cabecera()['boda']['disponible'])
            for llamada in (pedido._enteza_portal_boda_abrir,
                            pedido._enteza_portal_boda_aplicar):
                with self.assertRaises(UserError):
                    llamada()
            with self.assertRaises(UserError):
                pedido._enteza_portal_boda_paso('p3', 'siguiente', {})
        self.assertFalse(pedido.enteza_boda_asistente_ids)

    def test_ac9_no_se_aplica_una_propuesta_calculada_dentro_de_odoo(self):
        pedido = self.solicitud_boda()
        self.recorrer(pedido)
        self.asistente_de(pedido).action_calcular()
        antes = self.en_solicitud(pedido)
        with self.assertRaises(UserError):
            pedido._enteza_portal_boda_aplicar()
        self.assertEqual(self.en_solicitud(pedido), antes)

    def test_ac14_el_comercial_encuentra_las_respuestas(self):
        pedido = self.solicitud_boda()
        self.calcular_y_aplicar(pedido)
        del_portal = self.asistente_de(pedido)
        self.guardar_cesto(pedido, {**self.en_solicitud(pedido), self.vaso: 800})
        pedido.action_enteza_portal_submit()

        accion = pedido.with_user(self.comercial).action_enteza_asistente_boda()
        asistente = self.env['enteza.boda.asistente'].browse(accion['res_id'])
        self.assertEqual(asistente, del_portal.with_env(asistente.env))
        self.assertEqual(asistente.silla_id, self.silla_bambu)
        self.assertEqual((asistente.cobro, asistente.precio_plaza), ('plaza', 16.5))
        asistente.cobro = 'articulo'
        self.assertIn('VASO', asistente.aviso_modificadas)
        asistente.action_calcular()
        asistente.action_anadir()
        self.assertEqual(self.en_solicitud(pedido)[self.vaso], 700)
        self.assertEqual(self.en_solicitud(pedido)[self.silla_bambu_p], 150)
        self.assertEqual(asistente.enteza_portal_aplicado['cantidades'][str(self.vaso.id)], 700)
