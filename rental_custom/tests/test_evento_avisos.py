"""Spec 014: avisos de franja y antelación y ausencia de efectos (AC13-AC16)."""
from datetime import date, datetime

from odoo.tests import Form, tagged

from .common_lugar import FORMULARIO, LugarCommon


@tagged('post_install', '-at_install', 'enteza_014')
class TestEventoAvisos(LugarCommon):

    def _avisos(self, pedido):
        pedido.invalidate_recordset(['enteza_avisos_evento'])
        return pedido.enteza_avisos_evento or ''

    def test_ac13_franjas(self):
        lugar = self._lugar(entrega_desde='10:00', entrega_hasta='13:00',
                            recogida_desde='10:00', recogida_hasta='13:00')
        pedido = self._alquiler(enteza_lugar_id=lugar.id)
        for tramo in ('entrega', 'recogida'):
            campo = 'enteza_hora_' + tramo
            for hora, avisa in (('09:59', True), ('13:01', True), ('10:00', False),
                                ('13:00', False)):
                pedido[campo] = hora
                texto = self._avisos(pedido)
                self.assertEqual(bool(texto), avisa, (tramo, hora, texto))
                if avisa:
                    self.assertIn('franja de %s' % tramo, texto)
                    self.assertIn('de 10:00 a 13:00', texto)
            pedido[campo] = False
            lugar.write({tramo + '_desde': '22:00', tramo + '_hasta': '02:00'})
            for hora, avisa in (('12:00', True), ('01:00', False)):
                pedido[campo] = hora
                self.assertEqual(bool(self._avisos(pedido)), avisa, (tramo, hora))
            pedido[campo] = False

        lugar.write({'entrega_desde': '10:00', 'entrega_hasta': '13:00'})
        pedido.user_id = self.responsable
        self._dar_inventario(self.responsable)
        with Form(pedido.with_user(self.responsable), view=FORMULARIO) as formulario:
            formulario.enteza_hora_entrega = '9:00'
            self.assertIn('de 10:00 a 13:00', formulario.enteza_avisos_evento)
        self.assertIn('de 10:00 a 13:00', self._avisos(pedido))

    def test_ac14_antelacion(self):
        lugar = self._lugar(antelacion_max_horas=24)
        pedido = self._alquiler(enteza_lugar_id=lugar.id, enteza_hora_entrega='14:00')
        self.assertFalse(self._avisos(pedido))
        pedido.enteza_hora_entrega = '13:00'
        self.assertIn('25 h', self._avisos(pedido))
        self.assertIn('24 h', self._avisos(pedido))
        # 23:30 UTC del jueves es la 01:30 del viernes en España.
        pedido.rental_start_date = datetime(2027, 6, 17, 23, 30)
        self.assertIn('25 h', self._avisos(pedido))
        lugar.antelacion_max_horas = 0
        self.assertFalse(self._avisos(pedido))
        lugar.antelacion_max_horas = 1
        pedido.write({'rental_start_date': datetime(2027, 6, 19, 8),
                      'enteza_hora_entrega': '18:00'})
        self.assertFalse(self._avisos(pedido))
        # Cambio de hora (28-03-2027): entre las 14:00 del 27 y las 14:00 del 28 hay 23 h.
        lugar.antelacion_max_horas = 23
        pedido.write({'event_date': date(2027, 3, 28), 'enteza_hora_entrega': '14:00',
                      'rental_start_date': datetime(2027, 3, 27, 9),
                      'rental_return_date': datetime(2027, 3, 29, 9)})
        self.assertFalse(self._avisos(pedido))
        pedido.enteza_hora_entrega = '13:00'
        self.assertIn('24 h', self._avisos(pedido))

    def test_ac15_faltan_datos_y_no_bloquea(self):
        lugar = self._lugar(entrega_desde='10:00', entrega_hasta='12:00',
                            recogida_desde='16:00', recogida_hasta='18:00',
                            antelacion_max_horas=10)
        datos = {'enteza_lugar_id': lugar.id, 'enteza_hora_entrega': '09:00',
                 'enteza_hora_recogida': '20:00'}
        entrega, recogida, antelacion = ('franja de entrega', 'franja de recogida',
                                         'Entre la entrega y el evento')

        def presentes(pedido):
            texto = self._avisos(pedido)
            return {marca for marca in (entrega, recogida, antelacion) if marca in texto}

        todos = {entrega, recogida, antelacion}
        casos = [
            (lambda p: p.write({'enteza_lugar_id': False}), set()),
            (lambda p: lugar.write({'entrega_desde': False, 'entrega_hasta': False}),
             {recogida, antelacion}),
            (lambda p: lugar.write({'recogida_desde': False, 'recogida_hasta': False}),
             {entrega, antelacion}),
            (lambda p: lugar.write({'antelacion_max_horas': 0}), {entrega, recogida}),
            (lambda p: p.write({'event_date': False}), {entrega, recogida}),
            (lambda p: p.write({'enteza_hora_evento': False}), {entrega, recogida}),
            (lambda p: p.write({'rental_start_date': False, 'rental_return_date': False}),
             {entrega, recogida}),
            (lambda p: p.write({'enteza_hora_entrega': False}), {recogida}),
            (lambda p: p.write({'enteza_hora_recogida': False}), {entrega, antelacion}),
        ]
        original = lugar.copy_data()[0]
        for quitar, esperado in casos:
            pedido = self._alquiler(lineas=False, **datos)
            self.assertEqual(presentes(pedido), todos)
            quitar(pedido)
            self.assertEqual(presentes(pedido), esperado)
            lugar.write({c: original[c] for c in (
                'entrega_desde', 'entrega_hasta', 'recogida_desde', 'recogida_hasta',
                'antelacion_max_horas')})
        pedido = self._alquiler(**datos)
        self.assertEqual(presentes(pedido), todos)
        pedido.note = 'Se guarda con avisos'
        pedido.action_confirm()
        self.assertEqual(pedido.state, 'sale')

    def test_ac16_sin_efectos_en_el_pedido(self):
        producto = self.env['product.product'].create({
            'name': 'Silla (test 014)', 'type': 'consu', 'is_storable': True, 'rent_ok': True})
        almacen = self.env['stock.warehouse'].search(
            [('company_id', '=', self.company_a.id)], limit=1)
        self.env['stock.quant'].create({
            'product_id': producto.id, 'location_id': almacen.lot_stock_id.id,
            'inventory_quantity': 50}).action_apply_inventory()
        pedido = self._alquiler(lineas=False, order_line=[(0, 0, {
            'product_id': producto.id, 'product_uom_qty': 5})], confirmar=True)

        def foto():
            pedido.invalidate_recordset()
            lineas = pedido.order_line
            return (
                pedido.rental_start_date, pedido.rental_return_date, pedido.event_date,
                pedido.amount_total, pedido.partner_shipping_id,
                [(l.id, l.product_uom_qty, l.price_unit, l.price_subtotal) for l in lineas],
                [(m.id, m.state, m.product_uom_qty, m.date) for m in lineas.move_ids],
                [(p.id, p.state, p.scheduled_date) for p in pedido.picking_ids],
                pedido._fields.get('enteza_congelado_desde')
                and pedido.enteza_congelado_desde,
                producto.qty_available, producto.virtual_available)

        antes = foto()
        pedido.write({
            'enteza_lugar_id': self._lugar_completo().id,
            'enteza_tipo_evento_id': self.tipo_boda.id, 'enteza_hora_evento': '20:00',
            'enteza_hora_entrega': '08:00', 'enteza_hora_recogida': '23:00'})
        self.assertEqual(foto(), antes)
