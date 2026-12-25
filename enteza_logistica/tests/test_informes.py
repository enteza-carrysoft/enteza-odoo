from odoo import Command
from odoo.exceptions import ValidationError
from odoo.fields import Datetime
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import LogisticaCommon


@tagged('post_install', '-at_install')
class TestInformes(LogisticaCommon):
    """AC4, AC20-AC24."""

    def setUp(self):
        super().setUp()
        self._dar_stock(5000)
        self.Hoja = self.env['report.enteza_logistica.hoja_zona_picking'].with_user(
            self.user_puesto)
        self.Lote = self.env['report.enteza_logistica.hoja_zona_batch'].with_user(
            self.user_puesto)

    def _albaran(self, pedidos_cantidades, producto=None):
        """Albarán de salida con un movimiento por (pedido, cantidad)."""
        producto = producto or self.producto
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.almacen.out_type_id.id,
            'location_id': self.almacen.lot_stock_id.id,
            'location_dest_id': self.company.rental_loc_id.id or self.env.ref(
                'stock.stock_location_customers').id})
        for pedido, cantidad in pedidos_cantidades:
            self.env['stock.move'].create({
                'product_id': producto.id, 'product_uom_qty': cantidad,
                'product_uom': producto.uom_id.id, 'picking_id': picking.id,
                'location_id': picking.location_id.id,
                'location_dest_id': picking.location_dest_id.id,
                'sale_line_id': pedido.order_line[:1].id, 'company_id': self.company.id,
                'description_picking': 'x', 'date': Datetime.now()})
        return picking

    def _pedidos(self, cantidades):
        return [self._pedido(c, self._ahora_mas(days=5), self._ahora_mas(days=6))
                for c in cantidades]

    def test_1080_sillas_de_cinco_pedidos_y_desglose_por_pedido(self):
        cantidades = [200, 150, 300, 180, 250]
        pedidos = self._pedidos(cantidades)
        picking = self._albaran(list(zip(pedidos, cantidades)))
        datos = self.Hoja._get_report_values(picking.ids)['datos'][picking.id]
        articulo = datos[0]['articulos'][0]
        self.assertEqual(articulo['total']['cantidad'], 1080)
        self.assertEqual(len(articulo['pedidos']), 5)

    def test_dos_albaranes_del_mismo_pedido_una_fila(self):
        pedido = self._pedidos([100])[0]
        picking = self._albaran([(pedido, 60), (pedido, 40)])
        datos = self.Hoja._get_report_values(picking.ids)['datos'][picking.id]
        self.assertEqual(len(datos[0]['articulos'][0]['pedidos']), 1)
        self.assertEqual(datos[0]['articulos'][0]['pedidos'][0]['datos']['cantidad'], 100)

    def test_envases_263_copas_con_envase_de_25(self):
        envase = self.env['uom.uom'].create({
            'name': 'Caja 25 (test)', 'relative_factor': 25.0,
            'relative_uom_id': self.unidad.id})
        self.producto.product_tmpl_id.uom_ids = [Command.link(envase.id)]
        datos = self.env['enteza.logistica.informe']._enteza_desglose(self.producto, 263)
        self.assertEqual(datos['envases'], 10)
        self.assertEqual(datos['sueltas_txt'], '13')
        sin_envase = self.env['enteza.logistica.informe']._enteza_desglose(
            self.producto_ninguno, 263)
        self.assertFalse(sin_envase['tiene_envase'])

    def test_nave_de_otro_almacen_cae_en_la_por_defecto(self):
        categoria_b = self.env['product.category'].create({
            'name': 'Cat B', 'enteza_nave_id': self.nave.id, 'enteza_lavado_tipo': 'lavado'})
        producto = self._producto('Plato B', categoria_b)
        Nave = self.env['enteza.logistica.nave']
        self.assertEqual(Nave._enteza_nave_para(producto, self.almacen), self.nave)
        self.assertEqual(Nave._enteza_nave_para(producto, self.almacen_b), self.nave_b)
        self.nave_b.por_defecto = False
        self.assertFalse(Nave._enteza_nave_para(producto, self.almacen_b))

    def test_segunda_nave_por_defecto_en_el_mismo_almacen(self):
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'):
            with self.env.cr.savepoint():
                self.env['enteza.logistica.nave'].create({
                    'name': 'Otra', 'codigo': 'OTR', 'warehouse_id': self.almacen.id,
                    'por_defecto': True})

    def test_consolidacion_dos_pedidos_dos_secciones(self):
        pedidos = self._pedidos([10, 20])
        informe = self.env['report.enteza_logistica.consolidacion_sale'].with_user(
            self.user_puesto)
        valores = informe._get_report_values(pedidos[0].ids + pedidos[1].ids)
        self.assertEqual(len(valores['datos'][pedidos[0].id]), 1)
        self.assertEqual(valores['datos'][pedidos[0].id][0]['pedido'], pedidos[0])
        self.assertEqual(valores['datos'][pedidos[1].id][0]['pedido'], pedidos[1])

    def test_devolucion_sin_albaranes_y_con_faltas(self):
        self._activar_albaranes(False)
        pedido = self._pedidos([10])[0]
        informe = self.env['report.enteza_logistica.devolucion'].with_user(self.user_puesto)
        datos = informe._get_report_values(pedido.ids)['datos'][pedido.id]
        self.assertTrue(datos['sin_albaranes'])

    def test_lavado_acciones_vistas_y_categorias(self):
        for xmlid in ('enteza_logistica.action_enteza_logistica_lavado',
                      'enteza_logistica.action_product_category_logistica'):
            accion = self.env.ref(xmlid)
            self.assertTrue(self.env[accion.res_model].get_views(
                [(False, 'list'), (False, 'search')]))
        self.env['enteza.logistica.lavado'].get_views([(False, 'pivot'), (False, 'form')])
        sin = self.env['product.category'].search([('enteza_sin_configurar', '=', True)])
        self.assertIn(self.categ_sin_config, sin)
        self.assertNotIn(self.categ_lavado, sin)

    def test_lavado_incluye_articulo_archivado_y_vencidos(self):
        pedido = self._pedidos([10])[0]
        linea = pedido.order_line
        vencido = self._lavado(linea, 5, self._ahora_mas(days=-3), self._ahora_mas(days=-1))
        futuro = self._lavado(linea, 5, self._ahora_mas(days=-3), self._ahora_mas(days=2))
        liberado = self._lavado(linea, 5, self._ahora_mas(days=-3), self._ahora_mas(days=-1),
                                estado='liberado')
        self.producto.active = False
        encontrados = self.env['enteza.logistica.lavado'].search([('vencido', '=', True)])
        self.assertEqual(encontrados, vencido)
        self.assertNotIn(futuro | liberado, encontrados)
        self.assertTrue(self.env['enteza.logistica.lavado'].search(
            [('estado', '=', 'abierto')]))

    def test_vistas_sin_importes(self):
        import pathlib
        raiz = pathlib.Path(__file__).resolve().parent.parent
        for carpeta in ('views', 'wizard', 'report'):
            for ruta in (raiz / carpeta).glob('*.xml'):
                contenido = ruta.read_text(encoding='utf-8').lower()
                for palabra in ('price', 'amount', 'subtotal', 'currency', 'tax'):
                    self.assertNotIn(palabra, contenido, '%s: %s' % (ruta.name, palabra))

    def test_categoria_hereda_y_horas_van_con_el_tipo(self):
        hija = self.env['product.category'].create({
            'name': 'Hija', 'parent_id': self.categ_lavado.id})
        self.assertEqual(hija.enteza_lavado_tipo_efectivo, 'lavado')
        self.assertEqual(hija.enteza_horas_minimas_efectivas, 24.0)
        self.assertEqual(hija.enteza_nave_efectiva_id, self.nave)
        hija.write({'enteza_lavado_tipo': 'revision', 'enteza_horas_minimas': 0.0})
        self.assertEqual(hija.enteza_horas_minimas_efectivas, 0.0)
        with self.assertRaises(ValidationError):
            self.company.enteza_hora_liberacion = 25.0
