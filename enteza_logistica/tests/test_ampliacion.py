"""AC11-AC16 y AC24: pedidos de ampliación (escritas, NO ejecutadas)."""
from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import freeze_time, tagged

from .common_congelacion import ANTES, DENTRO, DESPUES, CongelacionCommon
from ..models.sale_order_ampliacion import CAMPOS_COPIADOS


@tagged('post_install', '-at_install')
class TestAmpliacion(CongelacionCommon):

    def setUp(self):
        super().setUp()
        self.principal = self._alquiler()

    def test_crear_en_principal(self):
        """AC11: congelado o no; AC12: copia la cabecera y no tiene líneas."""
        for momento in (ANTES, DENTRO):
            with freeze_time(momento):
                accion = self.principal.with_user(
                    self.user_comercial).action_enteza_crear_ampliacion()
                ampliacion = self.env['sale.order'].browse(accion['res_id'])
                self.assertEqual(accion['res_model'], 'sale.order')
                self.assertTrue(ampliacion.is_rental_order)
                self.assertFalse(ampliacion.order_line)
                self.assertEqual(ampliacion.state, 'draft')
                self.assertEqual(ampliacion.origin, self.principal.name)
                self.assertEqual(ampliacion.enteza_pedido_principal_id, self.principal)
                for campo in CAMPOS_COPIADOS:
                    self.assertEqual(ampliacion[campo], self.principal[campo], campo)

    def test_no_en_otros_pedidos(self):
        presupuesto = self._alquiler(confirmar=False)
        ampliacion = self._ampliacion(self.principal)
        for pedido in (presupuesto, ampliacion):
            with self.assertRaises(UserError):
                pedido.with_user(self.user_comercial).action_enteza_crear_ampliacion()

    def test_sin_grupo_ventas(self):
        with self.assertRaises(AccessError):
            self.principal.with_user(self.user_puesto).action_enteza_crear_ampliacion()

    def test_boton_y_mensajes(self):
        """AC13."""
        ampliacion = self._ampliacion(self.principal, confirmar=False)
        self.assertEqual(self.principal.enteza_ampliacion_count, 1)
        accion = self.principal.action_enteza_ver_ampliaciones()
        self.assertEqual(accion['domain'], [('enteza_pedido_principal_id', '=',
                                             self.principal.id)])
        self.assertIn(ampliacion.name, ' '.join(self.principal.message_ids.mapped('body')))
        self.assertIn(self.principal.name, ' '.join(ampliacion.message_ids.mapped('body')))

    def test_cabecera_de_principal(self):
        """AC14."""
        ampliacion = self._ampliacion(self.principal, confirmar=False).with_user(
            self.user_comercial)
        cambios = {
            'partner_id': self.contacto.id, 'event_date': date(2027, 2, 21),
            'rental_start_date': ANTES, 'rental_return_date': DESPUES,
            'warehouse_id': self.almacen_b.id, 'partner_shipping_id': self.contacto.id,
            'company_id': self.company_b.id}
        for campo, valor in cambios.items():
            with self.subTest(campo=campo), self.assertRaisesRegex(UserError, 'viene del'):
                ampliacion.write({campo: valor})

    def test_confirmar_desalineada(self):
        ampliacion = self._ampliacion(self.principal, confirmar=False)
        # La guarda de AC14 vale para todos (también el __system__): se descuadra por SQL.
        self.env.cr.execute("UPDATE sale_order SET event_date = %s WHERE id = %s",
                            (date(2027, 2, 21), ampliacion.id))
        ampliacion.invalidate_recordset(['event_date'])
        with self.assertRaisesRegex(UserError, ampliacion._fields['event_date'].string):
            ampliacion.with_user(self.user_comercial).action_confirm()

    def test_confirmar_con_principal_sin_confirmar(self):
        ampliacion = self._ampliacion(self.principal, confirmar=False)
        self.principal.with_context(disable_cancel_warning=True).action_cancel()
        with self.assertRaises(UserError):
            ampliacion.with_user(self.user_comercial).action_confirm()

    def test_principal_con_ampliacion_confirmada(self):
        """AC15: ni cabecera (ni desbloqueado) ni cancelar."""
        ampliacion = self._ampliacion(self.principal)
        with freeze_time(ANTES):
            principal = self.principal.with_user(self.user_comercial)
            with self.assertRaisesRegex(UserError, ampliacion.name):
                principal.write({'event_date': date(2027, 2, 21)})
            with self.assertRaisesRegex(UserError, ampliacion.name):
                principal._action_cancel()
        with freeze_time(DENTRO):
            self.principal.with_user(self.user_resp_ventas)._enteza_desbloquear('Motivo')
            with self.assertRaisesRegex(UserError, ampliacion.name):
                self.principal.with_user(self.user_comercial).write(
                    {'event_date': date(2027, 2, 21)})

    def test_propagacion_a_presupuestos(self):
        """AC15: con ampliaciones en presupuesto, la cabecera se propaga."""
        ampliacion = self._ampliacion(self.principal, confirmar=False)
        with freeze_time(ANTES):
            self.principal.with_user(self.user_comercial).write({
                'event_date': date(2027, 2, 21), 'partner_shipping_id': self.contacto.id})
        self.assertEqual(ampliacion.event_date, date(2027, 2, 21))
        self.assertEqual(ampliacion.partner_shipping_id, self.contacto)

    def test_restriccion_del_enlace(self):
        """AC16."""
        SaleOrder = self.env['sale.order'].with_context(in_rental_app=True)
        ampliacion = self._ampliacion(self.principal)
        presupuesto = self._alquiler(confirmar=False)
        malos = [
            (self.cliente, ampliacion),                 # una ampliación
            (self.cliente, presupuesto),                # sin confirmar
            (self.otro_cliente, self._alquiler()),      # otro cliente
        ]
        for partner, principal in malos:
            with self.assertRaises(ValidationError):
                SaleOrder.create({'partner_id': partner.id,
                                  'enteza_pedido_principal_id': principal.id})
        with self.assertRaises(ValidationError):
            presupuesto.write({'enteza_pedido_principal_id': presupuesto.id})
        # Tiene ampliaciones; como está confirmado, la guarda de `write` salta antes.
        with self.assertRaises(UserError):  # ValidationError también es UserError
            self.principal.write({'enteza_pedido_principal_id': self._alquiler().id})
        SaleOrder.create({'partner_id': self.contacto.id,  # mismo cliente comercial
                          'enteza_pedido_principal_id': self.principal.id})

    def test_otra_compania(self):
        principal_b = self._alquiler(company_id=self.company_b.id,
                                     warehouse_id=self.almacen_b.id)
        with self.assertRaises(ValidationError):
            self.env['sale.order'].create({
                'partner_id': self.cliente.id, 'company_id': self.company.id,
                'enteza_pedido_principal_id': principal_b.id})

    def test_enlace_fijo_tras_confirmar(self):
        ampliacion = self._ampliacion(self.principal)
        with self.assertRaisesRegex(UserError, 'confirmado'):
            ampliacion.write({'enteza_pedido_principal_id': self._alquiler().id})

    def test_duplicar(self):
        ampliacion = self._ampliacion(self.principal)
        self.assertFalse(ampliacion.copy().enteza_pedido_principal_id)
        with freeze_time(DENTRO):
            self.principal.with_user(self.user_resp_ventas)._enteza_desbloquear('Motivo')
            copia = self.principal.copy()
            self.assertFalse(copia.enteza_desbloqueado)
            self.assertEqual(copia.state, 'draft')
            self.assertEqual(self._estado(copia), 'no_aplica')

    def test_sin_albaranes_de_alquiler(self):
        """AC24: estado actual de `enteza`: ni referencias ni albaranes."""
        self._activar_albaranes(False)
        Picking = self.env['stock.picking']
        antes = Picking.search_count([])
        principal = self._alquiler()
        ampliacion = self._ampliacion(principal)
        self.assertFalse(principal.stock_reference_ids)
        self.assertFalse(ampliacion.stock_reference_ids)
        self.assertEqual(Picking.search_count([]), antes)
        with freeze_time(DENTRO), self.assertRaises(UserError):
            principal.order_line.with_user(self.user_comercial).write({'product_uom_qty': 1})
