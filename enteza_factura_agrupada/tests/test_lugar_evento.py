"""Spec 014, AC12: la factura agrupada muestra el lugar si todos sus alquileres lo comparten."""
from odoo import Command
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged('post_install', '-at_install', 'enteza_014')
class TestFacturaLugar(AccountTestInvoicingCommon):

    def _pedido(self, lugar):
        return self.env['sale.order'].sudo().with_context(in_rental_app=True).create({
            'partner_id': self.partner_a.id,
            'partner_shipping_id': self.entrega.id,
            'event_date': '2027-06-19',
            'rental_start_date': '2027-06-18 08:00:00',
            'rental_return_date': '2027-06-21 08:00:00',
            'enteza_lugar_id': lugar.id if lugar else False,
            'order_line': [Command.create({
                'product_id': self.servicio.id, 'product_uom_qty': 1})]})

    def _factura(self, pedidos):
        return self.env['account.move'].sudo().create({
            'move_type': 'out_invoice', 'partner_id': self.partner_a.id,
            'partner_shipping_id': self.entrega.id,
            'invoice_line_ids': [Command.create({
                'product_id': self.servicio.id, 'quantity': 1, 'price_unit': 10,
                'sale_line_ids': [Command.set(pedido.order_line.ids)]}) for pedido in pedidos]})

    def _html(self, factura):
        return self.env['ir.actions.report'].sudo()._render_qweb_html(
            'enteza_factura_agrupada.report_factura_agrupada', factura.ids)[0].decode()

    def test_ac12_factura(self):
        self.servicio = self.env['product.product'].sudo().create({
            'name': 'Porte (test)', 'type': 'service', 'rent_ok': True})
        self.entrega = self.env['res.partner'].sudo().create({
            'name': 'Entrega distinta (test)', 'type': 'delivery',
            'parent_id': self.partner_a.id})
        Lugar = self.env['enteza.lugar'].sudo()
        uno = Lugar.create({'name': 'Hacienda (test)', 'localidad': 'Jerez',
                            'direccion': 'Camino Viejo 3', 'contacto': 'Ana Contacto'})
        dos = Lugar.create({'name': 'Cortijo (test)'})

        comun = self._factura(self._pedido(uno) | self._pedido(uno))
        self.assertEqual(comun.enteza_lugar_evento(), 'Hacienda (test) · Jerez')
        html = self._html(comun)
        self.assertIn('Lugar del evento', html)
        self.assertIn('Hacienda (test) · Jerez', html)
        self.assertNotIn('Lugar de entrega', html)
        self.assertNotIn('Camino Viejo 3', html)
        self.assertNotIn('Ana Contacto', html)

        for segundo in (dos, False):
            mezclada = self._factura(self._pedido(uno) | self._pedido(segundo))
            self.assertFalse(mezclada.enteza_lugar_evento())
            html = self._html(mezclada)
            self.assertIn('Lugar de entrega', html)
            self.assertIn('Entrega distinta (test)', html)
            self.assertNotIn('Lugar del evento', html)
