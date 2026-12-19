from odoo import api, models

from odoo.addons.rental_custom.models.product_envase import fmt_num


class ReportDevolucion(models.AbstractModel):
    _name = 'report.enteza_logistica.devolucion'
    _inherit = 'enteza.logistica.informe'
    _description = 'Informe de devolución'
    _modelo_doc = 'sale.order'

    @api.model
    def _enteza_datos_devolucion(self, pedido):
        """Desde un principal, también las filas de sus ampliaciones confirmadas, debajo y
        rotuladas (spec 010, AC23). Clave de fila: (pedido, producto, unidad)."""
        self.env.user._enteza_comprobar_almacenes(pedido.warehouse_id)
        pedidos = pedido
        if not pedido.enteza_pedido_principal_id:
            pedidos |= pedido._enteza_ampliaciones_confirmadas()
        lineas = pedidos.order_line.filtered(self._enteza_es_material)
        movimientos = lineas.move_ids.filtered(lambda m: m.state != 'cancel' and m.picking_id)
        if not movimientos:
            return {'sin_albaranes': True, 'filas': []}
        filas = {}
        for linea in lineas:
            self._enteza_sumar_linea(filas, linea)
        resultado = []
        for fila in sorted(filas.values(), key=lambda f: (
                self._enteza_clave_pedido(f['pedido']), f['producto'].display_name)):
            diferencia = fila['entregado'] - fila['recibido']
            resultado.append({
                'producto': fila['producto'], 'unidad': fila['unidad'],
                'etiqueta': (self._enteza_etiqueta_pedido(fila['pedido'])
                             if fila['pedido'] != pedido else ''),
                'entregado': fmt_num(fila['entregado']), 'recibido': fmt_num(fila['recibido']),
                'diferencia': fmt_num(diferencia), 'faltas': fmt_num(fila['faltas']),
                'resaltar': self._enteza_distintos(diferencia, fila['faltas'], fila['rounding']),
            })
        return {'sin_albaranes': False, 'filas': resultado}

    @api.model
    def _enteza_sumar_linea(self, filas, linea):
        rental_loc = linea.order_id.company_id.rental_loc_id
        clave = (linea.order_id.id, linea.product_id.id, linea.product_uom_id.id)
        fila = filas.setdefault(clave, {
            'pedido': linea.order_id, 'producto': linea.product_id,
            'unidad': linea.product_uom_id.name, 'rounding': linea.product_uom_id.rounding,
            'entregado': 0.0, 'recibido': 0.0, 'faltas': 0.0})
        hechos = linea.move_ids.filtered(lambda m: m.state == 'done' and m.picking_id)
        for move in hechos:
            cantidad = self._enteza_a_unidad_linea(move, linea)
            if rental_loc and move.location_dest_id == rental_loc:
                fila['entregado'] += cantidad
            elif rental_loc and move.location_id == rental_loc:
                fila['recibido'] += cantidad
        fila['faltas'] += linea.qty_lost

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self._enteza_documentos(docids)
        return {
            'doc_ids': docs.ids,
            'doc_model': self._modelo_doc,
            'docs': docs,
            'datos': {doc.id: self._enteza_datos_devolucion(doc) for doc in docs},
        }
