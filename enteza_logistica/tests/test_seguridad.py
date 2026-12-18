from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import LogisticaCommon


@tagged('post_install', '-at_install')
class TestSeguridad(LogisticaCommon):
    """AC2 y AC3."""

    def setUp(self):
        super().setUp()
        self._dar_stock(100)
        pedido = self._pedido(10, self._ahora_mas(days=-3), self._ahora_mas(days=-2))
        self.linea = pedido.order_line
        self.registro = self._lavado(
            self.linea, 10, self._ahora_mas(days=-2), self._ahora_mas(days=2))

    def test_sin_grupo_no_accede_a_nada(self):
        Lavado = self.env['enteza.logistica.lavado'].with_user(self.user_comercial)
        with self.assertRaises(AccessError):
            Lavado.search([])
        with self.assertRaises(AccessError):
            self.env['enteza.logistica.nave'].with_user(self.user_comercial).search([])

    def test_puesto_no_crea_asistentes(self):
        with self.assertRaises(AccessError):
            self.env['enteza.logistica.liberar.parte'].with_user(self.user_puesto).create({
                'lavado_id': self.registro.id, 'cantidad': 1, 'motivo': 'x'})
        with self.assertRaises(AccessError):
            self.env['enteza.logistica.cambiar.fecha'].with_user(self.user_puesto).create({
                'lavado_id': self.registro.id, 'fecha_nueva': self._ahora_mas(days=3),
                'motivo': 'x'})

    def test_puesto_no_escribe_directamente(self):
        with self.assertRaises(AccessError):
            self.registro.with_user(self.user_puesto).write({'cantidad': 1})

    def test_puesto_con_almacenes_asignados_solo_ve_los_suyos(self):
        self.user_puesto.enteza_warehouse_ids = self.almacen_b
        visibles = self.env['enteza.logistica.lavado'].with_user(self.user_puesto).search([])
        self.assertFalse(visibles)
        self.user_puesto.enteza_warehouse_ids = self.almacen
        self.assertEqual(
            self.env['enteza.logistica.lavado'].with_user(self.user_puesto).search([]),
            self.registro)

    def test_puesto_sin_almacenes_ve_los_de_su_compania(self):
        self.assertEqual(
            self.env['enteza.logistica.lavado'].with_user(self.user_puesto).search([]),
            self.registro)

    def test_responsable_con_almacenes_ve_todos_los_de_su_compania(self):
        self.user_responsable.enteza_warehouse_ids = self.almacen_b
        self.assertEqual(
            self.env['enteza.logistica.lavado'].with_user(self.user_responsable).search([]),
            self.registro)

    def test_usuario_de_otra_compania_no_lee_por_id(self):
        with self.assertRaises(AccessError):
            self.registro.with_user(self.user_stileum).read(['cantidad'])

    def test_informes_exigen_grupo_y_almacen(self):
        pedido = self.linea.order_id
        for nombre in ('devolucion', 'consolidacion_sale'):
            informe = self.env['report.enteza_logistica.%s' % nombre]
            with self.assertRaises(AccessError):
                informe.with_user(self.user_comercial)._get_report_values(pedido.ids)
        informe = self.env['report.enteza_logistica.devolucion']
        with self.assertRaises(AccessError):
            informe.with_user(self.user_stileum)._get_report_values(pedido.ids)
        self.user_puesto.enteza_warehouse_ids = self.almacen_b
        with self.assertRaises(AccessError):
            informe.with_user(self.user_puesto)._get_report_values(pedido.ids)
