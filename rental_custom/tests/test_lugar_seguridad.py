"""Spec 014: menús, permisos, portal y tipos (AC4-AC6 y AC10)."""
from lxml import etree

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common_lugar import LugarCommon


@tagged('post_install', '-at_install', 'enteza_014')
class TestLugarSeguridad(LugarCommon):

    def test_ac4_menu_busqueda_y_pedidos(self):
        menu = self.env.ref('rental_custom.menu_enteza_lugares')
        self.assertEqual(menu.parent_id, self.env.ref('sale_renting.rental_menu_root'))
        self.assertEqual(menu.action.res_model, 'enteza.lugar')
        lugar = self._lugar('Cortijo Buscado (test)', localidad='Arcos de prueba')
        for texto in ('Cortijo Buscado', 'Arcos de prueba'):
            self.assertIn(lugar.id, [r[0] for r in self.env['enteza.lugar'].name_search(texto)])
        arch = etree.fromstring(self.env.ref('rental_custom.view_enteza_lugar_search').arch)
        nombre = arch.xpath("//field[@name='name']")[0].get('filter_domain')
        self.assertIn('localidad', nombre)
        dominios = ' '.join(f.get('domain') or '' for f in arch.xpath('//filter'))
        for vehiculo in ('trailer', 'camion_rigido', 'furgon_grande', 'furgoneta',
                         'sin_definir'):
            self.assertIn("'%s'" % vehiculo, dominios)

        propio = self._alquiler(enteza_lugar_id=lugar.id, user_id=self.comercial.id)
        self._alquiler(enteza_lugar_id=lugar.id, user_id=self.comercial2.id)
        self._alquiler(self.company_b, enteza_lugar_id=lugar.id, user_id=self.comercial2.id)
        visto = lugar.with_user(self.comercial).with_context(
            allowed_company_ids=self.todas.ids)
        accion = visto.action_ver_pedidos()
        pedidos = self.env['sale.order'].with_user(self.comercial).with_context(
            allowed_company_ids=self.todas.ids).search(accion['domain'])
        self.assertEqual(pedidos, propio)
        self.assertEqual(visto.pedido_count, 1)
        self.assertEqual(accion['res_model'], 'sale.order')
        self.assertTrue(accion['context']['in_rental_app'])

    def test_ac5_permisos(self):
        lugar = self._lugar('Permisos (test)')
        tipo = self.env['enteza.tipo.evento'].create({'name': 'Permisos (test)'})
        self.assertEqual(lugar.with_user(self.interno).name, 'Permisos (test)')
        self.assertEqual(tipo.with_user(self.interno).name, 'Permisos (test)')
        Interno = self.env['enteza.lugar'].with_user(self.interno)
        with self.assertRaises(AccessError):
            Interno.create({'name': 'No'})
        with self.assertRaises(AccessError):
            lugar.with_user(self.interno).write({'metre': 'No'})

        Lugar = self.env['enteza.lugar'].with_user(self.comercial)
        nuevo = Lugar.create({'name': 'Del comercial (test)'})
        nuevo.write({'metre': 'Sí'})
        with self.assertRaises(AccessError):
            nuevo.write({'active': False})
        with self.assertRaises(AccessError):
            nuevo.action_archive()
        with self.assertRaises(AccessError):
            Lugar.create({'name': 'Archivado (test)', 'active': False})
        with self.assertRaises(AccessError):
            Lugar.with_context(default_active=False).create({'name': 'Archivado 2 (test)'})
        with self.assertRaises(AccessError):
            nuevo.unlink()
        lugar.active = False
        with self.assertRaises(AccessError):
            lugar.with_user(self.comercial).write({'active': True})
        with self.assertRaises(AccessError):
            lugar.with_user(self.comercial).action_unarchive()

        jefe = lugar.with_user(self.responsable)
        jefe.action_unarchive()
        self.assertTrue(lugar.active)
        jefe.action_archive()
        self.assertFalse(lugar.active)
        jefe.unlink()

        usado = self._lugar('Usado (test)')
        tipo_usado = self.env['enteza.tipo.evento'].create({'name': 'Usado (test)'})
        pedido = self._alquiler(self.company_b, enteza_lugar_id=usado.id,
                                enteza_tipo_evento_id=tipo_usado.id)
        pedido.with_context(disable_cancel_warning=True).action_cancel()
        for registro in (usado, tipo_usado):
            with self.assertRaises(UserError):
                registro.with_user(self.responsable).unlink()

    def test_ac6_portal(self):
        portal = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'portal', 'login': 'enteza_014_portal', 'partner_id': self.cliente.id,
            'group_ids': [Command.set([self.env.ref('base.group_portal').id])]})
        lugar = self._lugar_completo()
        pedido = self._alquiler(enteza_lugar_id=lugar.id, confirmar=True,
                                enteza_tipo_evento_id=self.tipo_boda.id,
                                enteza_hora_entrega='09:00')
        for modelo, registro in (('enteza.lugar', lugar),
                                 ('enteza.tipo.evento', self.tipo_boda)):
            with self.assertRaises(AccessError):
                self.env[modelo].with_user(portal).browse(registro.id).read(['name'])
        visto = pedido.with_user(portal)
        ocultos = [c for c in (
            'enteza_lugar_id', 'enteza_tipo_evento_id', 'enteza_lugar_resumen',
            'enteza_avisos_evento', 'enteza_lugar_evento', 'event_calendar_label',
            'enteza_principal_lugar_id', 'enteza_principal_tipo_evento_id',
        ) if c in pedido._fields]  # los dos últimos módulos pueden no estar instalados
        visibles = visto.fields_get()
        for campo in ocultos:
            with self.subTest(campo=campo):
                self.assertNotIn(campo, visibles)
                with self.assertRaises(AccessError):
                    visto.read([campo])
        self._comprobar_lectura_portal(visto)

    def _comprobar_lectura_portal(self, visto):
        """Ni de golpe ni campo a campo obtiene el portal datos del lugar.

        Leer sin indicar campos falla en Odoo estándar (`sale_pdf_quote_builder`,
        `spreadsheet_sale_management`, `mail`… no restringen campos que el portal no puede
        leer), así que se admite el error: no devuelve nada.
        """
        try:
            datos = visto.read()[0]
        except AccessError:
            datos = {}
        for campo in visto.fields_get():
            try:
                datos[campo] = visto.read([campo])[0][campo]
            except AccessError:
                continue
        # sudo: valor de referencia para comparar lo que lee el portal
        self.assertEqual(datos['name'], visto.sudo().name)
        self.assertEqual(datos['enteza_hora_entrega'], '09:00')
        texto = str(datos)
        for secreto in ('Ana Contacto', 'Luis Metre', '956000111', '600999888',
                        'Puerta trasera'):
            self.assertNotIn(secreto, texto)

    def test_ac10_tipos(self):
        for xmlid, nombre in (('boda', 'Boda'), ('comunion', 'Comunión'),
                              ('bautizo', 'Bautizo'), ('empresa', 'Empresa')):
            tipo = self.env.ref('rental_custom.tipo_evento_' + xmlid)
            self.assertTrue(tipo.exists(), nombre)
            # noupdate: actualizar no deshace un cambio de nombre ni un archivado.
            dato = self.env['ir.model.data'].search([
                ('module', '=', 'rental_custom'), ('name', '=', 'tipo_evento_' + xmlid)])
            self.assertTrue(dato.noupdate)
        Jefe = self.env['enteza.tipo.evento'].with_user(self.responsable)
        nuevo = Jefe.create({'name': 'Congreso (test)'})
        nuevo.name = 'Convención (test)'
        nuevo.action_archive()
        self.assertFalse(nuevo.active)
        Comercial = self.env['enteza.tipo.evento'].with_user(self.comercial)
        boda = self.tipo_boda.with_user(self.comercial)
        with self.assertRaises(AccessError):
            Comercial.create({'name': 'No'})
        with self.assertRaises(AccessError):
            boda.write({'name': 'No'})
        with self.assertRaises(AccessError):
            boda.action_archive()
        with self.assertRaises(AccessError):
            boda.unlink()
        pedido = self._alquiler(user_id=self.comercial.id)
        pedido.with_user(self.comercial).enteza_tipo_evento_id = boda
        self.assertEqual(pedido.enteza_tipo_evento_id, self.tipo_boda)
