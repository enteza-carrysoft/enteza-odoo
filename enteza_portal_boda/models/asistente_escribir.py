"""La propuesta que ve el cliente y su escritura en la solicitud (spec 015, AC9-AC14).

No usa `action_anadir()`: no crea secciones, deja una línea por artículo, no toca lo puesto a mano
y no lee ni cambia `cobro` ni `precio_plaza`.
"""
from collections import OrderedDict

from markupsafe import Markup

from odoo import _, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

# Claves de la cabecera que no viajan al añadir: la respuesta no habla de importes.
CABECERA_SIN = ('currency', 'mostrar_importes')


class Asistente(models.Model):
    _inherit = 'enteza.boda.asistente'

    enteza_portal_aplicado = fields.Json(
        'Última pasada en la solicitud del portal', readonly=True, copy=False,
        help='{plazas, cantidades: {artículo: cantidad}} de lo que dejó el asistente.')

    # ------------------------------------------------------------------ ayudantes
    def _enteza_portal_repartir(self):
        """`({artículo servido: cantidad}, artículos que el portal no sirve)`."""
        sumas = OrderedDict()
        for linea in self.linea_ids:
            if linea.product_uom_qty > 0:
                sumas[linea.product_id] = sumas.get(linea.product_id, 0.0) \
                    + linea.product_uom_qty
        servidos = self.order_id._enteza_portal_productos_servidos([p.id for p in sumas])
        omitidos = [producto for producto in sumas if producto not in servidos]
        for producto in omitidos:
            del sumas[producto]
        return sumas, omitidos

    def _enteza_portal_lineas_de(self, producto):
        return self.order_id.order_line.filtered(
            lambda l: not l.display_type and l.product_id == producto)

    def _enteza_portal_foto_lineas(self):
        marcadas = self.order_id.order_line.filtered(
            lambda l: l.enteza_boda_asistente_id == self and not l.display_type)
        cantidades = {
            str(producto.id): self.order_id._enteza_portal_unidades(
                marcadas.filtered(lambda l, p=producto: l.product_id == p))
            for producto in marcadas.product_id}
        return {'plazas': self.plazas, 'cantidades': cantidades}

    # ------------------------------------------------------------------ propuesta (AC10, AC12)
    def _enteza_portal_propuesta(self):
        """Campo a campo: nunca se vuelca el registro."""
        sumas, omitidos = self._enteza_portal_repartir()
        filas = []
        for producto, qty in sumas.items():
            manuales = self._enteza_portal_lineas_de(producto).filtered(
                lambda l: not l.enteza_boda_asistente_id)
            envase = producto._enteza_envase_uom()
            filas.append({
                'product_id': producto.id,
                'nombre': self._enteza_portal_nombre(producto),
                'cantidad': qty,
                'envase': int(envase.relative_factor) if envase else 1,
                'conservada': self.order_id._enteza_portal_unidades(manuales)
                if manuales else False,
            })
        return {
            'filas': filas,
            'omitidos': [self._enteza_portal_nombre(p) for p in omitidos],
            'notas': (self.notas_calculo or '').splitlines(),
            'se_perderan': self._enteza_portal_se_perderan(sumas),
        }

    def _enteza_portal_se_perderan(self, sumas):
        """Cambios hechos a lo que dejó el asistente y que añadir otra vez desharía."""
        foto = (self.enteza_portal_aplicado or {}).get('cantidades', {})
        perdidas = []
        for product_id, antes in foto.items():
            producto = self.env['product.product'].browse(int(product_id)).exists()
            lineas = self._enteza_portal_lineas_de(producto)
            marcadas = lineas.filtered('enteza_boda_asistente_id')
            if not producto or lineas - marcadas or (producto not in sumas and not marcadas):
                continue
            actual = self.order_id._enteza_portal_unidades(lineas)
            if float_compare(actual, antes, precision_digits=2):
                perdidas.append({
                    'product_id': producto.id,
                    'nombre': self._enteza_portal_nombre(producto),
                    'actual': actual,
                    'propuesta': sumas.get(producto, 0.0),
                })
        return perdidas

    # ------------------------------------------------------------------ escritura (AC10-AC12)
    def _enteza_portal_aplicar(self):
        self.ensure_one()
        order = self.order_id
        if not self.enteza_portal_calculada or self.paso != 'resumen' \
                or self.plazas != order.place_number \
                or self.fecha_boda != order.event_date:
            raise UserError(_(
                "Han cambiado los datos de la solicitud. Vuelve a calcular el material."))
        sumas, omitidos = self._enteza_portal_repartir()
        self._enteza_portal_escribir_lineas(sumas)
        for linea in order.order_line.filtered(
                lambda l: l.enteza_boda_asistente_id == self and not l.display_type):
            linea.enteza_boda_huella = linea._enteza_huella_actual()
        self.enteza_portal_aplicado = self._enteza_portal_foto_lineas()
        nombres = [self._enteza_portal_nombre(p) for p in omitidos]
        order.message_post(
            body=self._enteza_portal_nota(nombres), subtype_xmlid='mail.mt_note')
        cabecera = order._enteza_portal_payload_cabecera()
        return {
            'order': {k: v for k, v in cabecera.items() if k not in CABECERA_SIN},
            'lines': [
                {'product_id': producto.id, 'qty': order._enteza_portal_unidades(lineas)}
                for producto, lineas in order._enteza_portal_lineas_cesto().items()],
            'omitidos': nombres,
        }

    def _enteza_portal_escribir_lineas(self, sumas):
        order = self.order_id
        marcadas = order.order_line.filtered('enteza_boda_asistente_id')
        sobrantes, nuevas = marcadas, []
        secuencia = max(order.order_line.mapped('sequence') or [0])
        for producto, qty in sumas.items():
            lineas = self._enteza_portal_lineas_de(producto)
            propias = lineas & marcadas
            if lineas - propias:
                continue  # puesto a mano: se conserva su cantidad
            if propias:
                self._enteza_portal_poner_cantidad(propias[0], qty)
                sobrantes -= propias[0]
            else:
                secuencia += 1
                nuevas.append(dict(
                    order._enteza_portal_vals_linea(producto, qty),
                    sequence=secuencia, enteza_boda_asistente_id=self.id))
        sobrantes.unlink()
        if nuevas:
            self.env['sale.order.line'].with_context(in_rental_app=True).create(nuevas)

    def _enteza_portal_poner_cantidad(self, linea, qty):
        """Cambia la cantidad conservando el precio manual y el descuento que hubiera."""
        unidad = linea.product_id.uom_id
        vals = {'enteza_boda_asistente_id': self.id}
        conservar = {}
        if float_compare(self.order_id._enteza_portal_unidades(linea), qty,
                         precision_rounding=unidad.rounding):
            vals['product_uom_qty'] = qty
            if linea.product_uom_id != unidad:
                vals['product_uom_id'] = unidad.id
            if float_compare(linea.price_unit, linea.technical_price_unit, precision_digits=4):
                conservar['price_unit'] = linea.price_unit
            if linea.discount:
                conservar['discount'] = linea.discount
        linea.write(vals)
        if conservar:
            linea.write(conservar)

    def _enteza_portal_nota(self, omitidos):
        """Nota interna: el cliente no la ve en la conversación."""
        partes = [_("%s comensales", self.plazas)]
        if omitidos:
            partes.append(_("no añadidos porque el portal no los sirve: %s",
                            ', '.join(omitidos)))
        partes += (self.notas_calculo or '').splitlines()
        return Markup('<p><b>%s</b></p><ul>%s</ul>') % (
            _("Asistente de boda (portal)"),
            Markup('').join(Markup('<li>%s</li>') % parte for parte in partes))

    # ------------------------------------------------------------------ interno (AC14)
    def action_anadir(self):
        """En una solicitud del portal, la foto pasa a ser lo que acaba de dejar el comercial."""
        resultado = super().action_anadir()
        if self.order_id.enteza_portal_state not in (False, 'none'):
            self.enteza_portal_aplicado = self._enteza_portal_foto_lineas()
        return resultado
