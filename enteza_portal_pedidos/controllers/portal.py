"""Páginas HTML del portal de pedidos (PRP §8.1; PRP v2 §8.4, F4).

Todas las rutas que pintan una página llevan `website=True`, como las del portal nativo: sin el
módulo `website` no hace nada, y con él instalado es lo que le da a la plantilla el objeto `website`
(sin eso, 500 en todas las páginas). El módulo sigue sin depender de `website`.
"""
from odoo import _
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.http import request, route
from odoo.addons.portal.controllers.portal import pager as portal_pager
from odoo.addons.sale.controllers.portal import CustomerPortal

from .common import enteza_get_solicitud, enteza_partner_portal_ok


class PortalPedidos(CustomerPortal):

    def _prepare_home_portal_values(self, counters):
        """Añade el contador de solicitudes a la portada de `/my` (PRP §8.1).

        No se condiciona a que `'solicitud_count'` esté en `counters`: el mecanismo nativo
        para saber qué contadores hace falta calcular no está verificado contra `enteza26`
        en este módulo, y un `search_count` de más en `/my` es gratis comparado con arriesgar
        que la tarjeta salga sin número por una condición que nunca se cumple.
        """
        values = super()._prepare_home_portal_values(counters)
        partner = enteza_partner_portal_ok()
        values['enteza_portal_pedidos_ok'] = bool(partner)
        # sudo: el dominio incluye siempre la empresa del usuario.
        SaleOrder = request.env['sale.order'].sudo()
        values['solicitud_count'] = (
            SaleOrder.search_count(
                SaleOrder._enteza_portal_dominio('solicitudes', partner)
                + [('state', '!=', 'cancel')]) if partner else 0
        )
        return values

    @route()
    def portal_order_page(self, order_id, **kw):
        """Sin propuesta del comercial, el presupuesto nativo todavía no es para el cliente:
        se le lleva a su solicitud (spec 011, AC2)."""
        if request.env.user.has_group('base.group_portal'):
            try:
                order = enteza_get_solicitud(order_id)
            except (AccessError, MissingError):
                order = None
            if order and order._enteza_portal_sin_propuesta():
                return request.redirect(order._enteza_portal_url())
        return super().portal_order_page(order_id, **kw)

    # ------------------------------------------------------------------
    # Nueva / editar (PRP §5, §8.1, §9)
    # ------------------------------------------------------------------

    @route(
        '/my/solicitud/nueva',
        type='http', auth='user', website=True, methods=['GET', 'POST'], csrf=True,
    )
    def portal_solicitud_nueva(self, **kw):
        partner = enteza_partner_portal_ok()
        if not partner:
            return request.redirect('/my')

        # Sin almacén no se sabe desde qué sociedad se le sirve: que hable con su comercial.
        if not partner.sudo()._enteza_portal_almacen():
            values = self._prepare_portal_layout_values()
            values['page_name'] = 'solicitud_sin_almacen'
            return request.render('enteza_portal_pedidos.portal_sin_almacen', values)

        # Una sola solicitud en composición por cliente (PRP §5): si ya existe, redirige a
        # la misma en vez de crear otra. Solo se crea por POST: un GET (enlace) no escribe.
        SaleOrder = request.env['sale.order']
        if request.httprequest.method == 'POST':
            pedido = SaleOrder._enteza_portal_get_or_create(partner)
        else:
            pedido = SaleOrder.search([
                ('partner_id', '=', partner.id),
                ('enteza_portal_state', '=', 'composing')], limit=1)
            if not pedido:
                return request.redirect('/my/solicitudes')
        return request.redirect('/my/solicitud/%d' % pedido.id)

    @route('/my/solicitud/<int:order_id>', type='http', auth='user', website=True)
    def portal_solicitud(self, order_id, **kw):
        if not enteza_partner_portal_ok():
            return request.redirect('/my')
        order = enteza_get_solicitud(order_id)

        # Fuera de composición, la pantalla editable no aplica: al resumen.
        if order.enteza_portal_state != 'composing':
            return request.redirect('/my/solicitud/%d/resumen' % order.id)

        # Spec 006: avisos de «Repetir pedido» (no múltiplo / omitidas); se muestran una vez.
        omitidas = request.session.pop('enteza_portal_omitidas', None)
        if not omitidas or omitidas.get('order_id') != order.id:
            omitidas = None

        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'solicitud',
            'order': order,
            'omitidas': omitidas['omitidas'] if omitidas else [],
            'avisos_repetir': omitidas['avisos'] if omitidas else [],
            'motivo': order._enteza_portal_motivo_devolucion(),
        })
        return request.render('enteza_portal_pedidos.portal_solicitud_grid', values)

    # ------------------------------------------------------------------
    # Resumen + diff de contrapropuesta + diálogo (PRP §8.1, §11; PRP v2 §8.3)
    # ------------------------------------------------------------------

    @route('/my/solicitud/<int:order_id>/resumen', type='http', auth='user', website=True)
    def portal_solicitud_resumen(self, order_id, **kw):
        if not enteza_partner_portal_ok():
            return request.redirect('/my')
        order = enteza_get_solicitud(order_id)

        # Ya confirmada: el detalle es el del pedido.
        if order._enteza_portal_es_pedido():
            return request.redirect(order._enteza_portal_url())
        return self._enteza_render_resumen(order)

    def _enteza_valores_cambio(self, order, error=None, texto=None):
        """Lo que necesita el formulario «Pedir un cambio» (resumen y pedido)."""
        hoy = request.env['sale.order']._enteza_portal_hoy()
        base = 'pedido' if order._enteza_portal_es_pedido() else 'solicitud'
        return {
            'puede_cambio': order._enteza_portal_puede_pedir_cambio(hoy),
            'aviso_plazo': order._enteza_portal_aviso_plazo(hoy),
            'url_cambio': '/my/%s/%d/cambio' % (base, order.id),
            'error_cambio': error,
            'texto_cambio': texto or '',
        }

    def _enteza_render_resumen(self, order, error=None, error_cambio=None, texto_cambio=None,
                               texto_mensaje=None):
        propuesta = order.enteza_portal_state == 'counter'
        diff = order._enteza_portal_diff_contrapropuesta() if propuesta else []
        cambios = order._enteza_portal_por_familia(
            [fila for fila in diff if fila['state'] != 'same'])
        articulos = order._enteza_portal_por_familia(
            list(order._enteza_portal_cantidades().values()))
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'solicitud_resumen',
            'order': order,
            'fechas': order._enteza_portal_textos_fechas(),
            'evento_datos': order._enteza_portal_payload_evento(),
            'propuesta': propuesta,
            'puede_firmar': propuesta and order._has_to_be_signed(),
            'diff_fechas': order._enteza_portal_diff_fechas() if propuesta else [],
            'diff_cambios': cambios,
            'articulos': articulos,
            # Las quitadas de la propuesta solo están en los cambios: su familia también cuenta.
            'familias': order._enteza_portal_opciones_familia(
                articulos + [f for f in cambios if f['state'] == 'removed']),
            'mostrar_importes': order.company_id.enteza_portal_mostrar_importes,
            'numero': order._enteza_portal_numero,
            'timeline': order._enteza_portal_timeline(),
            'mensajes': order._enteza_portal_mensajes(),
            'error_dialogo': error,
            'texto_mensaje': texto_mensaje or '',
        })
        values.update(self._enteza_valores_cambio(order, error_cambio, texto_cambio))
        return request.render('enteza_portal_pedidos.portal_solicitud_resumen', values)

    # ------------------------------------------------------------------
    # Diálogo cliente ↔ comercial (PRP v2 §8.4) — F4
    # ------------------------------------------------------------------

    def _enteza_portal_post_dialogo(self, order_id, accion, texto_mensaje=None, **kw):
        """Punto único para las tres rutas de diálogo: validan propiedad, ejecutan la
        acción y vuelven al resumen — con un mensaje de error legible si algo falla, en vez de
        un 500 (mismo criterio que `enteza_json_endpoint` para las rutas JSON). Si el pedido
        ya está confirmado, el error se pinta en el detalle del pedido (spec 013, AC4 y AC13).
        """
        partner = enteza_partner_portal_ok()
        if not partner:
            return request.redirect('/my')
        order = enteza_get_solicitud(order_id)
        try:
            accion(order, **kw)
        except (UserError, MissingError) as error:
            if order._enteza_portal_es_pedido():
                return self._enteza_render_pedido(order, error=str(error), texto=texto_mensaje)
            return self._enteza_render_resumen(
                order, error=str(error), texto_mensaje=texto_mensaje)
        return request.redirect('/my/solicitud/%d/resumen' % order.id)

    @route(
        '/my/solicitud/<int:order_id>/mensaje',
        type='http', auth='user', website=True, methods=['POST'], csrf=True,
    )
    def portal_solicitud_mensaje(self, order_id, body=None, **kw):
        return self._enteza_portal_post_dialogo(
            order_id, lambda order, **kw: order.action_enteza_portal_mensaje(
                body, autor=request.env.user.partner_id), texto_mensaje=body)

    @route(
        '/my/solicitud/<int:order_id>/aceptar',
        type='http', auth='user', website=True, methods=['POST'], csrf=True,
    )
    def portal_solicitud_aceptar(self, order_id, **kw):
        return self._enteza_portal_post_dialogo(
            order_id, lambda order, **kw: order.action_enteza_portal_aceptar(
                autor=request.env.user.partner_id))

    @route(
        '/my/solicitud/<int:order_id>/cambios',
        type='http', auth='user', website=True, methods=['POST'], csrf=True,
    )
    def portal_solicitud_cambios(self, order_id, body=None, **kw):
        return self._enteza_portal_post_dialogo(
            order_id, lambda order, **kw: order.action_enteza_portal_pedir_cambios(
                body, autor=request.env.user.partner_id))
