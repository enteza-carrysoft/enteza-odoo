import pytz
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import SQL, float_compare

from odoo.addons.rental_custom.models.product_envase import fmt_num


class EntezaLogisticaLavado(models.Model):
    _name = 'enteza.logistica.lavado'
    _description = 'Material en lavado'
    _order = 'fecha_liberacion, id'

    company_id = fields.Many2one('res.company', string="Compañía", required=True, index=True)
    warehouse_id = fields.Many2one(
        'stock.warehouse', string="Almacén", required=True, index=True)
    sale_line_id = fields.Many2one(
        'sale.order.line', string="Línea de pedido", required=True, ondelete='restrict',
        index=True)
    order_id = fields.Many2one(
        'sale.order', string="Pedido", related='sale_line_id.order_id', store=True, index=True)
    product_id = fields.Many2one(
        'product.product', string="Artículo", required=True, index=True,
        context={'active_test': False})
    product_uom_id = fields.Many2one(
        'uom.uom', string="Unidad", related='sale_line_id.product_uom_id')
    nave_id = fields.Many2one('enteza.logistica.nave', string="Nave")
    tipo_lavado = fields.Selection(
        [('lavado', "Lavado"), ('revision', "Revisión")], string="Familia", required=True)
    cantidad = fields.Float(string="Cantidad", digits='Product Unit', required=True)
    fecha_devolucion = fields.Datetime(string="Devuelto el", required=True)
    fecha_liberacion_original = fields.Datetime(
        string="Liberación original", required=True, readonly=True)
    fecha_liberacion = fields.Datetime(string="Liberación prevista", required=True, index=True)
    estado = fields.Selection(
        [('abierto', "Abierto"), ('liberado', "Liberado")],
        string="Estado", default='abierto', required=True, index=True)
    urgente = fields.Boolean(string="Urgente")
    move_id = fields.Many2one('stock.move', string="Movimiento", ondelete='restrict', index=True)
    origen_id = fields.Many2one(
        'enteza.logistica.lavado', string="Separado de", ondelete='restrict')
    motivo = fields.Text(string="Motivo")
    liberado_por_id = fields.Many2one('res.users', string="Liberado por")
    vencido = fields.Boolean(
        string="Vencido sin terminar", compute='_compute_vencido', search='_search_vencido')

    _move_unico = models.Constraint(
        'UNIQUE(move_id)', 'Ese movimiento ya tiene su registro de lavado.')
    _cantidad_positiva = models.Constraint(
        'CHECK(cantidad > 0)', 'La cantidad en lavado tiene que ser positiva.')
    _fechas_coherentes = models.Constraint(
        'CHECK(fecha_liberacion >= fecha_devolucion)',
        'La liberación no puede ser anterior a la devolución.')
    _linea_estado_idx = models.Index('(sale_line_id, estado)')

    # ------------------------------------------------------------------ cálculo
    @api.depends('estado', 'fecha_liberacion')
    def _compute_vencido(self):
        ahora = fields.Datetime.now()
        for registro in self:
            registro.vencido = (
                registro.estado == 'abierto' and registro.fecha_liberacion <= ahora)

    def _search_vencido(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            raise UserError(self.env._("Operador no admitido para «Vencido sin terminar»."))
        ahora = fields.Datetime.now()  # el servidor calcula `ahora`, no el cliente
        if (operator == '=') == value:
            return [('estado', '=', 'abierto'), ('fecha_liberacion', '<=', ahora)]
        return ['|', ('estado', '!=', 'abierto'), ('fecha_liberacion', '>', ahora)]

    @api.depends('order_id', 'product_id')
    def _compute_display_name(self):
        for registro in self:
            registro.display_name = "%s · %s" % (
                registro.order_id.name or '', registro.product_id.display_name or '')

    # ------------------------------------------------------------------ creación
    @api.model_create_multi
    def create(self, vals_list):
        """Fuera de `env.su` los valores se reconstruyen desde el movimiento.

        El Puesto necesita permiso de creación para que `_action_done` pueda registrar sin
        privilegios; este filtro impide que lo use para inventarse retenciones por RPC.
        """
        if not self.env.su:
            validadas = []
            for vals in vals_list:
                movimiento = self.env['stock.move'].browse(vals.get('move_id')).exists()
                if not movimiento or not movimiento._enteza_cumple_lavado(hecho=True):
                    raise ValidationError(self.env._(
                        "Solo se registra material en lavado desde una devolución de "
                        "alquiler validada."))
                validadas.append(movimiento._enteza_vals_lavado())
            vals_list = validadas
        return super().create(vals_list)

    # ------------------------------------------------------------------ utilidades
    def _enteza_comprobar_permiso(self, responsable):
        """Grupo, y compañía y almacén del registro (una sola definición)."""
        user = self.env.user
        if not user.has_group('enteza_logistica.group_logistica_puesto'):
            raise AccessError(self.env._("Necesitas el grupo «Logística: Puesto de almacén»."))
        if responsable and not user.has_group('enteza_logistica.group_logistica_responsable'):
            raise AccessError(self.env._("Esta acción exige el grupo «Logística: Responsable»."))
        self.check_access('read')
        user._enteza_comprobar_almacenes(self.warehouse_id)

    def _enteza_bloquear(self):
        """Bloqueo de fila y relectura: dos liberaciones simultáneas no superan lo abierto."""
        self.env.cr.execute(SQL(
            "SELECT id FROM enteza_logistica_lavado WHERE id IN %s FOR UPDATE",
            tuple(self.ids)))
        self.invalidate_recordset()

    def _enteza_escribir(self, vals, vals_parte=None):
        """Único punto de escritura privilegiada: solo tras permiso y bloqueo."""
        # sudo: nadie escribe lavado directamente; solo tras permiso, almacén y bloqueo
        privilegiado = self.sudo()
        privilegiado.write(vals)
        if vals_parte:
            privilegiado.create(vals_parte)
        return True

    def _enteza_fmt_local(self, fecha):
        tz = pytz.timezone(self.company_id.partner_id.tz or 'Europe/Madrid')
        return pytz.utc.localize(fecha).astimezone(tz).strftime('%d/%m/%Y %H:%M')

    def _enteza_mensaje_pedido(self, accion, cantidad, fecha_antes, fecha_despues, motivo):
        """Traza en el chatter del pedido, con el usuario real como autor."""
        self.ensure_one()
        cuerpo = Markup(
            "<p><b>%s</b></p><ul><li>%s: %s</li><li>%s: %s %s</li>"
            "<li>%s: %s → %s</li><li>%s: %s</li><li>%s: %s</li></ul>") % (
            accion,
            self.env._("Artículo"), self.product_id.display_name,
            self.env._("Cantidad"), fmt_num(cantidad), self.product_uom_id.name or '',
            self.env._("Fecha prevista"), self._enteza_fmt_local(fecha_antes),
            self._enteza_fmt_local(fecha_despues),
            self.env._("Motivo"), motivo or '-',
            self.env._("Usuario"), self.env.user.name)
        self.order_id.sudo().message_post(  # sudo: el Puesto no tiene por qué escribir en ventas
            body=cuerpo,
            author_id=self.env.user.partner_id.id,
            message_type='comment',
            subtype_xmlid='mail.mt_note')

    def _enteza_ajustar_fecha(self, fecha, ahora):
        """`min(prevista, ahora)` sin bajar de la devolución (restricción de fechas)."""
        return max(min(fecha, ahora), self.fecha_devolucion)

    # ------------------------------------------------------------------ acciones
    def action_terminar(self):
        """Libera el registro entero; si se adelanta, urgente y mensaje en el pedido."""
        self._enteza_comprobar_permiso(False)
        self._enteza_bloquear()
        for registro in self:
            if registro.estado != 'abierto':
                raise UserError(self.env._("«%s» ya está liberado.", registro.display_name))
            ahora = fields.Datetime.now()
            prevista = registro.fecha_liberacion
            nueva = registro._enteza_ajustar_fecha(prevista, ahora)
            adelantado = ahora < prevista
            registro._enteza_escribir({
                'estado': 'liberado',
                'fecha_liberacion': nueva,
                'urgente': registro.urgente or adelantado,
                'liberado_por_id': self.env.uid,
            })
            if adelantado:
                registro._enteza_mensaje_pedido(
                    self.env._("Liberación adelantada"), registro.cantidad, prevista, nueva,
                    registro.motivo)
        return True

    def _enteza_liberar_parte(self, cantidad, motivo):
        """Libera `cantidad` ya (siempre urgente); divide el registro si es menor."""
        self.ensure_one()
        self._enteza_comprobar_permiso(True)
        if not (motivo or '').strip():
            raise UserError(self.env._("El motivo es obligatorio."))
        self._enteza_bloquear()
        if self.estado != 'abierto':
            raise UserError(self.env._("Este registro ya no está abierto."))
        rounding = self.product_uom_id.rounding
        abierta = self.cantidad
        if (float_compare(cantidad, 0.0, precision_rounding=rounding) <= 0
                or float_compare(cantidad, abierta, precision_rounding=rounding) > 0):
            raise UserError(self.env._(
                "La cantidad tiene que ser mayor que 0 y no superar lo abierto (%s).",
                fmt_num(abierta)))
        ahora = fields.Datetime.now()
        prevista = self.fecha_liberacion
        nueva = self._enteza_ajustar_fecha(prevista, ahora)
        if float_compare(cantidad, abierta, precision_rounding=rounding) == 0:
            self._enteza_escribir({
                'estado': 'liberado', 'fecha_liberacion': nueva, 'urgente': True,
                'motivo': motivo, 'liberado_por_id': self.env.uid})
        else:
            self._enteza_escribir(
                {'cantidad': abierta - cantidad},
                vals_parte={
                    'company_id': self.company_id.id,
                    'warehouse_id': self.warehouse_id.id,
                    'sale_line_id': self.sale_line_id.id,
                    'product_id': self.product_id.id,
                    'nave_id': self.nave_id.id,
                    'tipo_lavado': self.tipo_lavado,
                    'cantidad': cantidad,
                    'fecha_devolucion': self.fecha_devolucion,
                    'fecha_liberacion_original': self.fecha_liberacion_original,
                    'fecha_liberacion': nueva,
                    'estado': 'liberado',
                    'urgente': True,
                    'move_id': False,
                    'origen_id': self.id,
                    'motivo': motivo,
                    'liberado_por_id': self.env.uid,
                })
        self._enteza_mensaje_pedido(
            self.env._("Liberación parcial"), cantidad, prevista, nueva, motivo)
        return True

    def _enteza_cambiar_fecha(self, nueva, motivo):
        """Mueve la fecha prevista de un registro abierto (el motivo es obligatorio)."""
        self.ensure_one()
        self._enteza_comprobar_permiso(True)
        if not (motivo or '').strip():
            raise UserError(self.env._("El motivo es obligatorio."))
        self._enteza_bloquear()
        if self.estado != 'abierto':
            raise UserError(self.env._("Este registro ya no está abierto."))
        if nueva < self.fecha_devolucion:
            raise UserError(self.env._(
                "La nueva fecha no puede ser anterior a la devolución (%s).",
                self._enteza_fmt_local(self.fecha_devolucion)))
        antes = self.fecha_liberacion
        self._enteza_escribir({'fecha_liberacion': nueva, 'motivo': motivo})
        self._enteza_mensaje_pedido(
            self.env._("Cambio de fecha prevista"), self.cantidad, antes, nueva, motivo)
        return True

    def _accion_asistente(self, modelo, titulo):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': titulo,
            'res_model': modelo,
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_lavado_id': self.id},
        }

    def action_abrir_liberar_parte(self):
        return self._accion_asistente('enteza.logistica.liberar.parte', self.env._("Liberar parte"))

    def action_abrir_cambiar_fecha(self):
        return self._accion_asistente(
            'enteza.logistica.cambiar.fecha', self.env._("Cambiar fecha prevista"))
