from markupsafe import Markup

from odoo import models
from odoo.fields import Domain
from odoo.exceptions import UserError

GRUPO_ALBARANES = 'sale_stock_renting.group_rental_stock_picking'
GRUPO_PUESTO = 'enteza_logistica.group_logistica_puesto'


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _enteza_cumple_lavado(self, hecho=False):
        """¿Este movimiento genera un registro de lavado? (condiciones de AC7)

        `hecho=False`: antes de validar (estado no hecho ni cancelado); `hecho=True`: ya hecho.
        """
        self.ensure_one()
        if not self.env['res.groups']._is_feature_enabled(GRUPO_ALBARANES):
            # La misma comprobación que `sale_stock_renting` 19 para subir `qty_returned`
            # (mira el grupo del superusuario, no el del usuario que valida).
            return False
        if hecho:
            if self.state != 'done':
                return False
        elif self.state in ('done', 'cancel'):
            return False
        linea = self.sale_line_id
        rental_loc = self.company_id.rental_loc_id
        producto = self.product_id
        return bool(
            self.picking_id and rental_loc and self.location_id == rental_loc
            and linea.is_rental and producto == linea.product_id
            and producto.type == 'consu' and producto.rent_ok
            and producto.categ_id.enteza_lavado_tipo_efectivo not in (False, 'ninguno'))

    def _enteza_candidatos_lavado(self):
        return self.filtered(lambda m: m._enteza_cumple_lavado(hecho=False))

    def _enteza_vals_lavado(self):
        """Valores del registro de lavado de un movimiento hecho."""
        self.ensure_one()
        linea = self.sale_line_id
        pedido = linea.order_id
        producto = self.product_id
        categoria = producto.categ_id
        cantidad = self.product_uom._compute_quantity(
            self.quantity, linea.product_uom_id, rounding_method='HALF-UP')
        liberacion = pedido.company_id._enteza_fecha_liberacion(
            self.date, categoria.enteza_horas_minimas_efectivas)
        nave = self.env['enteza.logistica.nave']._enteza_nave_para(producto, pedido.warehouse_id)
        return {
            'company_id': pedido.company_id.id,
            'warehouse_id': pedido.warehouse_id.id,
            'sale_line_id': linea.id,
            'product_id': producto.id,
            'nave_id': nave.id,
            'tipo_lavado': categoria.enteza_lavado_tipo_efectivo,
            'cantidad': cantidad,
            'fecha_devolucion': self.date,
            'fecha_liberacion_original': liberacion,
            'fecha_liberacion': liberacion,
            'move_id': self.id,
        }

    def _action_done(self, cancel_backorder=False):
        candidatos = self._enteza_candidatos_lavado()  # ANTES de super: solo no hechos
        if candidatos and not self.env.user.has_group(GRUPO_PUESTO):
            nombres = candidatos.product_id.mapped('display_name')
            articulos = ', '.join(nombres[:5]) + ('…' if len(nombres) > 5 else '')
            raise UserError(self.env._(
                "Para validar la devolución de %(articulos)s hace falta el grupo «Logística: "
                "Puesto de almacén»: este material pasa a lavado y queda retenido hasta su "
                "fecha de liberación. Pide a un responsable que te asigne el grupo o que "
                "valide él la devolución.", articulos=articulos))
        res = super()._action_done(cancel_backorder=cancel_backorder)  # sube qty_returned
        hechos = candidatos.exists().filtered(lambda m: m.state == 'done')
        vals = [m._enteza_vals_lavado() for m in hechos]
        vals = [v for v in vals if v['cantidad'] > 0]
        if vals:
            self.env['enteza.logistica.lavado'].create(vals)  # sin privilegios: ACL del Puesto
        return res

    # ------------------------------------------------ albarán único (spec 010)
    def _enteza_es_de_ampliacion(self):
        """Movimiento de una ampliación con la referencia de stock de su principal.

        Sale de campos del pedido, no del contexto: no se puede falsear por RPC.
        """
        self.ensure_one()
        pedido = self.sale_line_id.order_id
        principal = pedido.enteza_pedido_principal_id
        return bool(principal and self.reference_ids & principal.stock_reference_ids)

    def _search_picking_for_assignation_domain(self, *args, **kwargs):
        """AC17/AC18: solo para la ampliación, el albarán del principal vale aunque esté
        impreso: la condición sobre `printed` se sustituye por «siempre cierto».

        Se trabaja con `Domain`, no con listas: con las transferencias de alquiler activas,
        `sale_stock_renting` 19 devuelve el dominio ya optimizado como objeto `Domain`
        (verificado en el código de Enterprise 19), justo en las salidas hacia la ubicación de
        alquiler. `Domain(...)` acepta igual la lista de `stock`."""
        domain = super()._search_picking_for_assignation_domain(*args, **kwargs)
        if not self[:1]._enteza_es_de_ampliacion():
            return domain
        return Domain(domain).map_conditions(
            lambda cond: Domain.TRUE if cond.field_expr == 'printed' else cond)

    def _assign_picking_post_process(self, new=False):
        """AC19/AC21: marca y mensajes. Corre dentro del `_assign_picking` nativo y con el
        entorno que trae (sin `sudo()` propio)."""
        res = super()._assign_picking_post_process(new=new)
        de_ampliacion = self.filtered(lambda m: m.picking_id and m._enteza_es_de_ampliacion())
        for albaran in de_ampliacion.picking_id:
            pedidos = de_ampliacion.filtered(lambda m: m.picking_id == albaran
                                             ).sale_line_id.order_id
            for ampliacion in pedidos:
                ampliacion._enteza_aviso_albaran(albaran, new)
        return res
