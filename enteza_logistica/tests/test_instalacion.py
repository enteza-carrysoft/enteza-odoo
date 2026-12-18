import pathlib

from odoo.tests import tagged

from .common import LogisticaCommon, local_a_utc

RAIZ = pathlib.Path(__file__).resolve().parent.parent


@tagged('post_install', '-at_install')
class TestInstalacion(LogisticaCommon):
    """AC25 (estático) y AC26 (grupo de albaranes desactivado)."""

    def test_con_albaranes_desactivados_no_hay_registros_y_la_proyeccion_actua(self):
        self._activar_albaranes(False)
        self._dar_stock(100)
        domingo = local_a_utc(2030, 1, 6, 20)
        pedido = self._pedido(40, local_a_utc(2030, 1, 5, 9), domingo)
        self.assertTrue(pedido.order_line.enteza_liberacion_hasta)
        self.assertEqual(
            self.producto._get_unavailable_qty(
                local_a_utc(2030, 1, 7, 12), warehouse_id=self.almacen.id), 40)
        self.assertFalse(self.env['enteza.logistica.lavado'].search([]))

    def test_disponibilidad_sigue_respondiendo(self):
        self._dar_stock(100)
        disponible = self.env['enteza.disponibilidad'].disponible(
            self.producto, self.almacen, self._ahora_mas(days=10), self._ahora_mas(days=11))
        self.assertEqual(disponible[self.producto.id], 100)

    def test_informes_vacios_no_fallan(self):
        pedido = self._pedido(1, self._ahora_mas(days=10), self._ahora_mas(days=11),
                              confirmar=False)
        for nombre in ('devolucion', 'consolidacion_sale'):
            valores = self.env['report.enteza_logistica.%s' % nombre].with_user(
                self.user_puesto)._get_report_values(pedido.ids)
            self.assertTrue(valores['datos'])

    def test_estatico_manifiesto_y_datos(self):
        manifiesto = (RAIZ / '__manifest__.py').read_text(encoding='utf-8')
        self.assertNotIn('rental_multi_warehouse', manifiesto)
        self.assertNotIn('sale_stock_renting_extension', manifiesto)
        self.assertNotIn('post_init_hook', manifiesto)
        self.assertFalse((RAIZ / 'migrations').exists())
        self.assertFalse((RAIZ / 'data').exists())
        for ruta in list((RAIZ / 'security').glob('*.xml')) + list((RAIZ / 'views').glob('*.xml')):
            contenido = ruta.read_text(encoding='utf-8')
            for modelo in ('stock.location', 'stock.rule', 'stock.picking.type',
                           'stock.quant', 'stock.picking'):
                self.assertNotIn('model="%s"' % modelo, contenido, ruta.name)
            self.assertNotIn('group_rental_stock_picking', contenido, ruta.name)
