"""Medida de un mantel y servilleta a juego, a partir del nombre del artículo.

Funciones puras, sin ORM: se prueban sin base de datos (tests/test_medidas.py).
"""
import re

_NUM = r'(\d+(?:[.,]\d+)?)'
_RE_80_120 = re.compile(_NUM + r'\s*-\s*120')
_RE_AXB = re.compile(_NUM + r'\s*X\s*' + _NUM)
_RE_DIAM = re.compile(_NUM + r'\s*Ø')
_EXCLUIR_SERVILLETA = ('25X25', 'APERITIVO')
# Colores con género: el mantel dice «BLANCO» y la servilleta «BLANCA».
_COLOR_CANONICO = {'BLANCA': 'BLANCO', 'NEGRA': 'NEGRO', 'ROJA': 'ROJO', 'OSCURA': 'OSCURO'}
_PALABRAS_FIJAS = {'MANTEL', 'MANTELES', 'SERVILLETA', 'SERVILLETAS', 'COPIA', 'CON',
                   'DE', 'Y', 'LA', 'EL', '100%'}


def _cm(texto):
    """'3,60' -> 360; '0.76' -> 76; '360' -> 360. Con decimales son metros."""
    texto = texto.replace(',', '.')
    if '.' in texto:
        return int(round(float(texto) * 100))
    return int(texto)


def normalizar_medida(nombre):
    """Medida normalizada del nombre de un mantel, o None si el nombre no la lleva."""
    if not nombre:
        return None
    texto = nombre.upper()
    encontrado = _RE_80_120.search(texto)
    if encontrado:
        return '%s-120' % _cm(encontrado.group(1))
    encontrado = _RE_AXB.search(texto)
    if encontrado:
        return '%sX%s' % (_cm(encontrado.group(1)), _cm(encontrado.group(2)))
    encontrado = _RE_DIAM.search(texto)
    if encontrado:
        return '%sØ' % _cm(encontrado.group(1))
    return None


def _palabras(nombre, colores):
    """Palabras significativas del nombre, separadas en (colección, colores)."""
    texto = re.sub(r'\[[^\]]*\]', ' ', (nombre or '').upper())
    texto = _RE_80_120.sub(' ', texto)
    texto = _RE_AXB.sub(' ', texto)
    texto = _RE_DIAM.sub(' ', texto)
    palabras = {_COLOR_CANONICO.get(p, p)
                for p in re.findall(r'[A-ZÁÉÍÓÚÑÜ]{3,}', texto)} - _PALABRAS_FIJAS
    colores = {_COLOR_CANONICO.get(c, c) for c in colores}
    return palabras - colores, palabras & colores


def servilleta_a_juego(mantel, servilletas, colores):
    """La servilleta de la misma colección que el mantel, o None.

    :param mantel: nombre del mantel
    :param servilletas: lista de (clave, nombre), ya ordenada por uso (la más usada primero)
    :param colores: conjunto de palabras de color en mayúsculas (ajustes)
    :return: la clave de la servilleta elegida, o None
    """
    coleccion, color = _palabras(mantel, colores)
    if not coleccion:
        return None
    mejor, mejor_puntos = None, 0
    for clave, nombre in servilletas:
        nombre_mayus = (nombre or '').upper()
        if any(x in nombre_mayus for x in _EXCLUIR_SERVILLETA):
            continue
        col_s, color_s = _palabras(nombre, colores)
        if not coleccion & col_s:
            continue
        if color and color_s and not color & color_s:
            continue  # misma colección pero otro color: mejor la servilleta por defecto
        puntos = 10 * len(coleccion & col_s) + 5 * len(color & color_s)
        puntos -= 3 if 'COPIA' in nombre_mayus else 0
        if puntos > mejor_puntos:
            mejor, mejor_puntos = clave, puntos
    return mejor
