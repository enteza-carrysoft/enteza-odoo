"""Escenario común de las pruebas del asistente de boda (test-plan, «Datos de prueba»).

Las pruebas crean sus propios artículos y no dependen del catálogo. Se ejecutan en la copia de
pruebas, que sí tiene el catálogo real: por eso las comprobaciones sobre listas largas (manteles
de 360X360) miran que estén o no estén los artículos de prueba, y las de orden y de igualdad
exacta usan una medida que no existe en el catálogo (999X999).
"""
from datetime import timedelta

from odoo import Command, fields
from odoo.tests import TransactionCase


class AsistenteBodaCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.company_a = cls.env.company
        cls.company_b = cls.env['res.company'].create({'name': 'Stileum Test'})
        Almacen = cls.env['stock.warehouse']
        cls.wh_a = Almacen.search([('company_id', '=', cls.company_a.id)], limit=1)
        cls.wh_b = Almacen.search([('company_id', '=', cls.company_b.id)], limit=1)
        cls.unidad = cls.env.ref('uom.product_uom_unit')
        cls.caja_25 = cls.env['uom.uom'].create({
            'name': 'Caja 25 (test)', 'relative_uom_id': cls.unidad.id, 'relative_factor': 25})

        p = cls._articulo
        cls.mesa = p('T2552', 'MESA 180Ø TEST')
        cls.muleton = p('T4008', 'MULETON 200-180Ø ELASTICO TEST')
        cls.silla_bambu_p = p('T4181', 'SILLA BAMBU TEST')
        cls.silla_colonial_p = p('T4508', 'SILLA COLONIAL OSCURA TEST')
        cls.cojin = p('T4608', 'COJIN BAMBU/FORJA BEIGE TEST')
        cls.mantel_paris = p('T4039', 'MANTEL BEIGE 3,60X3,60 PARIS')
        cls.mantel_gris = p('T4607', 'MANTEL GRIS 360X360 ESTEPA')
        cls.mantel_velador = p('T3986', 'MANTEL BEIGE 121X61 PUNTO GORDO')
        cls.servilleta_naval = p('T4355', 'SERVILLETA BEIGE 60X60 LINO NAVAL')
        cls.servilleta_estepa = p('T2630', 'SERVILLETA GRIS ESTEPA')
        cls.plato = p('T4457', 'PLATO LLANO MONASTERIO 27Ø TEST')
        cls.copa = p('T3860', 'COPA DUCADO 44 CL TEST', envase=True)
        cls.vaso = p('T2626', 'VASO MACETA MAXI TEST', envase=True)
        cls.plaza = cls.env['product.product'].create({
            'name': 'PRECIO POR PLAZA TEST', 'default_code': 'T3542', 'type': 'service',
            'rent_ok': True, 'uom_id': cls.unidad.id})

        cls.formato = cls.env['enteza.boda.formato.mesa'].create({
            'name': '180Ø test', 'product_id': cls.mesa.id, 'uso': 'banquete', 'comensales': 10,
            'medida_ids': [Command.create({'medida': '360X360', 'factor': 1.0})],
            'muleton_ids': [Command.create({'product_id': cls.muleton.id})]})
        Silla = cls.env['enteza.boda.silla']
        cls.silla_bambu = Silla.create({
            'product_id': cls.silla_bambu_p.id,
            'cojin_ids': [Command.create({'product_id': cls.cojin.id})]})
        cls.silla_colonial = Silla.create({'product_id': cls.silla_colonial_p.id})

        Ajustes = cls.env['enteza.boda.ajustes']
        cls.ajustes_a = Ajustes.search([('company_id', '=', cls.company_a.id)])
        valores = {'producto_plaza_id': cls.plaza.id, 'servilleta_defecto_id':
                   cls.servilleta_naval.id, 'plazas_por_camarero': 10, 'margen_defecto': '10'}
        if cls.ajustes_a:
            cls.ajustes_a.write(valores)
        else:
            cls.ajustes_a = Ajustes.create(dict(valores, company_id=cls.company_a.id))
        cls.ajustes_b = Ajustes.create(dict(valores, company_id=cls.company_b.id))

        cls.cliente = cls.env['res.partner'].create({'name': 'Catering Test', 'is_company': True})
        cls.cliente.with_company(cls.company_a).enteza_precio_plaza = 16.5
        cls.cliente.with_company(cls.company_b).enteza_precio_plaza = 12.0
        cls.evento = fields.Date.today() + timedelta(days=60)

    @classmethod
    def _articulo(cls, codigo, nombre, envase=False, **extra):
        vals = {'name': nombre, 'default_code': codigo, 'type': 'consu', 'is_storable': True,
                'rent_ok': True, 'uom_id': cls.unidad.id, 'company_id': False}
        if envase:
            vals['uom_ids'] = [Command.set(cls.caja_25.ids)]
        vals.update(extra)
        return cls.env['product.product'].create(vals)

    def _pedido(self, company=None, lineas=None, **vals):
        company = company or self.company_a
        valores = {
            'partner_id': self.cliente.id, 'company_id': company.id,
            'event_date': self.evento,
            'rental_start_date': fields.Datetime.to_datetime(self.evento - timedelta(days=1)),
            'rental_return_date': fields.Datetime.to_datetime(self.evento + timedelta(days=1)),
            'order_line': [Command.create({'product_id': producto.id, 'product_uom_qty': qty})
                           for producto, qty in (lineas or [])]}
        valores.update(vals)
        return self.env['sale.order'].with_company(company).with_context(
            in_rental_app=True).create(valores)

    def _asistente(self, pedido=None):
        pedido = pedido or self._pedido()
        accion = pedido.action_enteza_asistente_boda()
        return self.env['enteza.boda.asistente'].browse(accion['res_id'])
