"""Cálculo de la propuesta y del resumen del asistente (spec 008, AC8-AC15).

Arriba, las funciones puras (sin ORM, guía §4.1): se prueban sin base de datos. Abajo, la
propuesta (§4.2) y `action_calcular` (§4.3). Ningún factor del negocio está aquí: todos salen de
la configuración y de los ajustes (AC12).
"""
import logging
import math
import time
import unicodedata
from collections import defaultdict

from odoo import models
from odoo.tools import float_round

from ..tools.medidas import normalizar_medida
from .config import MOMENTOS, TIPO_PIEZA

_logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------- funciones puras
def cantidad_base(base, factor, plazas, platos=1, camareros=0):
    """Cantidad de una regla sin duración, margen ni redondeo (AC8)."""
    if base == 'plaza':
        return plazas * factor
    if base == 'plato':
        return plazas * platos * factor
    if base == 'cada_n':
        return math.ceil(float_round(plazas / factor, precision_digits=6)) if factor else 0
    if base == 'camarero':
        return camareros * factor
    if base == 'fija':
        return factor
    raise ValueError(base)


def con_margen(qty, margen, aplica):
    return qty * (1 + margen / 100.0) if aplica else qty


def redondear_envase(qty, envase):
    """Hacia arriba al múltiplo del envase, o a la unidad (AC9). Antes se limpia el ruido de
    coma flotante: 220,00000001 con envase de 25 da 225, no 250."""
    qty = float_round(qty, precision_digits=6)
    paso = envase if envase and envase > 1 else 1
    return int(float_round(qty / paso, precision_digits=0, rounding_method='UP')) * paso


def _sin_acentos(texto):
    return ''.join(c for c in unicodedata.normalize('NFD', texto or '')
                   if unicodedata.category(c) != 'Mn').strip().lower()


MOMENTO_POR_NOMBRE = {_sin_acentos(nombre): clave for clave, nombre in MOMENTOS}
MOMENTO_POR_NOMBRE.update({clave: clave for clave, _nombre in MOMENTOS})


class AsistenteCalculo(models.Model):
    _inherit = 'enteza.boda.asistente'

    # ------------------------------------------------------------------ ayudantes
    def _material_valido(self, producto):
        """AC6, artículo a artículo (las reglas y las bodas anteriores no pasan por un dominio)."""
        unidad = self.env.ref('uom.product_uom_unit')
        return bool(producto and producto.active and producto.rent_ok
                    and producto.type == 'consu' and producto.uom_id == unidad
                    and producto.company_id in (self.env['res.company'], self.company_id))

    def _factor_duracion(self):
        ajustes = self.ajustes_id
        return {'corta': ajustes.duracion_corta, 'larga': ajustes.duracion_larga}.get(
            self.duracion_barra, 1.0)

    def _momentos_marcados(self):
        return [clave for clave, _nombre in MOMENTOS if self['con_%s' % clave]]

    def _cumple(self, condicion):
        if condicion == 'siempre':
            return True
        campo = {'cuchara': 'con_cuchara', 'pescado': 'con_pescado', 'postre': 'con_postre',
                 'pan': 'con_pan', 'te': 'con_te', 'ceniceros': 'con_ceniceros',
                 'veladores': 'con_veladores'}.get(condicion, condicion)
        return bool(self[campo])

    @staticmethod
    def _factor_mantel(formato, mantel):
        medida = normalizar_medida(mantel.name)
        fila = formato.medida_ids.filtered(lambda m: m.medida == medida)[:1]
        return fila.factor if fila else 0.0

    # ------------------------------------------------------------------ propuesta (§4.2)
    def _propuesta(self):
        """Lista de `(momento, producto, cantidad sin redondear, origen)` y las notas."""
        self.ensure_one()
        filas, notas = [], []

        def poner(momento, producto, qty, origen):
            if not producto or qty <= 0:
                return
            if not self._material_valido(producto):
                notas.append(self.env._('%(articulo)s (%(origen)s) no es material de alquiler '
                                        'activo en Unidades: se omite.',
                                        articulo=producto.display_name, origen=origen))
                return
            filas.append((momento, producto, qty, origen))

        if self.origen == 'anterior':
            self._propuesta_desde_anterior(poner, notas)
            return filas, notas
        margen = int(self.margen or 0)
        if self.con_coctel:
            self._propuesta_coctel(poner)
        if self.con_banquete:
            self._propuesta_banquete(poner, margen)
        self._propuesta_reglas(poner, notas, margen)
        return filas, notas

    def _propuesta_coctel(self, poner):
        _ = self.env._
        plazas = self.plazas
        mesa = self.mesa_coctel_id
        if mesa:
            numero = cantidad_base('cada_n', mesa.comensales, plazas)
            poner('coctel', mesa.product_id, numero, _('Mesas altas'))
            if self.mantel_coctel_id:
                poner('coctel', self.mantel_coctel_id,
                      numero * self._factor_mantel(mesa, self.mantel_coctel_id),
                      _('Manteles de mesa alta'))
        velador = self._formato_velador()
        if self.con_veladores and velador:
            numero = cantidad_base('cada_n', velador.comensales, plazas)
            poner('coctel', velador.product_id, numero, _('Veladores'))
            if self.mantel_velador_id:
                poner('coctel', self.mantel_velador_id,
                      numero * self._factor_mantel(velador, self.mantel_velador_id),
                      _('Manteles de velador'))
        ajustes = self.ajustes_id
        poner('coctel', ajustes.servilleta_coctel_id, plazas * ajustes.servilleta_coctel_factor,
              _('Servilletas de aperitivo'))

    def _propuesta_banquete(self, poner, margen):
        _ = self.env._
        for fila in self.mesa_ids:
            formato, numero = fila.formato_id, fila.numero
            poner('banquete', formato.product_id, numero, _('Mesas %s', formato.name))
            if fila.mantel_id and not formato.sin_mantel:
                poner('banquete', fila.mantel_id, numero * self._factor_mantel(formato,
                                                                               fila.mantel_id),
                      _('Manteles %s', formato.name))
            if fila.muleton_id:
                poner('banquete', fila.muleton_id, numero, _('Muletones %s', formato.name))
            for extra in formato.extra_ids:
                poner('banquete', extra.product_id, numero * extra.por_mesa,
                      _('Piezas por mesa %s', formato.name))
        poner('banquete', self.silla_id.product_id, self.plazas, _('Sillas'))
        if not self.sin_cojin:
            poner('banquete', self.cojin_id, self.plazas, _('Cojines'))
        poner('banquete', self.servilleta_id, con_margen(self.plazas, margen, True),
              _('Servilletas'))

    def _propuesta_reglas(self, poner, notas, margen):
        momentos = self._momentos_marcados()
        reglas = self.env['enteza.boda.regla'].search([
            ('momento', 'in', momentos), ('company_id', 'in', [False, self.company_id.id])])
        colecciones = {'vajilla': self.vajilla_id, 'cuberteria': self.cuberteria_id,
                       'cristaleria': self.cristaleria_id}
        piezas = dict(self.env['enteza.boda.regla']._fields['pieza'].selection)
        duracion = self._factor_duracion()
        for regla in reglas.filtered(lambda r: self._cumple(r.condicion)):
            producto = regla.product_id
            if regla.destino == 'pieza':
                coleccion = colecciones[TIPO_PIEZA[regla.pieza]]
                producto = coleccion.pieza_ids.filtered(
                    lambda p, pieza=regla.pieza: p.pieza == pieza)[:1].product_id
                producto = producto or regla.producto_reserva_id
                if not producto:
                    notas.append(self.env._(
                        '%(coleccion)s no tiene %(pieza)s: añádelo a mano.',
                        coleccion=coleccion.name or self.env._('No hay colección elegida y'),
                        pieza=piezas[regla.pieza].lower()))
                    continue
            qty = cantidad_base(regla.base, regla.factor, self.plazas, int(self.platos),
                                self.camareros)
            if regla.factor_duracion:
                qty *= duracion
            qty = con_margen(qty, margen, regla.aplica_margen)
            poner(regla.momento, producto, qty, self.env._('Regla'))

    def _propuesta_desde_anterior(self, poner, notas):
        """AC11: escala las líneas de material de la boda elegida, sin margen.

        sudo(): el pedido anterior puede ser de otro comercial (decisión 13). Solo se leen
        artículos, cantidades y nombres de sección.
        """
        anterior = self.anterior_id
        if not anterior or anterior.plazas <= 0:
            return
        proporcion = self.plazas / anterior.plazas
        momento = 'banquete'
        for linea in anterior.pedido_id.sudo().order_line.sorted(lambda l: (l.sequence, l.id)):
            if linea.display_type == 'line_section':
                momento = MOMENTO_POR_NOMBRE.get(_sin_acentos(linea.name), 'banquete')
                continue
            producto = linea.product_id
            if linea.display_type or not producto or producto.type != 'consu':
                continue
            poner(momento, self.env['product.product'].browse(producto.id),
                  linea.product_uom_qty * proporcion, self.env._('Boda anterior'))

    # ------------------------------------------------------------------ cálculo (§4.3)
    def _calcular(self):
        self.action_calcular()

    def action_calcular(self):
        self._rehacer_propuesta()
        self.action_recalcular_disponibilidad()
        return self._accion_reabrir()

    def _rehacer_propuesta(self):
        """Rehace las líneas y las notas de la propuesta. No consulta existencias: el portal usa
        solo esta parte (spec 015)."""
        self.ensure_one()
        self.linea_ids.unlink()
        filas, notas = self._propuesta()
        sumas, origenes, orden = defaultdict(float), {}, []
        for momento, producto, qty, origen in filas:
            clave = (momento, producto)
            if clave not in sumas:
                orden.append(clave)
                origenes[clave] = origen
            sumas[clave] += qty
        existentes = self.order_id.order_line.filtered(
            lambda l: not l.display_type and not l.enteza_boda_asistente_id)
        vals_list = []
        for secuencia, (momento, producto) in enumerate(orden, start=1):
            envase = producto._enteza_envase_uom()
            qty = redondear_envase(sumas[momento, producto],
                                   int(envase.relative_factor) if envase else 1)
            if qty <= 0:
                continue
            vals_list.append({
                'asistente_id': self.id, 'momento': momento, 'sequence': secuencia,
                'product_id': producto.id, 'product_origen_id': producto.id,
                'product_uom_qty': qty, 'origen': origenes[momento, producto],
                'linea_existente_id': existentes.filtered(
                    lambda l, p=producto: l.product_id == p)[:1].id,
            })
        self.env['enteza.boda.asistente.linea'].create(vals_list)
        self.notas_calculo = '\n'.join(notas) or False

    def action_recalcular_disponibilidad(self):
        """AC13-AC14: una sola consulta, con las fechas y el almacén de P1 y la cantidad total
        de cada artículo sumada entre momentos."""
        self.ensure_one()
        lineas = self.linea_ids
        if not lineas:
            return self._accion_reabrir()
        totales = defaultdict(float)
        for linea in lineas:
            totales[linea.product_id.id] += linea.product_uom_qty
        inicio = time.monotonic()
        resultado = self.env['enteza.disponibilidad'].consultar(
            list(totales), self.warehouse_id.id, self.fecha_inicio, self.fecha_fin,
            cantidades=dict(totales))
        _logger.info('Asistente de boda %s: disponibilidad de %s artículos en %.2f s',
                     self.id, len(totales), time.monotonic() - inicio)
        por_producto = {fila['product_id']: fila for fila in resultado}
        for linea in lineas:
            fila = por_producto.get(linea.product_id.id)
            linea.write({
                'sin_control': not fila,
                'disponible': fila['disponible'] if fila else 0.0,
                'prestable': fila['prestable'] if fila else 0.0,
                'falta': fila.get('falta', 0.0) if fila else 0.0,
            })
        return self._accion_reabrir()

    def action_volver_a_calcular(self):
        """Descarta las ediciones del resumen y rehace la propuesta."""
        return self.action_calcular()
