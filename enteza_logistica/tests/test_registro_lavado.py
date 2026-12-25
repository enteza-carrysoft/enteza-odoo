from datetime import timedelta

from odoo.exceptions import UserError
from odoo.fields import Datetime
from odoo.tests import tagged

from .common import LogisticaCommon


@tagged('post_install', '-at_install')
class TestRegistroLavado(LogisticaCommon):
    """AC7 y AC8. Requieren albaranes de alquiler activos para el registro."""

    def setUp(self):
        super().setUp()
        self._dar_stock(500)
        self.pedido = self._pedido(100, self._ahora_mas(days=-3), self._ahora_mas(days=-1))
        self.linea = self.pedido.order_line

    def _devolver(self, usuario=None):
        """Valida un movimiento rental_loc -> stock con albarán (devolución)."""
        self._activar_albaranes(True)
        rental_loc = self.company.rental_loc_id
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.almacen.in_type_id.id,
            'location_id': rental_loc.id,
            'location_dest_id': self.almacen.lot_stock_id.id,
            'partner_id': self.cliente.id})
        move = self.env['stock.move'].create({
            'product_id': self.producto.id, 'product_uom_qty': 40,
            'product_uom': self.unidad.id, 'picking_id': picking.id,
            'location_id': rental_loc.id, 'location_dest_id': self.almacen.lot_stock_id.id,
            'sale_line_id': self.linea.id, 'company_id': self.company.id,
            'description_picking': 'x', 'date': Datetime.now()})
        picking.with_user(usuario or self.user_puesto).action_confirm()
        move.quantity = 40
        picking.with_user(usuario or self.user_puesto).button_validate()
        return move

    def test_devolucion_crea_un_registro(self):
        move = self._devolver()
        registro = self.env['enteza.logistica.lavado'].search([('move_id', '=', move.id)])
        self.assertEqual(len(registro), 1)
        self.assertEqual(registro.cantidad, 40)
        self.assertEqual(registro.warehouse_id, self.almacen)
        self.assertEqual(registro.nave_id, self.nave)
        self.assertEqual(registro.tipo_lavado, 'lavado')
        # Se escriben con dos lecturas del reloj: pueden caer en segundos distintos.
        self.assertAlmostEqual(registro.fecha_devolucion, move.date, delta=timedelta(seconds=5))
        self.assertGreaterEqual(registro.fecha_liberacion, registro.fecha_devolucion)

    def test_segundo_action_done_no_duplica(self):
        move = self._devolver()
        move._action_done()
        self.assertEqual(self.env['enteza.logistica.lavado'].search_count(
            [('move_id', '=', move.id)]), 1)

    def test_validar_sin_grupo_puesto_da_error_y_no_crea(self):
        sin_grupo = self._usuario('sin_puesto', [self.env.ref('base.group_user'),
                                                 self.env.ref('stock.group_stock_user')])
        with self.assertRaises(UserError):
            self._devolver(usuario=sin_grupo)
        self.assertFalse(self.env['enteza.logistica.lavado'].search([]))

    def test_familia_ninguno_no_crea(self):
        self.linea.product_id.categ_id = self.categ_ninguno
        move = self._devolver()
        self.assertFalse(self.env['enteza.logistica.lavado'].search([('move_id', '=', move.id)]))

    def test_grupo_desactivado_qty_returned_no_crea_registros(self):
        """AC8: sin albaranes, `_move_qty` crea movimientos sin albarán y ningún registro."""
        self._activar_albaranes(False)
        # El pedido de `setUp` pudo confirmarse con albaranes: se usa uno sin ellos.
        self.linea = self._pedido(
            100, self._ahora_mas(days=-3), self._ahora_mas(days=-1)).order_line
        self.linea.write({'qty_returned': 10})
        movimientos = self.env['stock.move'].search([('sale_line_id', '=', self.linea.id)])
        self.assertTrue(movimientos)
        self.assertFalse(movimientos.filtered('picking_id'))
        self.assertFalse(self.env['enteza.logistica.lavado'].search([]))

    def test_creacion_directa_se_reconstruye_o_se_rechaza(self):
        from odoo.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            self.env['enteza.logistica.lavado'].with_user(self.user_puesto).create({
                'sale_line_id': self.linea.id, 'cantidad': 999})
