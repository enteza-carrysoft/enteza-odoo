"""Lo que se sirve al navegador: catálogo, cabecera, líneas, totales y semáforo (PRP §6, §8.3).

El catálogo no lleva precios. Los importes son los de las líneas que calcula Odoo con la tarifa de
alquiler, y solo viajan si la compañía los muestra (spec 011, AC21).
"""
from dateutil.relativedelta import relativedelta

from odoo import models

MAX_DISPONIBILIDAD = 50


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # ------------------------------------------------------------------
    # Cabecera, líneas y totales
    # ------------------------------------------------------------------

    def _enteza_portal_payload_cabecera(self):
        self.ensure_one()
        moneda = self.currency_id or self.company_id.currency_id
        return {
            'id': self.id,
            'ref': self.enteza_portal_ref or False,
            'state': self.enteza_portal_state,
            'event_date': self.event_date.isoformat() if self.event_date else False,
            'pickup_date': self._enteza_portal_fecha_local(self.rental_start_date),
            'return_date': self._enteza_portal_fecha_local(self.rental_return_date),
            'fechas_manuales': self.enteza_portal_fechas_manuales,
            'warehouse_name': self.warehouse_id.name or '',
            'semaforo_activo': self.company_id.enteza_portal_semaforo,
            'mostrar_importes': self.company_id.enteza_portal_mostrar_importes,
            'customer_note': self.enteza_portal_customer_note or '',
            'currency': {
                'symbol': moneda.symbol,
                'position': moneda.position,
                'decimals': moneda.decimal_places,
            },
            **self._enteza_portal_payload_evento(),
        }

    def _enteza_portal_payload_lineas(self):
        self.ensure_one()
        con_importe = self.company_id.enteza_portal_mostrar_importes
        filas = []
        for producto, lineas in self._enteza_portal_lineas_cesto().items():
            fila = {'product_id': producto.id, 'qty': self._enteza_portal_unidades(lineas)}
            if con_importe:
                fila['subtotal'] = sum(lineas.mapped('price_subtotal'))
            filas.append(fila)
        return filas

    def _enteza_portal_payload_extra(self):
        return [
            {'name': linea.product_id.display_name, 'qty': linea.product_uom_qty}
            for linea in self._enteza_portal_lineas_extra()
        ]

    def _enteza_portal_payload_totales(self):
        self.ensure_one()
        if not self.company_id.enteza_portal_mostrar_importes:
            return {}
        return {'untaxed': self.amount_untaxed}

    # ------------------------------------------------------------------
    # Catálogo
    # ------------------------------------------------------------------

    def _enteza_portal_productos_habituales(self):
        """Ids de los artículos que el cliente alquiló en los últimos 24 meses."""
        self.ensure_one()
        desde = self._enteza_portal_hoy() - relativedelta(months=24)
        grupos = self.env['sale.order.line'].sudo()._read_group(
            [
                ('order_id.partner_id', 'child_of', self.partner_id.commercial_partner_id.id),
                ('order_id.state', '=', 'sale'),
                ('order_id.date_order', '>=', desde),
                ('product_id', '!=', False),
            ],
            groupby=['product_id'],
        )
        return {producto.id for (producto,) in grupos}

    def _enteza_portal_payload_catalogo(self):
        """Catálogo completo de una vez: se filtra en el navegador."""
        self.ensure_one()
        productos = self.env['product.product'].sudo().search(
            self._enteza_portal_dominio_catalogo())
        habituales = self._enteza_portal_productos_habituales()
        filas = [self._enteza_portal_fila_producto(p, habituales) for p in productos]
        etiquetas = {tag for fila in filas for tag in fila['tag_ids']}
        return {
            'order': self._enteza_portal_payload_cabecera(),
            'event_types': self._enteza_portal_tipos_evento(),
            'categories':[{'id': c.id, 'name': c.name} for c in productos.categ_id],
            'facets': self._enteza_portal_payload_facetas(etiquetas),
            'products': filas,
            'lines': self._enteza_portal_payload_lineas(),
            'extra_lines': self._enteza_portal_payload_extra(),
            'totals': self._enteza_portal_payload_totales(),
        }

    def _enteza_portal_fila_producto(self, producto, habituales):
        return {
            'id': producto.id,
            'code': producto.default_code or '',
            'name': producto.with_context(display_default_code=False).display_name,
            'category_id': producto.categ_id.id or False,
            # Las etiquetas internas no tienen dimensión o no son visibles al cliente.
            'tag_ids': producto.product_tag_ids.filtered(
                lambda t: t.visible_to_customers and t.enteza_facet_id).ids,
            'box': producto.enteza_units_per_box or 0,
            'habitual': producto.id in habituales,
        }

    def _enteza_portal_payload_facetas(self, etiquetas_usadas):
        """Dimensiones con algún valor usado: un desplegable vacío es ruido."""
        facetas = []
        for faceta in self.env['enteza.product.facet'].sudo().search(
                [('portal_visible', '=', True)]):
            tags = faceta.tag_ids.filtered(
                lambda t: t.visible_to_customers and t.id in etiquetas_usadas)
            if tags:
                facetas.append({
                    'id': faceta.id,
                    'name': faceta.name,
                    'multi': faceta.multi,
                    'tags': [{'id': t.id, 'name': t.name} for t in tags],
                })
        return facetas

    # ------------------------------------------------------------------
    # Disponibilidad
    # ------------------------------------------------------------------

    def _enteza_portal_disponibilidad(self, items):
        """`{product_id: color}` para la cantidad tecleada. Nunca devuelve la cantidad libre."""
        self.ensure_one()
        cesto = self._enteza_portal_validar_items(
            items[:MAX_DISPONIBILIDAD] if isinstance(items, list) else items)
        colores = dict.fromkeys(cesto, 'grey')
        if not (self.company_id.enteza_portal_semaforo and self.warehouse_id
                and self.rental_start_date and self.rental_return_date):
            return colores
        lineas = self._enteza_portal_lineas_cesto()
        for producto in self._enteza_portal_productos_servidos(cesto):
            colores[producto.id] = producto._enteza_portal_semaforo(
                cesto[producto.id], self.rental_start_date, self.rental_return_date,
                self.warehouse_id, ignorar_linea=lineas.get(
                    producto, self.env['sale.order.line'])[:1])
        return colores

    def _enteza_portal_guardar_semaforo(self):
        """Fija en cada línea el color que vio el cliente al enviar. Devuelve las rojas."""
        activo = self.company_id.enteza_portal_semaforo
        rojas = self.env['sale.order.line']
        for producto, lineas in self._enteza_portal_lineas_cesto().items():
            color = producto._enteza_portal_semaforo(
                self._enteza_portal_unidades(lineas), self.rental_start_date,
                self.rental_return_date, self.warehouse_id,
                ignorar_linea=lineas[:1]) if activo else 'grey'
            lineas.write({
                'enteza_portal_availability': color,
                'enteza_portal_availability_date': self.env.cr.now(),
            })
            if color == 'red':
                rojas |= lineas
        return rojas
