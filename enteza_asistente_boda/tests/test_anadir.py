"""Fase D4: «Añadir al pedido» (spec 008, AC1, AC2, AC2b, AC14, AC16-AC21)."""
from datetime import timedelta
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged

from ..models.asistente_anadir import AsistenteAnadir
from .common import AsistenteBodaCase


@tagged('post_install', '-at_install')
class TestAnadir(AsistenteBodaCase):

    def _anadir(self, asistente):
        asistente.action_calcular()
        asistente.action_anadir()
        return asistente.order_id

    @staticmethod
    def _material(pedido, producto=None):
        lineas = pedido.order_line.filtered(lambda l: not l.display_type)
        return lineas.filtered(lambda l: l.product_id == producto) if producto else lineas

    def _foto(self, pedido):
        pedido.invalidate_recordset()
        pedido.order_line.invalidate_recordset()
        return (pedido.place_number, pedido.rental_return_date, sorted(
            (l.product_id.id, l.product_uom_qty, l.discount) for l in pedido.order_line))

    # ------------------------------------------------------------------ AC16
    def test_secciones_y_lineas_de_alquiler(self):
        pedido = self._anadir(self._caso_ac10(cobro='articulo'))
        secciones = pedido.order_line.filtered(lambda l: l.display_type == 'line_section')
        self.assertEqual(secciones.mapped('name'), ['Banquete', 'Barra libre'])
        material = self._material(pedido)
        self.assertTrue(all(material.mapped('is_rental')))
        self.assertTrue(all(material.mapped('enteza_boda_asistente_id')))
        self.assertTrue(all(secciones.mapped('enteza_boda_asistente_id')))
        self.assertEqual(pedido.state, 'draft')
        self.assertEqual(material[0].start_date, pedido.rental_start_date)
        self.assertEqual(material[0].return_date, pedido.rental_return_date)

    def test_mismo_articulo_dos_secciones(self):
        alta = self.env['enteza.boda.formato.mesa'].create({
            'name': 'Mesa alta test', 'product_id': self._articulo('TZK1', 'MESA ALTA TEST').id,
            'uso': 'coctel', 'comensales': 20,
            'medida_ids': [Command.create({'medida': '360X360'})]})
        pedido = self._anadir(self._caso_ac10(
            con_coctel=True, mesa_coctel_id=alta.id, mantel_coctel_id=self.mantel_paris.id))
        manteles = self._material(pedido, self.mantel_paris)
        self.assertEqual(sorted(manteles.mapped('product_uom_qty')), [10, 20])

    def test_todo_o_nada(self):
        asistente = self._caso_ac10()
        asistente.action_calcular()
        pedido = asistente.order_id
        antes = self._foto(pedido)
        with patch.object(AsistenteAnadir, '_linea_plaza', side_effect=UserError('forzado')):
            with self.assertRaises(UserError):
                asistente.action_anadir()
        self.assertEqual(self._foto(pedido), antes)

    # ------------------------------------------------------------------ AC17
    def test_cobro_por_plaza(self):
        pedido = self._anadir(self._caso_ac10())
        plaza = self._material(pedido, self.plaza)
        self.assertEqual(len(plaza), 1)
        self.assertEqual((plaza.product_uom_qty, plaza.price_unit), (200, 16.5))
        self.assertLess(plaza.sequence, min(pedido.order_line.filtered(
            'display_type').mapped('sequence')))
        material = self._material(pedido) - plaza
        self.assertTrue(all(d == 100 for d in material.mapped('discount')))
        self.assertAlmostEqual(pedido.amount_untaxed, 3300.0)
        self.assertEqual(pedido.place_number, 200)

    def test_cobro_por_plaza_actualiza_linea_existente(self):
        pedido = self._pedido(lineas=[(self.plaza, 150)])
        self._material(pedido, self.plaza).price_unit = 15.0
        self._anadir(self._caso_ac10(pedido))
        plaza = self._material(pedido, self.plaza)
        self.assertEqual(len(plaza), 1)
        self.assertEqual((plaza.product_uom_qty, plaza.price_unit), (200, 16.5))

    def test_precio_sugerido(self):
        cliente = self.env['res.partner'].create({'name': 'Sin acuerdo test', 'is_company': True})
        asistente = self._asistente(self._pedido(partner_id=cliente.id))
        self.assertEqual((asistente.precio_plaza, asistente.cobro), (0.0, 'articulo'))
        asistente.write({'cobro': 'plaza', 'paso': 'p2'})
        with self.assertRaises(UserError):
            asistente.action_siguiente()
        anterior = self._confirmar(self._pedido(partner_id=cliente.id,
                                                lineas=[(self.plaza, 100)]))
        self._material(anterior, self.plaza).price_unit = 13.35
        self.assertEqual(self._asistente(self._pedido(partner_id=cliente.id)).precio_plaza,
                         13.35)

    def test_varias_lineas_plaza_para(self):
        pedido = self._pedido(lineas=[(self.plaza, 100), (self.plaza, 80)])
        asistente = self._caso_ac10(pedido)
        asistente.action_calcular()
        antes = self._foto(pedido)
        with self.assertRaisesRegex(UserError, '2 líneas'):
            asistente.action_anadir()
        self.assertEqual(self._foto(pedido), antes)

    def test_descuento_en_manuales_sumadas(self):
        pedido = self._pedido(lineas=[(self.plato, 50), (self.copa, 25)])
        asistente = self._caso_ac10(pedido)
        asistente.action_calcular()
        asistente.linea_ids.filtered(lambda l: l.product_id == self.plato).accion_existente = \
            'sumar'
        asistente.action_anadir()
        plato, copa = self._material(pedido, self.plato), self._material(pedido, self.copa)
        self.assertEqual((plato.discount, plato.enteza_boda_cobro), (100, 'material'))
        self.assertEqual((copa.discount, copa.enteza_boda_cobro), (0, False))
        self.assertFalse(plato.enteza_boda_asistente_id | copa.enteza_boda_asistente_id)

    def test_precio_de_la_empresa_cliente(self):
        contacto = self.env['res.partner'].create({'name': 'Persona test',
                                                    'parent_id': self.cliente.id})
        self.assertEqual(self._asistente(self._pedido(partner_id=contacto.id)).precio_plaza,
                         16.5)

    def test_otra_moneda_no_cobra_por_plaza(self):
        usd = self.env.ref('base.USD')
        usd.active = True
        if usd == self.company_a.currency_id:
            usd = self.env.ref('base.EUR')
            usd.active = True
        tarifa = self.env['product.pricelist'].create({'name': 'Otra moneda test',
                                                       'currency_id': usd.id})
        asistente = self._caso_ac10(self._pedido(pricelist_id=tarifa.id))
        asistente.action_calcular()
        with self.assertRaisesRegex(UserError, 'cobro por artículo'):
            asistente.action_anadir()

    # ------------------------------------------------------------------ AC18
    def test_comercial_no_cambia_precio_acordado(self):
        asistente = self._caso_ac10(precio_plaza=20.0)
        self._anadir(asistente)
        self.assertEqual(self.cliente.with_company(self.company_a).enteza_precio_plaza, 16.5)
        self.assertEqual(self._material(asistente.order_id, self.plaza).price_unit, 20.0)

    def test_comercial_ve_precio_en_asistente(self):
        comercial = new_test_user(self.env, 'boda_ve_precio',
                                  groups='sales_team.group_sale_salesman')
        pedido = self._pedido(user_id=comercial.id)
        accion = pedido.with_user(comercial).action_enteza_asistente_boda()
        asistente = self.env['enteza.boda.asistente'].with_user(comercial).browse(
            accion['res_id'])
        self.assertEqual(asistente.precio_plaza, 16.5)

    # ------------------------------------------------------------------ AC19
    def test_cobro_por_articulo_no_toca_precios(self):
        pedido = self._anadir(self._caso_ac10(cobro='articulo'))
        self.assertFalse(self._material(pedido, self.plaza))
        plato = self._material(pedido, self.plato)
        self.assertEqual(plato.discount, 0)
        a_mano = self.env['sale.order.line'].with_context(in_rental_app=True).create({
            'order_id': pedido.id, 'product_id': self.plato.id, 'product_uom_qty': 1,
            'is_rental': True})
        self.assertEqual(plato.price_unit, a_mano.price_unit)
        self.assertFalse(any(self._material(pedido).mapped('enteza_boda_cobro')))

    def test_por_articulo_avisa_linea_plaza(self):
        pedido = self._pedido(lineas=[(self.plaza, 200)])
        asistente = self._caso_ac10(pedido, cobro='articulo')
        self.assertTrue(asistente.aviso_plaza)
        self._anadir(asistente)
        self.assertEqual(len(self._material(pedido, self.plaza)), 1)

    def test_cambio_plaza_a_articulo(self):
        pedido = self._pedido(lineas=[(self.plato, 50)])
        asistente = self._caso_ac10(pedido)
        asistente.action_calcular()
        asistente.linea_ids.filtered(lambda l: l.product_id == self.plato).accion_existente = \
            'sumar'
        asistente.action_anadir()
        asistente.cobro = 'articulo'
        self._anadir(asistente)
        self.assertFalse(self._material(pedido, self.plaza))
        self.assertIn(self.plato.name, asistente.aviso_descuento)
        self.assertEqual(self._material(pedido, self.plato).discount, 100)

    # ------------------------------------------------------------------ AC20
    def test_no_duplica_linea_manual(self):
        for accion, esperado in (('dejar', 50), ('sumar', 490), ('sustituir', 440)):
            pedido = self._pedido(lineas=[(self.plato, 50)])
            asistente = self._caso_ac10(pedido, cobro='articulo')
            asistente.action_calcular()
            asistente.linea_ids.filtered(
                lambda l: l.product_id == self.plato).accion_existente = accion
            asistente.action_anadir()
            plato = self._material(pedido, self.plato)
            self.assertEqual(len(plato), 1, accion)
            self.assertEqual(plato.product_uom_qty, esperado, accion)
            self.assertFalse(plato.enteza_boda_asistente_id)

    def test_manual_en_dos_momentos(self):
        alta = self.env['enteza.boda.formato.mesa'].create({
            'name': 'Mesa alta test', 'product_id': self._articulo('TZK1', 'MESA ALTA TEST').id,
            'uso': 'coctel', 'comensales': 20,
            'medida_ids': [Command.create({'medida': '360X360'})]})
        for accion, esperado in (('sumar', 35), ('sustituir', 30)):
            pedido = self._pedido(lineas=[(self.mantel_paris, 5)])
            asistente = self._caso_ac10(pedido, cobro='articulo', con_coctel=True,
                                        mesa_coctel_id=alta.id,
                                        mantel_coctel_id=self.mantel_paris.id)
            asistente.action_calcular()
            asistente.linea_ids.filtered(
                lambda l: l.product_id == self.mantel_paris).accion_existente = accion
            asistente.action_anadir()
            self.assertEqual(self._material(pedido, self.mantel_paris).product_uom_qty,
                             esperado, accion)

    def test_aviso_lineas_propias_modificadas(self):
        asistente = self._caso_ac10(cobro='articulo')
        pedido = self._anadir(asistente)
        self.assertFalse(asistente.aviso_modificadas)
        self._material(pedido, self.plato).product_uom_qty = 300
        asistente.action_calcular()
        self.assertIn(self.plato.name, asistente.aviso_modificadas)
        self.assertIn('440.0|', asistente.aviso_modificadas)
        self.assertIn('300.0|', asistente.aviso_modificadas)

    def test_repetir_sustituye_lo_propio(self):
        pedido = self._pedido(lineas=[(self.mantel_velador, 3)])
        asistente = self._caso_ac10(pedido)
        self._anadir(asistente)
        asistente.write({'plazas': 150})
        asistente.mesa_ids.plazas = 150
        self._anadir(asistente)
        self.assertEqual(len(pedido.order_line.filtered('display_type')), 2)
        self.assertEqual(self._material(pedido, self.plato).product_uom_qty, 330)
        self.assertEqual(self._material(pedido, self.plaza).product_uom_qty, 150)
        self.assertEqual(len(self._material(pedido, self.silla_bambu_p)), 1)
        self.assertEqual(self._material(pedido, self.mantel_velador).product_uom_qty, 3)

    # ------------------------------------------------------------------ AC21, AC1, AC2, AC2b
    def test_chatter_y_reapertura(self):
        asistente = self._caso_ac10()
        pedido = self._anadir(asistente)
        self.assertTrue(any('200 plazas' in (m.body or '') for m in pedido.message_ids))
        self.assertEqual(pedido.action_enteza_asistente_boda()['res_id'], asistente.id)
        self.assertEqual(asistente.silla_id, self.silla_bambu, 'Conserva las respuestas')

    def test_anadir_rechaza_pedido_confirmado(self):
        asistente = self._caso_ac10()
        asistente.action_calcular()
        self._confirmar(asistente.order_id)
        lineas = len(asistente.order_id.order_line)
        with self.assertRaises(UserError):
            asistente.action_anadir()
        self.assertEqual(len(asistente.order_id.order_line), lineas)

    def test_cabecera_solo_lo_cambiado(self):
        pedido = self._pedido()
        antes = {campo: pedido[campo] for campo in
                 ('event_date', 'rental_start_date', 'rental_return_date', 'warehouse_id')}
        self._anadir(self._caso_ac10(pedido))
        self.assertEqual(pedido.place_number, 200)
        for campo, valor in antes.items():
            self.assertEqual(pedido[campo], valor, campo)

        nuevo_fin = pedido.rental_return_date + timedelta(days=2)
        asistente = self._asistente(pedido)
        asistente.fecha_fin = nuevo_fin
        asistente.action_calcular()
        asistente.action_anadir()
        self.assertEqual(pedido.rental_return_date, nuevo_fin)
        self.assertEqual(pedido.rental_start_date, antes['rental_start_date'])
        mensaje = pedido.message_ids[0].body
        self.assertIn(str(antes['rental_return_date']), mensaje)
        self.assertIn(str(nuevo_fin), mensaje)

    def test_falta_no_bloquea(self):
        asistente = self._caso_ac10()
        asistente.action_calcular()
        self.assertIn('falta', asistente.linea_ids.mapped('estado'))
        asistente.action_anadir()
        self.assertTrue(self._material(asistente.order_id, self.plato))

    def test_editar_resumen(self):
        asistente = self._caso_ac10(cobro='articulo')
        asistente.action_calcular()
        asistente.linea_ids.filtered(lambda l: l.product_id == self.copa).product_uom_qty = 220
        asistente.linea_ids.filtered(lambda l: l.product_id == self.vaso).unlink()
        asistente.linea_ids.filtered(lambda l: l.product_id == self.mantel_paris).product_id = \
            self.mantel_gris
        asistente.linea_ids = [Command.create({
            'momento': 'cafe', 'product_id': self.mantel_velador.id, 'product_uom_qty': 2})]
        asistente.action_anadir()
        pedido = asistente.order_id
        self.assertEqual(self._material(pedido, self.copa).product_uom_qty, 220)
        self.assertFalse(self._material(pedido, self.vaso))
        self.assertFalse(self._material(pedido, self.mantel_paris))
        self.assertEqual(self._material(pedido, self.mantel_gris).product_uom_qty, 20)
        self.assertEqual(self._material(pedido, self.mantel_velador).product_uom_qty, 2)
        self.assertIn('Café', pedido.order_line.filtered('display_type').mapped('name'))
