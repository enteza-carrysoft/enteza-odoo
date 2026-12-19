"""Agregación y envases comunes a los tres informes (una sola definición).

`ir.actions.report.group_ids` oculta el botón pero NO protege la ruta `/report/...`: el servidor
busca la acción con privilegios. Por eso cada modelo de informe comprueba aquí, en
`_get_report_values`, grupo y almacén, y lee los documentos con el entorno del usuario.
"""
import math

from odoo import api, models
from odoo.exceptions import AccessError
from odoo.tools import float_compare, float_round

from odoo.addons.rental_custom.models.product_envase import fmt_num

GRUPO_PUESTO = 'enteza_logistica.group_logistica_puesto'


class EntezaLogisticaInforme(models.AbstractModel):
    _name = 'enteza.logistica.informe'
    _description = 'Utilidades comunes de los informes de logística'

    _modelo_doc = None  # lo fijan los informes concretos

    @api.model
    def _enteza_exigir_puesto(self):
        if not self.env.user.has_group(GRUPO_PUESTO):
            raise AccessError(self.env._("Necesitas el grupo «Logística: Puesto de almacén»."))

    @api.model
    def _enteza_documentos(self, docids):
        """Documentos con el entorno del usuario (las reglas cortan otras compañías)."""
        self._enteza_exigir_puesto()
        docs = self.env[self._modelo_doc].browse(docids).exists()
        docs.check_access('read')
        return docs

    @api.model
    def _enteza_almacen_de_movimiento(self, move):
        return (move.picking_type_id.warehouse_id
                or move.picking_id.picking_type_id.warehouse_id)

    @api.model
    def _enteza_desglose(self, producto, cantidad_base):
        """Cantidad en unidad base + envases completos y sueltas (AC22).

        263 con envase de 25 -> 10 envases + 13 sueltas. Sin envase: solo la cantidad.
        """
        rounding = producto.uom_id.rounding
        base = float_round(cantidad_base, precision_rounding=rounding)
        envase = producto._enteza_envase_uom()
        datos = {
            'cantidad': base, 'cantidad_txt': fmt_num(base), 'envase': 0.0,
            'envases': 0, 'sueltas_txt': '', 'tiene_envase': False,
            'unidad': producto.uom_id.name,
        }
        if envase:
            factor = envase.relative_factor
            # Media unidad de redondeo de tolerancia: no perder un envase por coma flotante.
            envases = int(math.floor((base + rounding / 2.0) / factor))
            sueltas = float_round(base - envases * factor, precision_rounding=rounding)
            datos.update({
                'envase': factor, 'envases': envases, 'tiene_envase': True,
                'sueltas_txt': fmt_num(sueltas),
            })
        return datos

    @api.model
    def _enteza_a_unidad_linea(self, move, linea):
        """Cantidad hecha de un movimiento en la unidad de la línea (como el nativo)."""
        return move.product_uom._compute_quantity(
            move.quantity, linea.product_uom_id, rounding_method='HALF-UP')

    @api.model
    def _enteza_es_material(self, linea):
        producto = linea.product_id
        return bool(linea.is_rental and producto.type == 'consu' and producto.rent_ok)

    @api.model
    def _enteza_etiqueta_pedido(self, pedido):
        """Rótulo de las filas de un pedido: las ampliaciones se distinguen (spec 010, AC23)."""
        if pedido.enteza_pedido_principal_id:
            return self.env._("Ampliación %(pedido)s", pedido=pedido.name)
        return pedido.name

    @api.model
    def _enteza_clave_pedido(self, pedido):
        """Orden: cada principal y, justo debajo, sus ampliaciones."""
        cabeza = pedido.enteza_pedido_principal_id or pedido
        return (cabeza.name or '', 1 if pedido.enteza_pedido_principal_id else 0, pedido.name or '')

    @api.model
    def _enteza_distintos(self, a, b, rounding):
        return float_compare(a, b, precision_rounding=rounding) != 0
