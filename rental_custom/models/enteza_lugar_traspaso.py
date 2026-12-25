"""Traspaso de las direcciones de entrega usadas como lugar al catálogo (spec 014, AC17-AC19).

Un documento en borrador es la simulación. Las líneas y las asignaciones son un registro de lo
hecho: solo las escribe el servidor (`sudo`), siempre después de comprobar el permiso.
"""
import csv
import io
import re

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .enteza_lugar import GRUPO_RESPONSABLE

MODELO_LINEA = 'enteza.lugar.traspaso.linea'
MODELO_ASIGNACION = 'enteza.lugar.traspaso.asignacion'
# Lo único que se escribe a mano en el documento.
CAMPOS_A_MANO = {'name', 'linea_ids'}
# Lo que pone el servidor al aplicar y deshacer.
CAMPOS_FIRMA = ('aplicado_por_id', 'aplicado_fecha', 'deshecho_por_id', 'deshecho_fecha',
                'observaciones', 'csv_id')


def _celda(valor):
    """Evita que una hoja de cálculo tome como fórmula un texto introducido por usuarios."""
    texto = str(valor or '')
    return "'" + texto if texto[:1] in ('=', '+', '-', '@', '\t', '\r') else texto


class EntezaLugarTraspaso(models.Model):
    _name = 'enteza.lugar.traspaso'
    _description = 'Traspaso de direcciones de entrega a lugares'
    _order = 'id desc'

    name = fields.Char(string="Nombre", required=True, default="Traspaso de lugares")
    state = fields.Selection(
        [('borrador', "Borrador"), ('aplicado', "Aplicado"), ('deshecho', "Deshecho")],
        string="Estado", default='borrador', required=True, readonly=True, copy=False)
    aplicado_por_id = fields.Many2one('res.users', "Aplicado por", readonly=True, copy=False)
    aplicado_fecha = fields.Datetime("Aplicado el", readonly=True, copy=False)
    deshecho_por_id = fields.Many2one('res.users', "Deshecho por", readonly=True, copy=False)
    deshecho_fecha = fields.Datetime("Deshecho el", readonly=True, copy=False)
    linea_ids = fields.One2many(MODELO_LINEA, 'traspaso_id', string="Direcciones")
    asignacion_ids = fields.One2many(
        MODELO_ASIGNACION, 'traspaso_id', string="Pedidos asignados", readonly=True)
    cambiado_ids = fields.One2many(
        MODELO_ASIGNACION, 'traspaso_id', string="Pedidos cambiados después", readonly=True,
        domain=[('estado', '=', 'cambiado')])
    observaciones = fields.Text(string="Observaciones", readonly=True, copy=False)
    csv_id = fields.Many2one('ir.attachment', "Relación", readonly=True, copy=False)

    # ---------------------------------------------------------------- permisos
    def _enteza_exigir_permiso(self):
        if not self.env.user.has_group(GRUPO_RESPONSABLE):
            raise AccessError(self.env._("El traspaso es solo para el responsable de ventas."))
        Pedido = self.env['sale.order']
        # sudo: para saber de qué compañías faltan permisos
        grupos = Pedido.sudo()._read_group(Pedido._enteza_dominio_traspaso(), ['company_id'])
        # sudo: nombres de compañías a las que el usuario no tiene acceso
        faltan = self.env['res.company'].sudo().browse(
            [compania.id for (compania,) in grupos]) - self.env.user.company_ids
        if faltan:
            raise AccessError(self.env._(
                "El traspaso exige acceso a todas las compañías con alquileres. Te faltan: "
                "%(companias)s.", companias=', '.join(faltan.mapped('name'))))

    def _enteza_exigir_estado(self, estado):
        self.ensure_one()
        if self.state != estado:
            raise UserError(self.env._("El traspaso no está en el estado necesario."))

    def _enteza_pedidos(self):
        """Pedidos con todas las compañías del usuario, estén o no activas. Sin `sudo`."""
        companias = self.env.company | self.env.user.company_ids
        return self.env['sale.order'].with_context(allowed_company_ids=companias.ids)

    @api.model_create_multi
    def create(self, vals_list):
        self._enteza_exigir_permiso()
        if not self.env.su and any(set(vals) - CAMPOS_A_MANO for vals in vals_list):
            raise AccessError(self.env._("Esos datos del traspaso no se editan a mano."))
        traspasos = super().create(vals_list)
        # Los valores por defecto del contexto no pasan por `vals`: se comprueba lo creado.
        if not self.env.su and any(
                t.state != 'borrador' or any(t[c] for c in CAMPOS_FIRMA) for t in traspasos):
            raise AccessError(self.env._("Un traspaso nace en borrador y sin firmar."))
        return traspasos

    def write(self, vals):
        if not self.env.su:
            if any(t.state != 'borrador' for t in self):
                raise UserError(self.env._(
                    "Un traspaso aplicado o deshecho no se puede modificar."))
            if set(vals) - CAMPOS_A_MANO:
                raise AccessError(self.env._("Esos datos del traspaso no se editan a mano."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_aplicado(self):
        if any(t.state != 'borrador' for t in self):
            raise UserError(self.env._("Un traspaso aplicado o deshecho no se puede borrar."))

    # ----------------------------------------------------------------- simular
    def _enteza_direcciones(self):
        """{contacto de entrega: [pedidos, pedidos sin lugar]} distinto del cliente."""
        Pedido = self._enteza_pedidos()
        grupos = Pedido._read_group(
            Pedido._enteza_dominio_traspaso(),
            ['partner_id', 'partner_shipping_id', 'enteza_lugar_id'], ['__count'])
        direcciones = {}
        for cliente, entrega, lugar, cuenta in grupos:
            if not entrega or entrega == cliente:
                continue
            totales = direcciones.setdefault(entrega, [0, 0])
            totales[0] += cuenta
            totales[1] += 0 if lugar else cuenta
        return direcciones

    def action_simular(self):
        self.ensure_one()
        self._enteza_exigir_permiso()
        self._enteza_exigir_estado('borrador')
        direcciones = self._enteza_direcciones()
        # sudo: las líneas no se crean ni borran a mano (permiso ya comprobado)
        self.sudo().linea_ids.unlink()
        # sudo: alta de líneas, que nadie crea a mano
        self.env[MODELO_LINEA].sudo().create([{
            'traspaso_id': self.id,
            'contacto_id': contacto.id,
            'name': contacto.name,
            'localidad': contacto.city,
            'num_pedidos': totales[0],
            'num_sin_lugar': totales[1],
        } for contacto, totales in sorted(
            direcciones.items(), key=lambda d: ((d[0].name or '').casefold(), d[0].id))])
        return True

    def action_marcar_todas(self):
        self.ensure_one()
        self._enteza_exigir_permiso()
        self._enteza_exigir_estado('borrador')
        self.linea_ids.write({'es_lugar': True})
        return True

    # ----------------------------------------------------------------- aplicar
    def _enteza_bloquear(self, estado):
        self.ensure_one()
        self.lock_for_update()
        self.invalidate_recordset(['state'])
        self._enteza_exigir_estado(estado)

    def action_aplicar(self):
        self.ensure_one()
        self._enteza_exigir_permiso()
        self._enteza_bloquear('borrador')
        marcadas = self.linea_ids.filtered('es_lugar')
        if not marcadas:
            raise UserError(self.env._("Marca al menos una dirección como lugar."))
        sin_nombre = marcadas.filtered(lambda l: not (l.name or '').strip())
        if sin_nombre:
            raise UserError(self.env._(
                "Hay direcciones marcadas sin nombre; ponles nombre o desmárcalas: "
                "%(contactos)s.",
                contactos=', '.join(sin_nombre.contacto_id.mapped('display_name'))))
        omitidas, asignaciones = [], []
        for linea in marcadas:
            lugar, creado = linea._enteza_resolver_lugar()
            if not lugar:
                omitidas.append(linea.contacto_id.display_name)
                continue
            asignaciones += self._enteza_asignar(linea, lugar)
            # sudo: registro de lo hecho
            linea.sudo().write({'lugar_id': lugar.id, 'creado': creado})
        # sudo: las asignaciones no se crean a mano (permiso ya comprobado)
        self.env[MODELO_ASIGNACION].sudo().create(asignaciones)
        adjunto = self._enteza_generar_csv()
        # sudo: estado y firma del traspaso no se escriben a mano
        self.sudo().write({
            'state': 'aplicado',
            'aplicado_por_id': self.env.uid,
            'aplicado_fecha': fields.Datetime.now(),
            'csv_id': adjunto.id,
            'observaciones': self.env._(
                "Omitidas porque su lugar ya traspasado está archivado: %(contactos)s.",
                contactos=', '.join(omitidas)) if omitidas else False,
        })
        return True

    def _enteza_asignar(self, linea, lugar):
        """Asigna `lugar` a los pedidos de esa dirección sin lugar; devuelve el registro."""
        Pedido = self._enteza_pedidos()
        contacto = linea.contacto_id
        pedidos = Pedido.search(Pedido._enteza_dominio_traspaso() + [
            ('partner_shipping_id', '=', contacto.id),
            ('partner_id', '!=', contacto.id),
            ('enteza_lugar_id', '=', False)])
        pedidos.write({'enteza_lugar_id': lugar.id})
        return [{
            'traspaso_id': self.id,
            'pedido_id': pedido.id,
            'pedido_nombre': pedido.name,
            'lugar_id': lugar.id,
            'lugar_nombre': lugar.display_name,
        } for pedido in pedidos]

    def _enteza_generar_csv(self):
        salida = io.StringIO()
        escritor = csv.writer(salida, delimiter=';')
        escritor.writerow(["Pedido", "Compañía", "Cliente", "Dirección de entrega", "Lugar",
                           "Lugar creado"])
        creados = self.linea_ids.filtered('creado').lugar_id
        for asignacion in self.asignacion_ids:
            pedido = asignacion.pedido_id.with_context(
                allowed_company_ids=(self.env.company | self.env.user.company_ids).ids)
            escritor.writerow([_celda(v) for v in (
                asignacion.pedido_nombre, pedido.company_id.name,
                pedido.partner_id.display_name, pedido.partner_shipping_id.display_name,
                asignacion.lugar_nombre,
                "Sí" if asignacion.lugar_id in creados else "No")])
        return self.env['ir.attachment'].create({
            'name': 'traspaso_lugares_%s.csv' % self.id,
            'raw': salida.getvalue().encode('utf-8-sig'),
            'mimetype': 'text/csv',
            'res_model': self._name,
            'res_id': self.id,
        })

    def action_descargar(self):
        self.ensure_one()
        if not self.csv_id:
            raise UserError(self.env._("La relación se genera al aplicar el traspaso."))
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % self.csv_id.id,
            'target': 'self',
        }

    # ---------------------------------------------------------------- deshacer
    def action_deshacer(self):
        self.ensure_one()
        self._enteza_exigir_permiso()
        self._enteza_bloquear('aplicado')
        companias = (self.env.company | self.env.user.company_ids).ids
        for asignacion in self.asignacion_ids:
            pedido = asignacion.pedido_id.with_context(allowed_company_ids=companias)
            intacto = (pedido and asignacion.lugar_id
                       and pedido.enteza_lugar_id == asignacion.lugar_id)
            if intacto:
                pedido.write({'enteza_lugar_id': False})
            # sudo: registro de lo hecho
            asignacion.sudo().estado = 'deshecho' if intacto else 'cambiado'
        for lugar in self.linea_ids.filtered('creado').lugar_id:
            # sudo: cuentan los pedidos de cualquier compañía o estado
            if not self.env['sale.order'].sudo().search_count(
                    [('enteza_lugar_id', '=', lugar.id)], limit=1):
                lugar.active = False
        # sudo: estado y firma del traspaso no se escriben a mano
        self.sudo().write({
            'state': 'deshecho',
            'deshecho_por_id': self.env.uid,
            'deshecho_fecha': fields.Datetime.now(),
        })
        return True


class EntezaLugarTraspasoLinea(models.Model):
    _name = MODELO_LINEA
    _description = 'Dirección a traspasar'
    _order = 'id'

    traspaso_id = fields.Many2one(
        'enteza.lugar.traspaso', required=True, ondelete='cascade', index=True)
    contacto_id = fields.Many2one(
        'res.partner', string="Dirección de entrega", required=True, ondelete='cascade')
    name = fields.Char(string="Nombre del lugar")
    localidad = fields.Char(string="Localidad")
    es_lugar = fields.Boolean(string="Es un lugar")
    num_pedidos = fields.Integer(string="Nº de pedidos", readonly=True)
    num_sin_lugar = fields.Integer(string="Sin lugar", readonly=True)
    accion = fields.Selection(
        [('crear', "Crear"), ('reutilizar', "Reutilizar"), ('archivado', "Archivado: se omite")],
        string="Acción", compute='_compute_accion')
    lugar_id = fields.Many2one(
        'enteza.lugar', string="Lugar asignado", ondelete='set null', readonly=True)
    creado = fields.Boolean(string="Lugar creado", readonly=True)

    def _enteza_lugar_traspasado(self):
        """Lugar de un traspaso aplicado y no deshecho desde el mismo contacto."""
        self.ensure_one()
        anterior = self.search([
            ('contacto_id', '=', self.contacto_id.id),
            ('traspaso_id.state', '=', 'aplicado'),
            ('lugar_id', '!=', False)], order='id desc', limit=1)
        return anterior.lugar_id

    def _enteza_lugar_mismo_nombre(self):
        self.ensure_one()
        Lugar = self.env['enteza.lugar']
        return Lugar.search(
            [('clave', '=', Lugar._enteza_clave(self.name, self.localidad))], limit=1)

    @api.depends('name', 'localidad', 'es_lugar', 'contacto_id', 'traspaso_id.linea_ids.name',
                 'traspaso_id.linea_ids.localidad', 'traspaso_id.linea_ids.es_lugar')
    def _compute_accion(self):
        Lugar = self.env['enteza.lugar']
        for linea in self:
            previo = linea._enteza_lugar_traspasado()
            if previo:
                linea.accion = 'reutilizar' if previo.active else 'archivado'
                continue
            clave = Lugar._enteza_clave(linea.name, linea.localidad)
            anteriores = linea.traspaso_id.linea_ids.filtered(
                lambda o: o.id < linea.id and (o.es_lugar or not linea.es_lugar)
                and Lugar._enteza_clave(o.name, o.localidad) == clave)
            repetida = (linea.name or '').strip() and (
                anteriores or linea._enteza_lugar_mismo_nombre())
            linea.accion = 'reutilizar' if repetida else 'crear'

    def _enteza_resolver_lugar(self):
        """(lugar, creado). Vacío si el ya traspasado desde ese contacto está archivado."""
        self.ensure_one()
        Lugar = self.env['enteza.lugar']
        previo = self._enteza_lugar_traspasado()
        if previo:
            return (previo if previo.active else Lugar), False
        existente = self._enteza_lugar_mismo_nombre()
        if existente:
            return existente, False
        return Lugar.create(self._enteza_vals_lugar()), True

    def _enteza_vals_lugar(self):
        self.ensure_one()
        contacto = self.contacto_id
        telefono = contacto.phone or ''
        # En la 19 el contacto solo tiene `phone`: los que empiezan por 6 o 7 son móviles.
        cifras = re.sub(r'^(\+|00)34', '', re.sub(r'[\s().-]', '', telefono))
        return {
            'name': self.name.strip(),
            'localidad': (self.localidad or '').strip() or False,
            'direccion': ', '.join(t for t in (contacto.street, contacto.street2) if t) or False,
            'codigo_postal': contacto.zip,
            'email': contacto.email,
            'telefono_movil' if cifras[:1] in ('6', '7') else 'telefono_fijo': telefono or False,
        }

    def write(self, vals):
        if not self.env.su:
            if any(l.traspaso_id.state != 'borrador' for l in self):
                raise UserError(self.env._(
                    "Un traspaso aplicado o deshecho no se puede modificar."))
            if set(vals) - {'name', 'localidad', 'es_lugar'}:
                raise AccessError(self.env._("Esos datos de la línea no se editan a mano."))
        return super().write(vals)


class EntezaLugarTraspasoAsignacion(models.Model):
    _name = MODELO_ASIGNACION
    _description = 'Pedido asignado por un traspaso'
    _order = 'id'

    traspaso_id = fields.Many2one(
        'enteza.lugar.traspaso', required=True, ondelete='cascade', index=True)
    pedido_id = fields.Many2one('sale.order', string="Pedido", ondelete='set null')
    pedido_nombre = fields.Char(string="Número de pedido")
    lugar_id = fields.Many2one('enteza.lugar', string="Lugar", ondelete='set null')
    lugar_nombre = fields.Char(string="Lugar asignado")
    estado = fields.Selection(
        [('asignado', "Asignado"), ('deshecho', "Deshecho"), ('cambiado', "Cambiado después")],
        string="Estado", default='asignado')
