"""Casos límite del §12 del PRP que no caen en ningún otro fichero."""

from datetime import timedelta

from odoo import Command
from odoo.exceptions import UserError
from odoo.fields import Datetime
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestCasosLimite(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Aprobar y devolver exigen ser responsable, también al usuario de sistema.
        cls.env.user.group_ids += cls.env.ref(
            'enteza_prestamo_intercompania.group_prestamo_responsable')
        # La base puede traer préstamos reales: no son de estas pruebas.
        cls.previos = cls.env['enteza.stock.loan'].search([])

        cls.propia = cls.env.company
        cls.otra = cls.env['res.company'].create({'name': 'Prestamista Test'})
        cls.almacen = cls.env['stock.warehouse'].search(
            [('company_id', '=', cls.propia.id)], limit=1,
        )
        cls.almacen_otra = cls.env['stock.warehouse'].search(
            [('company_id', '=', cls.otra.id)], limit=1,
        )
        cls.producto = cls.env['product.product'].create({
            'name': 'Vaso maceta (test)',
            'uom_id': cls.env.ref('uom.product_uom_unit').id,
            'rent_ok': True, 'is_storable': True, 'company_id': False,
        })
        cls.cliente = cls.env['res.partner'].create({'name': 'Cliente Test'})
        cls.desde = Datetime.now() + timedelta(days=10)
        cls.hasta = Datetime.now() + timedelta(days=12)

    def _prestamos(self):
        return self.env['enteza.stock.loan'].search([('id', 'not in', self.previos.ids)])

    def _dar_stock(self, cantidad, almacen):
        quant = self.env['stock.quant'].with_company(almacen.company_id).create({
            'product_id': self.producto.id,
            'inventory_quantity': cantidad,
            'location_id': almacen.lot_stock_id.id,
        })
        quant.action_apply_inventory()

    def _confirmar_con_prestamo(self, cantidad=95):
        pedido = self.env['sale.order'].with_context(in_rental_app=True).create({
            'partner_id': self.cliente.id,
            'rental_start_date': self.desde,
            'event_date': self.desde.date(),
            'rental_return_date': self.hasta,
            'order_line': [Command.create({
                'product_id': self.producto.id, 'product_uom_qty': cantidad,
            })],
        })
        accion = pedido.action_confirm()
        self.env['enteza.prestamo.confirm'].browse(accion['res_id']).action_confirmar()
        return pedido

    def _validar(self, albaran):
        for movimiento in albaran.move_ids:
            movimiento.quantity = movimiento.product_uom_qty
        albaran.move_ids.picked = True
        albaran._action_done()

    # ------------------------------------------------------------------
    # Caso 2: cambio de fechas de un pedido confirmado
    # ------------------------------------------------------------------

    def test_cambiar_fechas_con_el_prestamo_reservado_mueve_la_reserva(self):
        self._dar_stock(80, self.almacen)
        self._dar_stock(100, self.almacen_otra)
        pedido = self._confirmar_con_prestamo()
        prestamo = self._prestamos()
        nuevo_inicio = self.desde + timedelta(days=5)

        pedido.order_line.write({
            'start_date': nuevo_inicio,
            'return_date': self.hasta + timedelta(days=5),
        })

        self.assertEqual(prestamo.line_ids.date_from, nuevo_inicio)
        self.assertEqual(
            prestamo.date_transfer,
            self.env['enteza.stock.loan']._fecha_traslado_de(nuevo_inicio, self.otra),
        )

    def test_cambiar_fechas_con_el_prestamo_aprobado_pide_revision(self):
        """Hay un viaje programado y puede haber albaranes impresos: no se toca solo."""
        self._dar_stock(80, self.almacen)
        self._dar_stock(100, self.almacen_otra)
        pedido = self._confirmar_con_prestamo()
        prestamo = self._prestamos()
        prestamo.action_aprobar()
        fecha_original = prestamo.date_transfer

        pedido.order_line.write({'start_date': self.desde + timedelta(days=5)})

        self.assertTrue(prestamo.revision_pendiente)
        self.assertEqual(prestamo.date_transfer, fecha_original, 'No se mueve solo')

    # ------------------------------------------------------------------
    # Caso 3: material que no vuelve
    # ------------------------------------------------------------------

    def test_cerrar_con_diferencia_deja_rastro(self):
        self._dar_stock(80, self.almacen)
        self._dar_stock(100, self.almacen_otra)
        self._confirmar_con_prestamo()
        prestamo = self._prestamos()
        prestamo.action_aprobar()
        self._validar(prestamo.picking_out_id)
        self._validar(prestamo.picking_in_id)

        prestamo.action_cerrar_con_diferencia()

        self.assertEqual(prestamo.state, 'returned')
        self.assertTrue(prestamo.revision_pendiente)
        self.assertIn('15', prestamo.revision_motivo)
        self.assertTrue(prestamo.notes, 'Tiene que quedar anotado quién lo decidió')

    def test_no_se_cierra_con_diferencia_lo_que_no_ha_salido(self):
        self._dar_stock(80, self.almacen)
        self._dar_stock(100, self.almacen_otra)
        self._confirmar_con_prestamo()
        prestamo = self._prestamos()

        with self.assertRaises(UserError):
            prestamo.action_cerrar_con_diferencia()

    # ------------------------------------------------------------------
    # Caso 12: reserva huérfana
    # ------------------------------------------------------------------

    def test_el_analisis_detecta_una_reserva_huerfana(self):
        """Si la liberación al cancelar fallara, el material se quedaría inmovilizado.

        No se libera automáticamente: se marca. Deshacer una reserva por si acaso es peor
        que enseñarla.
        """
        self._dar_stock(80, self.almacen)
        self._dar_stock(100, self.almacen_otra)
        pedido = self._confirmar_con_prestamo()
        prestamo = self._prestamos()

        # Se escribe el estado directamente para saltarse `_action_cancel` y su liberación:
        # simula justo el fallo que esta red tiene que recoger.
        pedido.write({'state': 'cancel'})
        self.assertTrue(prestamo.line_ids, 'La reserva sigue ahí')

        self.env['enteza.stock.deficit']._marcar_reservas_huerfanas()

        self.assertTrue(prestamo.revision_pendiente)

    # ------------------------------------------------------------------
    # Caso 8: fechas con hora
    # ------------------------------------------------------------------

    def test_la_fecha_de_traslado_usa_la_zona_del_usuario(self):
        """Un alquiler que empieza de madrugada no puede adelantar el traslado un día.

        Los `Datetime` de Odoo son UTC: en España, las 00:30 del sábado están guardadas como
        las 22:30 del viernes. Quedarse con la fecha en crudo (viernes) contaría el día de la
        semana desde el día equivocado.

        El 15/08/2026 es sábado. Configurando el traslado en VIERNES —el mismo día de la
        semana que la fecha en crudo sin convertir, 14/08— se distingue el fallo: si el
        cálculo usara el UTC en bruto, la línea vería el viernes como «el mismo día» y
        saltaría a la semana anterior (07/08); convertido a Madrid, el sábado 15 cae después
        del viernes 14, así que el traslado es el 14, no el 07.
        """
        Prestamo = self.env['enteza.stock.loan']
        madrugada = Datetime.to_datetime('2026-08-14 22:30:00')  # 15/08 00:30 en Madrid
        self.propia.enteza_dia_traslado_semana = '4'  # viernes

        fecha = Prestamo.with_context(tz='Europe/Madrid')._fecha_traslado_de(
            madrugada, self.propia,
        )

        self.assertEqual(str(fecha), '2026-08-14', 'El viernes antes del sábado 15, en Madrid')

    def test_el_mismo_dia_de_la_semana_salta_a_la_anterior(self):
        """El evento cae justo en el día configurado: no es "antes", va a la semana anterior."""
        Prestamo = self.env['enteza.stock.loan']
        # 15/08/2026 es sábado (weekday 5).
        evento = Datetime.to_datetime('2026-08-15 10:00:00')
        self.propia.enteza_dia_traslado_semana = '5'  # sábado, el mismo día del evento

        fecha = Prestamo._fecha_traslado_de(evento, self.propia)

        self.assertEqual(str(fecha), '2026-08-08', 'El sábado de la semana anterior')

    def test_sin_configurar_usa_el_valor_por_defecto(self):
        """Una compañía sin día elegido no rompe el cálculo: cae en el valor por defecto."""
        Prestamo = self.env['enteza.stock.loan']
        # 15/08/2026 es sábado (weekday 5); el defecto es miércoles (weekday 2).
        evento = Datetime.to_datetime('2026-08-15 10:00:00')
        self.propia.enteza_dia_traslado_semana = False

        fecha = Prestamo._fecha_traslado_de(evento, self.propia)

        self.assertEqual(str(fecha), '2026-08-12')
