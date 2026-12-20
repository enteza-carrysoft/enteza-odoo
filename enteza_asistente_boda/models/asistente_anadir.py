"""«Añadir al pedido» (spec 008, AC1, AC2b, AC16, AC17, AC19-AC21; guía §4.4 y arquitectura §5.3).

Todo ocurre en la transacción de la llamada: cualquier `UserError` deshace lo hecho (AC16).
No confirma el pedido.
"""
from collections import OrderedDict
from datetime import date, datetime

from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

# Asistente -> pedido, en el orden en que se muestran en el chatter (AC2b)
CABECERA_P1 = [('fecha_boda', 'event_date'), ('fecha_inicio', 'rental_start_date'),
               ('fecha_fin', 'rental_return_date'), ('warehouse_id', 'warehouse_id')]


def _texto(valor):
    if hasattr(valor, 'display_name'):
        return valor.display_name or ''
    if isinstance(valor, datetime):
        return fields.Datetime.to_string(valor)
    if isinstance(valor, date):
        return fields.Date.to_string(valor)
    return '' if valor in (False, None) else str(valor)


class AsistenteAnadir(models.Model):
    _inherit = 'enteza.boda.asistente'

    aviso_plaza = fields.Boolean(compute='_compute_avisos')
    aviso_descuento = fields.Text(compute='_compute_avisos')
    aviso_modificadas = fields.Text(compute='_compute_avisos')

    # ------------------------------------------------------------------ avisos (AC19, AC20)
    @api.depends('cobro', 'order_id.order_line.discount', 'order_id.order_line.price_unit',
                 'order_id.order_line.product_uom_qty', 'ajustes_id')
    def _compute_avisos(self):
        for asistente in self:
            lineas = asistente.order_id.order_line.filtered(lambda l: not l.display_type)
            manuales = lineas.filtered(lambda l: not l.enteza_boda_asistente_id)
            plaza = asistente.ajustes_id.producto_plaza_id
            por_articulo = asistente.cobro == 'articulo'
            asistente.aviso_plaza = por_articulo and bool(
                plaza and manuales.filtered(lambda l: l.product_id == plaza))
            al_100 = manuales.filtered(lambda l: float_compare(
                l.discount, 100.0, precision_digits=2) == 0) if por_articulo else manuales[:0]
            asistente.aviso_descuento = '\n'.join(al_100.mapped('name')) or False
            cambiadas = []
            for linea in lineas.filtered(
                    lambda l: l.enteza_boda_huella and l.enteza_boda_asistente_id):
                actual = linea._enteza_huella_actual()
                if actual != linea.enteza_boda_huella:
                    cambiadas.append(self.env._(
                        '%(articulo)s: el asistente dejó %(antes)s y ahora es %(ahora)s '
                        '(cantidad|precio|descuento)', articulo=linea.product_id.display_name,
                        antes=linea.enteza_boda_huella, ahora=actual))
            asistente.aviso_modificadas = '\n'.join(cambiadas) or False

    # ------------------------------------------------------------------ añadir
    def action_anadir(self):
        self.ensure_one()
        order = self.order_id
        order.check_access('write')
        _ = self.env._
        if order.state not in ('draft', 'sent') or not order.is_rental_order \
                or order.rental_order_id:
            raise UserError(_('El pedido %s ya no es un presupuesto de alquiler: no se ha '
                              'añadido nada.', order.name))
        por_plaza = self.cobro == 'plaza'
        if por_plaza:
            self._comprobar_antes_plaza(order)
        cambios, escritos = self._escribir_cabecera(order)
        self._borrar_lo_propio(order)
        tratadas = self._aplicar_existentes(order, por_plaza)
        creadas = self._crear_secciones_y_lineas(order, self.linea_ids - tratadas, por_plaza)
        if por_plaza:
            self._linea_plaza(order, creadas)
        self._reponer_cabecera(order, escritos)
        if por_plaza:
            self._comprobar_cobro_plaza(order)
        for linea in order.order_line.filtered(lambda l: l.enteza_boda_asistente_id == self
                                               and not l.display_type):
            linea.enteza_boda_huella = linea._enteza_huella_actual()
        order.message_post(body=self._resumen_html(cambios, len(creadas)))
        return {'type': 'ir.actions.act_window_close'}

    def _comprobar_antes_plaza(self, order):
        _ = self.env._
        if self.num_lineas_plaza > 1:
            raise UserError(_('El pedido tiene %s líneas de precio por plaza; deja una sola y '
                              'vuelve a añadir.', self.num_lineas_plaza))
        if order.currency_id != order.company_id.currency_id:
            raise UserError(_('La tarifa del pedido está en %(moneda)s y el precio por plaza en '
                              '%(propia)s: usa el cobro por artículo.',
                              moneda=order.currency_id.name,
                              propia=order.company_id.currency_id.name))
        if float_compare(self.precio_plaza, 0.0, precision_digits=2) <= 0:
            raise UserError(_('Con el cobro por plaza hace falta un precio por plaza.'))

    def _valores_p1(self):
        return {'event_date': self.fecha_boda, 'rental_start_date': self.fecha_inicio,
                'rental_return_date': self.fecha_fin, 'warehouse_id': self.warehouse_id}

    def _escribir_cabecera(self, order):
        """AC2b: place_number siempre; los otros cuatro, solo si cambiaron en P1 respecto a como
        estaba el pedido al abrir el asistente. Antes de crear las líneas."""
        inicial = self.cabecera_inicial or {}
        valores = self._valores_p1()
        vals, cambios = {'place_number': self.plazas}, []
        if order.place_number != self.plazas:
            cambios.append((order._fields['place_number'].string, order.place_number,
                            self.plazas))
        for _campo, campo_pedido in CABECERA_P1:
            nuevo = valores[campo_pedido]
            como_texto = nuevo.id if campo_pedido == 'warehouse_id' else _texto(nuevo)
            if como_texto == inicial.get(campo_pedido):
                continue
            cambios.append((order._fields[campo_pedido].string, order[campo_pedido], nuevo))
            vals[campo_pedido] = nuevo.id if campo_pedido == 'warehouse_id' else nuevo
        order.write(vals)
        return cambios, list(vals)

    def _reponer_cabecera(self, order, escritos):
        """AC2b: si Odoo cambió por su cuenta algo de lo que se escribió al crear las líneas
        (`_rental_set_dates` de rental_custom), se vuelve a poner el valor de P1."""
        valores = dict(self._valores_p1(), place_number=self.plazas)
        reponer = {}
        for campo in escritos:
            if order[campo] != valores[campo]:
                valor = valores[campo]
                reponer[campo] = valor.id if campo == 'warehouse_id' else valor
        if reponer:
            order.write(reponer)

    def _borrar_lo_propio(self, order):
        """AC20: líneas y secciones de pasadas anteriores del asistente en este pedido."""
        order.order_line.filtered('enteza_boda_asistente_id').unlink()

    def _aplicar_existentes(self, order, por_plaza):
        """AC20: sumar, sustituir o dejar en la línea manual, una vez por artículo con la
        cantidad total de todos los momentos. Devuelve las líneas del resumen ya tratadas."""
        tratadas = self.linea_ids.filtered(
            lambda l: l.linea_existente_id.exists() and l.linea_existente_id.order_id == order)
        por_linea = OrderedDict()
        for linea in tratadas:
            por_linea.setdefault(linea.linea_existente_id, []).append(linea)
        for existente, lineas in por_linea.items():
            accion = lineas[0].accion_existente
            if accion == 'dejar':
                continue
            total = sum(linea.product_uom_qty for linea in lineas)
            vals = {'product_uom_qty': existente.product_uom_qty + total if accion == 'sumar'
                    else total}
            if por_plaza:
                vals.update(discount=100.0, enteza_boda_cobro='material')
            existente.write(vals)
        return tratadas

    def _nombres_momento(self):
        campo = self.env['enteza.boda.asistente.linea']._fields['momento']
        return dict(campo._description_selection(self.env))

    def _crear_secciones_y_lineas(self, order, lineas, por_plaza):
        """AC16: una sección por momento, en un solo `create`. Las líneas a 0 no se crean."""
        lineas = lineas.filtered(lambda l: l.product_uom_qty > 0)
        secuencia = max(order.order_line.mapped('sequence') or [0]) + 1
        nombres = self._nombres_momento()
        vals_list = []
        for momento in OrderedDict.fromkeys(lineas.sorted(
                lambda l: (l.momento_orden, l.sequence, l.id)).mapped('momento')):
            vals_list.append({'order_id': order.id, 'display_type': 'line_section',
                              'name': nombres[momento], 'sequence': secuencia,
                              'enteza_boda_asistente_id': self.id})
            secuencia += 1
            for linea in lineas.filtered(lambda l, m=momento: l.momento == m):
                vals = {'order_id': order.id, 'product_id': linea.product_id.id,
                        'product_uom_qty': linea.product_uom_qty,
                        'product_uom_id': linea.product_id.uom_id.id, 'is_rental': True,
                        'sequence': secuencia, 'enteza_boda_asistente_id': self.id}
                if por_plaza:
                    vals.update(discount=100.0, enteza_boda_cobro='material')
                vals_list.append(vals)
                secuencia += 1
        return self.env['sale.order.line'].with_context(in_rental_app=True).create(vals_list)

    def _linea_plaza(self, order, creadas):
        """AC17: una sola línea de precio por plaza, antes de la primera sección. Se crea sin
        precio y luego se escribe, para que quede como precio manual (como las de producción)."""
        producto = self.ajustes_id.producto_plaza_id
        if not producto:
            raise UserError(self.env._('Falta el artículo de precio por plaza en los ajustes del '
                                       'asistente de %s.', self.company_id.name))
        linea = order.order_line.filtered(lambda l: l.product_id == producto)[:1]
        if not linea:
            secciones = creadas.filtered('display_type')
            linea = self.env['sale.order.line'].with_context(in_rental_app=True).create({
                'order_id': order.id, 'product_id': producto.id,
                'product_uom_qty': self.plazas, 'product_uom_id': producto.uom_id.id,
                'is_rental': True, 'enteza_boda_asistente_id': self.id,
                'sequence': min(secciones.mapped('sequence') or [1]) - 1})
            linea.write({'price_unit': self.precio_plaza, 'enteza_boda_cobro': 'plaza'})
        else:
            linea.write({'product_uom_qty': self.plazas, 'price_unit': self.precio_plaza,
                         'enteza_boda_cobro': 'plaza'})

    def _comprobar_cobro_plaza(self, order):
        """Relee lo escrito: si Odoo recalculó algo, se deshace todo (arquitectura §5.3)."""
        order.order_line.invalidate_recordset()
        lineas = order.order_line
        plaza = lineas.filtered(lambda l: l.enteza_boda_cobro == 'plaza')
        material = lineas.filtered(lambda l: l.enteza_boda_cobro == 'material')
        precision = self.env['decimal.precision'].precision_get('Product Price')
        mal = len(plaza) != 1 or float_compare(plaza.price_unit, self.precio_plaza,
                                               precision_digits=precision) != 0
        mal = mal or any(float_compare(l.discount, 100.0, precision_digits=2) != 0
                         for l in material)
        if mal:
            raise UserError(self.env._('Odoo ha recalculado el cobro por plaza; avisa a sistemas. '
                                       'No se ha añadido nada.'))

    def _resumen_html(self, cambios, creadas):
        """AC21: resumen de las respuestas en el chatter, con los cambios de cabecera."""
        _ = self.env._
        nombres = self._nombres_momento()
        momentos = ', '.join(nombres[m] for m in self._momentos_marcados())
        partes = [_('%s plazas', self.plazas)]
        if self.cobro == 'plaza':
            partes.append(_('cobro por plaza a %s', self.precio_plaza))
        else:
            partes.append(_('cobro por artículo'))
        if self.origen == 'anterior':
            partes.append(_('a partir de %s', self.anterior_id.name))
        else:
            partes.append(_('momentos: %s', momentos))
            if self.con_banquete:
                partes.append(_('mesas: %s', ', '.join(
                    '%s × %s' % (fila.formato_id.name, fila.numero) for fila in self.mesa_ids)))
                partes.append(_('silla: %s', self.silla_id.display_name or '-'))
                partes.append(_('cojín: %s', self.cojin_id.display_name or _('sin cojín')))
                partes.append(_('colecciones: %s', ', '.join(filter(None, (
                    self.vajilla_id.name, self.cuberteria_id.name, self.cristaleria_id.name)))
                    or '-'))
            partes.append(_('margen: %s %%', self.margen))
        partes.append(_('%s líneas creadas', creadas))
        cuerpo = Markup('<p><b>%s</b></p><ul>%s</ul>') % (
            _('Asistente de boda'),
            Markup('').join(Markup('<li>%s</li>') % parte for parte in partes))
        if cambios:
            cuerpo += Markup('<p>%s</p><ul>%s</ul>') % (_('Cambios en la cabecera:'), Markup(
                '').join(Markup('<li>%s: %s → %s</li>') % (
                    etiqueta, _texto(antes), _texto(despues))
                for etiqueta, antes, despues in cambios))
        if self.notas_calculo:
            cuerpo += Markup('<p>%s</p>') % escape(self.notas_calculo)
        return cuerpo
