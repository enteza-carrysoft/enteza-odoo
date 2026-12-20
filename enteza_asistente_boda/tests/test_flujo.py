"""Fase D2: entrada, pasos y opciones del asistente (spec 008, AC1-AC7)."""
from datetime import timedelta

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import AsistenteBodaCase


@tagged('post_install', '-at_install')
class TestFlujo(AsistenteBodaCase):

    # ------------------------------------------------------------------ AC1
    def test_boton_visible_solo_borrador_alquiler(self):
        pedido = self._pedido(lineas=[(self.mesa, 1)])
        self.assertTrue(pedido.enteza_boda_visible)
        pedido.state = 'sent'
        self.assertTrue(pedido.enteza_boda_visible)
        pedido.state = 'sale'
        self.assertFalse(pedido.enteza_boda_visible)
        pedido.state = 'cancel'
        self.assertFalse(pedido.enteza_boda_visible)
        faltas = self._pedido(rental_order_id=self._pedido().id)
        self.assertFalse(faltas.enteza_boda_visible)
        venta = self.env['sale.order'].create({'partner_id': self.cliente.id})
        self.assertFalse(venta.enteza_boda_visible)
        sin_ajustes = self.env['res.company'].create({'name': 'Sin ajustes test'})
        self.assertFalse(self._pedido(company=sin_ajustes).enteza_boda_visible)

    # ------------------------------------------------------------------ AC2
    def test_plazas_obligatorias(self):
        asistente = self._asistente()
        asistente.plazas = 0
        with self.assertRaises(UserError):
            asistente.action_siguiente()
        asistente.plazas = 200
        asistente.action_siguiente()
        self.assertEqual(asistente.paso, 'p2')

    def test_plazas_iniciales(self):
        self.assertEqual(self._asistente(self._pedido(lineas=[(self.plaza, 180)])).plazas, 180)
        pedido = self._pedido(lineas=[(self.plaza, 180)], place_number=150)
        self.assertEqual(self._asistente(pedido).plazas, 150)
        self.assertEqual(self._asistente().plazas, 0)

    def test_plazas_iniciales_suma_varias(self):
        pedido = self._pedido(lineas=[(self.plaza, 100), (self.plaza, 80)])
        asistente = self._asistente(pedido)
        self.assertEqual(asistente.plazas, 180)
        self.assertEqual(asistente.num_lineas_plaza, 2)

    def test_p1_valida_fechas_y_almacen(self):
        asistente = self._asistente()
        asistente.plazas = 100
        asistente.fecha_fin = False
        with self.assertRaises(UserError):
            asistente.action_siguiente()
        asistente.fecha_fin = asistente.fecha_inicio
        with self.assertRaises(UserError):
            asistente.action_siguiente()
        asistente.fecha_fin = asistente.fecha_inicio + timedelta(days=2)
        asistente.warehouse_id = self.wh_b
        with self.assertRaisesRegex(UserError, 'almacén'):
            asistente.action_siguiente()
        asistente.warehouse_id = self.wh_a
        asistente.action_siguiente()
        self.assertEqual(asistente.paso, 'p2')

    def test_precio_plaza_por_compania(self):
        """AC17-AC18 (adelantado): el precio acordado sale de la compañía del pedido."""
        self.assertEqual(self._asistente().precio_plaza, 16.5)
        self.assertEqual(self._asistente().cobro, 'plaza')
        pedido_b = self._pedido(company=self.company_b, warehouse_id=self.wh_b.id)
        self.assertEqual(self._asistente(pedido_b).precio_plaza, 12.0)

    def test_reabrir_relee_p1_del_pedido(self):
        pedido = self._pedido()
        asistente = self._asistente(pedido)
        fin_1 = asistente.fecha_fin
        fin_2 = fin_1 + timedelta(days=1)
        pedido.rental_return_date = fin_2
        asistente.paso = 'p5_silla'
        otra_vez = self._asistente(pedido)
        self.assertEqual(otra_vez, asistente, 'Reabre el mismo asistente')
        self.assertEqual(otra_vez.paso, 'p1')
        self.assertEqual(otra_vez.fecha_fin, fin_2)
        self.assertEqual(otra_vez.cabecera_inicial['rental_return_date'],
                         fin_2.strftime('%Y-%m-%d %H:%M:%S'))

    # ------------------------------------------------------------------ AC3
    def test_pasos_activos_segun_momentos(self):
        asistente = self._asistente()
        asistente.write({'con_coctel': False, 'con_barra': False, 'con_cafe': False,
                         'con_sala': False, 'silla_id': self.silla_bambu.id,
                         'mesa_ids': [Command.create({'formato_id': self.formato.id,
                                                      'plazas': 100, 'comensales': 10})]})
        self.assertEqual(asistente._pasos_activos(), [
            'p1', 'p2', 'p3', 'p5_mesas', 'p5_silla', 'p5_cojin', 'p5_mantel', 'p5_menu',
            'p5_vajilla', 'p5_cuberteria', 'p5_cristaleria', 'p9', 'resumen'])
        asistente.origen = 'anterior'
        self.assertEqual(asistente._pasos_activos(), ['p1', 'p2', 'resumen'])

    # ------------------------------------------------------------------ AC4
    def test_cojin_solo_compatibles(self):
        asistente = self._asistente()
        asistente.silla_id = self.silla_bambu
        self.assertEqual(asistente.cojin_dominio_ids, self.cojin)
        asistente.silla_id = self.silla_colonial
        self.assertFalse(asistente.cojin_dominio_ids)
        self.assertNotIn('p5_cojin', asistente._pasos_activos())

    def test_sin_cojin_se_respeta(self):
        asistente = self._asistente()
        asistente.write({'plazas': 100, 'silla_id': self.silla_bambu.id, 'paso': 'p5_silla'})
        asistente.action_siguiente()
        self.assertEqual(asistente.paso, 'p5_cojin')
        self.assertEqual(asistente.cojin_id, self.cojin, 'Propone el primer compatible')
        asistente.sin_cojin = True
        asistente._onchange_sin_cojin()
        asistente.action_siguiente()
        asistente.action_atras()
        asistente.action_atras()
        self.assertEqual(asistente.paso, 'p5_silla')
        asistente.action_siguiente()
        self.assertFalse(asistente.cojin_id)
        self.assertTrue(asistente.sin_cojin)
        asistente.silla_id = self.silla_colonial
        asistente._onchange_silla_id()
        asistente.silla_id = self.silla_bambu
        asistente._onchange_silla_id()
        self.assertEqual(asistente.cojin_id, self.cojin)
        self.assertFalse(asistente.sin_cojin)

    # ------------------------------------------------------------------ AC5
    def _fila(self, asistente, formato=None, plazas=100):
        asistente.mesa_ids = [Command.create({
            'formato_id': (formato or self.formato).id, 'plazas': plazas,
            'comensales': (formato or self.formato).comensales})]
        return asistente.mesa_ids[-1:]

    def test_manteles_por_medida_y_color(self):
        asistente = self._asistente()
        fila = self._fila(asistente)
        self.assertIn(self.mantel_paris, fila.mantel_dominio_ids)
        self.assertIn(self.mantel_gris, fila.mantel_dominio_ids)
        self.assertNotIn(self.mantel_velador, fila.mantel_dominio_ids)
        asistente.color_filtro = 'GRIS'
        fila.invalidate_recordset(['mantel_dominio_ids'])
        self.assertIn(self.mantel_gris, fila.mantel_dominio_ids)
        self.assertNotIn(self.mantel_paris, fila.mantel_dominio_ids)

    def _confirmar_con(self, producto, veces):
        for _i in range(veces):
            pedido = self._pedido(lineas=[(producto, 1)])
            # Sin existencias, el módulo de préstamo abre su diálogo en vez de confirmar: se
            # da por aceptado, que es lo que haría el comercial.
            pedido.with_context(enteza_prestamo_aceptado=True).action_confirm()
            self.assertEqual(pedido.state, 'sale')

    def test_manteles_ordenados_por_uso(self):
        Producto = self.env['product.product']
        self._confirmar_con(self.mantel_gris, 3)
        self._confirmar_con(self.mantel_paris, 1)
        asistente = self._asistente()
        self.assertEqual(asistente._uso_12_meses((self.mantel_gris | self.mantel_paris).ids),
                         {self.mantel_gris.id: 3, self.mantel_paris.id: 1})
        fila = self._fila(asistente)
        self.assertLess(fila.mantel_orden_ids.index(self.mantel_gris.id),
                        fila.mantel_orden_ids.index(self.mantel_paris.id))
        dominio = [('id', 'in', (self.mantel_paris | self.mantel_gris).ids)]
        con_orden = Producto.with_context(enteza_boda_orden_ids=fila.mantel_orden_ids)
        resultado = con_orden.name_search('', dominio, 'ilike', 8)
        self.assertEqual([r[0] for r in resultado], [self.mantel_gris.id, self.mantel_paris.id])
        resultado = con_orden.name_search('MANTEL', dominio, 'ilike', 8)
        self.assertEqual(resultado[0][0], self.mantel_gris.id)
        sin_contexto = Producto.name_search('', dominio, 'ilike', 8)
        self.assertEqual({r[0] for r in sin_contexto}, set(dominio[0][2]))

        # 12 candidatos de una medida que no está en el catálogo; el más usado, el último.
        formato = self.env['enteza.boda.formato.mesa'].create({
            'name': 'Medida rara test', 'product_id': self.mesa.id, 'comensales': 10,
            'medida_ids': [Command.create({'medida': '999X999'})]})
        candidatos = Producto.browse([
            self._articulo('TZ%02d' % i, 'MANTEL AZUL 999X999 TEST %02d' % i).id
            for i in range(12)])
        self._confirmar_con(candidatos[-1], 2)
        fila = self._fila(asistente, formato)
        self.assertEqual(fila.mantel_dominio_ids, candidatos)
        resultado = Producto.with_context(
            enteza_boda_orden_ids=fila.mantel_orden_ids).name_search(
            '', [('id', 'in', fila.mantel_dominio_ids.ids)], 'ilike', 8)
        self.assertEqual(len(resultado), 8)
        self.assertEqual(resultado[0][0], candidatos[-1].id)

    def test_que_es_mantel_y_servilleta(self):
        no_mantel = self._articulo('TZM1', 'MULETON 360X360 TEST')
        funda = self._articulo('TZM2', 'FUNDA 360X360 TEST')
        aperitivo = self._articulo('TZS1', 'SERVILLETA APERITIVO BEIGE TEST')
        pequena = self._articulo('TZS2', 'SERVILLETA BEIGE 25X25 TEST')
        asistente = self._asistente()
        fila = self._fila(asistente)
        self.assertFalse((no_mantel | funda) & fila.mantel_dominio_ids)
        self.assertFalse((aperitivo | pequena) & asistente.servilleta_dominio_ids)
        self.assertIn(self.servilleta_naval, asistente.servilleta_dominio_ids)

    def test_color_palabra_completa(self):
        blanco = self._articulo('TZC1', 'MANTEL BLANCO 999X999 TEST')
        blancos = self._articulo('TZC2', 'MANTEL BLANCOS 999X999 TEST')
        blanquecino = self._articulo('TZC3', 'MANTEL 999X999 BLANQUECINO TEST')
        formato = self.env['enteza.boda.formato.mesa'].create({
            'name': 'Medida rara test', 'product_id': self.mesa.id, 'comensales': 10,
            'medida_ids': [Command.create({'medida': '999X999'})]})
        asistente = self._asistente()
        asistente.color_filtro = 'blanca'
        fila = self._fila(asistente, formato)
        self.assertEqual(fila.mantel_dominio_ids, blanco)
        self.assertNotIn(blancos | blanquecino, fila.mantel_dominio_ids)

    # ------------------------------------------------------------------ AC6
    def test_opciones_solo_material_de_alquiler(self):
        archivado = self._articulo('TZA1', 'MANTEL BEIGE 360X360 ARCHIVADO TEST', active=False)
        sin_alquiler = self._articulo('TZA2', 'MANTEL BEIGE 360X360 VENTA TEST', rent_ok=False)
        servicio = self._articulo('TZA3', 'MANTEL BEIGE 360X360 SERVICIO TEST', type='service',
                                  is_storable=False)
        docena = self.env['uom.uom'].create({
            'name': 'Docena (test)', 'relative_uom_id': self.unidad.id, 'relative_factor': 12})
        otra_udm = self._articulo('TZA4', 'MANTEL BEIGE 360X360 DOCENA TEST', uom_id=docena.id)
        de_b = self._articulo('TZA5', 'MANTEL BEIGE 360X360 STILEUM TEST',
                              company_id=self.company_b.id)
        asistente = self._asistente()
        fila = self._fila(asistente)
        for malo in (archivado, sin_alquiler, servicio, otra_udm, de_b):
            self.assertNotIn(malo, fila.mantel_dominio_ids, malo.name)
        self.assertIn(self.mantel_paris, fila.mantel_dominio_ids)

    # ------------------------------------------------------------------ AC7
    def test_cambiar_silla_borra_cojin(self):
        asistente = self._asistente()
        asistente.silla_id = self.silla_bambu
        asistente._onchange_silla_id()
        self.assertEqual(asistente.cojin_id, self.cojin)
        asistente.silla_id = self.silla_colonial
        asistente._onchange_silla_id()
        self.assertFalse(asistente.cojin_id)
        # También en el servidor al salir del paso, sin pasar por la pantalla
        asistente.write({'silla_id': self.silla_bambu.id, 'cojin_id': self.cojin.id})
        asistente.write({'silla_id': self.silla_colonial.id, 'paso': 'p5_silla',
                         'plazas': 100})
        asistente.action_siguiente()
        self.assertFalse(asistente.cojin_id)

    def test_atras_conserva_respuestas(self):
        asistente = self._asistente()
        asistente.write({'plazas': 100, 'cobro': 'articulo', 'con_barra': False,
                         'duracion_barra': 'larga', 'paso': 'p5_menu', 'platos': '3',
                         'con_pescado': True, 'silla_id': self.silla_colonial.id})
        self._fila(asistente)
        campos = ['plazas', 'cobro', 'con_barra', 'duracion_barra', 'platos', 'con_pescado']
        antes = asistente.read(campos)[0]
        asistente.action_atras()
        asistente.action_atras()
        asistente.action_siguiente()
        asistente.action_siguiente()
        self.assertEqual(asistente.read(campos)[0], antes)

    def test_dependencias_lista_cerrada(self):
        asistente = self._asistente()
        asistente.write({'plazas': 100, 'paso': 'p1'})
        fila = self._fila(asistente, plazas=100)
        # Plazas, con una sola fila: la fila se ajusta; los camareros se recalculan
        asistente.plazas = 150
        asistente.action_siguiente()
        self.assertEqual(fila.plazas, 150)
        self.assertEqual(fila.numero, 15)
        self.assertEqual(asistente.camareros, 15)
        # Plazas, con dos filas: P5.1 obliga a cuadrarlas
        self._fila(asistente, plazas=20)
        asistente.paso = 'p5_mesas'
        with self.assertRaisesRegex(UserError, 'cuádralas'):
            asistente.action_siguiente()
        asistente.mesa_ids[-1:].unlink()
        # Formato: comensales, mantel y muletón
        otro = self.env['enteza.boda.formato.mesa'].create({
            'name': 'Tablero test', 'product_id': self.mesa.id, 'comensales': 8,
            'medida_ids': [Command.create({'medida': '121X61'})]})
        fila.mantel_id = self.mantel_paris
        fila.muleton_id = self.muleton
        fila.formato_id = otro
        fila._onchange_formato_id()
        self.assertEqual(fila.comensales, 8)
        self.assertFalse(fila.mantel_id)
        self.assertFalse(fila.muleton_id)
        fila.formato_id = self.formato
        fila._onchange_formato_id()
        self.assertEqual(fila.muleton_id, self.muleton)
        # Mantel de la primera fila: servilleta a juego (Estepa gris; en la copia puede salir
        # una Estepa gris del catálogo) o, sin pareja, la de los ajustes
        fila.mantel_id = self.mantel_gris
        asistente._proponer_servilleta()
        self.assertIn('ESTEPA', asistente.servilleta_id.name)
        self.assertIn('GRIS', asistente.servilleta_id.name)
        fila.mantel_id = self._articulo('TZX1', 'MANTEL BEIGE 360X360 ZZQUIMERA')
        asistente._proponer_servilleta()
        self.assertEqual(asistente.servilleta_id, self.servilleta_naval)
        # Momentos: las respuestas de una rama desmarcada se conservan
        asistente.write({'duracion_barra': 'corta', 'con_barra': False})
        self.assertNotIn('p6', asistente._pasos_activos())
        asistente.con_barra = True
        self.assertEqual(asistente.duracion_barra, 'corta')
        self.assertIn('p6', asistente._pasos_activos())
        # Origen: cambia el recorrido y conserva las respuestas
        asistente.origen = 'anterior'
        self.assertEqual(asistente._pasos_activos(), ['p1', 'p2', 'resumen'])
        asistente.origen = 'nuevo'
        self.assertEqual(asistente.mesa_ids, fila)
