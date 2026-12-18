from odoo.tests import tagged

from .common import LogisticaCommon, local_a_utc, utc_a_local


@tagged('post_install', '-at_install')
class TestReglaLiberacion(LogisticaCommon):
    """AC9. 2030-01-06 es domingo (Europe/Madrid, UTC+1 en invierno)."""

    def _libera(self, fecha_local, horas=24.0):
        return self.company._enteza_fecha_liberacion(local_a_utc(*fecha_local), horas)

    def test_domingo_noche_libera_el_miercoles_a_medianoche(self):
        self.assertEqual(utc_a_local(self._libera((2030, 1, 6, 20))), utc_a_local(
            local_a_utc(2030, 1, 9, 0)))

    def test_lunes_mediodia(self):
        self.assertEqual(self._libera((2030, 1, 7, 12)), local_a_utc(2030, 1, 9, 0))

    def test_martes_manda_el_minimo_de_horas(self):
        self.assertEqual(self._libera((2030, 1, 8, 18)), local_a_utc(2030, 1, 9, 18))

    def test_miercoles_01_pasa_al_miercoles_siguiente(self):
        self.assertEqual(self._libera((2030, 1, 9, 1)), local_a_utc(2030, 1, 16, 0))

    def test_miercoles_a_la_hora_exacta_tambien_pasa_a_la_semana_siguiente(self):
        self.assertEqual(self._libera((2030, 1, 9, 0), horas=0.0), local_a_utc(2030, 1, 16, 0))

    def test_otro_dia_y_hora(self):
        self.company.write({'enteza_dia_liberacion': '4', 'enteza_hora_liberacion': 8.5})
        self.assertEqual(self._libera((2030, 1, 7, 12), horas=0.0), local_a_utc(2030, 1, 11, 8, 30))

    def test_sin_zona_horaria_se_usa_madrid(self):
        self.company.partner_id.tz = False
        self.assertEqual(self._libera((2030, 1, 7, 12)), local_a_utc(2030, 1, 9, 0))

    def test_se_guarda_en_utc_aunque_cambie_la_hora(self):
        # Verano (UTC+2): miércoles 00:00 local = martes 22:00 UTC.
        self.assertEqual(
            self.company._enteza_fecha_liberacion(local_a_utc(2030, 7, 8, 12), 0.0),
            local_a_utc(2030, 7, 10, 0))
        self.assertEqual(local_a_utc(2030, 7, 10, 0).hour, 22)
