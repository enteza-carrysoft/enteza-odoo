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

        # La copia de pruebas trae la configuración sembrada: se archiva dentro de la
        # transacción de la prueba para que solo cuente la de aquí.
        for modelo in ('enteza.boda.formato.mesa', 'enteza.boda.regla', 'enteza.boda.silla',
                       'enteza.boda.coleccion'):
            cls.env[modelo].search([]).write({'active': False})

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

        Coleccion = cls.env['enteza.boda.coleccion']
        cls.monasterio = Coleccion.create({
            'name': 'Monasterio test', 'tipo': 'vajilla',
            'pieza_ids': [Command.create({'pieza': 'llano', 'product_id': cls.plato.id})]})
        cls.ducado = Coleccion.create({
            'name': 'Ducado test', 'tipo': 'cristaleria',
            'pieza_ids': [Command.create({'pieza': 'copa_tinto', 'product_id': cls.copa.id})]})
        Regla = cls.env['enteza.boda.regla']
        cls.regla_vaso = Regla.create({
            'momento': 'barra', 'destino': 'producto', 'product_id': cls.vaso.id,
            'base': 'plaza', 'factor': 4.65, 'factor_duracion': True})
        cls.regla_llano = Regla.create({
            'momento': 'banquete', 'destino': 'pieza', 'pieza': 'llano', 'base': 'plato',
            'factor': 1.0, 'aplica_margen': True})
        cls.regla_tinto = Regla.create({
            'momento': 'banquete', 'condicion': 'copa_tinto', 'destino': 'pieza',
            'pieza': 'copa_tinto', 'base': 'plaza', 'factor': 1.0, 'aplica_margen': True})

        Ajustes = cls.env['enteza.boda.ajustes']
        cls.ajustes_a = Ajustes.search([('company_id', '=', cls.company_a.id)])
        valores = {'producto_plaza_id': cls.plaza.id, 'servilleta_defecto_id':
                   cls.servilleta_naval.id, 'plazas_por_camarero': 10, 'margen_defecto': '10',
                   'servilleta_coctel_id': False, 'servilleta_coctel_factor': 1.0,
                   'duracion_corta': 0.7, 'duracion_larga': 1.3}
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

    def _confirmar(self, pedido):
        """Sin existencias, el módulo de préstamo abre su diálogo en vez de confirmar (y no
        da error): se da por aceptado, que es lo que haría el comercial."""
        pedido.with_context(enteza_prestamo_aceptado=True).action_confirm()
        self.assertEqual(pedido.state, 'sale')
        return pedido

    def _asistente(self, pedido=None):
        pedido = pedido or self._pedido()
        accion = pedido.action_enteza_asistente_boda()
        return self.env['enteza.boda.asistente'].browse(accion['res_id'])

    def _caso_ac10(self, pedido=None, **cambios):
        asistente = self._asistente(pedido)
        vals = {
            'plazas': 200, 'cobro': 'plaza', 'precio_plaza': 16.5, 'con_coctel': False,
            'con_banquete': True, 'con_barra': True, 'con_cafe': False, 'con_sala': False,
            'silla_id': self.silla_bambu.id, 'cojin_id': self.cojin.id,
            'servilleta_id': self.servilleta_naval.id, 'platos': '2', 'con_cuchara': False,
            'con_pescado': False, 'con_postre': False, 'con_pan': False,
            'vajilla_id': self.monasterio.id, 'cuberteria_id': False,
            'cristaleria_id': self.ducado.id, 'copa_agua': False, 'copa_tinto': True,
            'copa_blanco': False, 'copa_cava': False, 'duracion_barra': 'normal',
            'margen': '10', 'camareros': 20,
            'mesa_ids': [Command.create({
                'formato_id': self.formato.id, 'comensales': 10, 'plazas': 200,
                'mantel_id': self.mantel_paris.id, 'muleton_id': self.muleton.id})]}
        vals.update(cambios)
        asistente.write(vals)
        return asistente

    @staticmethod
    def _cantidades(asistente, momento=None):
        resultado = {}
        for linea in asistente.linea_ids:
            if momento in (None, linea.momento):
                resultado[linea.product_id] = resultado.get(linea.product_id, 0) + \
                    linea.product_uom_qty
        return resultado
