"""Catálogo de lugares de evento (spec 014, AC1-AC7).

Un lugar no es un contacto ni pertenece a un cliente o a una compañía.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from . import enteza_horas

GRUPO_COMERCIAL = 'sales_team.group_sale_salesman'
GRUPO_RESPONSABLE = 'sales_team.group_sale_manager'

VEHICULOS = [
    ('trailer', "Tráiler"),
    ('camion_rigido', "Camión rígido"),
    ('furgon_grande', "Furgón grande"),
    ('furgoneta', "Solo furgoneta"),
    ('sin_definir', "Sin definir"),
]
CAMPOS_HORA = ('entrega_desde', 'entrega_hasta', 'recogida_desde', 'recogida_hasta')
# Carácter que `str.split()` considera espacio: no puede quedar dentro de un nombre normalizado.
SEPARADOR_CLAVE = '\x1f'


class EntezaLugar(models.Model):
    _name = 'enteza.lugar'
    _description = 'Lugar de evento'
    _order = 'name, localidad'
    _rec_names_search = ['name', 'localidad']

    name = fields.Char(string="Nombre", required=True)
    direccion = fields.Char(string="Dirección")
    codigo_postal = fields.Char(string="Código postal")
    localidad = fields.Char(string="Localidad")
    metre = fields.Char(string="Metre principal")
    contacto = fields.Char(string="Persona de contacto")
    email = fields.Char(string="Correo electrónico")
    telefono_fijo = fields.Char(string="Teléfono fijo")
    telefono_movil = fields.Char(string="Teléfono móvil")
    latitud = fields.Float(string="Latitud", digits=(10, 7))
    longitud = fields.Float(string="Longitud", digits=(10, 7))
    vehiculo_max = fields.Selection(
        VEHICULOS, string="Vehículo máximo", default='sin_definir', required=True)
    observaciones_acceso = fields.Text(string="Observaciones de acceso")
    excepciones_horario = fields.Text(string="Excepciones de horario")
    entrega_desde = fields.Char(string="Entrega desde")
    entrega_hasta = fields.Char(string="Entrega hasta")
    recogida_desde = fields.Char(string="Recogida desde")
    recogida_hasta = fields.Char(string="Recogida hasta")
    antelacion_max_horas = fields.Float(
        string="Antelación máxima (horas)",
        help="Horas como máximo entre la entrega y el evento. 0 significa sin límite.")
    active = fields.Boolean(string="Activo", default=True)
    clave = fields.Char(
        string="Clave de unicidad", compute='_compute_clave', store=True, precompute=True)
    pedido_count = fields.Integer(
        string="Nº de pedidos", compute='_compute_pedido_count', groups=GRUPO_COMERCIAL)

    _clave_unica = models.UniqueIndex(
        "(clave) WHERE active IS TRUE",
        "Ya existe un lugar activo con el mismo nombre y localidad.")

    @api.model
    def _enteza_clave(self, nombre, localidad):
        return SEPARADOR_CLAVE.join(
            ' '.join((texto or '').split()).casefold() for texto in (nombre, localidad))

    @api.depends('name', 'localidad')
    def _compute_clave(self):
        for lugar in self:
            lugar.clave = self._enteza_clave(lugar.name, lugar.localidad)

    @api.depends('name', 'localidad')
    def _compute_display_name(self):
        # Formato único en todos los sitios donde se ve el lugar (AC12).
        for lugar in self:
            lugar.display_name = ' · '.join(
                t.strip() for t in (lugar.name, lugar.localidad) if t and t.strip())

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_pedido_count(self):
        # Sin `sudo`: cuenta lo que el usuario puede ver.
        for lugar in self:
            lugar.pedido_count = self.env['sale.order'].search_count(
                lugar._enteza_dominio_pedidos())

    def _enteza_dominio_pedidos(self):
        return [('enteza_lugar_id', 'in', self.ids)]

    def _enteza_direccion_texto(self):
        self.ensure_one()
        poblacion = ' '.join(t for t in (self.codigo_postal, self.localidad) if t)
        return ', '.join(t for t in (self.direccion, poblacion) if t)

    # ------------------------------------------------------------ restricciones
    @api.constrains('name')
    def _check_name(self):
        if any(not (lugar.name or '').strip() for lugar in self):
            raise ValidationError(self.env._("El nombre del lugar es obligatorio."))

    @api.constrains('latitud', 'longitud')
    def _check_coordenadas(self):
        for lugar in self:
            if not (-90 <= lugar.latitud <= 90 and -180 <= lugar.longitud <= 180):
                raise ValidationError(self.env._(
                    "La latitud va de -90 a 90 y la longitud de -180 a 180."))
            if bool(lugar.latitud) != bool(lugar.longitud):
                raise ValidationError(self.env._(
                    "Informa la latitud y la longitud, o deja las dos a 0."))

    @api.constrains(*CAMPOS_HORA, 'antelacion_max_horas')
    def _check_franjas(self):
        for lugar in self:
            for campo in CAMPOS_HORA:
                if lugar[campo] and enteza_horas.a_minutos(lugar[campo]) is None:
                    raise ValidationError(self.env._(
                        "«%(valor)s» no es una hora válida (HH:MM).", valor=lugar[campo]))
            for tramo in ('entrega', 'recogida'):
                desde, hasta = lugar[tramo + '_desde'], lugar[tramo + '_hasta']
                if bool(desde) != bool(hasta):
                    raise ValidationError(self.env._(
                        "La franja de %(tramo)s necesita inicio y fin.", tramo=tramo))
                if desde and enteza_horas.a_minutos(desde) == enteza_horas.a_minutos(hasta):
                    raise ValidationError(self.env._(
                        "En la franja de %(tramo)s el inicio y el fin no pueden ser iguales.",
                        tramo=tramo))
            if lugar.antelacion_max_horas < 0:
                raise ValidationError(self.env._("La antelación máxima no puede ser negativa."))

    # ------------------------------------------------------------------ permisos
    def _enteza_exigir_responsable_archivo(self):
        if not (self.env.su or self.env.user.has_group(GRUPO_RESPONSABLE)):
            raise AccessError(self.env._(
                "Solo el responsable de ventas puede archivar o desarchivar lugares."))

    def _enteza_preparar_vals(self, vals):
        """Horas normalizadas y sin `clave`: la calcula el servidor, no se escribe por RPC."""
        nuevos = enteza_horas.normalizar_vals(vals, CAMPOS_HORA)
        if not self.env.su:
            nuevos.pop('clave', None)
        return nuevos

    @api.model_create_multi
    def create(self, vals_list):
        modelo = self
        if not self.env.su and 'default_clave' in self.env.context:
            modelo = self.with_context(
                {k: v for k, v in self.env.context.items() if k != 'default_clave'})
        lugares = super(EntezaLugar, modelo).create(
            [self._enteza_preparar_vals(v) for v in vals_list])
        if not all(lugares.mapped('active')):
            self._enteza_exigir_responsable_archivo()
        return lugares

    def write(self, vals):
        if 'active' in vals and any(l.active != bool(vals['active']) for l in self):
            self._enteza_exigir_responsable_archivo()
        return super().write(self._enteza_preparar_vals(vals))

    @api.ondelete(at_uninstall=False)
    def _unlink_except_usado(self):
        # sudo: hay que contar pedidos de todas las compañías y estados
        if self.env['sale.order'].sudo().search_count(
                [('enteza_lugar_id', 'in', self.ids)], limit=1):
            raise UserError(self.env._(
                "No se puede borrar un lugar usado en algún pedido. Archívalo."))

    def _enteza_url_mapa(self):
        """Dirección del mapa, o `False` si el lugar no tiene coordenadas."""
        self.ensure_one()
        if not (self.latitud or self.longitud):
            return False
        return 'https://www.google.com/maps/search/?api=1&query=%.7f,%.7f' % (
            self.latitud, self.longitud)

    # ------------------------------------------------------------------- botones
    def action_ver_mapa(self):
        self.ensure_one()
        url = self._enteza_url_mapa()
        if not url:
            raise UserError(self.env._("Este lugar no tiene ubicación."))
        return {'type': 'ir.actions.act_url', 'url': url, 'target': 'new'}

    def action_ver_pedidos(self):
        self.ensure_one()
        lista = self.env.ref('sale_renting.rental_order_view_tree')
        formulario = self.env.ref('sale_renting.rental_order_primary_form_view')
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Pedidos de %(lugar)s", lugar=self.display_name),
            'res_model': 'sale.order',
            'view_mode': 'list,form',
            'views': [(lista.id, 'list'), (formulario.id, 'form')],
            'domain': self._enteza_dominio_pedidos(),
            'context': {'in_rental_app': True, 'create': False},
        }
