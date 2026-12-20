"""AC23: la siembra es idempotente, tolera códigos ausentes y no escribe fuera del módulo."""
from unittest.mock import patch

from odoo.tests import TransactionCase, tagged

from ..data import semilla
from ..hooks import _sembrar_configuracion

MODELOS_CONFIG = ['enteza.boda.formato.mesa', 'enteza.boda.formato.medida',
                  'enteza.boda.formato.extra', 'enteza.boda.formato.muleton',
                  'enteza.boda.silla', 'enteza.boda.silla.cojin', 'enteza.boda.coleccion',
                  'enteza.boda.coleccion.pieza', 'enteza.boda.regla', 'enteza.boda.ajustes']
AJENOS = ['product.template', 'product.product', 'sale.order', 'sale.order.line', 'res.partner']


@tagged('post_install', '-at_install')
class TestSemilla(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        uom = cls.env.ref('uom.product_uom_unit')
        crear = cls.env['product.product'].create
        cls.mesa = crear({'name': 'MESA PRUEBA SEMILLA', 'default_code': 'ZZSEM1',
                          'rent_ok': True, 'type': 'consu', 'uom_id': uom.id})
        cls.silla = crear({'name': 'SILLA PRUEBA SEMILLA', 'default_code': 'ZZSEM2',
                           'rent_ok': True, 'type': 'consu', 'uom_id': uom.id})
        cls.cojin = crear({'name': 'COJIN PRUEBA SEMILLA', 'default_code': 'ZZSEM3',
                           'rent_ok': True, 'type': 'consu', 'uom_id': uom.id})

    def _vaciar(self):
        """Parte de cero: lo sembrado al instalar se borra dentro de la transacción."""
        for modelo in reversed(MODELOS_CONFIG):
            self.env[modelo].with_context(active_test=False).search([]).unlink()

    def _recuentos(self):
        return {m: self.env[m].with_context(active_test=False).search_count([])
                for m in MODELOS_CONFIG}

    def test_hook_idempotente(self):
        self._vaciar()
        _sembrar_configuracion(self.env)
        primera = self._recuentos()
        _sembrar_configuracion(self.env)
        self.assertEqual(self._recuentos(), primera)
        self.assertEqual(primera['enteza.boda.ajustes'],
                         self.env['res.company'].search_count([]),
                         'Un registro de ajustes por compañía')

    def test_hook_no_escribe_fuera(self):
        self._vaciar()

        def prohibido(*args, **kwargs):
            raise AssertionError('La siembra no puede escribir en modelos ajenos')
        for modelo in AJENOS:
            clase = type(self.env[modelo])
            self.patch(clase, 'create', prohibido)
            self.patch(clase, 'write', prohibido)
        _sembrar_configuracion(self.env)
        self.assertTrue(self.env['enteza.boda.ajustes'].search_count([]))

    def test_hook_tolera_codigos_ausentes(self):
        self._vaciar()
        formatos = [
            {'name': 'Existe', 'producto': 'ZZSEM1', 'uso': 'banquete', 'comensales': 10,
             'medidas': [('360X360', 1.0)], 'muletones': ['NOEXISTE1'], 'sin_mantel': False,
             'extras': [('NOEXISTE2', 4.0)], 'sequence': 10},
            {'name': 'No existe', 'producto': 'NOEXISTE3', 'uso': 'banquete', 'comensales': 8,
             'medidas': [], 'muletones': [], 'sin_mantel': True, 'extras': [], 'sequence': 20},
        ]
        sillas = [('ZZSEM2', ['NOEXISTE4', 'ZZSEM3']), ('NOEXISTE5', [])]
        reglas = [('barra', 'siempre', 'producto', 'NOEXISTE6', 'plaza', 1.0, False, False, None),
                  ('cafe', 'siempre', 'pieza', 'taza_cafe', 'plaza', 0.5, False, False,
                   'NOEXISTE7')]
        with patch.object(semilla, 'FORMATOS_MESA', formatos), \
                patch.object(semilla, 'SILLAS', sillas), \
                patch.object(semilla, 'COLECCIONES', []), \
                patch.object(semilla, 'REGLAS', reglas):
            _sembrar_configuracion(self.env)
        formato = self.env['enteza.boda.formato.mesa'].search([])
        self.assertEqual(formato.name, 'Existe')
        self.assertFalse(formato.muleton_ids)
        self.assertFalse(formato.extra_ids)
        silla = self.env['enteza.boda.silla'].search([])
        self.assertEqual(silla.product_id, self.silla)
        self.assertEqual(silla.cojin_ids.product_id, self.cojin)
        regla = self.env['enteza.boda.regla'].search([])
        self.assertEqual(regla.pieza, 'taza_cafe', 'La regla con artículo ausente se omite')
        self.assertFalse(regla.producto_reserva_id)

    def test_orden_de_preferencia(self):
        """El primero de la semilla es el propuesto, aunque su referencia vaya detrás (kb #6)."""
        self._vaciar()
        formatos = [{'name': 'Orden', 'producto': 'ZZSEM1', 'uso': 'banquete', 'comensales': 10,
                     'medidas': [], 'muletones': ['ZZSEM3', 'ZZSEM2'], 'sin_mantel': False,
                     'extras': [], 'sequence': 10}]
        sillas = [('ZZSEM2', ['ZZSEM3', 'ZZSEM1'])]
        with patch.object(semilla, 'FORMATOS_MESA', formatos), \
                patch.object(semilla, 'SILLAS', sillas), \
                patch.object(semilla, 'COLECCIONES', []), \
                patch.object(semilla, 'REGLAS', []):
            _sembrar_configuracion(self.env)
        formato = self.env['enteza.boda.formato.mesa'].search([])
        formato.invalidate_recordset()
        self.assertEqual(formato.muleton_ids.product_id.mapped('default_code'),
                         ['ZZSEM3', 'ZZSEM2'])
        silla = self.env['enteza.boda.silla'].search([])
        silla.invalidate_recordset()
        self.assertEqual(silla.cojin_ids.product_id.mapped('default_code'), ['ZZSEM3', 'ZZSEM1'])
