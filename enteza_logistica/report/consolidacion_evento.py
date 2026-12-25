from odoo import api, models

from odoo.addons.rental_custom.models.product_envase import fmt_num


class ReportConsolidacionBase(models.AbstractModel):
    _name = 'report.enteza_logistica.consolidacion_base'
    _inherit = 'enteza.logistica.informe'
    _description = 'Consolidación por evento (base)'

    @api.model
    def _enteza_tipo_preparacion(self, almacen):
        if almacen.delivery_steps != 'ship_only':
            return almacen.pick_type_id
        return almacen.out_type_id

    @api.model
    def _enteza_seccion(self, pedido, ampliaciones=None):
        """Una sección por pedido; desde un principal incluye sus ampliaciones confirmadas,
        con sus líneas debajo de las del principal en cada nave (spec 010, AC23)."""
        almacen = pedido.warehouse_id
        self.env.user._enteza_comprobar_almacenes(almacen)
        tipo_prep = self._enteza_tipo_preparacion(almacen)
        naves = {}
        albaranes = self.env['stock.picking']
        pedidos = (pedido | (ampliaciones or self.env['sale.order'])).sorted(
            key=self._enteza_clave_pedido)
        for actual in pedidos:
            etiqueta = self._enteza_etiqueta_pedido(actual) if actual != pedido else ''
            albaranes |= self._enteza_lineas_seccion(actual, etiqueta, almacen, tipo_prep, naves)
        entrega = pedido.partner_shipping_id
        principal = pedido.enteza_pedido_principal_id
        lugar = pedido._enteza_lugar_evento()
        return {
            'pedido': pedido,
            'titulo': (self.env._("Ampliación %(pedido)s (de %(principal)s)", pedido=pedido.name,
                                  principal=principal.name) if principal else pedido.name),
            'destinos': sorted(set(albaranes.location_dest_id.mapped('complete_name'))),
            'lugar_nombre': lugar.display_name if lugar else '',
            'lugar_direccion': lugar._enteza_direccion_texto() if lugar else '',
            # Con lugar, la entrega solo se imprime si no es el propio cliente.
            'muestra_entrega': not lugar or entrega != pedido.partner_id,
            'entrega_nombre': entrega.display_name,
            'entrega_direccion': entrega._display_address(without_company=True) if entrega else '',
            'naves': sorted(naves.values(), key=lambda e: e['nave'].name or '~'),
        }

    @api.model
    def _enteza_lineas_seccion(self, pedido, etiqueta, almacen, tipo_prep, naves):
        """Añade a `naves` las líneas de material de `pedido`; devuelve sus albaranes."""
        Nave = self.env['enteza.logistica.nave']
        albaranes = self.env['stock.picking']
        for linea in pedido.order_line.filtered(self._enteza_es_material):
            movimientos = linea.move_ids.filtered(
                lambda m: m.picking_type_id == tipo_prep and m.picking_id)
            hechos = movimientos.filtered(lambda m: m.state == 'done')
            albaranes |= movimientos.picking_id.filtered(lambda p: p.state != 'cancel')
            hecha = sum(self._enteza_a_unidad_linea(m, linea) for m in hechos)
            nave = Nave._enteza_nave_para(linea.product_id, almacen)
            naves.setdefault(nave.id, {'nave': nave, 'lineas': []})['lineas'].append({
                'producto': linea.product_id,
                'etiqueta': etiqueta,
                'pedida': fmt_num(linea.product_uom_qty),
                'hecha': fmt_num(hecha),
                'unidad': linea.product_uom_id.name,
                'incompleta': self._enteza_distintos(
                    hecha, linea.product_uom_qty, linea.product_uom_id.rounding),
            })
        return albaranes

    @api.model
    def _enteza_pedidos(self, doc):
        raise NotImplementedError

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self._enteza_documentos(docids)
        return {
            'doc_ids': docs.ids,
            'doc_model': self._modelo_doc,
            'docs': docs,
            'datos': {
                doc.id: [self._enteza_seccion(p, amp) for p, amp in self._enteza_pedidos(doc)]
                for doc in docs},
        }


class ReportConsolidacionSale(models.AbstractModel):
    _name = 'report.enteza_logistica.consolidacion_sale'
    _inherit = 'report.enteza_logistica.consolidacion_base'
    _description = 'Consolidación por evento (pedido)'
    _modelo_doc = 'sale.order'

    @api.model
    def _enteza_pedidos(self, doc):
        """[(pedido, ampliaciones)]: desde un principal, con sus ampliaciones confirmadas."""
        if doc.enteza_pedido_principal_id:
            return [(doc, None)]
        return [(doc, doc._enteza_ampliaciones_confirmadas())]


class ReportConsolidacionBatch(models.AbstractModel):
    _name = 'report.enteza_logistica.consolidacion_batch'
    _inherit = 'report.enteza_logistica.consolidacion_base'
    _description = 'Consolidación por evento (oleada)'
    _modelo_doc = 'stock.picking.batch'

    @api.model
    def _enteza_pedidos(self, doc):
        """Las ampliaciones van en la sección de su principal, sin repetirla."""
        moves = doc.move_ids.filtered(lambda m: m.state != 'cancel')
        pedidos = moves.sale_line_id.order_id | moves.picking_id.sale_id
        cabezas = pedidos.mapped(lambda p: p.enteza_pedido_principal_id or p).sorted('name')
        return [(cabeza, (pedidos - cabeza).filtered(
            lambda p: p.enteza_pedido_principal_id == cabeza and p.state == 'sale'))
            for cabeza in cabezas]
