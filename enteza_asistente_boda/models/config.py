"""Configuración del asistente de boda (spec 008, AC12 y AC22).

Todo factor del negocio vive aquí, en datos editables por el responsable de ventas, y no en el
código del cálculo. Los registros sin compañía valen para las dos (el catálogo es común).
"""
from odoo import api, fields, models
from odoo.exceptions import ValidationError

PIEZAS = [
    # vajilla
    ('presentacion', 'Plato de presentación'), ('llano', 'Plato llano'), ('hondo', 'Plato hondo'),
    ('postre', 'Plato de postre'), ('pan', 'Plato de pan'), ('plato_cafe', 'Plato de café'),
    ('taza_cafe', 'Taza de café'), ('taza_te', 'Taza de té'),
    # cubertería
    ('tenedor_mesa', 'Tenedor de mesa'), ('cuchillo_mesa', 'Cuchillo de mesa'),
    ('cuchara_mesa', 'Cuchara de mesa'), ('tenedor_pescado', 'Tenedor de pescado'),
    ('pala_pescado', 'Pala de pescado'), ('tenedor_postre', 'Tenedor de postre'),
    ('cuchara_postre', 'Cuchara de postre'), ('cuchillo_postre', 'Cuchillo de postre'),
    ('cuchara_moka', 'Cuchara de moka'),
    # cristalería
    ('copa_agua', 'Copa de agua'), ('copa_tinto', 'Copa de vino tinto'),
    ('copa_blanco', 'Copa de vino blanco'), ('copa_cava', 'Copa de cava'),
]
# Qué tipo de colección resuelve cada pieza
TIPO_PIEZA = {p: 'vajilla' for p in ('presentacion', 'llano', 'hondo', 'postre', 'pan',
                                      'plato_cafe', 'taza_cafe', 'taza_te')}
TIPO_PIEZA.update({p: 'cuberteria' for p in ('tenedor_mesa', 'cuchillo_mesa', 'cuchara_mesa',
                   'tenedor_pescado', 'pala_pescado', 'tenedor_postre', 'cuchara_postre',
                   'cuchillo_postre', 'cuchara_moka')})
TIPO_PIEZA.update({p: 'cristaleria' for p in ('copa_agua', 'copa_tinto', 'copa_blanco',
                                               'copa_cava')})
TIPOS_COLECCION = [('vajilla', 'Vajilla'), ('cuberteria', 'Cubertería'),
                   ('cristaleria', 'Cristalería')]
MOMENTOS = [('coctel', 'Cóctel'), ('banquete', 'Banquete'), ('barra', 'Barra libre'),
            ('cafe', 'Café'), ('sala', 'Servicio de sala')]
CONDICIONES = [('siempre', 'Siempre'), ('cuchara', 'Con entrante de cuchara'),
               ('pescado', 'Con pescado'), ('postre', 'Con postre emplatado'),
               ('pan', 'Con pan'), ('te', 'Con té'), ('copa_agua', 'Copa de agua'),
               ('copa_tinto', 'Copa de vino tinto'), ('copa_blanco', 'Copa de vino blanco'),
               ('copa_cava', 'Copa de cava'), ('ceniceros', 'Con ceniceros'),
               ('veladores', 'Con veladores')]
BASES = [('plaza', 'Por plaza'), ('plato', 'Por plato principal'),
         ('cada_n', '1 por cada N plazas'), ('camarero', 'Por camarero'), ('fija', 'Fija')]


def dominio_material(env):
    """AC6: artículo activo, de alquiler, físico y en «Unidades»."""
    return [('rent_ok', '=', True), ('type', '=', 'consu'),
            ('uom_id', '=', env.ref('uom.product_uom_unit').id)]


class EntezaBodaConfigMixin(models.AbstractModel):
    _name = 'enteza.boda.config.mixin'
    _description = 'Asistente de boda: campos comunes de la configuración'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', 'Compañía',
                                 help='Vacío: vale para las dos compañías.')


class FormatoMesa(models.Model):
    _name = 'enteza.boda.formato.mesa'
    _inherit = 'enteza.boda.config.mixin'
    _description = 'Asistente de boda: formato de mesa'
    _order = 'sequence, id'

    name = fields.Char('Nombre', required=True)
    product_id = fields.Many2one('product.product', 'Mesa', required=True,
                                 domain=lambda self: dominio_material(self.env))
    uso = fields.Selection([('banquete', 'Banquete'), ('coctel', 'Cóctel'),
                            ('velador', 'Velador')], required=True, default='banquete')
    comensales = fields.Integer('Comensales', required=True, default=10,
                                help='En cóctel y velador: 1 mesa por cada N plazas.')
    sin_mantel = fields.Boolean('Sin mantel')
    medida_ids = fields.One2many('enteza.boda.formato.medida', 'formato_id', 'Medidas de mantel')
    # O2m con `sequence` y no M2m: un M2m no guarda el orden y Odoo lo leería por referencia
    # (product.product._order), con lo que propondría otro muletón (kb #6, decisión de G1).
    muleton_ids = fields.One2many('enteza.boda.formato.muleton', 'formato_id', 'Muletones',
                                  help='Por orden de preferencia: el primero es el propuesto.')
    extra_ids = fields.One2many('enteza.boda.formato.extra', 'formato_id', 'Piezas por mesa')

    _comensales_positivos = models.Constraint('CHECK (comensales > 0)',
                                              'Los comensales deben ser más de cero.')


class FormatoMedida(models.Model):
    _name = 'enteza.boda.formato.medida'
    _description = 'Asistente de boda: medida de mantel de un formato'

    formato_id = fields.Many2one('enteza.boda.formato.mesa', required=True, ondelete='cascade')
    medida = fields.Char('Medida', required=True, help='Normalizada: 360X360, 80-120, 180Ø.')
    factor = fields.Float('Manteles por mesa', default=1.0, required=True)

    _factor_positivo = models.Constraint('CHECK (factor > 0)',
                                         'Los manteles por mesa deben ser más de cero.')


class FormatoExtra(models.Model):
    _name = 'enteza.boda.formato.extra'
    _description = 'Asistente de boda: pieza que acompaña a cada mesa'

    formato_id = fields.Many2one('enteza.boda.formato.mesa', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Artículo', required=True,
                                 domain=lambda self: dominio_material(self.env))
    por_mesa = fields.Float('Por mesa', default=1.0, required=True)

    _por_mesa_positivo = models.Constraint('CHECK (por_mesa > 0)',
                                           'Las piezas por mesa deben ser más de cero.')


class FormatoMuleton(models.Model):
    _name = 'enteza.boda.formato.muleton'
    _description = 'Asistente de boda: muletón de un formato, por preferencia'
    _order = 'sequence, id'

    formato_id = fields.Many2one('enteza.boda.formato.mesa', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    product_id = fields.Many2one('product.product', 'Muletón', required=True,
                                 domain=lambda self: dominio_material(self.env))

    _muleton_unico = models.Constraint('UNIQUE (formato_id, product_id)',
                                       'El muletón ya está en el formato.')


class Silla(models.Model):
    _name = 'enteza.boda.silla'
    _inherit = 'enteza.boda.config.mixin'
    _description = 'Asistente de boda: silla y sus cojines'
    _order = 'sequence, id'
    _rec_name = 'product_id'

    product_id = fields.Many2one('product.product', 'Silla', required=True,
                                 domain=lambda self: dominio_material(self.env))
    # O2m ordenado, como los muletones: `cojin_ids.product_id` da los artículos en orden.
    cojin_ids = fields.One2many('enteza.boda.silla.cojin', 'silla_id', 'Cojines',
                                help='Por orden de preferencia: el primero es el propuesto.')


class Coleccion(models.Model):
    _name = 'enteza.boda.coleccion'
    _inherit = 'enteza.boda.config.mixin'
    _description = 'Asistente de boda: colección de vajilla, cubertería o cristalería'
    _order = 'tipo, sequence, id'

    name = fields.Char('Nombre', required=True)
    tipo = fields.Selection(TIPOS_COLECCION, required=True)
    pieza_ids = fields.One2many('enteza.boda.coleccion.pieza', 'coleccion_id', 'Piezas')


class ColeccionPieza(models.Model):
    _name = 'enteza.boda.coleccion.pieza'
    _description = 'Asistente de boda: pieza de una colección'

    coleccion_id = fields.Many2one('enteza.boda.coleccion', required=True, ondelete='cascade')
    pieza = fields.Selection(PIEZAS, required=True)
    product_id = fields.Many2one('product.product', 'Artículo', required=True,
                                 domain=lambda self: dominio_material(self.env))

    _pieza_unica = models.Constraint('UNIQUE (coleccion_id, pieza)',
                                     'Cada pieza solo puede estar una vez en la colección.')

    @api.constrains('pieza', 'coleccion_id')
    def _check_tipo(self):
        for pieza in self:
            if TIPO_PIEZA[pieza.pieza] != pieza.coleccion_id.tipo:
                raise ValidationError(self.env._(
                    '«%(pieza)s» no es una pieza de %(tipo)s.',
                    pieza=dict(PIEZAS)[pieza.pieza],
                    tipo=dict(TIPOS_COLECCION)[pieza.coleccion_id.tipo].lower()))


class Regla(models.Model):
    _name = 'enteza.boda.regla'
    _inherit = 'enteza.boda.config.mixin'
    _description = 'Asistente de boda: regla de cálculo'
    _order = 'momento, sequence, id'

    momento = fields.Selection(MOMENTOS, required=True)
    condicion = fields.Selection(CONDICIONES, required=True, default='siempre')
    destino = fields.Selection([('producto', 'Artículo fijo'),
                                ('pieza', 'Pieza de la colección elegida')],
                               required=True, default='producto')
    product_id = fields.Many2one('product.product', 'Artículo',
                                 domain=lambda self: dominio_material(self.env))
    pieza = fields.Selection(PIEZAS)
    base = fields.Selection(BASES, required=True, default='plaza')
    factor = fields.Float('Factor', required=True, default=1.0, digits=(16, 3),
                          help='Con «1 por cada N plazas», el valor de N.')
    aplica_margen = fields.Boolean('Aplica margen')
    factor_duracion = fields.Boolean('Según la duración',
                                     help='Se multiplica por el factor de duración de la barra.')
    producto_reserva_id = fields.Many2one(
        'product.product', 'Artículo de reserva',
        domain=lambda self: dominio_material(self.env),
        help='Si la colección elegida no tiene la pieza, se usa este artículo. Vacío: la regla '
             'se omite y se anota en el resumen.')

    @api.constrains('destino', 'product_id', 'pieza', 'factor')
    def _check_regla(self):
        for regla in self:
            if regla.destino == 'producto' and not regla.product_id:
                raise ValidationError(self.env._('Una regla de artículo fijo necesita el artículo.'))
            if regla.destino == 'pieza' and not regla.pieza:
                raise ValidationError(self.env._('Una regla de pieza necesita la pieza.'))
            if regla.factor <= 0:
                raise ValidationError(self.env._('El factor de la regla debe ser más de cero.'))


class SillaCojin(models.Model):
    _name = 'enteza.boda.silla.cojin'
    _description = 'Asistente de boda: cojín compatible con una silla, por preferencia'
    _order = 'sequence, id'

    silla_id = fields.Many2one('enteza.boda.silla', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    product_id = fields.Many2one('product.product', 'Cojín', required=True,
                                 domain=lambda self: dominio_material(self.env))

    _cojin_unico = models.Constraint('UNIQUE (silla_id, product_id)',
                                     'El cojín ya está en la silla.')
