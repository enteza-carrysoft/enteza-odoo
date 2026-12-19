"""Pedidos de ampliación (spec 010, AC11-AC22).

Una ampliación es un pedido de alquiler enlazado a su principal (`enteza_pedido_principal_id`)
con la misma cabecera. Nace desde el principal, no se congela nunca y, con las transferencias de
alquiler activas, comparte la referencia de stock del principal para que su material salga en el
mismo albarán (`stock_move.py`).
"""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .enteza_marcas import CAMPOS_CABECERA

GRUPO_VENTAS = 'sales_team.group_sale_salesman'

# Campos que la ampliación copia del principal además de la cabecera (AC12, D4).
CAMPOS_COPIADOS = (
    'partner_id', 'partner_invoice_id', 'partner_shipping_id', 'company_id', 'warehouse_id',
    'pricelist_id', 'fiscal_position_id', 'payment_term_id', 'rental_start_date',
    'rental_return_date', 'event_date', 'rental_billable_days', 'user_id', 'team_id')


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    enteza_pedido_principal_id = fields.Many2one(
        'sale.order', string="Pedido principal", copy=False, index='btree_not_null',
        ondelete='restrict', prefetch=False, check_company=True, readonly=True,
        help="Pedido de alquiler al que amplía este pedido: misma entrega y mismo albarán.")
    enteza_ampliacion_ids = fields.One2many(
        'sale.order', 'enteza_pedido_principal_id', string="Ampliaciones")
    enteza_ampliacion_count = fields.Integer(
        string="Nº de ampliaciones", compute='_compute_enteza_ampliacion_count')

    @api.depends('enteza_ampliacion_ids')
    def _compute_enteza_ampliacion_count(self):
        for pedido in self:
            pedido.enteza_ampliacion_count = len(pedido.enteza_ampliacion_ids)

    # ------------------------------------------------------------ restricción
    @api.constrains('enteza_pedido_principal_id', 'company_id', 'partner_id')
    def _check_enteza_pedido_principal(self):
        for pedido in self.filtered('enteza_pedido_principal_id'):
            principal = pedido.enteza_pedido_principal_id
            if (principal == pedido or not principal._enteza_es_principal()
                    or principal.company_id != pedido.company_id
                    or principal.partner_id.commercial_partner_id
                    != pedido.partner_id.commercial_partner_id
                    or pedido.enteza_ampliacion_ids):
                raise ValidationError(self.env._(
                    "%(pedido)s no puede ser ampliación de %(principal)s: el principal tiene que "
                    "ser un pedido de alquiler confirmado (ni ampliación ni pedido de faltas), de "
                    "la misma compañía y del mismo cliente, y una ampliación no puede tener a su "
                    "vez ampliaciones.", pedido=pedido.display_name,
                    principal=principal.display_name))

    # ----------------------------------------------------------------- botones
    def action_enteza_crear_ampliacion(self):
        self.ensure_one()
        if not self.env.user.has_group(GRUPO_VENTAS):
            raise AccessError(self.env._("Crear una ampliación exige el grupo «Ventas: Usuario»."))
        if not self._enteza_es_principal():
            raise UserError(self.env._(
                "Solo se puede ampliar un pedido de alquiler confirmado que no sea ampliación ni "
                "pedido de faltas."))
        vals = {campo: self._fields[campo].convert_to_write(self[campo], self)
                for campo in CAMPOS_COPIADOS}
        vals.update({
            'is_rental_order': True,
            'origin': self.name,
            'enteza_pedido_principal_id': self.id,
        })
        ampliacion = self.env['sale.order'].with_company(self.company_id).with_context(
            in_rental_app=True).create(vals)
        ampliacion._enteza_nota(self.env._(
            "Ampliación de %(principal)s.", principal=self.name))
        self._enteza_nota(self.env._(
            "Ampliación %(ampliacion)s creada desde %(principal)s.",
            ampliacion=ampliacion.name, principal=self.name))
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Ampliación"),
            'res_model': 'sale.order',
            'view_mode': 'form',
            'res_id': ampliacion.id,
            'target': 'current',
            'context': {'in_rental_app': True},
        }

    def action_enteza_ver_ampliaciones(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Ampliaciones de %(pedido)s", pedido=self.name),
            'res_model': 'sale.order',
            'view_mode': 'list,form',
            'domain': [('enteza_pedido_principal_id', '=', self.id)],
            'context': {'in_rental_app': True, 'create': False},
        }

    # ------------------------------------------------------------ AC14 y AC15
    def _enteza_ampliaciones_confirmadas(self):
        return self.enteza_ampliacion_ids.filtered(lambda a: a.state == 'sale')

    def _enteza_error_ampliaciones(self, ampliaciones):
        raise UserError(self.env._(
            "El pedido %(pedido)s tiene ampliaciones confirmadas: no se puede cancelar ni cambiar "
            "su cliente, fechas, almacén ni entrega. Cancela antes las ampliaciones: "
            "%(ampliaciones)s.", pedido=self.name,
            ampliaciones=', '.join(ampliaciones.mapped('name'))))

    def _enteza_exigir_sin_ampliaciones_confirmadas(self, cambios):
        """AC15: vale también desbloqueado y para cualquier usuario (integridad de datos)."""
        for pedido in cambios:
            confirmadas = pedido._enteza_ampliaciones_confirmadas()
            if confirmadas:
                pedido._enteza_error_ampliaciones(confirmadas)

    def _enteza_exigir_cabecera_de_principal(self, vals, cambios):
        """AC14: en una ampliación, la cabecera solo puede tomar los valores del principal."""
        for pedido, campos in cambios.items():
            principal = pedido.enteza_pedido_principal_id
            if not principal:
                continue
            for campo in campos:
                if campo == 'cancelar':
                    continue
                field = pedido._fields[campo]
                nuevo = field.convert_to_record(field.convert_to_cache(vals[campo], pedido), pedido)
                if nuevo != principal[campo]:
                    raise UserError(self.env._(
                        "En una ampliación, %(campo)s viene del pedido principal %(principal)s "
                        "y no se puede cambiar.", campo=field.string, principal=principal.name))

    def _enteza_propagar_cabecera(self):
        """AC15: los presupuestos de ampliación siguen la cabecera de su principal."""
        for pedido in self:
            borradores = pedido.enteza_ampliacion_ids.filtered(
                lambda a: a.state in ('draft', 'sent'))
            if not borradores:
                continue
            vals = {c: pedido._fields[c].convert_to_write(pedido[c], pedido)
                    for c in CAMPOS_CABECERA}
            borradores.write(vals)

    # ------------------------------------------------------------ confirmación
    def action_confirm(self):
        for pedido in self.filtered('enteza_pedido_principal_id'):
            principal = pedido.enteza_pedido_principal_id
            if not principal._enteza_es_principal():
                raise UserError(self.env._(
                    "No se puede confirmar la ampliación %(pedido)s: su pedido principal "
                    "%(principal)s no está confirmado.", pedido=pedido.name,
                    principal=principal.name))
            for campo in CAMPOS_CABECERA:
                if pedido[campo] != principal[campo]:
                    raise UserError(self.env._(
                        "No se puede confirmar la ampliación %(pedido)s: %(campo)s no coincide "
                        "con el del pedido principal %(principal)s.", pedido=pedido.name,
                        campo=pedido._fields[campo].string, principal=principal.name))
        return super().action_confirm()

    def _action_confirm(self):
        """Albarán único: la ampliación toma la referencia del principal ANTES de que
        `sale_stock` lance las reglas (así no crea una nueva y sus movimientos la heredan)."""
        for pedido in self.filtered('enteza_pedido_principal_id'):
            referencias = pedido.enteza_pedido_principal_id.stock_reference_ids
            if referencias and not pedido.stock_reference_ids:
                pedido._add_reference(referencias)
        return super()._action_confirm()

    # ------------------------------------------------------------------- AC22
    def _enteza_quitar_de_albaranes_comunes(self):
        """Saca de los albaranes del principal los movimientos no hechos de la ampliación."""
        for pedido in self:
            movimientos = pedido.order_line.move_ids.filtered(
                lambda m: m.state not in ('done', 'cancel') and m.picking_id
                and m.picking_id.sale_id != pedido)
            if not movimientos:
                continue
            impresos = movimientos.picking_id.filtered('printed')
            movimientos._action_cancel()
            movimientos.write({'picking_id': False})
            for albaran in impresos:
                albaran.write({'enteza_reimprimir': True})
                texto = self.env._(
                    "Material de la ampliación %(ampliacion)s quitado del albarán %(albaran)s, "
                    "que ya estaba impreso: hay que volver a imprimirlo.",
                    ampliacion=pedido.name, albaran=albaran.name)
                albaran.message_post(body=Markup('<p>%s</p>') % texto,
                                     subtype_xmlid='mail.mt_note')
                (pedido | pedido.enteza_pedido_principal_id)._enteza_nota(texto)

    # ------------------------------------------------- faltas con albarán común
    @api.depends('order_line.move_ids.picking_id.state')
    def _compute_missing_from_order_allowed(self):
        """AC20: con un albarán abierto que lleva material del pedido (también uno compartido
        del principal), primero se valida y después se registran las faltas."""
        res = super()._compute_missing_from_order_allowed()
        for pedido in self.filtered('missing_from_order_allowed'):
            abiertos = pedido.order_line.move_ids.picking_id.filtered(
                lambda p: p.state not in ('done', 'cancel'))
            if abiertos:
                pedido.missing_from_order_allowed = False
        return res

    def _enteza_aviso_albaran(self, albaran, nuevo):
        """Mensajes de AC19 (albarán impreso) y AC21 (albarán aparte) de una ampliación."""
        self.ensure_one()
        pedidos = self | self.enteza_pedido_principal_id
        if nuevo:
            pedidos._enteza_nota(self.env._(
                "Material de ampliación en albarán aparte: %(albaran)s (ampliación "
                "%(ampliacion)s).", albaran=albaran.name, ampliacion=self.name))
            return
        if not albaran.printed:
            return
        albaran.write({'enteza_reimprimir': True})
        texto = self.env._(
            "Material de la ampliación %(ampliacion)s añadido al albarán %(albaran)s, que ya "
            "estaba impreso: hay que volver a imprimirlo.",
            ampliacion=self.name, albaran=albaran.name)
        albaran.message_post(body=Markup('<p>%s</p>') % texto, subtype_xmlid='mail.mt_note')
        pedidos._enteza_nota(texto)
