"""Escenario del asistente de boda en el portal: la configuración de las pruebas de la spec 008 y
el cliente de portal de las de la spec 011."""
from odoo.addons.enteza_asistente_boda.tests.common import AsistenteBodaCase
from odoo.addons.enteza_portal_pedidos.tests.common import PortalPedidosMixin, dia

PASOS_EN_CASA = ('p1', 'p2', 'p9', 'resumen')


class PortalBodaCase(PortalPedidosMixin, AsistenteBodaCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preparar_boda()

    @classmethod
    def preparar_boda(cls):
        cls.preparar_portal()
        # `preparar_portal` reutiliza el nombre `mesa` para un artículo suyo.
        cls.mesa_banquete = cls.formato.product_id
        cls.boda = cls.env.ref('rental_custom.tipo_evento_boda')
        cls.boda.active = True
        cls.empresa.with_company(cls.company).enteza_precio_plaza = 16.5

    def solicitud_boda(self, comensales=150, partner=None, **evento):
        pedido = self.solicitud(partner)
        pedido._enteza_portal_guardar(
            header={'event_date': dia(60)},
            evento={'tipo_id': self.boda.id, 'comensales': comensales,
                    'lugar_id': self.lugar.id, **evento})
        return pedido

    def respuestas(self, payload):
        """Lo que contesta el cliente en cada paso."""
        paso = payload['paso']
        if paso == 'p5_mantel':
            filas = payload['preguntas'][0]['valor']
            # Servilleta fija: la propuesta a juego podría elegir una del catálogo de la copia.
            return {'manteles': [{'id': f['id'], 'mantel_id': self.mantel_paris.id}
                                 for f in filas],
                    'servilleta_id': self.servilleta_naval.id}
        return {
            'p3': {'con_coctel': False, 'con_banquete': True, 'con_barra': True,
                   'con_cafe': False, 'con_sala': False},
            'p5_silla': {'silla_id': self.silla_bambu.id},
            'p5_vajilla': {'vajilla_id': self.monasterio.id},
            'p5_cristaleria': {'cristaleria_id': self.ducado.id, 'copa_agua': False,
                               'copa_tinto': True},
        }.get(paso, {})

    def recorrer(self, pedido, hasta='resumen'):
        """Abre el asistente y avanza hasta `hasta`. Devuelve todas las respuestas del servidor."""
        payloads = [pedido._enteza_portal_boda_abrir()]
        while payloads[-1]['paso'] != hasta:
            actual = payloads[-1]
            payloads.append(pedido._enteza_portal_boda_paso(
                actual['paso'], 'siguiente', self.respuestas(actual)))
            self.assertLess(len(payloads), 20)
        return payloads

    def calcular_y_aplicar(self, pedido):
        self.recorrer(pedido)
        return pedido._enteza_portal_boda_aplicar()

    def asistente_de(self, pedido):
        return pedido._enteza_portal_boda_asistente()

    @staticmethod
    def en_solicitud(pedido):
        """`{artículo: unidades}` de las líneas de la solicitud."""
        cantidades = {}
        for linea in pedido.order_line.filtered('product_id'):
            cantidades[linea.product_id] = cantidades.get(linea.product_id, 0) \
                + linea.product_uom_qty
        return cantidades

    def guardar_cesto(self, pedido, cantidades):
        return pedido._enteza_portal_guardar(lines=self.cesto(cantidades))
