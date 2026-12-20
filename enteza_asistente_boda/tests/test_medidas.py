"""AC5: medida de mantel y servilleta a juego, con nombres reales del catálogo (test-plan)."""
from odoo.tests import BaseCase, tagged

from ..tools.medidas import normalizar_medida, servilleta_a_juego

COLORES = {'BEIGE', 'BLANCO', 'BLANCA', 'GRIS', 'PLATA', 'MARFIL', 'NEGRO', 'VERDE', 'ROSA',
           'AZUL', 'ORO', 'AGUA', 'MARINA', 'INGLES', 'CORAL', 'OSCURO'}


@tagged('post_install', '-at_install')
class TestMedidas(BaseCase):

    def test_normalizar_medida(self):
        casos = [
            ('MANTEL GRIS 3,60X3,60 CAIRO-LINO 430', '360X360'),
            ('MANTEL MALVA 3,80X3,80 CAIRO-LINO 430', '380X380'),
            ('MANTEL BEIGE 360X360 NAVAL  430', '360X360'),
            ('MANTEL BEIGE 380x380 LINO SALAMANCA 430', '380X380'),
            ('MANTEL ANTEQUERA BOURGOGNE 360x360', '360X360'),
            ('MANTEL NEGRO 1.83X0.76 STRECH', '183X76'),
            ('MANTEL NEGRO 1.21X0.61 STRECH H.A', '121X61'),
            ('MANTEL BLANCO 1.83X0.76 STRECH FERIA 250X150', '183X76'),
            ('MANTEL BEIGE 121x61 CANCUN', '121X61'),
            ('MANTEL BLANCO 0,80-120 -3X3 PUNTO GORDO', '80-120'),
            ('MANTEL GRIS PLATA 0,80-120Ø CAIRO-LINO H.N', '80-120'),
            ('MANTEL BEIGE 80-120Ø CANCUN -3X3', '80-120'),
            ('MANTEL BLANCO 0,80 -2,50X2,50 PUNTO GORDO', '250X250'),
            ('MANTEL VERDE PRIMAVERA 1.80Ø SATEN', '180Ø'),
            ('MANTEL ORO 180Ø PARIS', '180Ø'),
            ('MANTEL BEIGE 270X270 CAIRO-LINO EXLUSIVO ALDA Y TERRY', '270X270'),
            ('MANTEL VERDE OSCURO 390X390 CORIA', '390X390'),
            ('MANTEL MINDELO 600X300 (ALDA)', '600X300'),
            ('MANTEL ROTERDAM', None),
            ('MANTEL CACHIMIRA', None),
            ('MANTEL AZUL NILO ALEJANDRIA 100% LINO MERCELIZADO', None),
        ]
        for nombre, esperado in casos:
            with self.subTest(nombre=nombre):
                self.assertEqual(normalizar_medida(nombre), esperado)

    def _juego(self, mantel, servilletas):
        return servilleta_a_juego(mantel, list(enumerate(servilletas)), COLORES)

    def test_servilleta_misma_coleccion_y_color(self):
        estepa = ['SERVILLETA GRIS ESTEPA', 'SERVILLETA MARFIL ESTEPA',
                  'SERVILLETA BEIGE 60X60 LINO NAVAL']
        self.assertEqual(self._juego('MANTEL GRIS 360X360 ESTEPA', estepa), 0)
        self.assertIsNone(self._juego('MANTEL ORO 360X360 ESTEPA', estepa))

    def test_servilleta_blanco_es_blanca(self):
        self.assertEqual(self._juego('MANTEL BLANCO 360X360 ESTEPA',
                                     ['SERVILLETA GRIS ESTEPA', 'SERVILLETA BLANCA ESTEPA']), 1)

    def test_servilleta_otro_color(self):
        self.assertIsNone(self._juego('MANTEL AZUL 360X360 JAEN',
                                      ['SERVILLETA ROSA JAEN', 'SERVILLETA BEIGE JAEN']))

    def test_servilleta_color_compuesto(self):
        self.assertEqual(self._juego('MANTEL VERDE INGLES 360X360 PABNA',
                                     ['SERVILLETA VERDE PABNA FLECOS',
                                      'SERVILLETA BEIGE PABNA FLECOS']), 0)

    def test_servilleta_empate_primera_por_uso(self):
        self.assertEqual(self._juego('MANTEL ANDORRA 360X360',
                                     ['SERVILLETA ANDORRA', 'SERVILLETA ANDORRA CORAL']), 0)

    def test_servilleta_sin_coleccion(self):
        self.assertIsNone(self._juego('MANTEL BEIGE 3,60X3,60 PARIS',
                                      ['SERVILLETA GRIS ESTEPA']))

    def test_servilleta_no_copia(self):
        self.assertEqual(self._juego('MANTEL AGUA MARINA 360X360 CORIA',
                                     ['SERVILLETA AGUA MARINA CORIA (copia)',
                                      'SERVILLETA AGUA MARINA CORIA']), 1)

    def test_servilleta_aperitivo_excluida(self):
        self.assertIsNone(self._juego('MANTEL GRIS 360X360 ESTEPA',
                                      ['SERVILLETA 25X25 APERITIVO GRIS ESTEPA']))
