from odoo import api, models


class ReportHojaZonaBase(models.AbstractModel):
    _name = 'report.enteza_logistica.hoja_zona_base'
    _inherit = 'enteza.logistica.informe'
    _description = 'Hoja por zona (base)'

    @api.model
    def _enteza_datos_hoja(self, moves):
        """Por nave -> artículo (total) -> pedido de origen (suma por pedido, no por albarán)."""
        Nave = self.env['enteza.logistica.nave']
        naves = {}
        for move in moves.filtered(lambda m: m.state != 'cancel'):
            producto = move.product_id
            almacen = self._enteza_almacen_de_movimiento(move)
            self.env.user._enteza_comprobar_almacenes(almacen)
            nave = Nave._enteza_nave_para(producto, almacen)
            pedido = move.sale_line_id.order_id or move.picking_id.sale_id
            cantidad = producto._enteza_a_unidad_base(move.product_uom_qty, move.product_uom)
            entrada = naves.setdefault(nave.id, {'nave': nave, 'articulos': {}})
            articulo = entrada['articulos'].setdefault(
                producto.id, {'producto': producto, 'total': 0.0, 'pedidos': {}})
            articulo['total'] += cantidad
            articulo['pedidos'][pedido.id] = articulo['pedidos'].get(pedido.id, 0.0) + cantidad
        return self._enteza_formatear_hoja(naves)

    @api.model
    def _enteza_formatear_hoja(self, naves):
        resultado = []
        for entrada in sorted(naves.values(), key=lambda e: e['nave'].name or '~'):
            filas = []
            for articulo in sorted(entrada['articulos'].values(),
                                   key=lambda a: a['producto'].display_name):
                producto = articulo['producto']
                filas.append({
                    'producto': producto,
                    'total': self._enteza_desglose(producto, articulo['total']),
                    'pedidos': self._enteza_filas_pedido(producto, articulo['pedidos']),
                })
            resultado.append({'nave': entrada['nave'], 'articulos': filas})
        return resultado

    @api.model
    def _enteza_filas_pedido(self, producto, cantidades):
        """Filas por pedido de origen, con las ampliaciones debajo de su principal (AC23)."""
        filas = []
        for pid, cantidad in cantidades.items():
            pedido = self.env['sale.order'].browse(pid)
            filas.append({
                'pedido': pedido,
                'etiqueta': self._enteza_etiqueta_pedido(pedido) if pedido else '',
                'datos': self._enteza_desglose(producto, cantidad)})
        return sorted(filas, key=lambda f: self._enteza_clave_pedido(f['pedido'])
                      if f['pedido'] else ('~', 0, ''))

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self._enteza_documentos(docids)
        return {
            'doc_ids': docs.ids,
            'doc_model': self._modelo_doc,
            'docs': docs,
            'datos': {doc.id: self._enteza_datos_hoja(doc.move_ids) for doc in docs},
        }


class ReportHojaZonaPicking(models.AbstractModel):
    _name = 'report.enteza_logistica.hoja_zona_picking'
    _inherit = 'report.enteza_logistica.hoja_zona_base'
    _description = 'Hoja por zona (albarán)'
    _modelo_doc = 'stock.picking'


class ReportHojaZonaBatch(models.AbstractModel):
    _name = 'report.enteza_logistica.hoja_zona_batch'
    _inherit = 'report.enteza_logistica.hoja_zona_base'
    _description = 'Hoja por zona (oleada)'
    _modelo_doc = 'stock.picking.batch'
