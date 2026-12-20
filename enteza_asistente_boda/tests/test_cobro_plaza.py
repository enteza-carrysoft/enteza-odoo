"""Protección del cobro por plaza (spec 008, AC17, AC17b y AC19; arquitectura §5.3).

La prueba de verdad de AC17b es la de pantalla P-03: estas cubren las mismas operaciones por
el servidor.
"""
from datetime import timedelta
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged

from ..models.asistente_anadir import AsistenteAnadir
from .common import AsistenteBodaCase


@tagged('post_install', '-at_install')
class TestCobroPlaza(AsistenteBodaCase):

    def setUp(self):
        super().setUp()
        self.pedido = self._pedido(lineas=[(self.plato, 50), (self.copa, 25)])
        self.asistente = self._caso_ac10(self.pedido)
        self.asistente.action_calcular()
        lineas = self.asistente.linea_ids
        lineas.filtered(lambda l: l.product_id == self.plato).accion_existente = 'sumar'
        self.asistente.action_anadir()

    def _lineas(self):
        self.pedido.order_line.invalidate_recordset()
        return self.pedido.order_line.filtered(lambda l: not l.display_type)

    def _comprobar_intacto(self):
        lineas = self._lineas()
        plaza = lineas.filtered(lambda l: l.product_id == self.plaza)
        self.assertEqual(plaza.price_unit, 16.5)
        material = lineas.filtered(lambda l: l.enteza_boda_cobro == 'material')
        self.assertTrue(material)
        self.assertTrue(all(d == 100 for d in material.mapped('discount')),
                        material.mapped(lambda l: (l.product_id.name, l.discount)))
        self.assertAlmostEqual(self.pedido.amount_untaxed, plaza.price_subtotal + sum(
            (lineas - plaza - material).mapped('price_subtotal')))

    def test_marca_solo_en_lineas_permitidas(self):
        lineas = self._lineas()
        marca = {l.product_id: l.enteza_boda_cobro for l in lineas}
        self.assertEqual(marca[self.plaza], 'plaza')
        self.assertEqual(marca[self.plato], 'material')
        self.assertEqual(marca[self.silla_bambu_p], 'material')
        self.assertFalse(marca[self.copa], 'La manual con «dejar» no se marca')

    def test_3542_queda_como_precio_manual(self):
        plaza = self._lineas().filtered(lambda l: l.product_id == self.plaza)
        self.assertNotEqual(plaza.technical_price_unit, plaza.price_unit)

    def test_dias_facturables_ida_y_vuelta(self):
        self.pedido.write({'rental_billable_days': 1.5})
        self._comprobar_intacto()
        self.pedido.write({'rental_billable_days': 1.0})
        self._comprobar_intacto()

    def test_cambiar_fecha_devolucion(self):
        self.pedido.rental_return_date += timedelta(days=1)
        self._comprobar_intacto()

    def test_actualizar_precios_alquiler_y_tarifa(self):
        self.pedido.action_update_rental_prices()
        self._comprobar_intacto()
        self.pedido.action_update_prices()
        self._comprobar_intacto()

    def test_cambiar_cantidades(self):
        self.env.user.group_ids += self.env.ref('sale.group_discount_per_so_line')
        lineas = self._lineas()
        lineas.filtered(lambda l: l.product_id == self.silla_bambu_p).product_uom_qty = 210
        lineas.filtered(lambda l: l.product_id == self.plaza).product_uom_qty = 210
        self._comprobar_intacto()

    def test_comprobacion_revierte(self):
        pedido = self._pedido()
        asistente = self._caso_ac10(pedido)
        asistente.action_calcular()
        original = AsistenteAnadir._linea_plaza

        def estropear(this, order, creadas):
            original(this, order, creadas)
            creadas.filtered('enteza_boda_cobro')[:1].discount = 0
        with patch.object(AsistenteAnadir, '_linea_plaza', estropear):
            # assertRaises (no la variante Regex) abre un savepoint: deshace como en pantalla
            with self.assertRaises(UserError) as error:
                asistente.action_anadir()
        self.assertIn('recalculado', str(error.exception))
        pedido.invalidate_recordset()
        self.assertFalse(pedido.order_line)

    def test_control_sin_marca_recalcula(self):
        """Sin marca, Odoo hace lo de siempre: «Actualizar precios» pone el descuento a 0."""
        manual = self._lineas().filtered(lambda l: l.product_id == self.copa)
        manual.discount = 100
        self.pedido.action_update_rental_prices()
        manual.invalidate_recordset()
        self.assertEqual(manual.discount, 0)
