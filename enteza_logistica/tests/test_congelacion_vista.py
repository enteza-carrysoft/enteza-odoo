"""AC7: estados y filtro «Congelados» (escritas, NO ejecutadas)."""
from odoo.tests import freeze_time, tagged

from .common_congelacion import ANTES, DENTRO, DESPUES, CongelacionCommon


@tagged('post_install', '-at_install')
class TestCongelacionVista(CongelacionCommon):

    def test_estados(self):
        pedido = self._alquiler()
        presupuesto = self._alquiler(confirmar=False)
        ampliacion = self._ampliacion(pedido)
        with freeze_time(ANTES):
            self.assertEqual(self._estado(pedido), 'pendiente')
        with freeze_time(DENTRO):
            self.assertEqual(self._estado(pedido), 'congelado')
            self.assertEqual(self._estado(presupuesto), 'no_aplica')
            self.assertEqual(self._estado(ampliacion), 'no_aplica')
        with freeze_time(DESPUES):
            self.assertEqual(self._estado(pedido), 'terminado')
        self.company.enteza_congelacion_activa = False
        with freeze_time(DENTRO):
            self.assertEqual(self._estado(pedido), 'no_aplica')

    def test_filtro_congelados(self):
        congelado = self._alquiler()
        desbloqueado = self._alquiler()
        presupuesto = self._alquiler(confirmar=False)
        with freeze_time(DENTRO):
            desbloqueado.with_user(self.user_resp_ventas)._enteza_desbloquear('Cliente VIP')
            SaleOrder = self.env['sale.order']
            encontrados = SaleOrder.search([('enteza_congelado', '=', True)])
            self.assertIn(congelado, encontrados)
            self.assertNotIn(desbloqueado, encontrados)
            self.assertNotIn(presupuesto, encontrados)
            resto = SaleOrder.search([('enteza_congelado', '=', False)])
            self.assertNotIn(congelado, resto)
            self.assertIn(desbloqueado, resto)
            self.assertIn(presupuesto, resto)
            todos = SaleOrder.search([('id', 'in', (congelado | desbloqueado | presupuesto).ids)])
            self.assertEqual(todos.filtered('enteza_congelado'), congelado)
