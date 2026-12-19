"""Escenario común de las pruebas del spec 010 (escritas, NO ejecutadas).

Semana de referencia (febrero de 2027, sin cambio de hora): evento el sábado 20, entrega el
sábado 20 a las 08:00, devolución el lunes 22 a las 20:00. Con martes 09:00 se congela el
martes 16 a las 09:00 locales. El entorno de las pruebas es el `__system__` (exento): los
bloqueos se prueban siempre con `with_user` de un usuario normal.
"""
from datetime import date

from odoo import Command

from .common import LogisticaCommon, local_a_utc

EVENTO = date(2027, 2, 20)
ENTREGA = local_a_utc(2027, 2, 20, 8)
DEVOLUCION = local_a_utc(2027, 2, 22, 20)
CONGELA = local_a_utc(2027, 2, 16, 9)
ANTES = local_a_utc(2027, 2, 15, 12)     # pendiente
DENTRO = local_a_utc(2027, 2, 17, 12)    # congelado
DESPUES = local_a_utc(2027, 2, 23, 12)   # terminado


class CongelacionCommon(LogisticaCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.write({
            'enteza_congelacion_activa': True,
            'enteza_congelacion_dia': '1',
            'enteza_congelacion_hora': 9.0})
        group_user = cls.env.ref('base.group_user')
        cls.g_ventas_todos = cls.env.ref('sales_team.group_sale_salesman_all_leads')
        cls.user_resp_ventas = cls._usuario(
            'resp_ventas', [group_user, cls.g_responsable, cls.g_ventas_todos])
        cls.user_resp_stileum = cls._usuario(
            'resp_stileum', [group_user, cls.g_responsable, cls.g_ventas_todos],
            company=cls.company_b)
        cls.user_admin_test = cls._usuario('admin_test', [
            group_user, cls.env.ref('base.group_system'),
            cls.env.ref('sales_team.group_sale_manager')])
        cls.contacto = cls.env['res.partner'].create({
            'name': 'Contacto Cliente Test', 'parent_id': cls.cliente.id, 'type': 'contact'})
        cls.otro_cliente = cls.env['res.partner'].create({'name': 'Otro Cliente Test'})

    def setUp(self):
        super().setUp()
        # Sin existencias, enteza_prestamo_intercompania no confirma: abre su asistente de
        # préstamo y el pedido se queda en presupuesto (visto al ejecutarlas, 2026-12-20).
        self._dar_stock(1000)

    @staticmethod
    def _estado(pedido):
        """Estado leído de nuevo: el campo no se almacena y depende del reloj, así que tras
        un `freeze_time` hay que sacarlo de la caché."""
        pedido.invalidate_recordset(['enteza_estado_congelacion', 'enteza_congelado'])
        return pedido.enteza_estado_congelacion

    def _alquiler(self, cantidad=10, confirmar=True, evento=EVENTO, desde=ENTREGA,
                  hasta=DEVOLUCION, partner=None, **extra):
        vals = {
            'partner_id': (partner or self.cliente).id,
            'rental_start_date': desde,
            'rental_return_date': hasta,
            'event_date': evento,
            'order_line': [Command.create({
                'product_id': self.producto.id, 'product_uom_qty': cantidad})],
        }
        vals.update(extra)
        pedido = self.env['sale.order'].with_context(in_rental_app=True).create(vals)
        if confirmar:
            pedido.action_confirm()
        return pedido

    def _ampliacion(self, principal, cantidad=5, confirmar=True, usuario=None):
        accion = principal.with_user(usuario or self.user_comercial
                                     ).action_enteza_crear_ampliacion()
        ampliacion = self.env['sale.order'].browse(accion['res_id'])
        if cantidad:
            # Como el formulario que abre el botón (contexto `in_rental_app`): sin él la línea
            # no es de alquiler y sale hacia Clientes (visto al ejecutarlas, 2026-12-20).
            ampliacion.with_context(in_rental_app=True).write({'order_line': [Command.create({
                'product_id': self.producto.id, 'product_uom_qty': cantidad})]})
        if confirmar:
            ampliacion.action_confirm()
        return ampliacion
