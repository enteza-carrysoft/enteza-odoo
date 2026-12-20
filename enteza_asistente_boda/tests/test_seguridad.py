"""AC22: el comercial lee la configuración y el responsable la edita. AC23: compañía sin ajustes."""
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from .common import AsistenteBodaCase


@tagged('post_install', '-at_install')
class TestSeguridadConfiguracion(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        uom = cls.env.ref('uom.product_uom_unit')
        cls.mesa = cls.env['product.product'].create({
            'name': 'MESA PRUEBA SEGURIDAD', 'rent_ok': True, 'type': 'consu',
            'uom_id': uom.id})
        cls.formato = cls.env['enteza.boda.formato.mesa'].create({
            'name': 'Formato de prueba', 'product_id': cls.mesa.id, 'comensales': 10})
        cls.comercial = new_test_user(cls.env, 'boda_comercial',
                                      groups='sales_team.group_sale_salesman')
        cls.responsable = new_test_user(cls.env, 'boda_responsable',
                                        groups='sales_team.group_sale_manager')

    def test_comercial_lee_responsable_escribe(self):
        como_comercial = self.formato.with_user(self.comercial)
        self.assertEqual(como_comercial.comensales, 10)
        with self.assertRaises(AccessError):
            como_comercial.write({'comensales': 8})
        with self.assertRaises(AccessError):
            self.env['enteza.boda.regla'].with_user(self.comercial).create({
                'momento': 'barra', 'destino': 'producto', 'product_id': self.mesa.id})

        como_responsable = self.formato.with_user(self.responsable)
        como_responsable.write({'comensales': 8})
        self.assertEqual(self.formato.comensales, 8)
        regla = self.env['enteza.boda.regla'].with_user(self.responsable).create({
            'momento': 'barra', 'destino': 'producto', 'product_id': self.mesa.id})
        regla.unlink()
        como_responsable.unlink()

    def test_compania_sin_ajustes(self):
        nueva = self.env['res.company'].create({'name': 'Compañía sin ajustes'})
        with self.assertRaisesRegex(UserError, 'Compañía sin ajustes'):
            self.env['enteza.boda.ajustes']._de_compania(nueva)


@tagged('post_install', '-at_install')
class TestSeguridadAsistente(AsistenteBodaCase):
    """AC11 (decisión 13) y AC24c: lo que ve un comercial con «solo mis documentos»."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.comercial = new_test_user(cls.env, 'boda_comercial_propio',
                                      groups='sales_team.group_sale_salesman')
        cls.otro = new_test_user(cls.env, 'boda_otro_comercial',
                                 groups='sales_team.group_sale_salesman')
        cls.cliente_sin_precio = cls.env['res.partner'].create({
            'name': 'Cliente sin precio test', 'is_company': True})

    def test_historico_de_otro_comercial(self):
        anterior = self._confirmar(self._pedido(
            partner_id=self.cliente_sin_precio.id, user_id=self.otro.id, place_number=120,
            lineas=[(self.plaza, 120)]))
        anterior.order_line.price_unit = 14.0
        mio = self._pedido(partner_id=self.cliente_sin_precio.id, user_id=self.comercial.id)
        accion = mio.with_user(self.comercial).action_enteza_asistente_boda()
        asistente = self.env['enteza.boda.asistente'].with_user(self.comercial).browse(
            accion['res_id'])
        self.assertEqual(asistente.precio_plaza, 14.0)
        self.assertIn(str(anterior.name), asistente.anterior_ids.mapped('name')[0])
        self.assertEqual(asistente.anterior_ids.plazas, 120)
        with self.assertRaises(AccessError):
            anterior.with_user(self.comercial).check_access('read')

    def test_asistente_solo_pedidos_propios(self):
        ajeno = self._asistente(self._pedido(user_id=self.otro.id))
        propio = self._asistente(self._pedido(user_id=self.comercial.id))
        sin_comercial = self._asistente(self._pedido(user_id=False))
        visibles = self.env['enteza.boda.asistente'].with_user(self.comercial).search(
            [('id', 'in', (ajeno | propio | sin_comercial).ids)])
        self.assertEqual(visibles, propio | sin_comercial)
        todos = new_test_user(self.env, 'boda_todos',
                              groups='sales_team.group_sale_salesman_all_leads')
        self.assertEqual(self.env['enteza.boda.asistente'].with_user(todos).search(
            [('id', 'in', (ajeno | propio | sin_comercial).ids)]), ajeno | propio | sin_comercial)
