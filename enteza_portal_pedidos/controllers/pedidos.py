"""Pantalla principal con pestañas, detalle del pedido, petición de cambios y «Repetir»
(spec 013).

Todo lo de «Pedidos» pasa por `_enteza_portal_dominio`: lista y contador aquí, y detalle,
petición y «Repetir» por `enteza_get_pedido`.
"""
from urllib.parse import urlencode

from odoo.exceptions import UserError
from odoo.http import request, route
from odoo.addons.portal.controllers.portal import pager as portal_pager

from .common import enteza_get_pedido, enteza_get_solicitud, enteza_partner_portal_ok
from .portal import PortalPedidos

URL_PORTADA = '/my/solicitudes'
POR_PAGINA = 20


class PortalPedidosPortada(PortalPedidos):

    # ------------------------------------------------------------------
    # Pantalla principal
    # ------------------------------------------------------------------

    @route(
        ['/my/solicitudes', '/my/solicitudes/page/<int:page>'],
        type='http', auth='user', website=True,
    )
    def portal_my_solicitudes(self, page=1, **kw):
        partner = enteza_partner_portal_ok()
        if not partner:
            return request.redirect('/my')

        # sudo: el portal no lee artículos ni compañías; el dominio incluye siempre su empresa.
        SaleOrder = request.env['sale.order'].sudo().with_context(active_test=False)
        pestana = 'pedidos' if kw.get('tab') == 'pedidos' else 'solicitudes'
        hoy = SaleOrder._enteza_portal_hoy()
        filtros = SaleOrder._enteza_portal_leer_filtros(pestana, kw)
        base = SaleOrder._enteza_portal_dominio(pestana, partner)
        dominio = base + SaleOrder._enteza_portal_dominio_filtros(pestana, filtros, hoy)

        args = SaleOrder._enteza_portal_url_args(pestana, filtros)
        paginador = portal_pager(
            url=URL_PORTADA, url_args=args, total=SaleOrder.search_count(dominio),
            page=page, step=POR_PAGINA)
        registros = SaleOrder.search(
            dominio, order=SaleOrder._enteza_portal_orden(filtros['periodo']),
            limit=POR_PAGINA, offset=paginador['offset'])

        values = self._prepare_portal_layout_values()
        values.update(self._enteza_valores_filtros(SaleOrder, pestana, filtros, args))
        values.update({
            'page_name': 'solicitudes',
            'registros': registros,
            'pager': paginador,
            'totales': {
                clave: SaleOrder.search_count(SaleOrder._enteza_portal_dominio(clave, partner))
                for clave in ('solicitudes', 'pedidos')},
            'default_url': URL_PORTADA,
        })
        return request.render('enteza_portal_pedidos.portal_my_solicitudes', values)

    def _enteza_valores_filtros(self, SaleOrder, pestana, filtros, args):
        """Formulario, enlaces y texto de los filtros."""
        def url(params):
            return '%s?%s' % (URL_PORTADA, urlencode(params))

        # Al cambiar de pestaña no viajan el estado ni «Pendiente de mí».
        comunes = {
            clave: valor for clave, valor in args.items()
            if clave in ('desde', 'hasta', 'periodo', 'q', 'cambio')}
        textos = SaleOrder._enteza_portal_filtros_texto(pestana, filtros)
        return {
            'pestana': pestana,
            'filtros': filtros,
            'params': args,
            'estados': SaleOrder._enteza_portal_estados(pestana),
            'url_tabs': {
                clave: url(dict(comunes, tab=clave)) for clave in ('solicitudes', 'pedidos')},
            'periodos': [
                (clave, nombre, url(dict(args, periodo=clave)))
                for clave, nombre in (
                    ('proximos', "Próximos"), ('pasados', "Pasados"), ('todos', "Todos"))],
            'textos_filtros': textos,
            'hay_filtros': bool(textos or filtros['periodo_elegido']),
            'url_sin_filtros': url({'tab': pestana}),
        }

    # ------------------------------------------------------------------
    # Detalle del pedido
    # ------------------------------------------------------------------

    @route('/my/pedido/<int:order_id>', type='http', auth='user', website=True)
    def portal_pedido(self, order_id, **kw):
        if not enteza_partner_portal_ok():
            return request.redirect('/my')
        return self._enteza_render_pedido(enteza_get_pedido(order_id))

    def _enteza_render_pedido(self, order, error=None, texto=None):
        articulos = order._enteza_portal_por_familia(
            list(order._enteza_portal_cantidades(order._enteza_portal_material()).values()))
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'pedido',
            'order': order,
            'fechas': order._enteza_portal_textos_fechas(),
            'articulos': articulos,
            'mostrar_importes': order.company_id.enteza_portal_mostrar_importes,
            'numero': order._enteza_portal_numero,
            'mensajes': order._enteza_portal_mensajes(solo_cambios=True),
        })
        values.update(self._enteza_valores_cambio(order, error, texto))
        return request.render('enteza_portal_pedidos.portal_pedido', values)

    # ------------------------------------------------------------------
    # Pedir un cambio
    # ------------------------------------------------------------------

    def _enteza_portal_enviar_cambio(self, order, body):
        """Devuelve el error para pintar, o `None` si se ha enviado. No deja nada a medias."""
        try:
            with request.env.cr.savepoint():
                order._enteza_portal_pedir_cambio(body, request.env.user.partner_id)
        except UserError as error:
            return str(error)
        return None

    @route(
        '/my/pedido/<int:order_id>/cambio',
        type='http', auth='user', website=True, methods=['POST'], csrf=True,
    )
    def portal_pedido_cambio(self, order_id, body=None, **kw):
        if not enteza_partner_portal_ok():
            return request.redirect('/my')
        order = enteza_get_pedido(order_id)
        error = self._enteza_portal_enviar_cambio(order, body)
        if error:
            return self._enteza_render_pedido(order, error=error, texto=body)
        return request.redirect(order._enteza_portal_url())

    @route(
        '/my/solicitud/<int:order_id>/cambio',
        type='http', auth='user', website=True, methods=['POST'], csrf=True,
    )
    def portal_solicitud_cambio(self, order_id, body=None, **kw):
        if not enteza_partner_portal_ok():
            return request.redirect('/my')
        order = enteza_get_solicitud(order_id)
        error = self._enteza_portal_enviar_cambio(order, body)
        if not error:
            return request.redirect(order._enteza_portal_url())
        # Si se ha confirmado mientras escribía, la página es la del pedido.
        if order._enteza_portal_es_pedido():
            return self._enteza_render_pedido(order, error=error, texto=body)
        return self._enteza_render_resumen(order, error_cambio=error, texto_cambio=body)

    # ------------------------------------------------------------------
    # Repetir un pedido
    # ------------------------------------------------------------------

    @route(
        '/my/solicitudes/<int:order_id>/repetir',
        type='http', auth='user', website=True, methods=['POST'], csrf=True,
    )
    def portal_solicitud_repetir(self, order_id, **kw):
        partner = enteza_partner_portal_ok()
        if not partner:
            return request.redirect('/my')
        origen = enteza_get_pedido(order_id)

        # sudo: el portal no lee almacenes; es la ficha del propio usuario.
        if not partner.sudo()._enteza_portal_almacen():
            return request.redirect('/my/solicitud/nueva')

        omitidas, avisos = [], []
        nueva = origen.action_enteza_portal_repetir(partner, omitidas, avisos)
        if omitidas or avisos:
            # Solo textos de aviso del propio pedido del cliente (spec 006).
            request.session['enteza_portal_omitidas'] = {
                'order_id': nueva.id, 'omitidas': omitidas, 'avisos': avisos}
        return request.redirect('/my/solicitud/%d' % nueva.id)
