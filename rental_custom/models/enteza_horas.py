"""Horas «HH:MM» y franjas (spec 014). Python puro, sin modelos.

Las horas se guardan como texto para que «vacío» y «00:00» sean cosas distintas: un Float vacío
se lee como 0.0.
"""
import re

_PATRON = re.compile(r'^\s*(\d{1,2})(?::(\d{2}))?\s*$')


def a_minutos(texto):
    """Minutos desde las 00:00, o `None` si está vacío o no es una hora válida."""
    partes = _PATRON.match(texto or '')
    if not partes:
        return None
    horas, minutos = int(partes.group(1)), int(partes.group(2) or 0)
    if horas > 23 or minutos > 59:
        return None
    return horas * 60 + minutos


def normalizar(texto):
    """«9», «9:30» y «09:30» a «HH:MM»; `None` si no es una hora válida."""
    minutos = a_minutos(texto)
    if minutos is None:
        return None
    return '%02d:%02d' % divmod(minutos, 60)


def normalizar_vals(vals, campos):
    """Copia de `vals` con las horas normalizadas.

    Un texto no válido se deja como está para que la restricción del modelo lo rechace.
    """
    nuevos = dict(vals)
    for campo in campos:
        if campo in nuevos:
            texto = (nuevos[campo] or '').strip()
            nuevos[campo] = (normalizar(texto) or texto) if texto else False
    return nuevos


def en_franja(hora, desde, hasta):
    """¿`hora` está en la franja, con los límites dentro? `None` si falta algún dato.

    Si el fin es menor que el inicio, la franja cruza la medianoche.
    """
    valor, inicio, fin = a_minutos(hora), a_minutos(desde), a_minutos(hasta)
    if valor is None or inicio is None or fin is None:
        return None
    if inicio <= fin:
        return inicio <= valor <= fin
    return valor >= inicio or valor <= fin
