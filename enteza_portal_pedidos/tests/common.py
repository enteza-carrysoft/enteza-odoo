"""Datos comunes de las pruebas del portal. Fechas relativas a hoy: con fechas fijas, las pruebas
de envío dejarían de valer en cuanto pasaran (enviar con fechas pasadas está prohibido)."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from odoo import fields, http
from odoo.tests.common import new_test_user


def dia(n):
    """El día a `n` días de hoy, en ISO. Hoy es el de España, como en el portal."""
    hoy = datetime.now(ZoneInfo('Europe/Madrid')).date()
    return fields.Date.to_string(hoy + timedelta(days=n))


def crear_tipo_y_lugar(env):
    """Tipo y lugar propios: en la copia de pruebas los de serie pueden haber cambiado."""
    tipo = env['enteza.tipo.evento'].create({'name': 'Tipo portal (test)'})
    lugar = env['enteza.lugar'].create({'name': 'Lugar portal (test)', 'localidad': 'Jerez'})
    return tipo, lugar


class PortalPedidosMixin:

    def evento_completo(self, **cambios):
        """Los datos del evento que hacen falta para enviar (spec 015, AC2)."""
        return {
            'tipo_id': self.tipo_evento.id, 'comensales': 150, 'lugar_id': self.lugar.id,
            **cambios}

    @classmethod
    def preparar_portal(cls):
        cls.company = cls.env.company
        cls.company.partner_id.tz = 'Europe/Madrid'
        cls.company.write({
            'enteza_portal_semaforo': False,
            'enteza_portal_mostrar_importes': False,
            'enteza_portal_aviso_email': True,
        })
        cls.warehouse = cls.env['stock.warehouse'].search(
            [('company_id', '=', cls.company.id)], limit=1)
        cls.comercial = new_test_user(
            cls.env, login='enteza_test_comercial', groups='sales_team.group_sale_salesman',
            email='comercial.portal@example.com')
        cls.empresa = cls.env['res.partner'].create({
            'name': 'Eventos de prueba SL', 'is_company': True,
            'enteza_portal_warehouse_id': cls.warehouse.id, 'user_id': cls.comercial.id,
        })
        cls.user_cliente = cls.crear_usuario_portal('enteza_test_cliente', cls.empresa)
        cls.cliente = cls.user_cliente.partner_id
        cls.silla = cls.crear_producto('Silla portal (test)')
        cls.mesa = cls.crear_producto('Mesa portal (test)')
        cls.tipo_evento, cls.lugar = crear_tipo_y_lugar(cls.env)

    @classmethod
    def crear_usuario_portal(cls, login, empresa=None):
        usuario = new_test_user(
            cls.env, login=login, groups='base.group_portal', email=login + '@example.com')
        usuario.partner_id.write({
            'enteza_portal_pedidos_ok': True, 'parent_id': empresa.id if empresa else False})
        return usuario

    @classmethod
    def crear_producto(cls, nombre, **vals):
        return cls.env['product.product'].create({
            'name': nombre, 'type': 'consu', 'rent_ok': True, 'list_price': 2.5, **vals})

    def solicitud(self, partner=None):
        return self.env['sale.order']._enteza_portal_get_or_create(partner or self.cliente)

    def enviada(self, cesto=None, partner=None, **kw):
        pedido = self.solicitud(partner)
        kw.setdefault('evento', self.evento_completo())
        pedido.action_enteza_portal_submit(
            header={'event_date': dia(60)},
            lines=self.cesto(cesto or {self.silla: 10}), **kw)
        return pedido

    def propuesta(self, **kw):
        pedido = self.enviada(**kw)
        pedido.action_enteza_portal_tomar()
        pedido.action_enteza_portal_marcar_contrapropuesta()
        return pedido

    @staticmethod
    def cesto(cantidades):
        return [{'product_id': p.id, 'qty': qty} for p, qty in cantidades.items()]

    # ---- spec 013: pantalla principal y cambios ----

    def solicitud_en(self, estado='submitted', evento=30, partner=None, productos=None, **vals):
        """Solicitud creada ya en un estado; `evento` en días desde hoy, o `None`."""
        partner = partner or self.cliente
        lineas = [(0, 0, {'product_id': p.id, 'product_uom_qty': 1, 'is_rental': True})
                  for p in (productos or [])]
        return self.env['sale.order'].with_context(in_rental_app=True).create({
            'partner_id': partner.id, 'user_id': self.comercial.id,
            'warehouse_id': self.warehouse.id, 'enteza_portal_state': estado,
            'event_date': False if evento is None else dia(evento),
            'order_line': lineas, **vals})

    def pedido_confirmado(self, evento=30, partner=None, productos=None, **vals):
        """Pedido de alquiler confirmado hecho por el comercial, sin portal."""
        dias = 30 if evento is None else evento
        pedido = self.solicitud_en(
            'none', dias, partner, productos or [self.silla],
            rental_start_date=dia(dias - 1) + ' 06:00:00',
            rental_return_date=dia(dias + 1) + ' 18:00:00', **vals)
        pedido.with_context(enteza_prestamo_aceptado=True).action_confirm()
        if evento is None:
            pedido.event_date = False
        return pedido

    def otra_empresa(self):
        return self.env['res.partner'].create({
            'name': 'Otra empresa (test)', 'is_company': True,
            'enteza_portal_warehouse_id': self.warehouse.id})

    def en_pestana(self, pestana, partner=None, **params):
        """Lo que ve `partner` en una pestaña con esos parámetros de la dirección, en orden."""
        SaleOrder = self.env['sale.order'].sudo().with_context(active_test=False)
        filtros = SaleOrder._enteza_portal_leer_filtros(pestana, params)
        return SaleOrder.search(
            SaleOrder._enteza_portal_dominio(pestana, partner or self.cliente)
            + SaleOrder._enteza_portal_dominio_filtros(pestana, filtros),
            order=SaleOrder._enteza_portal_orden(filtros['periodo']))

    def cambios(self, pedido):
        return pedido.activity_ids.filtered(
            lambda a: a.activity_type_id == self.env.ref(
                'enteza_portal_pedidos.mail_activity_cambio'))

    def actividades(self, pedido):
        return pedido.activity_ids.filtered(
            lambda a: a.activity_type_id == self.env.ref(
                'enteza_portal_pedidos.mail_activity_solicitud'))


class PortalHttpMixin(PortalPedidosMixin):
    """Para las pruebas de rutas (`HttpCase`)."""

    def _entrar(self, login='enteza_test_cliente'):
        self.authenticate(login, login)

    def _ver(self, url):
        respuesta = self.url_open(url)
        self.assertEqual(respuesta.status_code, 200, url)
        return respuesta.text

    def _post(self, url, **datos):
        datos['csrf_token'] = http.Request.csrf_token(self)
        return self.url_open(url, data=datos, allow_redirects=False)
