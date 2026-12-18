from odoo import api, fields, models


class EntezaLogisticaNave(models.Model):
    _name = 'enteza.logistica.nave'
    _description = 'Nave de almacén'
    _order = 'warehouse_id, codigo'

    name = fields.Char(string="Nombre", required=True)
    codigo = fields.Char(string="Código", required=True)
    warehouse_id = fields.Many2one(
        'stock.warehouse', string="Almacén", required=True, ondelete='restrict', index=True)
    company_id = fields.Many2one(
        'res.company', string="Compañía", related='warehouse_id.company_id',
        store=True, index=True)
    por_defecto = fields.Boolean(
        string="Por defecto del almacén",
        help="Nave que recibe el material de una categoría cuya nave es de otro almacén.")
    active = fields.Boolean(string="Activa", default=True)

    _codigo_unico = models.Constraint(
        'UNIQUE(warehouse_id, codigo)', 'El código de nave ya existe en ese almacén.')
    _por_defecto_unica = models.UniqueIndex(
        '(warehouse_id) WHERE por_defecto IS TRUE AND active IS TRUE',
        'Solo puede haber una nave por defecto activa en cada almacén.')

    @api.model
    def _enteza_nave_para(self, product, warehouse):
        """Nave efectiva de un artículo en un documento del almacén `warehouse`.

        1. La nave de su categoría (efectiva, heredada) si es de ese almacén.
        2. Si no, la nave por defecto activa del almacén.
        3. Si no, vacío («Sin nave»).

        Se busca con el entorno del usuario: la regla multicompañía oculta las naves ajenas
        sin lanzar error (no se lee ningún campo de un registro que no se puede ver).
        """
        if not warehouse:
            return self.browse()
        dominio = [('warehouse_id', '=', warehouse.id)]
        de_categoria = product.categ_id.enteza_nave_efectiva_id
        if de_categoria:
            nave = self.search(dominio + [('id', '=', de_categoria.id)], limit=1)
            if nave:
                return nave
        return self.search(dominio + [('por_defecto', '=', True)], limit=1)
