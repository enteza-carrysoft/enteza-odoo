"""Escenario común de las pruebas de la spec 014."""
from datetime import date, datetime

from odoo import Command
from odoo.tests import TransactionCase

EVENTO = date(2027, 6, 19)              # sábado
INICIO = datetime(2027, 6, 18, 8, 0)    # viernes en España
FIN = datetime(2027, 6, 21, 8, 0)
FORMULARIO = 'sale_renting.rental_order_primary_form_view'


class LugarCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.company_a = cls.env.company
        cls.company_b = cls.env['res.company'].create({'name': 'Stileum Lugares (test)'})
        cls.todas = cls.env['res.company'].search([])
        cls.interno = cls._usuario('interno', 'base.group_user')
        cls.comercial = cls._usuario('comercial', 'sales_team.group_sale_salesman')
        cls.comercial2 = cls._usuario('comercial2', 'sales_team.group_sale_salesman')
        cls.responsable = cls._usuario('responsable', 'sales_team.group_sale_manager')
        cls.cliente = cls.env['res.partner'].create({'name': 'Cliente Lugares (test)'})
        cls.otro_cliente = cls.env['res.partner'].create({'name': 'Otro cliente (test)'})
        cls.entrega = cls.env['res.partner'].create({
            'name': 'Entrega distinta (test)', 'type': 'delivery',
            'parent_id': cls.cliente.id})
        cls.servicio = cls.env['product.product'].create({
            'name': 'Porte (test)', 'type': 'service', 'rent_ok': True})
        cls.tipo_boda = cls.env.ref('rental_custom.tipo_evento_boda')

    @classmethod
    def _usuario(cls, nombre, grupo, companias=None):
        companias = companias or cls.todas
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': nombre, 'login': 'enteza_014_%s' % nombre,
            'company_id': cls.company_a.id, 'company_ids': [Command.set(companias.ids)],
            'group_ids': [Command.set([cls.env.ref(grupo).id])]})

    def _dar_inventario(self, usuario):
        """Grupo de Inventario de un comercial real: el formulario lee lotes de las líneas."""
        usuario.group_ids = [Command.link(self.env.ref('stock.group_stock_user').id)]

    def _lugar(self, nombre="Hacienda (test)", **extra):
        return self.env['enteza.lugar'].create(dict({'name': nombre}, **extra))

    def _lugar_completo(self, **extra):
        valores = {
            'localidad': 'Jerez', 'direccion': 'Camino Viejo 3', 'codigo_postal': '11400',
            'vehiculo_max': 'furgoneta', 'observaciones_acceso': 'Puerta trasera',
            'excepciones_horario': 'Lunes cerrado', 'entrega_desde': '10:00',
            'entrega_hasta': '13:00', 'recogida_desde': '16:00', 'recogida_hasta': '18:00',
            'contacto': 'Ana Contacto', 'metre': 'Luis Metre',
            'telefono_fijo': '956000111', 'telefono_movil': '600999888'}
        valores.update(extra)
        return self._lugar(**valores)

    def _alquiler(self, company=None, confirmar=False, lineas=True, **extra):
        company = company or self.company_a
        valores = {
            'partner_id': self.cliente.id, 'company_id': company.id,
            'event_date': EVENTO, 'rental_start_date': INICIO, 'rental_return_date': FIN}
        if lineas:
            valores['order_line'] = [Command.create({
                'product_id': self.servicio.id, 'product_uom_qty': 1})]
        valores.update(extra)
        pedido = self.env['sale.order'].with_company(company).with_context(
            in_rental_app=True).create(valores)
        if confirmar:
            pedido.action_confirm()
        return pedido
