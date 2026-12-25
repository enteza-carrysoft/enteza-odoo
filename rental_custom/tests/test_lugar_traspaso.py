"""Spec 014: traspaso de direcciones de entrega a lugares (AC17-AC19)."""
import base64
import csv
import io
from datetime import datetime

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common_lugar import LugarCommon


@tagged('post_install', '-at_install', 'enteza_014')
class TestLugarTraspaso(LugarCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Contacto = cls.env['res.partner']
        cls.cortijo = Contacto.create({
            'name': 'Cortijo A (test)', 'street': 'Carril 1', 'street2': 'Km 2',
            'zip': '11400', 'city': 'Jerez', 'phone': '+34 612 345 678',
            'email': 'a@example.com'})
        cls.salon = Contacto.create({
            'name': 'Salón B (test)', 'city': 'Jerez', 'phone': '956 111 222'})
        cls.sin_marcar = Contacto.create({'name': 'Casa particular (test)'})
        cls.solo_cancelada = Contacto.create({'name': 'Solo cancelada (test)'})

    def setUp(self):
        super().setUp()
        self.a1 = self._pedido(self.cortijo, confirmar=True)
        self.a2 = self._pedido(
            self.cortijo, company=self.company_b,
            rental_start_date=datetime(2020, 1, 1), rental_return_date=datetime(2020, 1, 3))
        self.b1 = self._pedido(self.salon)
        self.libre = self._pedido(self.sin_marcar)
        self.anulado = self._pedido(self.cortijo)
        self.solo_anulado = self._pedido(self.solo_cancelada)
        (self.anulado | self.solo_anulado).with_context(
            disable_cancel_warning=True).action_cancel()
        self.propio = self._pedido(self.cliente)
        self.ya = self._lugar('Ya puesto (test)')
        self.con_lugar = self._pedido(self.cortijo, enteza_lugar_id=self.ya.id)

    def _pedido(self, entrega, **extra):
        return self._alquiler(partner_shipping_id=entrega.id, **extra)

    def _traspaso(self):
        traspaso = self.env['enteza.lugar.traspaso'].with_user(self.responsable).create({})
        traspaso.action_simular()
        return traspaso

    def _linea(self, traspaso, contacto):
        return traspaso.linea_ids.filtered(lambda l: l.contacto_id == contacto)

    def _recuento(self):
        return (
            self.env['enteza.lugar'].with_context(active_test=False).search_count([]),
            self.env['res.partner'].with_context(active_test=False).search_count([]),
            self.env['sale.order'].search_count([('enteza_lugar_id', '!=', False)]))

    def _aplicar(self, *contactos):
        traspaso = self._traspaso()
        for contacto in contactos:
            self._linea(traspaso, contacto).es_lugar = True
        traspaso.action_aplicar()
        return traspaso

    def test_ac17_simulacion_y_permisos(self):
        existente = self._lugar('salón  b (test)', localidad='JEREZ')
        antes = self._recuento()
        entregas = [p.partner_shipping_id for p in (self.a1, self.b1, self.con_lugar)]
        traspaso = self._traspaso()
        self.assertEqual(self._recuento(), antes)
        self.assertEqual(
            [p.partner_shipping_id for p in (self.a1, self.b1, self.con_lugar)], entregas)
        cortijo = self._linea(traspaso, self.cortijo)
        self.assertEqual((cortijo.num_pedidos, cortijo.num_sin_lugar), (3, 2))
        self.assertEqual((cortijo.name, cortijo.localidad, cortijo.accion),
                         ('Cortijo A (test)', 'Jerez', 'crear'))
        self.assertFalse(cortijo.es_lugar)
        self.assertEqual(self._linea(traspaso, self.salon).accion, 'reutilizar')
        self.assertFalse(self._linea(traspaso, self.solo_cancelada))
        self.assertFalse(self._linea(traspaso, self.cliente))
        cortijo.write({'name': existente.name, 'localidad': 'jerez'})
        self.assertEqual(cortijo.accion, 'reutilizar')

        limitado = self._usuario(
            'una_compania', 'sales_team.group_sale_manager', self.company_a)
        for usuario in (self.comercial, limitado):
            with self.assertRaises(AccessError):
                self.env['enteza.lugar.traspaso'].with_user(usuario).create({})
            for metodo in ('action_simular', 'action_aplicar', 'action_deshacer'):
                with self.subTest(usuario=usuario.login, metodo=metodo), \
                        self.assertRaises(AccessError):
                    getattr(traspaso.with_user(usuario), metodo)()
        with self.assertRaises(AccessError):
            traspaso.write({'state': 'aplicado'})
        with self.assertRaises(AccessError):
            cortijo.write({'creado': True})

    def _comprobar_relacion(self, traspaso):
        """AC18: la relación descargable tiene una fila por pedido asignado."""
        texto = base64.b64decode(traspaso.csv_id.datas).decode('utf-8-sig')
        filas = list(csv.reader(io.StringIO(texto), delimiter=';'))[1:]
        self.assertEqual(sorted(f[0] for f in filas),
                         sorted((self.a1 | self.a2 | self.b1).mapped('name')))
        self.assertEqual(traspaso.action_descargar()['type'], 'ir.actions.act_url')

    def test_ac18_aplicar(self):
        existente = self._lugar('salón  b (test)', localidad='JEREZ', direccion='Original')
        traspaso = self._traspaso()
        lugares = self._recuento()[0]
        self._linea(traspaso, self.cortijo).es_lugar = True
        self._linea(traspaso, self.salon).write({'es_lugar': True, 'name': '  '})
        with self.assertRaisesRegex(UserError, 'Salón B'):
            traspaso.action_aplicar()
        self.assertEqual(self._recuento()[0], lugares)
        self.assertFalse(self.a1.enteza_lugar_id)
        self.assertEqual(traspaso.state, 'borrador')

        self._linea(traspaso, self.salon).name = 'Salón B (test)'
        traspaso.action_aplicar()
        nuevo = self.a1.enteza_lugar_id
        self.assertEqual(
            (nuevo.name, nuevo.localidad, nuevo.direccion, nuevo.codigo_postal, nuevo.email),
            ('Cortijo A (test)', 'Jerez', 'Carril 1, Km 2', '11400', 'a@example.com'))
        self.assertEqual(nuevo.telefono_movil, '+34 612 345 678')
        self.assertFalse(nuevo.telefono_fijo)
        self.assertEqual(self.a2.enteza_lugar_id, nuevo)
        self.assertEqual(self.b1.enteza_lugar_id, existente)
        self.assertEqual(existente.direccion, 'Original')
        self.assertFalse(existente.telefono_fijo)
        self.assertEqual(self.con_lugar.enteza_lugar_id, self.ya)
        for pedido in (self.anulado, self.libre, self.propio):
            self.assertFalse(pedido.enteza_lugar_id)
        self.assertEqual(self.a1.partner_shipping_id, self.cortijo)
        self.assertEqual(self.cortijo.street, 'Carril 1')

        self._comprobar_relacion(traspaso)

        total = self._recuento()
        segundo = self._aplicar(self.cortijo, self.salon)
        self.assertEqual(self._recuento()[0], total[0])
        self.assertEqual(self._recuento()[2], total[2])
        self.assertFalse(segundo.asignacion_ids)
        # Reutiliza por contacto ya traspasado aunque se cambie el nombre propuesto.
        otro = self._pedido(self.cortijo)
        tercero = self._traspaso()
        self._linea(tercero, self.cortijo).write({'es_lugar': True, 'name': 'Otro nombre'})
        tercero.action_aplicar()
        self.assertEqual(otro.enteza_lugar_id, nuevo)
        # Si el ya traspasado está archivado, se omite: ni se asigna ni se duplica.
        nuevo.active = False
        pendiente = self._pedido(self.cortijo)
        cuarto = self._aplicar(self.cortijo)
        self.assertFalse(pendiente.enteza_lugar_id)
        self.assertIn('Cortijo A', cuarto.observaciones)
        self.assertEqual(self._recuento()[0], total[0])

    def test_ac17_no_se_crea_firmado(self):
        Traspaso = self.env['enteza.lugar.traspaso'].with_user(self.responsable)
        for vals in ({'deshecho_por_id': self.comercial.id},
                     {'aplicado_por_id': self.comercial.id},
                     {'observaciones': 'Inventado'}, {'state': 'aplicado'}):
            with self.subTest(vals=vals), self.assertRaises(AccessError):
                Traspaso.create(vals)
        with self.assertRaises(AccessError):
            Traspaso.with_context(default_deshecho_por_id=self.comercial.id).create({})
        self.assertEqual(Traspaso.create({'name': 'Válido'}).state, 'borrador')

    def test_ac18_telefono_fijo(self):
        self._aplicar(self.salon)
        self.assertEqual(self.b1.enteza_lugar_id.telefono_fijo, '956 111 222')
        self.assertFalse(self.b1.enteza_lugar_id.telefono_movil)

    def test_ac19_deshacer(self):
        reutilizado = self._lugar('Salón B (test)', localidad='Jerez')
        traspaso = self._aplicar(self.cortijo, self.salon, self.sin_marcar)
        creado = self.a1.enteza_lugar_id
        huerfano = self.libre.enteza_lugar_id
        otro = self._lugar('Cambiado (test)')
        self.a1.enteza_lugar_id = otro
        ajeno = self._pedido(self.cliente, enteza_lugar_id=creado.id)
        traspaso.action_deshacer()
        self.assertEqual(traspaso.state, 'deshecho')
        self.assertEqual(self.a1.enteza_lugar_id, otro)
        self.assertEqual(traspaso.cambiado_ids.pedido_id, self.a1)
        for pedido in (self.a2, self.b1, self.libre):
            self.assertFalse(pedido.enteza_lugar_id)
        self.assertEqual(ajeno.enteza_lugar_id, creado)
        self.assertTrue(creado.active)
        self.assertTrue(reutilizado.active)
        self.assertFalse(huerfano.active)
        with self.assertRaises(UserError):
            traspaso.action_deshacer()
        with self.assertRaises(UserError):
            traspaso.unlink()
        with self.assertRaises(UserError):
            traspaso.write({'name': 'No'})
