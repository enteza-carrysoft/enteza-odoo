"""Orden por uso en los desplegables de artículos del asistente (spec 008, AC5, opción A).

Solo cambia el resultado cuando la llamada lleva el contexto `enteza_boda_orden_ids`, que pone
el asistente en sus campos de mantel y servilleta. Cualquier otro desplegable de artículos de la
instancia sigue llamando al `name_search` nativo, sin cambios.
"""
from odoo import api, models
from odoo.fields import Domain


class ProductProduct(models.Model):
    _inherit = 'product.product'

    @api.model
    def name_search(self, name='', domain=None, operator='ilike', limit=100):
        orden = self.env.context.get('enteza_boda_orden_ids')
        if not orden:
            return super().name_search(name, domain, operator, limit)
        # No se llama a super(): el nativo pone antes los favoritos y corta por `limit` antes
        # de que se pueda ordenar por uso sobre todo el dominio.
        filtro = Domain(domain or Domain.TRUE) & Domain('id', 'in', list(orden))
        if name:
            filtro &= Domain('display_name', operator, name)
        encontrados = set(self.search(filtro).ids)
        ids = [i for i in orden if i in encontrados]
        if limit:
            ids = ids[:limit]
        return [(producto.id, producto.display_name) for producto in self.browse(ids)]
