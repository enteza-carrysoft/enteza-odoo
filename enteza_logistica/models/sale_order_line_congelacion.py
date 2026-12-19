"""Congelación en las líneas del pedido (spec 010, AC2, AC3, AC9, AC26).

Es cambio de material crear, borrar o cambiar `product_id`, `product_uom_qty` o
`product_uom_id` (y `display_type` u `order_id`) de una línea que no sea sección ni nota. La
comprobación va siempre ANTES de `super()`.

Exenciones (líneas que Odoo crea sin que lo pida el usuario), sin `sudo()`:

| Línea | Marca (la pone este módulo en el flujo nativo) | Contenido que se comprueba |
|---|---|---|
| Retraso (`sale_renting`) | `_generate_delay_line` | `product_id` = `company.extra_product` |
| Añadida al validar (`sale_stock`) | `stock.picking._action_done` | `product_uom_qty` = 0 y `move_ids` |
| Recogida de más de lo pedido | `rental.order.wizard.line._apply` | solo `product_uom_qty` y = `qty_delivered` |

Por qué un centinela y no una clave de contexto normal: por RPC/JSON se puede mandar cualquier
clave de contexto con texto, números, listas o diccionarios, pero nunca un objeto Python. La
comprobación es de identidad (`ctx.get(clave) is MARCA`), así que una marca solo existe si la
ha puesto este módulo. Y la marca sola no basta: se comprueba además el contenido.
"""
from odoo import SUPERUSER_ID, api, models
from odoo.tools import float_compare, float_is_zero

from .enteza_marcas import (
    CAMPOS_LINEA, CLAVE_RECOGIDA, CLAVE_RETRASO, CLAVE_VALIDACION, MARCA_RECOGIDA,
    MARCA_RETRASO, MARCA_VALIDACION, valor_cambia)
from .sale_order_congelacion import _texto


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    # ---------------------------------------------------------------- exenciones
    def _enteza_marca(self, clave, marca):
        return self.env.context.get(clave) is marca

    def _enteza_alta_exenta(self, vals):
        pedido = self.env['sale.order'].browse(vals.get('order_id'))
        if (self._enteza_marca(CLAVE_RETRASO, MARCA_RETRASO) and pedido.company_id.extra_product
                and vals.get('product_id') == pedido.company_id.extra_product.id):
            return True
        return bool(
            self._enteza_marca(CLAVE_VALIDACION, MARCA_VALIDACION) and 'move_ids' in vals
            and float_is_zero(vals.get('product_uom_qty') or 0.0, precision_digits=6))

    def _enteza_cambio_material(self, vals):
        """¿`vals` es un cambio de material en esta línea? (descontada la recogida)."""
        self.ensure_one()
        if 'order_id' in vals and valor_cambia(self, 'order_id', vals['order_id']):
            return True
        if 'display_type' in vals and (vals['display_type'] or False) != self.display_type:
            return True
        if self.display_type:
            return False
        campos = [c for c in CAMPOS_LINEA if c in vals and valor_cambia(self, c, vals[c])]
        if campos == ['product_uom_qty'] and self._enteza_marca(CLAVE_RECOGIDA, MARCA_RECOGIDA):
            recogida = vals.get('qty_delivered', self.qty_delivered)
            if float_compare(vals['product_uom_qty'], recogida, precision_digits=6) == 0:
                return False
        return bool(campos)

    # ------------------------------------------------------------------- CRUD
    @api.model_create_multi
    def create(self, vals_list):
        if self.env.uid != SUPERUSER_ID:
            ids = {v['order_id'] for v in vals_list
                   if v.get('order_id') and not v.get('display_type')
                   and not self._enteza_alta_exenta(v)}
            self.env['sale.order'].browse(list(ids))._enteza_exigir_no_congelado()
        lineas = super().create(vals_list)
        lineas.filtered(lambda l: not l.display_type)._enteza_traza('alta')
        return lineas

    def write(self, vals):
        if self.env.uid != SUPERUSER_ID and any(
                c in vals for c in CAMPOS_LINEA + ('order_id', 'display_type')):
            cambiadas = self.filtered(lambda l: l._enteza_cambio_material(vals))
            pedidos = cambiadas.order_id
            if cambiadas and vals.get('order_id'):
                pedidos |= self.env['sale.order'].browse(vals['order_id'])
            pedidos._enteza_exigir_no_congelado()
        vigiladas = self._enteza_lineas_desbloqueadas()
        foto = {l.id: {c: l[c] for c in CAMPOS_LINEA} for l in vigiladas}
        res = super().write(vals)
        vigiladas._enteza_traza_cambios(foto)
        return res

    def unlink(self):
        material = self.filtered(lambda l: not l.display_type)
        if self.env.uid != SUPERUSER_ID:
            material.order_id._enteza_exigir_no_congelado()
        material._enteza_traza('baja')
        return super().unlink()

    # -------------------------------------------------------------------- traza
    def _enteza_lineas_desbloqueadas(self):
        return self.filtered(lambda l: not l.display_type
                             and l.order_id.enteza_estado_congelacion == 'desbloqueado')

    def _enteza_descripcion(self):
        self.ensure_one()
        return '%s × %s %s' % (self.product_id.display_name, self.product_uom_qty,
                               self.product_uom_id.name)

    def _enteza_traza(self, accion):
        for linea in self._enteza_lineas_desbloqueadas():
            texto = (self.env._("Línea añadida con el pedido desbloqueado: %(linea)s",
                                linea=linea._enteza_descripcion()) if accion == 'alta'
                     else self.env._("Línea borrada con el pedido desbloqueado: %(linea)s",
                                     linea=linea._enteza_descripcion()))
            linea.order_id._enteza_nota(texto)

    def _enteza_traza_cambios(self, foto):
        for linea in self.exists():
            partes = []
            for campo in CAMPOS_LINEA:
                antes, ahora = foto[linea.id][campo], linea[campo]
                if antes != ahora:
                    partes.append('%s: %s → %s' % (
                        linea._fields[campo].string, _texto(antes), _texto(ahora)))
            if partes:
                linea.order_id._enteza_nota(self.env._(
                    "Línea cambiada con el pedido desbloqueado (%(producto)s). %(cambios)s",
                    producto=linea.product_id.display_name, cambios='; '.join(partes)))

    # -------------------------------------------------------------- retraso
    def _generate_delay_line(self, *args, **kwargs):
        """Marca de la línea de retraso nativa de `sale_renting` (AC3)."""
        return super(SaleOrderLine, self.with_context(
            **{CLAVE_RETRASO: MARCA_RETRASO}))._generate_delay_line(*args, **kwargs)
