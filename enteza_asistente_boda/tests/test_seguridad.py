"""AC22: el comercial lee la configuración y el responsable la edita. AC23: compañía sin ajustes."""
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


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
