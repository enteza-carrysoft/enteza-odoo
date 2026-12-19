"""AC23: filas de ampliación en los informes del spec 009 (escritas, NO ejecutadas)."""
from odoo.tests import tagged

from .common_congelacion import CongelacionCommon


@tagged('post_install', '-at_install')
class TestInformesAmpliacion(CongelacionCommon):

    def setUp(self):
        super().setUp()
        self._activar_albaranes()
        self._dar_stock(500)
        self.principal = self._alquiler(cantidad=10)
        self.ampliacion = self._ampliacion(self.principal, cantidad=5)
        # La ampliación tiene salida y devolución; el albarán compartido es el de salida.
        self.albaran = self.ampliacion.order_line.move_ids.picking_id.filtered(
            lambda p: p.picking_type_id.code == 'outgoing')
        self.etiqueta = 'Ampliación %s' % self.ampliacion.name

    def _informe(self, nombre):
        return self.env['report.enteza_logistica.%s' % nombre].with_user(self.user_puesto)

    def test_hoja_por_zona(self):
        datos = self._informe('hoja_zona_picking')._get_report_values(
            self.albaran.ids)['datos'][self.albaran.id]
        filas = datos[0]['articulos'][0]['pedidos']
        self.assertEqual([f['pedido'] for f in filas], [self.principal, self.ampliacion])
        self.assertEqual(filas[0]['etiqueta'], self.principal.name)
        self.assertEqual(filas[1]['etiqueta'], self.etiqueta)

    def test_consolidacion_desde_principal(self):
        secciones = self._informe('consolidacion_sale')._get_report_values(
            self.principal.ids)['datos'][self.principal.id]
        self.assertEqual(len(secciones), 1)
        lineas = secciones[0]['naves'][0]['lineas']
        self.assertEqual([l['etiqueta'] for l in lineas], ['', self.etiqueta])

    def test_consolidacion_desde_ampliacion(self):
        secciones = self._informe('consolidacion_sale')._get_report_values(
            self.ampliacion.ids)['datos'][self.ampliacion.id]
        self.assertIn('de %s' % self.principal.name, secciones[0]['titulo'])

    def test_consolidacion_desde_oleada(self):
        oleada = self.env['stock.picking.batch'].create({'picking_ids': self.albaran.ids})
        secciones = self._informe('consolidacion_batch')._get_report_values(
            oleada.ids)['datos'][oleada.id]
        self.assertEqual([s['pedido'] for s in secciones], [self.principal])

    def test_devolucion_desde_principal(self):
        filas = self._informe('devolucion')._get_report_values(
            self.principal.ids)['datos'][self.principal.id]['filas']
        self.assertEqual([f['etiqueta'] for f in filas], ['', self.etiqueta])

    def test_devolucion_sin_ampliaciones_canceladas(self):
        self.ampliacion._action_cancel()
        filas = self._informe('devolucion')._get_report_values(
            self.principal.ids)['datos'][self.principal.id]['filas']
        self.assertEqual([f['etiqueta'] for f in filas], [''])
