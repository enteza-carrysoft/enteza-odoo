"""Las dos compañías (spec 008, AC18, AC24 y AC24b)."""
from odoo import Command
from odoo.tests import new_test_user, tagged

from .common import AsistenteBodaCase


@tagged('post_install', '-at_install')
class TestMulticompania(AsistenteBodaCase):

    def _usuario(self, login, companias, actual):
        usuario = new_test_user(self.env, login, groups='sales_team.group_sale_salesman_all_leads,'
                                                        'stock.group_stock_user')
        usuario.write({'company_ids': [Command.set(companias.ids)], 'company_id': actual.id})
        return usuario

    def test_precio_plaza_por_compania(self):
        self.assertEqual(self._asistente().precio_plaza, 16.5)
        pedido_b = self._pedido(company=self.company_b, warehouse_id=self.wh_b.id)
        self.assertEqual(self._asistente(pedido_b).precio_plaza, 12.0)

    def test_usuario_b_sin_sudo(self):
        usuario = self._usuario('boda_solo_b', self.company_b, self.company_b)
        solo_a = self.env['enteza.boda.formato.mesa'].create({
            'name': 'Solo A test', 'product_id': self.mesa.id, 'comensales': 10,
            'company_id': self.company_a.id})
        pedido = self._pedido(company=self.company_b, warehouse_id=self.wh_b.id,
                              user_id=usuario.id)
        env_b = self.env(user=usuario, context=dict(self.env.context,
                                                    allowed_company_ids=self.company_b.ids))
        accion = pedido.with_env(env_b).action_enteza_asistente_boda()
        asistente = env_b['enteza.boda.asistente'].browse(accion['res_id'])
        self.assertEqual(asistente.precio_plaza, 12.0)
        self.assertEqual(asistente.warehouse_id, self.wh_b)
        formatos = env_b['enteza.boda.formato.mesa'].search([])
        self.assertIn(self.formato, formatos)
        self.assertNotIn(solo_a, formatos)
        asistente.write({'plazas': 200, 'silla_id': self.silla_bambu.id,
                         'con_coctel': False, 'con_cafe': False, 'con_sala': False,
                         'vajilla_id': self.monasterio.id, 'cristaleria_id': self.ducado.id,
                         'mesa_ids': [Command.create({'formato_id': self.formato.id,
                                                      'comensales': 10, 'plazas': 200})]})
        asistente.action_calcular()
        self.assertTrue(asistente.linea_ids)
        asistente.action_anadir()
        self.assertEqual(pedido.order_line.filtered(
            lambda l: l.product_id == self.plaza).price_unit, 12.0)

    def test_dos_companias_activas(self):
        usuario = self._usuario('boda_dos', self.company_a | self.company_b, self.company_b)
        pedido = self._pedido(user_id=usuario.id)
        env_ba = self.env(user=usuario, context=dict(
            self.env.context, allowed_company_ids=(self.company_b | self.company_a).ids))
        accion = pedido.with_env(env_ba).action_enteza_asistente_boda()
        asistente = env_ba['enteza.boda.asistente'].browse(accion['res_id'])
        self.assertEqual(asistente.company_id, self.company_a)
        self.assertEqual(asistente.precio_plaza, 16.5)
        self.assertEqual(asistente.warehouse_id, self.wh_a)
        de_b = self._articulo('TZB1', 'MANTEL BEIGE 360X360 DE B TEST',
                              company_id=self.company_b.id)
        asistente.mesa_ids = [Command.create({'formato_id': self.formato.id, 'plazas': 200,
                                              'comensales': 10})]
        self.assertNotIn(de_b, asistente.mesa_ids.mantel_dominio_ids)
        self.assertIn(self.mantel_paris, asistente.mesa_ids.mantel_dominio_ids)
