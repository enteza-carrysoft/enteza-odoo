"""El asistente de boda: respuestas, pasos y navegación (spec 008, AC2-AC7 y AC21).

Es un modelo persistente y no transitorio porque al reabrirlo hay que recuperar las respuestas
(AC21). P1 se vuelve a leer del pedido cada vez que se abre (revisión 3.1).
"""
import math
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

from .ajustes import MARGENES

PASOS = [
    ('p1', 'Plazas'), ('p2', 'Cobro'), ('p3', 'Momentos'), ('p4', 'Cóctel'),
    ('p5_mesas', 'Mesas'), ('p5_silla', 'Silla'), ('p5_cojin', 'Cojín'),
    ('p5_mantel', 'Mantelería'), ('p5_menu', 'Menú'), ('p5_vajilla', 'Vajilla'),
    ('p5_cuberteria', 'Cubertería'), ('p5_cristaleria', 'Cristalería'),
    ('p6', 'Barra'), ('p7', 'Café'), ('p8', 'Sala'), ('p9', 'Margen'), ('resumen', 'Resumen'),
]
BANQUETE = ('p5_mesas', 'p5_silla', 'p5_cojin', 'p5_mantel', 'p5_menu', 'p5_vajilla',
            'p5_cuberteria', 'p5_cristaleria')
# Campos de cabecera que se leen del pedido al abrir (AC2b): asistente -> pedido
CABECERA = {'fecha_boda': 'event_date', 'fecha_inicio': 'rental_start_date',
            'fecha_fin': 'rental_return_date', 'warehouse_id': 'warehouse_id'}


def _visible(asistente, paso):
    """AC3: qué pasos se preguntan según el origen y los momentos marcados."""
    if paso in ('p1', 'p2', 'resumen'):
        return True
    if asistente.origen != 'nuevo':
        return False
    if paso in BANQUETE:
        if not asistente.con_banquete:
            return False
        if paso == 'p5_cojin':
            return bool(asistente.silla_id.cojin_ids)
        if paso == 'p5_mantel':
            return any(not m.formato_id.sin_mantel for m in asistente.mesa_ids)
        return True
    return {'p4': asistente.con_coctel, 'p6': asistente.con_barra, 'p7': asistente.con_cafe,
            'p8': asistente.con_sala}.get(paso, True)


class Asistente(models.Model):
    _name = 'enteza.boda.asistente'
    _description = 'Asistente de boda'
    _order = 'id desc'

    # ---- enlace
    order_id = fields.Many2one('sale.order', 'Pedido', required=True, ondelete='cascade',
                               index=True)
    company_id = fields.Many2one(related='order_id.company_id', store=True)
    partner_id = fields.Many2one(related='order_id.partner_id')
    ajustes_id = fields.Many2one('enteza.boda.ajustes', compute='_compute_ajustes_id')
    paso = fields.Selection(PASOS, default='p1', required=True)
    cabecera_inicial = fields.Json(
        help='Cabecera del pedido al abrir el asistente: con ella se sabe qué cambió (AC2b).')

    # ---- P1
    plazas = fields.Integer('Plazas', help='¿Cuántas plazas tiene la boda?')
    fecha_boda = fields.Date('Fecha de la boda')
    fecha_inicio = fields.Datetime('Inicio del alquiler')
    fecha_fin = fields.Datetime('Fin del alquiler')
    warehouse_id = fields.Many2one('stock.warehouse', 'Almacén')
    origen = fields.Selection([('nuevo', 'Boda nueva'), ('anterior', 'Partir de una boda anterior')],
                              default='nuevo', required=True)
    anterior_ids = fields.One2many('enteza.boda.asistente.anterior', 'asistente_id',
                                   'Bodas anteriores del cliente')
    anterior_id = fields.Many2one('enteza.boda.asistente.anterior', 'Boda anterior',
                                  domain="[('asistente_id', '=', id)]")

    # ---- P2
    cobro = fields.Selection([('plaza', 'Por plaza'), ('articulo', 'Por artículo')],
                             default='articulo', required=True)
    precio_plaza = fields.Float('Precio por plaza', digits='Product Price')
    num_lineas_plaza = fields.Integer(compute='_compute_num_lineas_plaza')

    # ---- P3
    con_coctel = fields.Boolean('Cóctel de bienvenida', default=True)
    con_banquete = fields.Boolean('Banquete', default=True)
    con_barra = fields.Boolean('Barra libre', default=True)
    con_cafe = fields.Boolean('Café', default=True)
    con_sala = fields.Boolean('Servicio de sala', default=True)

    # ---- P4
    mesa_coctel_id = fields.Many2one('enteza.boda.formato.mesa', 'Mesa alta')
    mantel_coctel_id = fields.Many2one('product.product', 'Mantel de la mesa alta')
    con_veladores = fields.Boolean('Veladores')
    mantel_velador_id = fields.Many2one('product.product', 'Mantel de los veladores')
    con_ceniceros = fields.Boolean('Ceniceros', default=True)

    # ---- P5
    mesa_ids = fields.One2many('enteza.boda.asistente.mesa', 'asistente_id', 'Mesas')
    silla_id = fields.Many2one('enteza.boda.silla', 'Silla')
    silla_anterior_id = fields.Many2one('enteza.boda.silla')
    cojin_id = fields.Many2one('product.product', 'Cojín')
    sin_cojin = fields.Boolean('Sin cojín')
    color_filtro = fields.Char('Color', help='Filtra los manteles por esta palabra de color.')
    servilleta_id = fields.Many2one('product.product', 'Servilleta')
    mantel_base_id = fields.Many2one(
        'product.product', help='Mantel de la primera fila con el que se propuso la servilleta.')
    platos = fields.Selection([('1', '1'), ('2', '2'), ('3', '3')], 'Platos principales',
                              default='2', required=True)
    con_cuchara = fields.Boolean('Entrante de cuchara')
    con_pescado = fields.Boolean('Pescado')
    con_postre = fields.Boolean('Postre emplatado')
    con_pan = fields.Boolean('Pan')
    vajilla_id = fields.Many2one('enteza.boda.coleccion', 'Vajilla')
    cuberteria_id = fields.Many2one('enteza.boda.coleccion', 'Cubertería')
    cristaleria_id = fields.Many2one('enteza.boda.coleccion', 'Cristalería')
    copa_agua = fields.Boolean('Copa de agua', default=True)
    copa_tinto = fields.Boolean('Copa de vino tinto', default=True)
    copa_blanco = fields.Boolean('Copa de vino blanco')
    copa_cava = fields.Boolean('Copa de cava')

    # ---- P6-P9
    duracion_barra = fields.Selection([('corta', 'Corta'), ('normal', 'Normal'),
                                       ('larga', 'Larga')], default='normal', required=True)
    con_te = fields.Boolean('Té')
    camareros = fields.Integer('Camareros')
    margen = fields.Selection(MARGENES, 'Margen de reposición', default='10', required=True)

    # ---- resumen
    linea_ids = fields.One2many('enteza.boda.asistente.linea', 'asistente_id', 'Propuesta')
    notas_calculo = fields.Text('Notas', readonly=True)

    # ------------------------------------------------------------------ computes
    @api.depends('company_id')
    def _compute_ajustes_id(self):
        Ajustes = self.env['enteza.boda.ajustes']
        for asistente in self:
            asistente.ajustes_id = Ajustes.search(
                [('company_id', '=', asistente.company_id.id)], limit=1)

    @api.depends('order_id.order_line.product_id', 'ajustes_id')
    def _compute_num_lineas_plaza(self):
        for asistente in self:
            producto = asistente.ajustes_id.producto_plaza_id
            asistente.num_lineas_plaza = len(asistente.order_id.order_line.filtered(
                lambda linea: producto and linea.product_id == producto))

    # ------------------------------------------------------------------ apertura
    @api.model_create_multi
    def create(self, vals_list):
        asistentes = super().create(vals_list)
        for asistente in asistentes:
            asistente._preparar_nuevo()
        return asistentes

    def _preparar_nuevo(self):
        """Valores iniciales que dependen del pedido y de los ajustes de su compañía."""
        self.ensure_one()
        ajustes = self.env['enteza.boda.ajustes']._de_compania(self.company_id)
        precio = self._precio_plaza_sugerido()
        self.write({
            'precio_plaza': precio,
            'cobro': 'plaza' if float_compare(precio, 0.0, precision_digits=2) > 0
            else 'articulo',
            'margen': ajustes.margen_defecto,
        })
        self._cargar_desde_pedido()
        self.camareros = self._camareros_por_defecto()

    def _cargar_desde_pedido(self):
        """P1 desde el pedido, siempre al abrir (AC2, AC21), y la foto de la cabecera (AC2b)."""
        self.ensure_one()
        order = self.order_id
        vals = {campo: order[campo_pedido] for campo, campo_pedido in CABECERA.items()}
        vals['warehouse_id'] = order.warehouse_id.id
        vals['plazas'] = self._plazas_iniciales()
        vals['cabecera_inicial'] = {
            'event_date': fields.Date.to_string(order.event_date),
            'rental_start_date': fields.Datetime.to_string(order.rental_start_date),
            'rental_return_date': fields.Datetime.to_string(order.rental_return_date),
            'warehouse_id': order.warehouse_id.id,
        }
        self.write(vals)
        self._cargar_anteriores()

    def _plazas_iniciales(self):
        """AC2: `place_number`; si no, la suma de las líneas de precio por plaza; si no, 0."""
        order = self.order_id
        if order.place_number > 0:
            return order.place_number
        producto = self.ajustes_id.producto_plaza_id
        lineas = order.order_line.filtered(lambda linea: producto and linea.product_id == producto)
        return int(sum(lineas.mapped('product_uom_qty')))

    def _camareros_por_defecto(self):
        por_camarero = self.ajustes_id.plazas_por_camarero or 1
        return math.ceil(self.plazas / por_camarero) if self.plazas > 0 else 0

    def _accion_reabrir(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id,
                'view_mode': 'form', 'target': 'new', 'name': self.env._('Asistente de boda')}

    # ------------------------------------------------------------------ onchanges (AC7)
    @api.onchange('fecha_boda')
    def _onchange_fecha_boda(self):
        """AC2: como `rental_custom.event_date_change`, evento − 1 y evento + 1."""
        if self.fecha_boda:
            self.fecha_inicio = self.fecha_boda - timedelta(days=1)
            self.fecha_fin = self.fecha_boda + timedelta(days=1)

    @api.onchange('silla_id')
    def _onchange_silla_id(self):
        if self.silla_id != self.silla_anterior_id:
            self._proponer_cojin(silla_cambiada=True)

    @api.onchange('sin_cojin')
    def _onchange_sin_cojin(self):
        if self.sin_cojin:
            self.cojin_id = False

    @api.onchange('cojin_id')
    def _onchange_cojin_id(self):
        if self.cojin_id:
            self.sin_cojin = False

    def _proponer_cojin(self, silla_cambiada):
        """AC4 y AC7: con otra silla se propone su primer cojín; con la misma se respeta la
        elección, también «sin cojín», salvo que el cojín ya no sea compatible."""
        compatibles = self.silla_id.cojin_ids.product_id
        if silla_cambiada:
            self.sin_cojin = False
            self.cojin_id = compatibles[:1]
        elif self.cojin_id and self.cojin_id not in compatibles:
            self.cojin_id = compatibles[:1]
        elif not self.cojin_id and not self.sin_cojin:
            self.cojin_id = compatibles[:1]
        self.silla_anterior_id = self.silla_id

    # ------------------------------------------------------------------ navegación
    def _pasos_activos(self):
        self.ensure_one()
        return [paso for paso, _nombre in PASOS if _visible(self, paso)]

    def action_siguiente(self):
        self.ensure_one()
        self._validar_paso()
        self._al_salir(self.paso)
        activos = self._pasos_activos()
        actual = self.paso if self.paso in activos else 'p1'
        siguiente = activos[min(activos.index(actual) + 1, len(activos) - 1)]
        self._al_entrar(siguiente)
        self.paso = siguiente
        if siguiente == 'resumen':
            self._calcular()
        return self._accion_reabrir()

    def action_atras(self):
        """AC7: vuelve al paso activo anterior sin borrar ninguna respuesta."""
        self.ensure_one()
        activos = self._pasos_activos()
        if self.paso in activos and activos.index(self.paso) > 0:
            self.paso = activos[activos.index(self.paso) - 1]
        else:
            self.paso = 'p1'
        return self._accion_reabrir()

    def _calcular(self):
        """La propuesta del resumen. La escribe la fase D3 (asistente_calculo.py)."""

    def _validar_paso(self):
        self.ensure_one()
        error = getattr(self, '_validar_%s' % self.paso, lambda: None)()
        if error:
            raise UserError(error)

    def _validar_p1(self):
        _ = self.env._
        if self.plazas <= 0:
            return _('Indica cuántas plazas tiene la boda.')
        if not self.fecha_inicio or not self.fecha_fin:
            return _('Faltan las fechas del alquiler.')
        if self.fecha_inicio >= self.fecha_fin:
            return _('El inicio del alquiler tiene que ser anterior al fin.')
        if not self.warehouse_id:
            return _('Falta el almacén.')
        if self.warehouse_id.company_id != self.company_id:
            return _('El almacén tiene que ser de %(compania)s.', compania=self.company_id.name)
        if self.origen == 'anterior' and not self.anterior_id:
            return _('Elige la boda anterior de la que partir.')
        return None

    def _validar_p2(self):
        if self.cobro == 'plaza' and float_compare(
                self.precio_plaza, 0.0, precision_digits=2) <= 0:
            return self.env._('Con el cobro por plaza hace falta un precio por plaza.')
        return None

    def _validar_p3(self):
        if not any((self.con_coctel, self.con_banquete, self.con_barra, self.con_cafe,
                    self.con_sala)):
            return self.env._('Marca al menos un momento de la boda.')
        return None

    def _validar_p5_mesas(self):
        _ = self.env._
        if not self.mesa_ids:
            return _('Añade al menos una fila de mesas.')
        if any(not fila.formato_id for fila in self.mesa_ids):
            return _('Cada fila de mesas necesita su formato.')
        if any(fila.plazas <= 0 for fila in self.mesa_ids):
            return _('Cada fila de mesas necesita sus plazas.')
        suma = sum(self.mesa_ids.mapped('plazas'))
        if suma != self.plazas:
            return _('Las filas suman %(suma)s plazas y la boda tiene %(plazas)s: cuádralas.',
                     suma=suma, plazas=self.plazas)
        return None

    def _validar_p5_silla(self):
        if not self.silla_id:
            return self.env._('Elige la silla.')
        return None

    def _al_salir(self, paso):
        """AC7: las dependencias se rehacen también en el servidor, no solo en pantalla."""
        if paso == 'p1':
            if len(self.mesa_ids) == 1:
                self.mesa_ids.plazas = self.plazas
            self.camareros = self._camareros_por_defecto()
        elif paso == 'p5_mesas':
            self.mesa_ids._ajustar_al_formato()
        elif paso == 'p5_silla':
            self._proponer_cojin(silla_cambiada=self.silla_id != self.silla_anterior_id)
        elif paso == 'p5_cojin':
            if self.sin_cojin:
                self.cojin_id = False
        elif paso == 'p5_mantel':
            self.mesa_ids._ajustar_al_formato()
            self._proponer_servilleta()

    def _al_entrar(self, paso):
        if paso == 'p5_mesas' and not self.mesa_ids:
            formato = self.env['enteza.boda.formato.mesa'].search(
                [('uso', '=', 'banquete'), ('company_id', 'in', [False, self.company_id.id])],
                limit=1)
            if formato:
                self.mesa_ids = [(0, 0, {'formato_id': formato.id, 'plazas': self.plazas,
                                         'comensales': formato.comensales,
                                         'muleton_id': formato.muleton_ids[:1].product_id.id})]
        elif paso == 'p5_cojin' and not self.cojin_id and not self.sin_cojin:
            self._proponer_cojin(silla_cambiada=False)

    @api.model
    def _cron_limpiar(self):
        """Borra los asistentes de más de 90 días cuyo pedido ya no está en borrador ni enviado."""
        limite = fields.Datetime.subtract(fields.Datetime.now(), days=90)
        self.search([('create_date', '<', limite),
                     ('order_id.state', 'not in', ('draft', 'sent'))]).unlink()
