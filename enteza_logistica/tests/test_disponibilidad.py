from odoo.tests import tagged

from .common import LogisticaCommon, local_a_utc


@tagged('post_install', '-at_install')
class TestDisponibilidad(LogisticaCommon):
    """AC5, AC10-AC14, AC19. 2030-01-06 es domingo (Madrid, UTC+1)."""

    def setUp(self):
        super().setUp()
        self._dar_stock(5000)
        self.domingo = local_a_utc(2030, 1, 6, 20)
        self.lunes = local_a_utc(2030, 1, 7, 12)
        self.martes = local_a_utc(2030, 1, 8, 12)
        self.miercoles = local_a_utc(2030, 1, 9, 0)

    def _no_disponible(self, producto, desde, hasta=None, **kw):
        return producto._get_unavailable_qty(desde, hasta, warehouse_id=self.almacen.id, **kw)

    def _pedido_domingo(self, cantidad, producto=None):
        return self._pedido(cantidad, local_a_utc(2030, 1, 5, 9), self.domingo, producto)

    def test_proyeccion_antes_de_la_devolucion(self):
        self._pedido_domingo(1000)
        self.assertEqual(self._no_disponible(self.producto, self.lunes, self.martes), 1000)
        self.assertEqual(self._no_disponible(self.producto, self.miercoles), 0)

    def test_familia_ninguno_igual_que_el_nativo(self):
        self._pedido_domingo(1000, self.producto_ninguno)
        self.assertEqual(self._no_disponible(self.producto_ninguno, self.lunes, self.martes), 0)

    def test_tras_la_devolucion_5000_copas(self):
        """AC11: 4.200 devueltas; 3.800 terminadas y 400 abiertas hasta el miércoles."""
        pedido = self._pedido_domingo(4200)
        linea = pedido.order_line
        self._lavado(linea, 400, self.domingo, self.miercoles)
        self._lavado(linea, 3800, self.domingo, self.miercoles, estado='liberado',
                     fecha_liberacion=self.domingo)
        linea.qty_returned = 4200
        self.assertEqual(self._no_disponible(self.producto, self.martes), 400)
        self.assertEqual(5000 - self._no_disponible(self.producto, self.martes), 4600)

    def test_registro_vencido_no_resta_y_sigue_abierto(self):
        pedido = self._pedido_domingo(100)
        linea = pedido.order_line
        linea.qty_returned = 100
        registro = self._lavado(linea, 100, self.domingo, self.miercoles)
        self.assertEqual(self._no_disponible(self.producto, local_a_utc(2030, 1, 10)), 0)
        self.assertEqual(registro.estado, 'abierto')

    def test_en_el_instante_exacto_ya_esta_libre(self):
        pedido = self._pedido_domingo(100)
        linea = pedido.order_line
        linea.qty_returned = 100
        self._lavado(linea, 100, self.domingo, self.miercoles)
        self.assertEqual(self._no_disponible(self.producto, self.miercoles), 0)

    def test_active_rental_lines_sin_duplicados_e_ignorando_linea(self):
        pedido = self._pedido_domingo(100)
        linea = pedido.order_line
        lineas = self.producto._get_active_rental_lines(self.lunes, self.martes)
        self.assertEqual(lineas, linea)
        ignoradas = self.producto._get_active_rental_lines(
            self.lunes, self.martes, ignored_soline_id=linea.id)
        self.assertFalse(ignoradas)

    def test_pivot_date_igual_que_el_nativo(self):
        pedido = self._pedido_domingo(100)
        self._lavado(pedido.order_line, 50, self.domingo, self.miercoles)
        con = self.producto._get_virtual_unavailable_qty_in_rent(self.lunes)
        # sudo: limpiar el escenario de la prueba
        pedido.order_line.enteza_lavado_ids.sudo().unlink()
        self.assertEqual(con, self.producto._get_virtual_unavailable_qty_in_rent(self.lunes))

    def test_misma_cifra_para_comercial_puesto_y_responsable(self):
        """AC5 (comercial con «todos los documentos»; ver nota Q4 de la arquitectura)."""
        pedido = self._pedido_domingo(100)
        pedido.order_line.qty_returned = 100
        self._lavado(pedido.order_line, 100, self.domingo, self.miercoles)
        cifras = set()
        for usuario in (self.user_comercial, self.user_puesto, self.user_responsable):
            producto = self.producto.with_user(usuario)
            cifras.add(producto._get_unavailable_qty(
                self.lunes, self.martes, warehouse_id=self.almacen.id))
        self.assertEqual(cifras, {100})

    def test_disponibilidad_del_prestamo_refleja_el_lavado(self):
        """AC14: `enteza.disponibilidad` recoge el lavado sin segundo término."""
        pedido = self._pedido_domingo(4200)
        # Primero la recogida: sin albaranes, `qty_returned` solo mueve Alquiler → Stock, y sin
        # una salida antes el stock subiría a 9.200 (visto al ejecutarla, 2026-12-20).
        pedido.order_line.qty_delivered = 4200
        pedido.order_line.qty_returned = 4200
        self._lavado(pedido.order_line, 400, self.domingo, self.miercoles)
        motor = self.env['enteza.disponibilidad']
        deficit = motor.deficit(
            self.producto, self.almacen, self.martes, self.martes,
            {self.producto.id: 4700})
        self.assertEqual(deficit.get(self.producto.id), 100)

    def test_devolucion_temprana_cuenta_una_vez(self):
        """AC12: return_date futura y parte devuelta hoy con registro abierto."""
        ahora = self._ahora_mas()
        retorno = self._ahora_mas(days=5)
        liberacion = self._ahora_mas(days=3)
        pedido = self._pedido(1000, self._ahora_mas(days=-1), retorno)
        linea = pedido.order_line
        linea.qty_returned = 300
        self._lavado(linea, 300, ahora, liberacion)
        self.assertEqual(self._no_disponible(self.producto, self._ahora_mas(days=1)), 1000)
        self.assertEqual(self._no_disponible(self.producto, self._ahora_mas(days=-2)), 0)
