"""Qué pidió el cliente y qué se le propone (PRP §11; spec 011, AC17 y AC28)."""
from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.tools import float_compare


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    enteza_portal_cambios = fields.Html(
        string="Cambios respecto a lo que pidió el cliente",
        compute='_compute_enteza_portal_cambios')

    def _enteza_portal_foto(self):
        """Lo que se guarda al enviar. Las fechas van como texto local, tal como las vio."""
        self.ensure_one()
        return {
            'fechas': self._enteza_portal_textos_fechas(),
            'lines': [{
                'product_id': fila['product_id'],
                'product_name': fila['product_name'],
                'qty': fila['qty'],
            } for fila in self._enteza_portal_cantidades().values()],
        }

    def _enteza_portal_material(self):
        """Las líneas de material: artículos de tipo bien y alquilables."""
        self.ensure_one()
        return self.order_line.filtered(
            lambda l: l.product_id.type == 'consu' and l.product_id.rent_ok)

    def _enteza_portal_cantidades(self, lineas=None):
        """`{product_id: {...}}` con las cantidades actuales, sumadas por artículo. Sin
        `lineas`, las de todo el pedido."""
        filas = {}
        lineas = self.order_line if lineas is None else lineas
        for linea in lineas.filtered('product_id'):
            producto = linea.product_id
            fila = filas.setdefault(producto.id, {
                'product_id': producto.id, 'product_name': producto.display_name, 'qty': 0.0})
            fila['qty'] += self._enteza_portal_unidades(linea)
        return filas

    def _enteza_portal_diff_contrapropuesta(self):
        """Filas «artículo · pediste · te proponemos». Las que cambian, primero."""
        self.ensure_one()
        pedido = {
            linea['product_id']: linea
            for linea in (self.enteza_portal_snapshot or {}).get('lines', [])}
        propuesto = self._enteza_portal_cantidades()
        filas = []
        for pid in [*pedido, *(p for p in propuesto if p not in pedido)]:
            antes = pedido.get(pid, {}).get('qty', 0.0)
            ahora = propuesto.get(pid, {}).get('qty', 0.0)
            if pid not in propuesto:
                estado = 'removed'
            elif pid not in pedido:
                estado = 'added'
            else:
                estado = 'changed' if float_compare(antes, ahora, precision_digits=2) else 'same'
            filas.append({
                'product_id': pid,
                'product_name': (propuesto.get(pid) or pedido[pid])['product_name'],
                'qty_original': antes,
                'qty_actual': ahora,
                'state': estado,
            })
        return sorted(filas, key=lambda fila: fila['state'] == 'same')

    @api.model
    def _enteza_portal_por_familia(self, filas):
        """Pone la familia (categoría) a cada fila y las ordena por familia."""
        productos = self.env['product.product'].sudo().browse(
            [fila['product_id'] for fila in filas]).exists()
        familias = {producto.id: producto.categ_id for producto in productos}
        for fila in filas:
            familia = familias.get(fila['product_id'])
            fila['familia_id'] = familia.id if familia else 0
            fila['familia'] = familia.name if familia else _("Sin familia")
        return sorted(filas, key=lambda f: (f['familia'].lower(), f['product_name'].lower()))

    @api.model
    def _enteza_portal_opciones_familia(self, filas):
        """`[(id, nombre, artículos)]` de las familias presentes en `filas`, por nombre."""
        opciones = {}
        for fila in filas:
            opcion = opciones.setdefault(fila['familia_id'], [fila['familia'], 0])
            opcion[1] += 1
        return sorted(
            ((clave, nombre, total) for clave, (nombre, total) in opciones.items()),
            key=lambda opcion: opcion[1].lower())

    def _enteza_portal_diff_fechas(self):
        """`[(nombre, antes, ahora)]` de las fechas que han cambiado desde el envío."""
        self.ensure_one()
        antes = (self.enteza_portal_snapshot or {}).get('fechas')
        if not antes:
            return []
        nombres = {
            'evento': _("Fecha del evento"), 'entrega': _("Entrega"), 'retirada': _("Retirada")}
        return [
            (nombres[clave], antes.get(clave, ''), ahora)
            for clave, ahora in self._enteza_portal_textos_fechas().items()
            if ahora != antes.get(clave, '')
        ]

    @api.depends('enteza_portal_snapshot', 'order_line.product_id',
                 'order_line.product_uom_qty', 'order_line.product_uom_id', 'event_date',
                 'rental_start_date', 'rental_return_date')
    def _compute_enteza_portal_cambios(self):
        for pedido in self:
            pedido.enteza_portal_cambios = (
                pedido._enteza_portal_tabla_cambios() if pedido.enteza_portal_snapshot else False)

    def _enteza_portal_tabla_cambios(self):
        filas = self._enteza_portal_diff_fechas() + [
            (fila['product_name'], self._enteza_portal_numero(fila['qty_original']),
             self._enteza_portal_numero(fila['qty_actual']))
            for fila in self._enteza_portal_diff_contrapropuesta() if fila['state'] != 'same']
        if not filas:
            return False
        fila_html = Markup("<tr><td>%s</td><td>%s</td><td>%s</td></tr>")
        return Markup(
            "<table class='table table-sm'><thead><tr><th>%s</th><th>%s</th><th>%s</th></tr>"
            "</thead><tbody>%s</tbody></table>"
        ) % (_("Dato"), _("Pidió"), _("Ahora"), Markup().join(fila_html % fila for fila in filas))

    @api.model
    def _enteza_portal_numero(self, valor):
        """1200.0 → «1.200»; 12.5 → «12,5»."""
        texto = f"{valor:,.2f}".rstrip('0').rstrip('.')
        return texto.translate(str.maketrans(',.', '.,'))

    def _enteza_portal_timeline(self):
        """Enlace al presupuesto propuesto. Sin propuesta todavía no hay nada que enlazar; el
        pedido confirmado y las facturas no se enlazan desde aquí (spec 013, AC4)."""
        self.ensure_one()
        if self._enteza_portal_sin_propuesta() or self.state in ('cancel', 'sale'):
            return []
        return [{'label': _("Presupuesto %s", self.name), 'url': self.get_portal_url()}]
