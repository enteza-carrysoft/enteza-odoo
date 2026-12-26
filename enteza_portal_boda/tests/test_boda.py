"""Cuándo se ofrece el asistente, sus pasos, el aviso y los permisos (spec 015, AC7, AC8, AC13,
AC15 y AC16)."""
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import PASOS_EN_CASA, PortalBodaCase


@tagged('post_install', '-at_install')
class TestBodaPortal(PortalBodaCase):

    def _disponible(self, pedido):
        return pedido._enteza_portal_payload_cabecera()['boda']['disponible']

    def test_ac7_cuando_se_ofrece(self):
        pedido = self.solicitud_boda()
        self.assertTrue(self._disponible(pedido))
        self.boda.name = 'Enlace'
        self.assertTrue(self._disponible(pedido))
        for vals in ({'enteza_tipo_evento_id': self.tipo_evento.id},
                     {'enteza_tipo_evento_id': False}, {'event_date': False},
                     {'place_number': 0}):
            otro = {campo: pedido[campo] for campo in vals}
            pedido.write(vals)
            self.assertFalse(self._disponible(pedido), vals)
            pedido.write({campo: getattr(valor, 'id', valor) for campo, valor in otro.items()})
        self.ajustes_a.unlink()
        pedido.invalidate_recordset()
        self.assertFalse(self._disponible(pedido))

    def test_ac7_no_usarlo_no_impide_enviar(self):
        pedido = self.solicitud_boda()
        self.guardar_cesto(pedido, {self.silla: 10})
        pedido.action_enteza_portal_submit()
        self.assertEqual(pedido.enteza_portal_state, 'submitted')

    def test_ac7_otro_tipo_se_rechaza(self):
        pedido = self.solicitud_boda(tipo_id=self.tipo_evento.id)
        with self.assertRaises(UserError):
            pedido._enteza_portal_boda_abrir()
        self.assertFalse(pedido.enteza_boda_asistente_ids)

    def test_ac8_pasos_segun_momentos(self):
        pedido = self.solicitud_boda()
        payloads = self.recorrer(pedido)
        vistos = [p['paso'] for p in payloads[:-1]]
        self.assertEqual(vistos, [
            'p3', 'p5_mesas', 'p5_silla', 'p5_cojin', 'p5_mantel', 'p5_menu', 'p5_vajilla',
            'p5_cuberteria', 'p5_cristaleria', 'p6'])
        self.assertFalse(set(vistos) & set(PASOS_EN_CASA))

    def test_ac8_atras_y_reabrir_conservan_respuestas(self):
        pedido = self.solicitud_boda()
        payload = self.recorrer(pedido, hasta='p5_cojin')[-1]
        atras = pedido._enteza_portal_boda_paso(payload['paso'], 'atras', {})
        self.assertEqual(atras['paso'], 'p5_silla')
        self.assertEqual(atras['preguntas'][0]['valor'], self.silla_bambu.id)
        reabierto = self.recorrer(pedido, hasta='p5_silla')[-1]
        self.assertEqual(reabierto['preguntas'][0]['valor'], self.silla_bambu.id)
        self.assertEqual(len(pedido.enteza_boda_asistente_ids), 1)

    def test_ac8_lista_blanca(self):
        pedido = self.solicitud_boda()
        self.recorrer(pedido, hasta='p3')
        for respuestas in ({'silla_id': self.silla_bambu.id}, {'cobro': 'plaza'},
                           {'precio_plaza': 1}, {'con_barra': 'si'}, 'x'):
            with self.assertRaises(UserError, msg=respuestas):
                pedido._enteza_portal_boda_paso('p3', 'siguiente', respuestas)
        self.recorrer(pedido, hasta='p5_silla')
        self.silla_colonial.active = False
        with self.assertRaises(UserError):
            pedido._enteza_portal_boda_paso(
                'p5_silla', 'siguiente', {'silla_id': self.silla_colonial.id})
        with self.assertRaises(UserError):
            pedido._enteza_portal_boda_paso('p6', 'siguiente', {})

    def test_ac8_mantel_no_servido_no_se_ofrece(self):
        self.mantel_gris.enteza_portal_ok = False
        pedido = self.solicitud_boda()
        payload = self.recorrer(pedido, hasta='p5_mantel')[-1]
        ids = [opcion['id'] for opcion in payload['preguntas'][0]['opciones']]
        self.assertIn(self.mantel_paris.id, ids)
        self.assertNotIn(self.mantel_gris.id, ids)
        fila = payload['preguntas'][0]['valor'][0]
        with self.assertRaises(UserError):
            pedido._enteza_portal_boda_paso('p5_mantel', 'siguiente', {
                'manteles': [{'id': fila['id'], 'mantel_id': self.mantel_gris.id}]})

    def test_ac13_avisa_y_no_cambia_el_material(self):
        pedido = self.solicitud_boda()
        self.calcular_y_aplicar(pedido)
        antes = self.en_solicitud(pedido)
        boda = pedido._enteza_portal_guardar(evento={'comensales': 180})['order']['boda']
        self.assertEqual(boda, {'disponible': True, 'calculado_para': 150, 'desfasado': True})
        self.assertEqual(self.en_solicitud(pedido), antes)
        with self.assertRaises(UserError):
            pedido._enteza_portal_boda_aplicar()
        comunion = self.env.ref('rental_custom.tipo_evento_comunion')
        comunion.active = True
        boda = pedido._enteza_portal_guardar(
            evento={'tipo_id': comunion.id, 'comensales': 150})['order']['boda']
        self.assertEqual(boda, {'disponible': False, 'calculado_para': 150, 'desfasado': True})
        pedido.action_enteza_portal_submit()
        self.assertEqual(pedido.enteza_portal_state, 'submitted')

    def test_ac15_solo_en_preparacion(self):
        pedido = self.solicitud_boda()
        self.recorrer(pedido)
        for estado in ('submitted', 'reviewing', 'counter', 'closed'):
            pedido.enteza_portal_state = estado
            for llamada in (pedido._enteza_portal_boda_abrir,
                            pedido._enteza_portal_boda_aplicar):
                with self.assertRaises(UserError):
                    llamada()
            with self.assertRaises(UserError):
                pedido._enteza_portal_boda_paso('resumen', 'atras', {})
        self.assertFalse(pedido.order_line)

    def test_ac16_el_portal_no_accede(self):
        usuario = self.user_cliente
        modelos = [nombre for nombre in self.env.registry
                   if nombre.startswith('enteza.boda.') and not self.env[nombre]._abstract]
        self.assertIn('enteza.boda.asistente', modelos)
        for nombre in modelos + ['enteza.lugar', 'enteza.tipo.evento']:
            modelo = self.env[nombre].with_user(usuario)
            for operacion in ('read', 'write', 'create', 'unlink'):
                with self.assertRaises(AccessError, msg=(nombre, operacion)):
                    modelo.check_access(operacion)
            with self.assertRaises(AccessError, msg=nombre):
                modelo.search([])
        pedido = self.solicitud_boda().with_user(usuario)
        for campo in ('enteza_boda_asistente_ids', 'enteza_boda_visible',
                      'enteza_portal_lugar_nombre', 'enteza_portal_lugar_localidad'):
            with self.assertRaises(AccessError, msg=campo):
                pedido.read([campo])
