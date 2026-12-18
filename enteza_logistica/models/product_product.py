from odoo import models


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def _get_active_rental_lines(self, from_date, to_date, ignored_soline_id=False,
                                 warehouse_id=False, **kwargs):
        """Añade, en la misma búsqueda (OR, sin duplicados), las líneas retenidas por lavado.

        Con `rental_pivot_date` (`_get_virtual_unavailable_qty_in_rent`) o artículos con número
        de serie devuelve el nativo tal cual.
        """
        self.ensure_one()
        if kwargs.get('rental_pivot_date') or self.tracking == 'serial':
            return super()._get_active_rental_lines(
                from_date, to_date, ignored_soline_id=ignored_soline_id,
                warehouse_id=warehouse_id, **kwargs)
        extra = [
            ('is_rental', '=', True),
            ('product_id', '=', self.id),
            ('state', '=', 'sale'),
        ]
        if ignored_soline_id:
            extra.append(('id', '!=', ignored_soline_id))
        if warehouse_id:
            extra.append(('order_id.warehouse_id', '=', warehouse_id))
        extra += [
            ('enteza_liberacion_hasta', '>', from_date),
            ('reservation_begin', '<=' if from_date == to_date else '<', to_date),
        ]
        lineas = super(ProductProduct, self.with_context(enteza_lavado_or_domain=extra)
                       )._get_active_rental_lines(
            from_date, to_date, ignored_soline_id=ignored_soline_id,
            warehouse_id=warehouse_id, **kwargs)
        return lineas.with_context(enteza_lavado_or_domain=None)
