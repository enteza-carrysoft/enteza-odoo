"""Opciones de cada paso del asistente (spec 008, AC4-AC6 y AC11).

Los dominios de artículos se calculan en Python (medida y color salen del nombre) y se exponen
como campos `*_dominio_ids`; el orden por uso, como listas de ids (`*_orden_ids`) que lee
`product.product.name_search` (AC5, opción A).

`sudo()` solo en tres lecturas (decisión 13 de la spec): `_uso_12_meses`, `_precio_historico`
y `_pedidos_anteriores`. Las tres van filtradas por la compañía del pedido y no escriben nada.
"""
import re

from odoo import api, fields, models
from odoo.tools import float_compare

from ..tools.medidas import _COLOR_CANONICO, normalizar_medida, servilleta_a_juego
from .config import dominio_material

_PALABRA = re.compile(r'[A-ZÁÉÍÓÚÑÜ0-9]+')


def es_mantel(nombre):
    """AC5: un mantel es un artículo cuyo nombre empieza por «MANTEL »."""
    return (nombre or '').upper().startswith('MANTEL ')


def es_servilleta(nombre):
    """AC5: empieza por «SERVILLETA(S) » y no es de aperitivo (25X25 o APERITIVO)."""
    texto = (nombre or '').upper()
    return (texto.startswith(('SERVILLETA ', 'SERVILLETAS '))
            and '25X25' not in texto and 'APERITIVO' not in texto)


def tiene_color(nombre, filtro):
    """AC5: palabra completa, sin mayúsculas, con BLANCO = BLANCA y NEGRO = NEGRA."""
    buscadas = {_COLOR_CANONICO.get(p, p) for p in _PALABRA.findall((filtro or '').upper())}
    if not buscadas:
        return True
    palabras = {_COLOR_CANONICO.get(p, p) for p in _PALABRA.findall((nombre or '').upper())}
    return buscadas <= palabras


class AsistenteDominios(models.Model):
    _inherit = 'enteza.boda.asistente'

    cojin_dominio_ids = fields.Many2many('product.product', compute='_compute_cojin_dominio')
    mantel_coctel_dominio_ids = fields.Many2many('product.product',
                                                 compute='_compute_manteles_coctel')
    mantel_coctel_orden_ids = fields.Json(compute='_compute_manteles_coctel')
    mantel_velador_dominio_ids = fields.Many2many('product.product',
                                                  compute='_compute_manteles_coctel')
    mantel_velador_orden_ids = fields.Json(compute='_compute_manteles_coctel')
    servilleta_dominio_ids = fields.Many2many('product.product',
                                              compute='_compute_servilleta_dominio')
    servilleta_orden_ids = fields.Json(compute='_compute_servilleta_dominio')

    # ------------------------------------------------------------------ material
    def _material(self, dominio_extra=None):
        """AC6: artículos activos, de alquiler, físicos, en Unidades y de la compañía del
        pedido (AC24b: nunca la compañía activa del usuario)."""
        self.ensure_one()
        dominio = dominio_material(self.env) + [
            ('company_id', 'in', [False, self.company_id.id])] + (dominio_extra or [])
        return self.env['product.product'].search(dominio)

    def _manteles(self):
        return self._material([('name', '=ilike', 'MANTEL %')]).filtered(
            lambda p: es_mantel(p.name))

    def _manteles_de(self, formato):
        """Manteles cuya medida está entre las del formato, con el filtro de color (AC5)."""
        if not formato or formato.sin_mantel:
            return self.env['product.product']
        medidas = set(formato.medida_ids.mapped('medida'))
        return self._manteles().filtered(
            lambda p: normalizar_medida(p.name) in medidas
            and tiene_color(p.name, self.color_filtro))

    def _ordenar_por_uso(self, productos):
        """Ids ordenados de más a menos pedidos de 12 meses; a igualdad, por nombre."""
        uso = self._uso_12_meses(productos.ids)
        return [p.id for p in productos.sorted(
            lambda p: (-uso.get(p.id, 0), p.display_name or '', p.id))]

    def _uso_12_meses(self, product_ids):
        """Nº de pedidos de alquiler confirmados de los últimos 365 días, por artículo.

        sudo(): un comercial con «solo mis documentos» no ve los pedidos de los demás y el orden
        le saldría distinto. Solo devuelve recuentos por artículo de la compañía del pedido: no
        expone ningún dato de clientes ni de pedidos (decisión 13).
        """
        if not product_ids:
            return {}
        desde = fields.Datetime.subtract(fields.Datetime.now(), days=365)
        grupos = self.env['sale.order.line'].sudo()._read_group(
            [('product_id', 'in', product_ids), ('order_id.state', '=', 'sale'),
             ('order_id.is_rental_order', '=', True),
             ('order_id.company_id', '=', self.company_id.id),
             ('order_id.date_order', '>=', desde)],
            ['product_id'], ['order_id:count_distinct'])
        return {producto.id: numero for producto, numero in grupos}

    # ------------------------------------------------------------------ computes
    @api.depends('silla_id', 'company_id')
    def _compute_cojin_dominio(self):
        for asistente in self:
            asistente.cojin_dominio_ids = asistente.silla_id.cojin_ids.product_id & (
                asistente._material() if asistente.silla_id else self.env['product.product'])

    def _formato_velador(self):
        return self.env['enteza.boda.formato.mesa'].search(
            [('uso', '=', 'velador'), ('company_id', 'in', [False, self.company_id.id])],
            limit=1)

    @api.depends('mesa_coctel_id', 'company_id')
    def _compute_manteles_coctel(self):
        for asistente in self:
            coctel = asistente._manteles_de(asistente.mesa_coctel_id)
            velador = asistente._manteles_de(asistente._formato_velador())
            asistente.mantel_coctel_dominio_ids = coctel
            asistente.mantel_coctel_orden_ids = asistente._ordenar_por_uso(coctel)
            asistente.mantel_velador_dominio_ids = velador
            asistente.mantel_velador_orden_ids = asistente._ordenar_por_uso(velador)

    def _servilletas(self):
        return self._material([('name', '=ilike', 'SERVILLETA%')]).filtered(
            lambda p: es_servilleta(p.name))

    @api.depends('company_id')
    def _compute_servilleta_dominio(self):
        for asistente in self:
            servilletas = asistente._servilletas()
            asistente.servilleta_dominio_ids = servilletas
            asistente.servilleta_orden_ids = asistente._ordenar_por_uso(servilletas)

    # ------------------------------------------------------------------ servilleta (AC7)
    def _proponer_servilleta(self):
        """Si cambió el mantel de la primera fila (o no hay servilleta), la de la misma
        colección y color; si no hay, la de los ajustes."""
        mantel = self.mesa_ids[:1].mantel_id
        if self.servilleta_id and mantel == self.mantel_base_id:
            return
        servilletas = self.env['product.product'].browse(
            self._ordenar_por_uso(self._servilletas()))
        elegida = False
        if mantel:
            elegida = servilleta_a_juego(mantel.name, [(s.id, s.name) for s in servilletas],
                                         self.ajustes_id._lista_colores())
        self.servilleta_id = elegida or self.ajustes_id.servilleta_defecto_id
        self.mantel_base_id = mantel

    # ------------------------------------------------------------------ precio por plaza
    def _precio_plaza_sugerido(self):
        """AC17-AC18: el acordado con la empresa cliente en esta compañía; si no, el último
        cobrado. Siempre del `commercial_partner_id`."""
        self.ensure_one()
        cliente = self.partner_id.commercial_partner_id.with_company(self.company_id)
        if float_compare(cliente.enteza_precio_plaza, 0.0, precision_digits=2) > 0:
            return cliente.enteza_precio_plaza
        return self._precio_historico()

    def _precio_historico(self):
        """Último precio por plaza > 0 cobrado a este cliente en esta compañía.

        sudo(): el pedido puede ser de otro comercial (decisión 13). Solo lee un precio.
        """
        producto = self.ajustes_id.producto_plaza_id
        if not producto:
            return 0.0
        linea = self.env['sale.order.line'].sudo().search([
            ('product_id', '=', producto.id),
            ('order_id.partner_id', 'child_of', self.partner_id.commercial_partner_id.id),
            ('order_id.state', '=', 'sale'),
            ('order_id.company_id', '=', self.company_id.id),
            ('price_unit', '>', 0)], order='id desc', limit=1)
        return linea.price_unit

    # ------------------------------------------------------------------ bodas anteriores (AC11)
    def _pedidos_anteriores(self):
        """Los 10 pedidos de alquiler confirmados más recientes del cliente en esta compañía,
        con plazas conocidas.

        sudo(): el comercial ve la lista aunque el pedido lo llevara otro (decisión 13), pero
        no puede abrir esos pedidos: el asistente solo copia su nombre, fecha y plazas.
        """
        self.ensure_one()
        producto = self.ajustes_id.producto_plaza_id
        pedidos = self.env['sale.order'].sudo().search([
            ('company_id', '=', self.company_id.id),
            ('partner_id', 'child_of', self.partner_id.commercial_partner_id.id),
            ('is_rental_order', '=', True), ('state', '=', 'sale'),
            ('rental_order_id', '=', False), ('id', '!=', self.order_id.id)],
            order='date_order desc')
        resultado = []
        for pedido in pedidos:
            plazas = pedido.place_number or int(sum(pedido.order_line.filtered(
                lambda linea: producto and linea.product_id == producto
            ).mapped('product_uom_qty')))
            if plazas > 0:
                resultado.append((pedido, plazas))
            if len(resultado) == 10:
                break
        return resultado

    def _cargar_anteriores(self):
        """Rellena la lista de bodas anteriores de P1 sin dar acceso a los pedidos."""
        self.ensure_one()
        elegido = self.anterior_id.pedido_id
        self.anterior_ids.unlink()
        filas = [{'asistente_id': self.id, 'pedido_id': pedido.id, 'plazas': plazas,
                  'name': '%s · %s · %s plazas' % (
                      pedido.name, fields.Date.to_string(pedido.event_date) or '', plazas)}
                 for pedido, plazas in self._pedidos_anteriores()]
        nuevas = self.env['enteza.boda.asistente.anterior'].create(filas)
        self.anterior_id = nuevas.filtered(lambda a: a.pedido_id == elegido)[:1]


class AsistenteAnterior(models.Model):
    _name = 'enteza.boda.asistente.anterior'
    _description = 'Asistente de boda: boda anterior del cliente'
    _order = 'id'

    asistente_id = fields.Many2one('enteza.boda.asistente', required=True, ondelete='cascade',
                                   index=True)
    # Sin acceso de lectura para el comercial si el pedido es de otro: no se muestra.
    pedido_id = fields.Many2one('sale.order', required=True, ondelete='cascade')
    name = fields.Char('Boda', required=True)
    plazas = fields.Integer('Plazas')
