"""Qué se ve en cada pestaña de la pantalla principal y con qué filtros (spec 013, AC1 a AC11)."""
from datetime import datetime

from odoo import _, api, models
from odoo.tools.sql import escape_psql

PESTANAS = ('solicitudes', 'pedidos')
PERIODOS = ('proximos', 'pasados', 'todos')
MAX_BUSQUEDA = 100


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _enteza_portal_es_pedido(self):
        """Pedido de alquiler confirmado: lo que sale en la pestaña «Pedidos»."""
        self.ensure_one()
        return bool(self.is_rental_order) and self.state == 'sale'

    @api.model
    def _enteza_portal_dominio(self, pestana, partner):
        """Único sitio con la condición de cada pestaña. Lista, contador, detalle, «Repetir» y
        petición de cambios pasan por aquí.

        Misma empresa por `commercial_partner_id` (no `child_of`). Los pedidos de faltas quedan
        fuera porque `rental_custom` les fuerza `is_rental_order = False`.
        """
        dominio = [
            ('partner_id.commercial_partner_id', '=', partner.commercial_partner_id.id)]
        if pestana == 'pedidos':
            return dominio + [('is_rental_order', '=', True), ('state', '=', 'sale')]
        return dominio + [('enteza_portal_state', '!=', 'none'), ('state', '!=', 'sale')]

    @api.model
    def _enteza_portal_estados(self, pestana):
        """`[(valor, etiqueta)]` del filtro «Estado»."""
        if pestana == 'pedidos':
            return [('confirmado', _("Confirmado"))]
        return [
            ('composing', _("En preparación")),
            ('submitted', _("Enviada")),
            ('reviewing', _("En revisión")),
            ('counter', _("Tienes una propuesta")),
            ('aceptada', _("Propuesta aceptada")),
            ('cancelada', _("Cancelada")),
        ]

    # ------------------------------------------------------------------
    # Filtros
    # ------------------------------------------------------------------

    @api.model
    def _enteza_portal_filtro_fecha(self, valor):
        """`date`, o `False` si está mal escrita: en un filtro no se protesta."""
        try:
            fecha = datetime.strptime(valor or '', '%Y-%m-%d').date()
        except (TypeError, ValueError):
            return False
        return fecha if 2000 <= fecha.year <= 2100 else False

    @api.model
    def _enteza_portal_leer_filtros(self, pestana, params):
        """Normaliza lo que llega en la dirección de la página. Lo desconocido se descarta."""
        def leer(clave):
            valor = params.get(clave)
            return valor if isinstance(valor, str) else ''

        desde = self._enteza_portal_filtro_fecha(leer('desde'))
        hasta = self._enteza_portal_filtro_fecha(leer('hasta'))
        estado = leer('estado')
        if estado not in dict(self._enteza_portal_estados(pestana)):
            estado = ''
        pendiente = pestana == 'solicitudes' and leer('pendiente') == '1'
        elegido = leer('periodo') if leer('periodo') in PERIODOS else ''
        automatico = 'todos' if (desde or hasta or pendiente) else 'proximos'
        return {
            'desde': desde,
            'hasta': hasta,
            'periodo_elegido': elegido,
            'periodo': elegido or automatico,
            'estado': estado,
            'cambio': leer('cambio') == '1',
            'pendiente': pendiente,
            'q': leer('q').replace('\x00', '').strip()[:MAX_BUSQUEDA],
        }

    @api.model
    def _enteza_portal_dominio_fechas(self, pestana, filtros, hoy):
        dominio = []
        if filtros['periodo'] == 'proximos':
            if pestana == 'solicitudes':
                dominio += ['|', ('event_date', '>=', hoy), ('event_date', '=', False)]
            else:
                dominio.append(('event_date', '>=', hoy))
        elif filtros['periodo'] == 'pasados':
            dominio.append(('event_date', '<', hoy))
        # Una comparación con un extremo deja fuera los registros sin fecha.
        if filtros['desde']:
            dominio.append(('event_date', '>=', filtros['desde']))
        if filtros['hasta']:
            dominio.append(('event_date', '<=', filtros['hasta']))
        return dominio

    @api.model
    def _enteza_portal_dominio_estado(self, estado):
        if not estado:
            return []
        if estado == 'confirmado':
            return [('enteza_portal_cambio_el', '=', False)]
        if estado == 'cancelada':
            return [('state', '=', 'cancel')]
        dominio = [('state', '!=', 'cancel')]
        if estado in ('counter', 'aceptada'):
            operador = '!=' if estado == 'aceptada' else '='
            return dominio + [('enteza_portal_state', '=', 'counter'),
                              ('enteza_portal_aceptada_el', operador, False)]
        return dominio + [('enteza_portal_state', '=', estado)]

    @api.model
    def _enteza_portal_dominio_texto(self, texto):
        """Referencia, número de pedido o material. `%` y `_` son texto: se escapan."""
        patron = escape_psql(texto)
        material = [
            ('product_id.type', '=', 'consu'),
            ('product_id.rent_ok', '=', True),
            '|', ('product_id.name', 'ilike', patron),
            ('product_id.default_code', 'ilike', patron),
        ]
        return [
            '|', '|',
            ('enteza_portal_ref', 'ilike', patron),
            ('name', 'ilike', patron),
            ('order_line', 'any', material),
        ]

    @api.model
    def _enteza_portal_dominio_filtros(self, pestana, filtros, hoy=None):
        hoy = hoy or self.browse()._enteza_portal_hoy()
        dominio = self._enteza_portal_dominio_fechas(pestana, filtros, hoy)
        dominio += self._enteza_portal_dominio_estado(filtros['estado'])
        if filtros['cambio']:
            dominio.append(('enteza_portal_cambio_el', '!=', False))
        if filtros['pendiente']:
            dominio += [
                ('state', '!=', 'cancel'),
                '|', ('enteza_portal_state', '=', 'composing'),
                '&', ('enteza_portal_state', '=', 'counter'),
                ('enteza_portal_aceptada_el', '=', False),
            ]
        if filtros['q']:
            dominio += self._enteza_portal_dominio_texto(filtros['q'])
        return dominio

    @api.model
    def _enteza_portal_orden(self, periodo):
        sentido = 'asc' if periodo == 'proximos' else 'desc'
        return 'event_date %s nulls last, id desc' % sentido

    # ------------------------------------------------------------------
    # Para la página
    # ------------------------------------------------------------------

    @api.model
    def _enteza_portal_url_args(self, pestana, filtros):
        """Pestaña y filtros tal como van en la dirección. El periodo solo si se ha elegido."""
        args = {'tab': pestana}
        for clave in ('desde', 'hasta'):
            if filtros[clave]:
                args[clave] = filtros[clave].isoformat()
        if filtros['periodo_elegido']:
            args['periodo'] = filtros['periodo_elegido']
        for clave in ('estado', 'q'):
            if filtros[clave]:
                args[clave] = filtros[clave]
        for clave in ('cambio', 'pendiente'):
            if filtros[clave]:
                args[clave] = '1'
        return args

    @api.model
    def _enteza_portal_filtros_texto(self, pestana, filtros):
        """Los filtros puestos, para verlos sin desplegar el formulario."""
        textos = []
        if filtros['desde']:
            textos.append(_("Desde %s", filtros['desde'].strftime('%d/%m/%Y')))
        if filtros['hasta']:
            textos.append(_("Hasta %s", filtros['hasta'].strftime('%d/%m/%Y')))
        if filtros['estado']:
            estados = dict(self._enteza_portal_estados(pestana))
            textos.append(_("Estado: %s", estados[filtros['estado']]))
        if filtros['cambio']:
            textos.append(_("Cambio solicitado"))
        if filtros['pendiente']:
            textos.append(_("Pendiente de mí"))
        if filtros['q']:
            textos.append(_("Texto: «%s»", filtros['q']))
        return textos
