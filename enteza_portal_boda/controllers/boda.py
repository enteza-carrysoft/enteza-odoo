"""Rutas del asistente de boda del portal (spec 015). Orden fijo: propiedad de la solicitud,
estado, disponibilidad; las dos últimas las comprueba el modelo antes de tocar el asistente."""
from odoo.http import Controller, route

from odoo.addons.enteza_portal_pedidos.controllers.common import (
    enteza_get_solicitud,
    enteza_json_endpoint,
)


class PortalBodaAPI(Controller):

    @route('/enteza_portal/solicitud/boda/abrir', type='jsonrpc', auth='user')
    @enteza_json_endpoint
    def boda_abrir(self, order_id, **kw):
        return enteza_get_solicitud(order_id)._enteza_portal_boda_abrir()

    @route('/enteza_portal/solicitud/boda/paso', type='jsonrpc', auth='user')
    @enteza_json_endpoint
    def boda_paso(self, order_id, paso=None, sentido=None, respuestas=None, **kw):
        order = enteza_get_solicitud(order_id)
        return order._enteza_portal_boda_paso(paso, sentido, respuestas)

    @route('/enteza_portal/solicitud/boda/aplicar', type='jsonrpc', auth='user')
    @enteza_json_endpoint
    def boda_aplicar(self, order_id, **kw):
        return enteza_get_solicitud(order_id)._enteza_portal_boda_aplicar()
