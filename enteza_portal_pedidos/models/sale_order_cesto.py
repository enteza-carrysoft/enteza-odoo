"""Guardado idempotente del cesto completo (PRP v2 §2.2; spec 011, AC5, AC12 y AC32).

El navegador manda siempre el cesto ENTERO y aquí se reconcilia: repetir la llamada deja el mismo
resultado. Solo se tocan las líneas cuyo artículo sirve el portal; lo que haya añadido el comercial
(portes, precio por plaza, un artículo oculto) se conserva.
"""
import math

from odoo import _, models
from odoo.exceptions import ValidationError
from odoo.tools import float_compare

MAX_LINEAS = 500
MAX_UNIDADES = 1000000


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # ------------------------------------------------------------------
    # Validación de lo que llega del navegador
    # ------------------------------------------------------------------

    def _enteza_portal_validar_items(self, items):
        """`[{product_id, qty}]` del navegador → `{product_id: qty}`, o `ValidationError`."""
        if not isinstance(items, list) or len(items) > MAX_LINEAS:
            raise ValidationError(_("La lista de artículos no es válida."))
        cesto = {}
        for item in items:
            pid = item.get('product_id') if isinstance(item, dict) else None
            if not isinstance(pid, int) or isinstance(pid, bool):
                raise ValidationError(_("Hay un artículo que no es válido."))
            qty = item.get('qty') or 0
            if (isinstance(qty, bool) or not isinstance(qty, (int, float))
                    or not math.isfinite(qty) or not 0 <= qty <= MAX_UNIDADES):
                raise ValidationError(_("Hay una cantidad que no es válida. Revísala."))
            cesto[pid] = cesto.get(pid, 0.0) + qty
        return cesto

    # ------------------------------------------------------------------
    # Qué líneas son del cesto
    # ------------------------------------------------------------------

    def _enteza_portal_dominio_catalogo(self):
        """Lo que el portal sirve. `type='consu'`: hay servicios marcados como alquilables."""
        return [
            ('rent_ok', '=', True),
            ('type', '=', 'consu'),
            ('enteza_portal_ok', '=', True),
            ('active', '=', True),
        ]

    def _enteza_portal_productos_servidos(self, ids):
        return self.env['product.product'].sudo().search(
            [('id', 'in', list(ids))] + self._enteza_portal_dominio_catalogo())

    def _enteza_portal_lineas_cesto(self):
        """`{producto: líneas}` de los artículos que sirve el portal."""
        self.ensure_one()
        lineas = self.order_line.filtered('product_id')
        servidos = self._enteza_portal_productos_servidos(lineas.product_id.ids)
        return {
            producto: lineas.filtered(lambda l, p=producto: l.product_id == p)
            for producto in servidos
        }

    def _enteza_portal_lineas_extra(self):
        """Líneas con artículo que no son del cesto: las ha puesto el comercial."""
        self.ensure_one()
        lineas = self.order_line.filtered('product_id')
        servidos = self._enteza_portal_productos_servidos(lineas.product_id.ids)
        return lineas.filtered(lambda l: l.product_id not in servidos)

    def _enteza_portal_unidades(self, lineas):
        """Suma en la unidad base del artículo (una línea puede ir en otra unidad)."""
        return sum(
            linea.product_id._enteza_a_unidad_base(linea.product_uom_qty, linea.product_uom_id)
            for linea in lineas)

    # ------------------------------------------------------------------
    # Reconciliación
    # ------------------------------------------------------------------

    def _enteza_portal_reconciliar_lineas(self, items, avisos):
        """Deja las líneas del cesto igual que `items`. Añade a `avisos` lo que no bloquea.

        :return: avisos de envase por artículo, para señalar la fila en la rejilla.
        """
        self.ensure_one()
        cesto = {pid: qty for pid, qty in self._enteza_portal_validar_items(items).items() if qty}
        productos = {p.id: p for p in self._enteza_portal_productos_servidos(cesto)}
        if len(productos) < len(cesto):
            avisos.append(_(
                "Algunos artículos de tu cesto ya no están disponibles en el portal y no se han "
                "guardado."))
            cesto = {pid: qty for pid, qty in cesto.items() if pid in productos}

        actuales = {p.id: lineas for p, lineas in self._enteza_portal_lineas_cesto().items()}
        sobrantes = self.env['sale.order.line']
        for pid, lineas in actuales.items():
            if pid not in cesto:
                sobrantes |= lineas
            else:
                sobrantes |= self._enteza_portal_ajustar_lineas(
                    productos[pid], lineas, cesto[pid])
        sobrantes.sudo().unlink()

        nuevas = [
            self._enteza_portal_vals_linea(productos[pid], qty)
            for pid, qty in cesto.items() if pid not in actuales
        ]
        if nuevas:
            self.env['sale.order.line'].sudo().with_context(in_rental_app=True).create(nuevas)

        cambios = [(productos[pid], qty) for pid, qty in cesto.items()]
        avisos.extend(self._enteza_portal_errores_envase(cambios))
        return [
            aviso for producto, qty in cambios
            if (aviso := self._enteza_portal_check_multiplo(producto, qty))
        ]

    def _enteza_portal_ajustar_lineas(self, producto, lineas, qty):
        """Lleva las líneas de un artículo a `qty`. Devuelve las que sobran."""
        total = self._enteza_portal_unidades(lineas)
        if float_compare(total, qty, precision_rounding=producto.uom_id.rounding) == 0:
            return self.env['sale.order.line']
        vals = {'product_uom_qty': qty}
        if lineas[0].product_uom_id != producto.uom_id:
            vals['product_uom_id'] = producto.uom_id.id
        lineas[0].write(vals)
        return lineas[1:]

    def _enteza_portal_vals_linea(self, producto, qty):
        return {
            'order_id': self.id,
            'product_id': producto.id,
            'product_uom_qty': qty,
            'product_uom_id': producto.uom_id.id,
            # `in_rental_app` no fija este valor por defecto en la línea.
            'is_rental': True,
        }

    def _enteza_portal_check_multiplo(self, producto, qty):
        """`None` si `qty` encaja en el envase; si no, los dos redondeos propuestos."""
        multiplo = producto.enteza_units_per_box or 0.0
        if not multiplo or qty <= 0:
            return None
        cercano = round(qty / multiplo) * multiplo
        if float_compare(cercano, qty, precision_rounding=producto.uom_id.rounding) == 0:
            return None
        return {
            'product_id': producto.id,
            'product_name': producto.display_name,
            'qty': qty,
            'box': multiplo,
            'round_down': math.floor(qty / multiplo) * multiplo,
            'round_up': math.ceil(qty / multiplo) * multiplo,
        }

    # ------------------------------------------------------------------
    # Guardar
    # ------------------------------------------------------------------

    def _enteza_portal_guardar(self, header=None, lines=None, customer_note=None, evento=None):
        """Guarda lo que venga (fechas, evento, cesto o comentario) y devuelve el estado real."""
        self.ensure_one()
        self._enteza_portal_check_composing()

        avisos, avisos_fechas = [], []
        if header:
            avisos_fechas = self._enteza_portal_escribir_header(header)
        if evento is not None:
            self._enteza_portal_escribir_evento(evento)
        if customer_note is not None:
            if not isinstance(customer_note, str):
                raise ValidationError(_("El comentario no es válido."))
            self.enteza_portal_customer_note = customer_note.strip()[:5000]
        avisos_envase = []
        if lines is not None:
            avisos_envase = self._enteza_portal_reconciliar_lineas(lines, avisos)

        return {
            'order': self._enteza_portal_payload_cabecera(),
            'lines': self._enteza_portal_payload_lineas(),
            'extra_lines': self._enteza_portal_payload_extra(),
            'totals': self._enteza_portal_payload_totales(),
            'date_warnings': avisos_fechas,
            'warnings': avisos,
            'box_warnings': avisos_envase,
        }
