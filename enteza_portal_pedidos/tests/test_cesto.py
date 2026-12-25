"""Guardado del cesto: validación, líneas ajenas y lotes (spec 011, AC5, AC10, AC12, AC21, AC32)."""
from unittest.mock import patch

from odoo.addons.sale.models.sale_order_line import SaleOrderLine
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase, tagged

from .common import PortalPedidosMixin, dia


@tagged('post_install', '-at_install')
class TestCesto(PortalPedidosMixin, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preparar_portal()

    def test_guardar_es_idempotente(self):
        pedido = self.solicitud()
        for _vez in range(2):
            pedido._enteza_portal_guardar(lines=self.cesto({self.silla: 10}))
        self.assertEqual(len(pedido.order_line), 1)
        self.assertEqual(pedido.order_line.product_uom_qty, 10)
        self.assertTrue(pedido.order_line.is_rental)

    def test_lo_que_falta_en_el_cesto_se_borra(self):
        pedido = self.solicitud()
        pedido._enteza_portal_guardar(lines=self.cesto({self.silla: 5, self.mesa: 3}))
        pedido._enteza_portal_guardar(lines=self.cesto({self.silla: 5}))
        self.assertEqual(pedido.order_line.product_id, self.silla)

    def test_articulo_no_servido_se_ignora_y_avisa(self):
        oculto = self.crear_producto('Oculto (test)', enteza_portal_ok=False)
        pedido = self.solicitud()
        resultado = pedido._enteza_portal_guardar(lines=self.cesto({oculto: 5}))
        self.assertFalse(pedido.order_line)
        self.assertTrue(resultado['warnings'])

    def test_entradas_invalidas(self):
        pedido = self.solicitud()
        pedido._enteza_portal_guardar(lines=self.cesto({self.silla: 5}))
        pid = self.silla.id
        malos = [
            'x', [1], [{'product_id': 'x', 'qty': 1}], [{'product_id': True, 'qty': 1}],
            [{'product_id': pid, 'qty': 'abc'}], [{'product_id': pid, 'qty': float('nan')}],
            [{'product_id': pid, 'qty': float('inf')}], [{'product_id': pid, 'qty': -1}],
            [{'product_id': pid, 'qty': True}], [{'product_id': pid, 'qty': 10 ** 9}],
        ]
        for lineas in malos:
            with self.subTest(lineas=lineas), self.assertRaises(ValidationError):
                pedido._enteza_portal_guardar(lines=lineas)
            self.assertEqual(pedido.order_line.product_uom_qty, 5)

    def test_lineas_del_comercial_se_conservan(self):
        oculto = self.crear_producto('Material oculto (test)', enteza_portal_ok=False)
        portes = self.env['product.product'].create({'name': 'Portes (test)', 'type': 'service'})
        pedido = self.enviada()
        extra = self.env['sale.order.line'].create([
            {'order_id': pedido.id, 'product_id': oculto.id, 'product_uom_qty': 3},
            {'order_id': pedido.id, 'product_id': portes.id, 'price_unit': 40},
        ])
        pedido.action_enteza_portal_devolver('Revisa las sillas')
        resultado = pedido._enteza_portal_guardar(lines=self.cesto({self.mesa: 2}))
        self.assertEqual(extra.exists(), extra)
        self.assertEqual(extra[1].price_unit, 40)
        self.assertEqual(len(resultado['extra_lines']), 2)
        self.assertEqual([fila['product_id'] for fila in resultado['lines']], [self.mesa.id])

    def test_comentario_se_guarda_solo(self):
        pedido = self.solicitud()
        pedido._enteza_portal_guardar(customer_note=' Entrega por detrás ')
        self.assertEqual(
            pedido._enteza_portal_payload_catalogo()['order']['customer_note'],
            'Entrega por detrás')

    def test_cien_lineas_en_un_lote(self):
        productos = self.env['product.product'].create([
            {'name': 'Lote %d (test)' % n, 'type': 'consu', 'rent_ok': True} for n in range(100)])
        pedido = self.solicitud()
        original, llamadas = SaleOrderLine.create, []

        def contar(lineas, vals_list):
            llamadas.append(len(vals_list))
            return original(lineas, vals_list)

        contar._api_model = getattr(original, '_api_model', None)
        with patch.object(SaleOrderLine, 'create', contar):
            pedido._enteza_portal_guardar(lines=self.cesto(dict.fromkeys(productos, 1)))
        self.assertEqual(llamadas, [100])
        self.assertEqual(len(pedido.order_line), 100)

    def test_importes_segun_el_ajuste(self):
        pedido = self.solicitud()
        header = {'event_date': dia(60)}
        apagado = pedido._enteza_portal_guardar(header=header, lines=self.cesto({self.silla: 4}))
        self.assertEqual(apagado['totals'], {})
        self.assertNotIn('subtotal', apagado['lines'][0])
        catalogo = pedido._enteza_portal_payload_catalogo()
        self.assertFalse(any('price' in fila for fila in catalogo['products']))

        self.company.enteza_portal_mostrar_importes = True
        pedido.order_line.price_unit = 7
        encendido = pedido._enteza_portal_guardar(lines=self.cesto({self.silla: 4}))
        self.assertEqual(encendido['lines'][0]['subtotal'], pedido.order_line.price_subtotal)
        self.assertEqual(encendido['totals']['untaxed'], pedido.amount_untaxed)
