from odoo import api, fields, models


class ProductCategory(models.Model):
    _inherit = 'product.category'

    # --- Valores propios (los que se editan) ---
    enteza_nave_id = fields.Many2one(
        'enteza.logistica.nave', string="Nave", ondelete='restrict',
        help="Nave donde se guarda el material de esta categoría. Vacío: la de la categoría "
             "padre más cercana que la tenga.")
    enteza_lavado_tipo = fields.Selection(
        [('lavado', "Lavado"), ('revision', "Revisión"), ('ninguno', "Ninguno")],
        string="Familia de lavado",
        help="Vacío: se hereda de la categoría padre más cercana que la tenga.")
    enteza_horas_minimas = fields.Float(string="Horas mínimas", default=0.0)

    # --- Valores efectivos (heredados), almacenados para filtrar y para depender de ellos ---
    enteza_nave_efectiva_id = fields.Many2one(
        'enteza.logistica.nave', string="Nave efectiva",
        compute='_compute_enteza_nave_efectiva', store=True, recursive=True)
    enteza_lavado_tipo_efectivo = fields.Selection(
        [('lavado', "Lavado"), ('revision', "Revisión"), ('ninguno', "Ninguno")],
        string="Familia efectiva",
        compute='_compute_enteza_lavado_tipo_efectivo', store=True, recursive=True)
    enteza_horas_minimas_efectivas = fields.Float(
        string="Horas mínimas efectivas",
        compute='_compute_enteza_horas_efectivas', store=True, recursive=True)
    enteza_lavado_configurado = fields.Boolean(
        string="Familia configurada",
        compute='_compute_enteza_lavado_configurado', store=True, recursive=True)
    enteza_sin_configurar = fields.Boolean(
        string="Sin configurar", compute='_compute_enteza_sin_configurar', store=True)

    @api.depends('enteza_nave_id', 'parent_id.enteza_nave_efectiva_id')
    def _compute_enteza_nave_efectiva(self):
        for categ in self:
            categ.enteza_nave_efectiva_id = (
                categ.enteza_nave_id or categ.parent_id.enteza_nave_efectiva_id)

    @api.depends('enteza_lavado_tipo', 'parent_id.enteza_lavado_tipo_efectivo')
    def _compute_enteza_lavado_tipo_efectivo(self):
        for categ in self:
            categ.enteza_lavado_tipo_efectivo = (
                categ.enteza_lavado_tipo
                or categ.parent_id.enteza_lavado_tipo_efectivo
                or 'ninguno')

    @api.depends('enteza_lavado_tipo', 'enteza_horas_minimas',
                 'parent_id.enteza_horas_minimas_efectivas')
    def _compute_enteza_horas_efectivas(self):
        # Par indivisible con el tipo: las horas son las de la categoría más cercana que
        # tenga tipo informado (un 0 no distingue «sin valor» de «cero horas»).
        for categ in self:
            if categ.enteza_lavado_tipo:
                categ.enteza_horas_minimas_efectivas = categ.enteza_horas_minimas
            else:
                categ.enteza_horas_minimas_efectivas = (
                    categ.parent_id.enteza_horas_minimas_efectivas or 0.0)

    @api.depends('enteza_lavado_tipo', 'parent_id.enteza_lavado_configurado')
    def _compute_enteza_lavado_configurado(self):
        for categ in self:
            categ.enteza_lavado_configurado = bool(
                categ.enteza_lavado_tipo or categ.parent_id.enteza_lavado_configurado)

    @api.depends('enteza_nave_efectiva_id', 'enteza_lavado_configurado')
    def _compute_enteza_sin_configurar(self):
        for categ in self:
            categ.enteza_sin_configurar = (
                not categ.enteza_nave_efectiva_id or not categ.enteza_lavado_configurado)
