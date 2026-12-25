"""Spec 014: catálogo de lugares (AC1-AC3 y AC7)."""
from psycopg2 import IntegrityError

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common_lugar import LugarCommon


@tagged('post_install', '-at_install', 'enteza_014')
class TestLugar(LugarCommon):

    def _choca(self, funcion):
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError):
            funcion()
            self.env.flush_all()

    def test_ac1_lugar_comun_y_unico(self):
        campos = self.env['enteza.lugar']._fields
        self.assertNotIn('company_id', campos)
        self.assertFalse([f for f in campos.values()
                          if f.comodel_name in ('res.partner', 'res.company')])
        for nombre in ('name', 'direccion', 'codigo_postal', 'localidad', 'metre', 'contacto',
                       'email', 'telefono_fijo', 'telefono_movil', 'latitud', 'longitud',
                       'vehiculo_max', 'observaciones_acceso', 'entrega_desde', 'entrega_hasta',
                       'recogida_desde', 'recogida_hasta', 'excepciones_horario',
                       'antelacion_max_horas'):
            self.assertIn(nombre, campos)
        self.assertTrue(campos['name'].required)
        self.assertEqual(
            [k for k, _v in campos['vehiculo_max'].selection],
            ['trailer', 'camion_rigido', 'furgon_grande', 'furgoneta', 'sin_definir'])
        solo_nombre = self._lugar('Solo nombre (test)')
        for usuario, company in ((self.comercial, self.company_a),
                                 (self.comercial2, self.company_b)):
            visto = solo_nombre.with_user(usuario).with_company(company)
            self.assertEqual(visto.name, 'Solo nombre (test)')

        primero = self._lugar('Finca  X', localidad='Jerez')
        self._choca(lambda: self._lugar(' finca x ', localidad='JEREZ'))
        self._lugar('Finca X', localidad='Sevilla')
        self._lugar('Sin pueblo (test)')
        self._choca(lambda: self._lugar('SIN PUEBLO (test)'))

        primero.active = False
        self.env.flush_all()
        self._lugar('finca x', localidad='jerez')
        self._choca(lambda: primero.write({'active': True}))
        with self.assertRaises(ValidationError):
            self._lugar('   ')

    def test_ac1_la_clave_no_se_escribe_por_rpc(self):
        Lugar = self.env['enteza.lugar'].with_user(self.comercial)
        primero = Lugar.create({'name': 'Clave (test)', 'clave': 'inventada'})
        esperada = self.env['enteza.lugar']._enteza_clave('Clave (test)', False)
        self.assertEqual(primero.clave, esperada)
        primero.write({'clave': 'inventada'})
        primero.invalidate_recordset(['clave'])
        self.assertEqual(primero.clave, esperada)
        otro = Lugar.with_context(default_clave='inventada').create({'name': 'Otra (test)'})
        self.assertNotEqual(otro.clave, 'inventada')
        self._choca(lambda: Lugar.create({'name': 'clave (test)', 'clave': 'distinta'}))

    def test_ac2_ubicacion_y_mapa(self):
        lugar = self._lugar(latitud=37.38, longitud=-5.98)
        accion = lugar.action_ver_mapa()
        self.assertEqual(accion['type'], 'ir.actions.act_url')
        self.assertEqual(accion['target'], 'new')
        self.assertIn('37.3800000,-5.9800000', accion['url'])
        sin = self._lugar('Sin mapa (test)', latitud=0, longitud=0)
        with self.assertRaises(UserError):
            sin.action_ver_mapa()
        boton = self.env.ref('rental_custom.view_enteza_lugar_form').arch
        self.assertIn('invisible="not latitud and not longitud"', boton)
        for i, (lat, lon) in enumerate(((37.38, 0), (0, -5.98), (90.1, 10), (10, -180.1))):
            with self.subTest(lat=lat, lon=lon), self.assertRaises(ValidationError):
                self._lugar('Mala %s' % i, latitud=lat, longitud=lon)
        self._lugar('Límite (test)', latitud=-90, longitud=180)

    def test_ac3_franjas_y_antelacion(self):
        for i, valores in enumerate((
                {'entrega_desde': '10:00'}, {'entrega_hasta': '10:00'},
                {'recogida_desde': '10:00'}, {'recogida_hasta': '10:00'},
                {'entrega_desde': '10:00', 'entrega_hasta': '10:00'},
                {'recogida_desde': '10:00', 'recogida_hasta': '10:00'},
                {'entrega_desde': '24:00', 'entrega_hasta': '10:00'},
                {'entrega_desde': '9h', 'entrega_hasta': '10:00'},
                {'antelacion_max_horas': -1})):
            with self.subTest(valores=valores), self.assertRaises(ValidationError):
                self._lugar('Franja %s' % i, **valores)
        noche = self._lugar(entrega_desde='22:00', entrega_hasta='2:00')
        self.assertEqual(noche.entrega_hasta, '02:00')
        from ..models.enteza_horas import en_franja
        for hora, dentro in (('23:00', True), ('00:00', True), ('02:00', True),
                             ('22:00', True), ('12:00', False)):
            self.assertEqual(
                en_franja(hora, noche.entrega_desde, noche.entrega_hasta), dentro, hora)
        cero = self._lugar('Medianoche (test)', entrega_desde='00:00', entrega_hasta='08:00',
                           antelacion_max_horas=0)
        self.assertEqual(cero.entrega_desde, '00:00')
        self.assertFalse(cero.recogida_desde)
        self.assertEqual(cero.antelacion_max_horas, 0)

    def test_ac7_archivados(self):
        lugar = self._lugar('Archivable (test)')
        tipo = self.env['enteza.tipo.evento'].create({'name': 'Feria (test)'})
        pedido = self._alquiler(enteza_lugar_id=lugar.id, enteza_tipo_evento_id=tipo.id)
        lugar.active = False
        tipo.active = False
        self.assertFalse(self.env['enteza.lugar'].name_search('Archivable (test)'))
        self.assertFalse(self.env['enteza.tipo.evento'].name_search('Feria (test)'))
        pedido.invalidate_recordset()
        self.assertEqual(pedido.enteza_lugar_id.display_name, 'Archivable (test)')
        self.assertEqual(pedido.enteza_tipo_evento_id.display_name, 'Feria (test)')
        pedido.write({'enteza_hora_entrega': '10:00'})
        self.assertEqual(pedido.enteza_lugar_id, lugar)
