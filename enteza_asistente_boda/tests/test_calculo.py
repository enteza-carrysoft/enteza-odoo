"""Fase D3: cálculo de la propuesta y resumen (spec 008, AC6 y AC8-AC15)."""
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import BaseCase, tagged

from ..models.asistente_calculo import cantidad_base, con_margen, redondear_envase
from .common import AsistenteBodaCase


@tagged('post_install', '-at_install')
class TestCalculoPuro(BaseCase):
    """Funciones puras, sin base de datos (guía §4.1)."""

    def test_bases(self):
        self.assertAlmostEqual(cantidad_base('plaza', 0.166, 200), 33.2)
        self.assertEqual(cantidad_base('plato', 1, 200, platos=2), 400)
        self.assertEqual(cantidad_base('cada_n', 21, 200), 10)
        self.assertAlmostEqual(cantidad_base('camarero', 1.07, 200, camareros=20), 21.4)
        self.assertEqual(cantidad_base('fija', 3, 200), 3)
        self.assertEqual(cantidad_base('cada_n', 10, 200), 20, 'Sin saltar por coma flotante')

    def test_margen_solo_en_reglas_marcadas(self):
        self.assertAlmostEqual(con_margen(200, 10, True), 220)
        self.assertEqual(con_margen(200, 10, False), 200)

    def test_redondeo_envase(self):
        for qty, envase, esperado in ((930, 25, 950), (220, 25, 225), (225, 25, 225),
                                      (0.5, 25, 25), (33.2, 1, 34), (220, 1, 220),
                                      (220, 0, 220)):
            self.assertEqual(redondear_envase(qty, envase), esperado, (qty, envase))

    def test_redondeo_sin_ruido_float(self):
        self.assertEqual(redondear_envase(220.00000001, 25), 225)
        self.assertEqual(redondear_envase(200 * 1.1, 25), 225)
        self.assertEqual(redondear_envase(200 * 4.65, 25), 950)
        self.assertEqual(redondear_envase(2 * 200 * 1.1, 1), 440)
        self.assertEqual(redondear_envase(25 * 9, 25), 225)


@tagged('post_install', '-at_install')
class TestCalculo(AsistenteBodaCase):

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

    # ------------------------------------------------------------------ AC10
    def test_ejemplo_200_plazas(self):
        asistente = self._caso_ac10()
        asistente.paso = 'p9'
        asistente.action_siguiente()
        self.assertEqual(asistente.paso, 'resumen')
        self.assertEqual(self._cantidades(asistente), {
            self.mesa: 20, self.mantel_paris: 20, self.muleton: 20,
            self.silla_bambu_p: 200, self.cojin: 200, self.servilleta_naval: 220,
            self.plato: 440, self.copa: 225, self.vaso: 950})
        self.assertFalse(asistente.notas_calculo)

    # ------------------------------------------------------------------ AC8
    def test_orden_duracion_margen_suma_redondeo(self):
        self.regla_vaso.factor = 0.62
        asistente = self._caso_ac10(duracion_barra='larga')
        asistente.action_calcular()
        # 200 × 0,62 × 1,3 = 161,2, sin margen → envase de 25 → 175
        self.assertEqual(self._cantidades(asistente, 'barra')[self.vaso], 175)
        # Dos reglas del mismo artículo y momento se suman antes de redondear:
        # 161,2 + 200 × 0,05 × 1,3 = 174,2 → 175 (redondeando cada una saldría 175 + 25 = 200)
        self.regla_vaso.copy({'factor': 0.05})
        asistente.action_calcular()
        self.assertEqual(self._cantidades(asistente, 'barra')[self.vaso], 175,
                         '161,2 + 13 = 174,2 → 175: una sola línea y un solo redondeo')
        self.assertEqual(len(asistente.linea_ids.filtered(
            lambda l: l.product_id == self.vaso)), 1)

    def test_margen_en_reglas_de_la_propuesta(self):
        asistente = self._caso_ac10(margen='0')
        asistente.action_calcular()
        cantidades = self._cantidades(asistente)
        self.assertEqual(cantidades[self.plato], 400)
        self.assertEqual(cantidades[self.copa], 200)
        self.assertEqual(cantidades[self.servilleta_naval], 200)
        self.assertEqual(cantidades[self.vaso], 950, 'La barra no lleva margen')

    def test_pieza_reserva_y_omitida(self):
        taza = self._articulo('TZT1', 'TAZA CAFE TEST')
        regla = self.env['enteza.boda.regla'].create({
            'momento': 'cafe', 'destino': 'pieza', 'pieza': 'taza_cafe', 'base': 'plaza',
            'factor': 1.0, 'producto_reserva_id': taza.id})
        asistente = self._caso_ac10(con_cafe=True)
        asistente.action_calcular()
        self.assertEqual(self._cantidades(asistente, 'cafe'), {taza: 200})
        regla.producto_reserva_id = False
        asistente.action_calcular()
        self.assertFalse(self._cantidades(asistente, 'cafe'))
        self.assertIn('Monasterio test', asistente.notas_calculo)

    # ------------------------------------------------------------------ AC6
    def test_regla_con_articulo_archivado(self):
        self.vaso.active = False
        asistente = self._caso_ac10()
        asistente.action_calcular()
        self.assertNotIn(self.vaso, self._cantidades(asistente))
        self.assertIn('VASO MACETA MAXI TEST', asistente.notas_calculo)

    # ------------------------------------------------------------------ AC8b
    def test_mesas_mixtas_presidencial_y_extras(self):
        imperial = self.env['enteza.boda.formato.mesa'].create({
            'name': 'Imperial test', 'product_id': self._articulo('TZI1', 'MESA 183X76 TEST').id,
            'comensales': 10, 'medida_ids': [Command.create({'medida': '360X360',
                                                             'factor': 1.5})]})
        asistente = self._caso_ac10(mesa_ids=[Command.clear(), Command.create({
            'formato_id': self.formato.id, 'comensales': 10, 'plazas': 190,
            'mantel_id': self.mantel_gris.id}), Command.create({
                'formato_id': imperial.id, 'comensales': 10, 'plazas': 10,
                'presidencial': True, 'mantel_id': self.mantel_paris.id})])
        asistente.action_calcular()
        cantidades = self._cantidades(asistente, 'banquete')
        self.assertEqual(cantidades[self.mesa], 19)
        self.assertEqual(cantidades[self.mantel_gris], 19)
        self.assertEqual(cantidades[imperial.product_id], 1)
        self.assertEqual(cantidades[self.mantel_paris], 2, '1 × 1,5 → 2')

        tablero = self._articulo('TZV1', 'TABLERO VINTAGE 180X80 TEST')
        pata = self._articulo('TZV2', 'PATA BAJA TEST')
        vintage = self.env['enteza.boda.formato.mesa'].create({
            'name': 'Vintage test', 'product_id': tablero.id, 'comensales': 8,
            'sin_mantel': True,
            'extra_ids': [Command.create({'product_id': pata.id, 'por_mesa': 4})]})
        otro = self._caso_ac10(plazas=80, mesa_ids=[Command.clear(), Command.create({
            'formato_id': vintage.id, 'comensales': 8, 'plazas': 80})])
        otro.action_calcular()
        cantidades = self._cantidades(otro, 'banquete')
        self.assertEqual(cantidades[tablero], 10)
        self.assertEqual(cantidades[pata], 40)

        otro.mesa_ids.plazas = 70
        otro.paso = 'p5_mesas'
        with self.assertRaises(UserError):
            otro.action_siguiente()

    def test_coctel(self):
        alta = self.env['enteza.boda.formato.mesa'].create({
            'name': 'Mesa alta test', 'product_id': self._articulo('TZK1', 'MESA ALTA TEST').id,
            'uso': 'coctel', 'comensales': 21,
            'medida_ids': [Command.create({'medida': '360X360'})]})
        velador = self.env['enteza.boda.formato.mesa'].create({
            'name': 'Velador test', 'product_id': self._articulo('TZK2', 'VELADOR TEST').id,
            'uso': 'velador', 'comensales': 19,
            'medida_ids': [Command.create({'medida': '121X61'})]})
        aperitivo = self._articulo('TZK3', 'SERVILLETA 25X25 APERITIVO TEST')
        self.ajustes_a.servilleta_coctel_id = aperitivo
        asistente = self._caso_ac10(
            con_coctel=True, con_banquete=False, con_barra=False, mesa_coctel_id=alta.id,
            mantel_coctel_id=self.mantel_gris.id, con_veladores=True,
            mantel_velador_id=self.mantel_velador.id)
        asistente.action_calcular()
        self.assertEqual(self._cantidades(asistente, 'coctel'), {
            alta.product_id: 10, self.mantel_gris: 10, velador.product_id: 11,
            self.mantel_velador: 11, aperitivo: 200})

    # ------------------------------------------------------------------ AC11
    def _boda_anterior(self, plazas=100, lineas=None, company=None, **vals):
        pedido = self._pedido(company=company, place_number=plazas, order_line=lineas or [
            Command.create({'product_id': self.plato.id, 'product_uom_qty': 100})], **vals)
        return self._confirmar(pedido)

    def test_partir_de_boda_anterior(self):
        anterior = self._boda_anterior(lineas=[
            Command.create({'product_id': self.plato.id, 'product_uom_qty': 100}),
            Command.create({'product_id': self.copa.id, 'product_uom_qty': 50}),
            Command.create({'product_id': self.plaza.id, 'product_uom_qty': 100,
                            'price_unit': 15}),
            Command.create({'display_type': 'line_section', 'name': 'Otros'})])
        asistente = self._caso_ac10(origen='anterior')
        asistente.anterior_id = asistente.anterior_ids.filtered(
            lambda a: a.pedido_id == anterior)
        self.assertEqual(asistente.anterior_id.plazas, 100)
        self.assertEqual(asistente._pasos_activos(), ['p1', 'p2', 'resumen'])
        asistente.paso = 'p2'
        asistente.action_siguiente()
        self.assertEqual(self._cantidades(asistente), {self.plato: 200, self.copa: 100})

    def test_boda_anterior_excluye_faltas(self):
        principal = self._boda_anterior()
        # Se marca como confirmado sin confirmarlo: confirmar un pedido de faltas da de baja
        # el material, y aquí solo importa que no se ofrezca.
        faltas = self._pedido(place_number=100, rental_order_id=principal.id)
        faltas.state = 'sale'
        asistente = self._asistente()
        self.assertIn(principal, asistente.anterior_ids.pedido_id)
        self.assertNotIn(faltas, asistente.anterior_ids.pedido_id)

    def test_boda_anterior_misma_compania_y_10(self):
        ahora = fields.Datetime.now()
        pedidos = self.env['sale.order']
        for dias in range(12):
            pedido = self._boda_anterior()
            pedido.date_order = ahora - timedelta(days=30 + dias)  # confirmar la pone a hoy
            pedidos |= pedido
        de_b = self._boda_anterior(company=self.company_b, warehouse_id=self.wh_b.id)
        asistente = self._asistente()
        self.assertEqual(asistente.anterior_ids.pedido_id, pedidos[:10])
        self.assertNotIn(de_b, asistente.anterior_ids.pedido_id)

    def test_boda_anterior_sin_margen_y_omitidos(self):
        retirado = self._articulo('TZR1', 'COPA RETIRADA TEST')
        anterior = self._boda_anterior(lineas=[
            Command.create({'product_id': self.plato.id, 'product_uom_qty': 100}),
            Command.create({'product_id': retirado.id, 'product_uom_qty': 10})])
        retirado.active = False
        asistente = self._caso_ac10(origen='anterior', margen='10')
        asistente.anterior_id = asistente.anterior_ids.filtered(
            lambda a: a.pedido_id == anterior)
        asistente.action_calcular()
        self.assertEqual(self._cantidades(asistente), {self.plato: 200})
        self.assertIn('COPA RETIRADA TEST', asistente.notas_calculo)

    def test_boda_anterior_plazas_y_momentos(self):
        anterior = self._boda_anterior(plazas=0, lineas=[
            Command.create({'product_id': self.plaza.id, 'product_uom_qty': 60}),
            Command.create({'product_id': self.plaza.id, 'product_uom_qty': 40}),
            Command.create({'product_id': self.plato.id, 'product_uom_qty': 100}),
            Command.create({'display_type': 'line_section', 'name': 'Cóctel'}),
            Command.create({'product_id': self.copa.id, 'product_uom_qty': 50})])
        asistente = self._caso_ac10(origen='anterior')
        asistente.anterior_id = asistente.anterior_ids.filtered(
            lambda a: a.pedido_id == anterior)
        self.assertEqual(asistente.anterior_id.plazas, 100)
        asistente.action_calcular()
        self.assertEqual(self._cantidades(asistente, 'banquete'), {self.plato: 200})
        self.assertEqual(self._cantidades(asistente, 'coctel'), {self.copa: 100})

    # ------------------------------------------------------------------ AC12
    def test_configuracion_manda(self):
        self.formato.comensales = 8
        asistente = self._caso_ac10()
        asistente.mesa_ids.comensales = self.formato.comensales
        asistente.action_calcular()
        self.assertEqual(self._cantidades(asistente)[self.mesa], 25)

    # ------------------------------------------------------------------ AC13-AC15
    def _espiar_consultar(self):
        Disponibilidad = type(self.env['enteza.disponibilidad'])
        original = Disponibilidad.consultar
        llamadas = []

        def espia(this, *args, **kwargs):
            llamadas.append((args, kwargs))
            return original(this, *args, **kwargs)
        return patch.object(Disponibilidad, 'consultar', espia), llamadas

    def test_resumen_agrupa_y_consulta(self):
        asistente = self._caso_ac10()
        parche, llamadas = self._espiar_consultar()
        with parche:
            asistente.action_calcular()
        self.assertEqual(len(llamadas), 1)
        self.assertEqual(asistente.linea_ids.mapped('momento')[0], 'banquete')
        self.assertEqual(asistente.linea_ids.mapped('momento')[-1], 'barra')
        plato = asistente.linea_ids.filtered(lambda l: l.product_id == self.plato)
        self.assertEqual(plato.falta, 440)
        self.assertEqual(plato.estado, 'falta')

    def test_disponibilidad_real(self):
        quant = self.env['stock.quant'].create({
            'product_id': self.plato.id, 'inventory_quantity': 100,
            'location_id': self.wh_a.lot_stock_id.id})
        quant.action_apply_inventory()
        asistente = self._caso_ac10()
        asistente.action_calcular()
        plato = asistente.linea_ids.filtered(lambda l: l.product_id == self.plato)
        self.assertEqual(plato.disponible, 100)
        self.assertEqual(plato.falta, 340)

    def test_disponibilidad_suma_momentos_y_sin_control(self):
        alta = self.env['enteza.boda.formato.mesa'].create({
            'name': 'Mesa alta test', 'product_id': self._articulo('TZK1', 'MESA ALTA TEST').id,
            'uso': 'coctel', 'comensales': 20,
            'medida_ids': [Command.create({'medida': '360X360'})]})
        sin_stock = self._articulo('TZN1', 'CARTEL SIN STOCK TEST', is_storable=False)
        self.env['enteza.boda.regla'].create({
            'momento': 'banquete', 'destino': 'producto', 'product_id': sin_stock.id,
            'base': 'fija', 'factor': 3})
        asistente = self._caso_ac10(con_coctel=True, mesa_coctel_id=alta.id,
                                    mantel_coctel_id=self.mantel_paris.id)
        asistente.fecha_inicio += timedelta(hours=5)
        parche, llamadas = self._espiar_consultar()
        with parche:
            asistente.action_calcular()
        args, kwargs = llamadas[0]
        self.assertEqual(kwargs['cantidades'][self.mantel_paris.id], 30)
        self.assertEqual(args[1], asistente.warehouse_id.id)
        self.assertEqual(args[2], asistente.fecha_inicio)
        self.assertNotEqual(args[2], asistente.order_id.rental_start_date)
        linea = asistente.linea_ids.filtered(lambda l: l.product_id == sin_stock)
        self.assertTrue(linea.sin_control)
        self.assertEqual(linea.estado, 'ok')

    def test_editar_resumen_y_naranja(self):
        asistente = self._caso_ac10()
        asistente.action_calcular()
        copa = asistente.linea_ids.filtered(lambda l: l.product_id == self.copa)
        self.assertFalse(copa.no_multiplo)
        copa.product_uom_qty = 220
        self.assertTrue(copa.no_multiplo, '220 con envase de 25 no se redondea: se marca')
        self.assertEqual(copa.product_uom_qty, 220)
        self.assertEqual(copa.categ_origen_id, self.copa.categ_id)
        asistente.linea_ids.filtered(lambda l: l.product_id == self.vaso).unlink()
        asistente.linea_ids = [Command.create({
            'momento': 'cafe', 'product_id': self.mantel_gris.id, 'product_uom_qty': 2})]
        parche, llamadas = self._espiar_consultar()
        with parche:
            asistente.action_recalcular_disponibilidad()
        self.assertEqual(len(llamadas), 1)
        self.assertEqual(llamadas[0][1]['cantidades'][self.copa.id], 220)
        self.assertNotIn(self.vaso.id, llamadas[0][1]['cantidades'])
        self.assertEqual(self._cantidades(asistente, 'cafe'), {self.mantel_gris: 2})
