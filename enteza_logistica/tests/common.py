"""Escenario común de las pruebas de enteza_logistica (escritas, NO ejecutadas)."""
from datetime import datetime, timedelta

import pytz

from odoo import Command, fields
from odoo.tests import TransactionCase

TZ = pytz.timezone('Europe/Madrid')


def local_a_utc(anio, mes, dia, hora=0, minuto=0):
    """Hora local de Madrid -> datetime UTC naive (como guarda Odoo)."""
    local = TZ.localize(datetime(anio, mes, dia, hora, minuto))
    return local.astimezone(pytz.utc).replace(tzinfo=None)


def utc_a_local(fecha):
    return pytz.utc.localize(fecha).astimezone(TZ).replace(tzinfo=None)


class LogisticaCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.company = cls.env.company
        cls.company.partner_id.tz = 'Europe/Madrid'
        cls.company.write({'enteza_dia_liberacion': '2', 'enteza_hora_liberacion': 0.0})
        cls.company_b = cls.env['res.company'].create({'name': 'Stileum Test'})
        cls.almacen = cls.env['stock.warehouse'].search(
            [('company_id', '=', cls.company.id)], limit=1)
        cls.almacen_b = cls.env['stock.warehouse'].search(
            [('company_id', '=', cls.company_b.id)], limit=1)

        Nave = cls.env['enteza.logistica.nave']
        cls.nave = Nave.create({
            'name': 'Sillas y mesas', 'codigo': 'SIL', 'warehouse_id': cls.almacen.id})
        cls.nave_defecto = Nave.create({
            'name': 'Principal', 'codigo': 'PRI', 'warehouse_id': cls.almacen.id,
            'por_defecto': True})
        cls.nave_b = Nave.create({
            'name': 'Jerez', 'codigo': 'JER', 'warehouse_id': cls.almacen_b.id,
            'por_defecto': True})

        Categ = cls.env['product.category']
        cls.categ_lavado = Categ.create({
            'name': 'Vajilla (test)', 'enteza_nave_id': cls.nave.id,
            'enteza_lavado_tipo': 'lavado', 'enteza_horas_minimas': 24.0})
        cls.categ_ninguno = Categ.create({
            'name': 'Sillas (test)', 'enteza_nave_id': cls.nave.id,
            'enteza_lavado_tipo': 'ninguno'})
        cls.categ_sin_config = Categ.create({'name': 'Sin configurar (test)'})

        cls.unidad = cls.env.ref('uom.product_uom_unit')
        cls.producto = cls._producto('Copa (test)', cls.categ_lavado)
        cls.producto_ninguno = cls._producto('Silla (test)', cls.categ_ninguno)
        cls.cliente = cls.env['res.partner'].create({'name': 'Cliente Test'})

        group_user = cls.env.ref('base.group_user')
        cls.g_puesto = cls.env.ref('enteza_logistica.group_logistica_puesto')
        cls.g_responsable = cls.env.ref('enteza_logistica.group_logistica_responsable')
        cls.user_puesto = cls._usuario('puesto', [group_user, cls.g_puesto])
        cls.user_responsable = cls._usuario('responsable', [group_user, cls.g_responsable])
        cls.user_comercial = cls._usuario('comercial', [
            group_user, cls.env.ref('sales_team.group_sale_salesman_all_leads')])
        cls.user_stileum = cls._usuario(
            'stileum', [group_user, cls.g_puesto], company=cls.company_b)

    # ---------------------------------------------------------------- fábricas
    @classmethod
    def _producto(cls, nombre, categoria, uom=None):
        return cls.env['product.product'].create({
            'name': nombre, 'type': 'consu', 'is_storable': True, 'rent_ok': True,
            'categ_id': categoria.id, 'uom_id': (uom or cls.unidad).id,
            'company_id': False})

    @classmethod
    def _usuario(cls, login, grupos, company=None):
        company = company or cls.company
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': login, 'login': 'enteza_log_%s' % login,
            'company_id': company.id, 'company_ids': [Command.set(company.ids)],
            'group_ids': [Command.set([g.id for g in grupos])]})

    def _dar_stock(self, cantidad, producto=None, almacen=None):
        almacen = almacen or self.almacen
        quant = self.env['stock.quant'].with_company(almacen.company_id).create({
            'product_id': (producto or self.producto).id,
            'inventory_quantity': cantidad,
            'location_id': almacen.lot_stock_id.id})
        quant.action_apply_inventory()

    def _pedido(self, cantidad, desde, hasta, producto=None, confirmar=True):
        pedido = self.env['sale.order'].with_context(in_rental_app=True).create({
            'partner_id': self.cliente.id,
            'rental_start_date': desde,
            'rental_return_date': hasta,
            # rental_custom no deja confirmar un alquiler sin fecha de evento
            'event_date': fields.Date.to_date(desde),
            'order_line': [Command.create({
                'product_id': (producto or self.producto).id,
                'product_uom_qty': cantidad})]})
        if confirmar:
            pedido.action_confirm()
        return pedido

    def _lavado(self, linea, cantidad, devolucion, liberacion, estado='abierto', **extra):
        """Registro fabricado directamente (en `sudo`, como la división de «Liberar parte»)."""
        vals = {
            'company_id': linea.order_id.company_id.id,
            'warehouse_id': linea.order_id.warehouse_id.id,
            'sale_line_id': linea.id,
            'product_id': linea.product_id.id,
            'nave_id': self.nave.id,
            'tipo_lavado': 'lavado',
            'cantidad': cantidad,
            'fecha_devolucion': devolucion,
            'fecha_liberacion_original': liberacion,
            'fecha_liberacion': liberacion,
            'estado': estado}
        vals.update(extra)
        # sudo: fabricación de datos de prueba, como la división de «Liberar parte»
        return self.env['enteza.logistica.lavado'].sudo().create(vals)

    def _activar_albaranes(self, activo=True):
        grupo = self.env.ref('sale_stock_renting.group_rental_stock_picking')
        if not activo:
            # Con «Traslado de alquiler» encendido en Ajustes lo hereda todo usuario interno:
            # quitárselo a cada uno no lo apaga.
            # sudo: preparar el escenario de la prueba
            self.env.ref('base.group_user').sudo().write(
                {'implied_ids': [Command.unlink(grupo.id)]})
        usuarios = self.env.user | self.user_puesto | self.user_responsable
        for user in usuarios:
            # sudo: preparar el escenario de la prueba
            user.sudo().write({'group_ids': [Command.link(grupo.id) if activo
                                             else Command.unlink(grupo.id)]})

    @staticmethod
    def _ahora_mas(**delta):
        return fields.Datetime.now() + timedelta(**delta)
