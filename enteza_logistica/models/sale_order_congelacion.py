"""Congelación de pedidos de alquiler (spec 010, AC1-AC10).

Un pedido principal confirmado no admite cambios de material desde su momento de congelación
(`enteza_congelado_desde`) hasta `rental_return_date`, salvo que el Responsable logístico lo
desbloquee con motivo. La comprobación está en el servidor (`write` y `_action_cancel` aquí;
`create`/`write`/`unlink` de las líneas en `sale_order_line_congelacion.py`), siempre antes de
escribir. Solo el usuario del sistema (`SUPERUSER_ID`) está exento: `sudo()` conserva el uid y
no exime.
"""
from markupsafe import Markup

from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_datetime

from .enteza_marcas import (
    CAMPOS_CABECERA, CLAVE_DESBLOQUEO, MARCA_DESBLOQUEO, valor_cambia)

GRUPO_RESPONSABLE = 'enteza_logistica.group_logistica_responsable'
GRUPO_VENTAS = 'sales_team.group_sale_salesman'


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    enteza_congelado_desde = fields.Datetime(
        string="Congelado desde", compute='_compute_enteza_congelado_desde', store=True,
        prefetch=False, index='btree_not_null', copy=False,
        help="Desde este momento el pedido confirmado no admite cambios de material: los "
             "cambios van como ampliación.")
    enteza_desbloqueado = fields.Boolean(
        string="Desbloqueado", copy=False, readonly=True, prefetch=False,
        help="El Responsable logístico ha desbloqueado este pedido congelado.")
    enteza_estado_congelacion = fields.Selection(
        [('no_aplica', "No aplica"), ('pendiente', "Pendiente"), ('congelado', "Congelado"),
         ('desbloqueado', "Desbloqueado"), ('terminado', "Terminado")],
        string="Congelación", compute='_compute_enteza_estado_congelacion')
    enteza_congelado = fields.Boolean(
        string="Congelado", compute='_compute_enteza_estado_congelacion',
        search='_search_enteza_congelado')

    # ------------------------------------------------------------------ cálculo
    @api.depends('is_rental_order', 'event_date', 'rental_start_date', 'company_id',
                 'company_id.enteza_congelacion_dia', 'company_id.enteza_congelacion_hora',
                 'company_id.partner_id.tz')
    def _compute_enteza_congelado_desde(self):
        for pedido in self:
            pedido.enteza_congelado_desde = pedido._enteza_calcular_congelado_desde()

    def _enteza_calcular_congelado_desde(self):
        self.ensure_one()
        if not self.is_rental_order or not self.company_id:
            return False
        company = self.company_id
        fechas = [f for f in (self.event_date, company._enteza_fecha_local(self.rental_start_date))
                  if f]
        if not fechas:
            return False
        return company._enteza_momento_congelacion(min(fechas))

    def _enteza_es_principal(self):
        self.ensure_one()
        return bool(self.is_rental_order and self.state == 'sale'
                    and not self.rental_order_id and not self.enteza_pedido_principal_id)

    @api.depends('is_rental_order', 'state', 'rental_order_id', 'enteza_pedido_principal_id',
                 'company_id.enteza_congelacion_activa', 'enteza_congelado_desde',
                 'rental_return_date', 'enteza_desbloqueado')
    def _compute_enteza_estado_congelacion(self):
        ahora = fields.Datetime.now()
        for pedido in self:
            estado = pedido._enteza_estado_en(ahora)
            pedido.enteza_estado_congelacion = estado
            pedido.enteza_congelado = estado == 'congelado'

    def _enteza_estado_en(self, ahora):
        self.ensure_one()
        if (not self._enteza_es_principal() or not self.company_id.enteza_congelacion_activa
                or not self.enteza_congelado_desde or not self.rental_return_date):
            return 'no_aplica'
        if ahora >= self.rental_return_date:
            return 'terminado'
        if ahora < self.enteza_congelado_desde:
            return 'pendiente'
        return 'desbloqueado' if self.enteza_desbloqueado else 'congelado'

    def _enteza_estado(self):
        """Estado de congelación ahora mismo, para DECIDIR (bloquear, desbloquear, trazar).

        El campo `enteza_estado_congelacion` no se almacena y depende del reloj: su valor se
        queda en la caché de la transacción aunque pase la hora de congelación (visto al
        ejecutar las pruebas con `freeze_time`, 2026-12-20). Las decisiones lo recalculan.
        """
        self.ensure_one()
        return self._enteza_estado_en(fields.Datetime.now())

    def _search_enteza_congelado(self, operator, value):
        if operator not in ('=', '!=', 'in', 'not in'):
            return NotImplemented
        if operator in ('in', 'not in'):
            positivo = (True in value) == (operator == 'in')
        else:
            positivo = bool(value) == (operator == '=')
        ahora = fields.Datetime.now()
        dominio = [
            ('is_rental_order', '=', True), ('state', '=', 'sale'),
            ('rental_order_id', '=', False), ('enteza_pedido_principal_id', '=', False),
            ('company_id.enteza_congelacion_activa', '=', True),
            ('enteza_congelado_desde', '<=', ahora), ('rental_return_date', '>', ahora),
            ('enteza_desbloqueado', '=', False)]
        return dominio if positivo else ['!'] + ['&'] * (len(dominio) - 1) + dominio

    # ------------------------------------------------------------ comprobación
    def _enteza_exigir_no_congelado(self):
        """`UserError` si algún pedido de `self` está congelado. Solo exime el `__system__`."""
        if self.env.uid == SUPERUSER_ID:
            return
        for pedido in self:
            if pedido._enteza_estado() == 'congelado':
                raise UserError(self.env._(
                    "El pedido %(pedido)s está congelado desde el %(fecha)s (preparación en "
                    "marcha): ya no se puede cambiar su material. Crea una ampliación desde el "
                    "pedido con «Crear ampliación».",
                    pedido=pedido.name, fecha=pedido._enteza_texto_congelado_desde()))

    def _enteza_texto_congelado_desde(self):
        self.ensure_one()
        tz = self.company_id.partner_id.tz or 'Europe/Madrid'
        return format_datetime(self.env, self.enteza_congelado_desde, tz=tz,
                               dt_format='dd/MM/yyyy HH:mm')

    def _enteza_foto_cabecera(self):
        return {p.id: {c: p[c] for c in CAMPOS_CABECERA} for p in self}

    def _enteza_cabecera_cambiada(self, vals):
        """{pedido: [campos de cabecera que `vals` cambia]} (más 'cancelar' si se cancela)."""
        campos = [c for c in CAMPOS_CABECERA if c in vals]
        cambios = {}
        for pedido in self:
            lista = [c for c in campos if valor_cambia(pedido, c, vals[c])]
            if vals.get('state') == 'cancel' and pedido.state != 'cancel':
                lista.append('cancelar')
            if lista:
                cambios[pedido] = lista
        return cambios

    # ------------------------------------------------------------------- write
    def write(self, vals):
        self._enteza_guardas_write(vals)
        cambios = self._enteza_cabecera_cambiada(vals)
        con_cambios = self.browse([p.id for p in cambios])
        con_cambios._enteza_exigir_no_congelado()  # AC2, antes de escribir
        self._enteza_exigir_sin_ampliaciones_confirmadas(cambios)  # AC15
        self._enteza_exigir_cabecera_de_principal(vals, cambios)  # AC14
        vigilados = self.filtered(lambda p: p._enteza_estado() in (
            'congelado', 'desbloqueado') or p._enteza_ampliaciones_confirmadas())
        estados = {p.id: p._enteza_estado() for p in vigilados}
        foto = vigilados._enteza_foto_cabecera()
        res = super().write(vals)
        vigilados._enteza_comprobar_despues(estados, foto)
        if any(c in vals for c in CAMPOS_CABECERA):
            self._enteza_propagar_cabecera()  # AC15
        vigilados.filtered(lambda p: estados[p.id] == 'desbloqueado')._enteza_traza_cabecera(foto)
        return res

    def _enteza_guardas_write(self, vals):
        if ('enteza_desbloqueado' in vals and self.env.uid != SUPERUSER_ID
                and self.env.context.get(CLAVE_DESBLOQUEO) is not MARCA_DESBLOQUEO):
            raise AccessError(self.env._(
                "Solo el Responsable logístico puede desbloquear o volver a congelar un pedido, "
                "con el botón del pedido y un motivo."))
        if 'enteza_pedido_principal_id' in vals:
            nuevo = vals['enteza_pedido_principal_id'] or False
            for pedido in self.filtered(lambda p: p.state == 'sale'):
                if pedido.enteza_pedido_principal_id.id != nuevo:
                    raise UserError(self.env._(
                        "No se puede cambiar el pedido principal de %(pedido)s: ya está "
                        "confirmado.", pedido=pedido.name))

    def _enteza_comprobar_despues(self, estados, foto):
        """Valores que Odoo recalcula al escribir (p. ej. la entrega al cambiar el cliente)."""
        for pedido in self:
            cambiados = [c for c in CAMPOS_CABECERA if pedido[c] != foto[pedido.id][c]]
            if not cambiados:
                continue
            if estados[pedido.id] == 'congelado':
                pedido._enteza_exigir_congelado_previo()
            confirmadas = pedido._enteza_ampliaciones_confirmadas()
            if confirmadas:
                pedido._enteza_error_ampliaciones(confirmadas)

    def _enteza_exigir_congelado_previo(self):
        """Lanza el error de congelación de un pedido que lo estaba antes de escribir."""
        if self.env.uid == SUPERUSER_ID:
            return
        raise UserError(self.env._(
            "El pedido %(pedido)s está congelado desde el %(fecha)s (preparación en marcha): ya "
            "no se puede cambiar su material. Crea una ampliación desde el pedido con «Crear "
            "ampliación».", pedido=self.name, fecha=self._enteza_texto_congelado_desde()))

    def _action_cancel(self):
        self._enteza_exigir_no_congelado()  # cancelar es un cambio de material (AC2)
        self._enteza_exigir_sin_ampliaciones_confirmadas({p: ['cancelar'] for p in self})
        self.filtered(lambda p: p.enteza_pedido_principal_id and p.state == 'sale'
                      )._enteza_quitar_de_albaranes_comunes()  # AC22
        return super()._action_cancel()

    # --------------------------------------------------------------- desbloqueo
    def _enteza_exigir_responsable(self):
        user = self.env.user
        if not (user.has_group(GRUPO_RESPONSABLE) and user.has_group(GRUPO_VENTAS)):
            raise AccessError(self.env._(
                "Desbloquear y volver a congelar pedidos exige los grupos «Logística: "
                "Responsable» y «Ventas: Usuario»."))
        if self.company_id - user.company_ids:
            raise AccessError(self.env._(
                "No tienes acceso a la compañía de este pedido."))

    def _enteza_abrir_asistente(self, accion):
        self.ensure_one()
        self._enteza_exigir_responsable()
        titulo = (self.env._("Desbloquear pedido congelado") if accion == 'desbloquear'
                  else self.env._("Volver a congelar el pedido"))
        return {
            'type': 'ir.actions.act_window',
            'name': titulo,
            'res_model': 'enteza.logistica.desbloqueo',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_order_id': self.id, 'default_accion': accion},
        }

    def action_enteza_abrir_desbloqueo(self):
        return self._enteza_abrir_asistente('desbloquear')

    def action_enteza_abrir_recongelar(self):
        return self._enteza_abrir_asistente('congelar')

    def _enteza_motivo_valido(self, motivo):
        motivo = (motivo or '').strip()
        if not motivo:
            raise UserError(self.env._("Indica el motivo: es obligatorio."))
        return motivo

    def _enteza_desbloquear(self, motivo):
        self.ensure_one()
        self._enteza_exigir_responsable()
        motivo = self._enteza_motivo_valido(motivo)
        if self._enteza_estado() != 'congelado':
            raise UserError(self.env._("Solo se puede desbloquear un pedido congelado."))
        self.with_context(**{CLAVE_DESBLOQUEO: MARCA_DESBLOQUEO}).write(
            {'enteza_desbloqueado': True})
        self._enteza_nota_desbloqueo(self.env._("Pedido desbloqueado"), motivo)

    def _enteza_volver_a_congelar(self, motivo):
        self.ensure_one()
        self._enteza_exigir_responsable()
        motivo = self._enteza_motivo_valido(motivo)
        if not (self.enteza_desbloqueado and self._enteza_es_principal()):
            raise UserError(self.env._("Solo se puede volver a congelar un pedido desbloqueado."))
        self.with_context(**{CLAVE_DESBLOQUEO: MARCA_DESBLOQUEO}).write(
            {'enteza_desbloqueado': False})
        self._enteza_nota_desbloqueo(self.env._("Pedido congelado de nuevo"), motivo)

    def _enteza_nota_desbloqueo(self, accion, motivo):
        tz = self.company_id.partner_id.tz or 'Europe/Madrid'
        hora = format_datetime(self.env, fields.Datetime.now(), tz=tz,
                               dt_format='dd/MM/yyyy HH:mm')
        self.message_post(
            body=Markup('<p><b>%s</b> por %s el %s.</p><p>Motivo: %s</p>') % (
                accion, self.env.user.name, hora, motivo),
            subtype_xmlid='mail.mt_note')

    # -------------------------------------------------------------------- traza
    def _enteza_nota(self, texto):
        """Nota en el historial (AC9) de cada pedido de `self`. `texto` se escapa.

        `message_post` exige un solo registro (visto al ejecutar las pruebas, 2026-12-20)."""
        for pedido in self:
            pedido.message_post(body=Markup('<p>%s</p>') % texto, subtype_xmlid='mail.mt_note')

    def _enteza_traza_cabecera(self, foto):
        for pedido in self:
            partes = []
            for campo in CAMPOS_CABECERA:
                antes, ahora = foto[pedido.id][campo], pedido[campo]
                if antes != ahora:
                    partes.append('%s: %s → %s' % (
                        pedido._fields[campo].string, _texto(antes), _texto(ahora)))
            if partes:
                pedido._enteza_nota(self.env._(
                    "Cambio con el pedido desbloqueado. %(cambios)s", cambios='; '.join(partes)))


def _texto(valor):
    """Texto legible de un valor de campo para la traza."""
    if isinstance(valor, models.BaseModel):
        return valor.display_name or '—'
    if valor is False or valor is None:
        return '—'
    return str(valor)
