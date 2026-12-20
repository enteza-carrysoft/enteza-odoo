"""Siembra de la configuración inicial del asistente de boda (spec 008, AC23).

Solo se ejecuta al instalar (post_init_hook): una actualización no pisa nada. Es idempotente y
no escribe en ningún modelo ajeno al módulo: ni artículos, ni pedidos, ni clientes.
Los códigos que no existen o están archivados se omiten y se anotan en el log.
"""
import logging

_logger = logging.getLogger(__name__)


def _buscador(env):
    """Devuelve `prod(codigo)`: el artículo activo con esa referencia, o vacío (y lo anota)."""
    producto = env['product.product']
    cache = {}

    def prod(codigo):
        if not codigo:
            return producto
        if codigo not in cache:
            cache[codigo] = producto.search([('default_code', '=', codigo)], limit=1)
            if not cache[codigo]:
                _logger.warning('Asistente de boda: no existe o está archivado el artículo '
                                '[%s]; se omite.', codigo)
        return cache[codigo]
    return prod


def _vals_ajustes(datos, company, prod):
    return {
        'company_id': company.id,
        'servilleta_defecto_id': prod(datos['servilleta_defecto']).id,
        'servilleta_coctel_id': prod(datos['servilleta_coctel']).id,
        'servilleta_coctel_factor': datos['servilleta_coctel_factor'],
        'producto_plaza_id': prod(datos['producto_plaza']).id,
        'margen_defecto': datos['margen_defecto'],
        'duracion_corta': datos['duracion_corta'],
        'duracion_larga': datos['duracion_larga'],
        'plazas_por_camarero': datos['plazas_por_camarero'],
        'colores': datos['colores'],
    }


def _por_preferencia(prod, codigos):
    """Filas O2m (product_id, sequence) de los artículos que existen, en el orden de la semilla:
    el orden es la preferencia y el primero es el que propone el asistente."""
    filas = [p for p in (prod(c) for c in codigos) if p]
    return [(0, 0, {'product_id': p.id, 'sequence': (i + 1) * 10}) for i, p in enumerate(filas)]


def _sembrar_formatos(env, formatos, prod):
    vals_list = []
    for f in formatos:
        mesa = prod(f['producto'])
        if not mesa:
            continue
        vals_list.append({
            'name': f['name'], 'product_id': mesa.id, 'uso': f['uso'],
            'comensales': f['comensales'], 'sin_mantel': f['sin_mantel'],
            'sequence': f['sequence'],
            'medida_ids': [(0, 0, {'medida': m, 'factor': factor})
                           for m, factor in f['medidas']],
            'muleton_ids': _por_preferencia(prod, f['muletones']),
            'extra_ids': [(0, 0, {'product_id': prod(c).id, 'por_mesa': n})
                          for c, n in f['extras'] if prod(c)],
        })
    env['enteza.boda.formato.mesa'].create(vals_list)


def _sembrar_sillas(env, sillas, prod):
    vals_list = []
    for secuencia, (codigo, cojines) in enumerate(sillas, start=1):
        silla = prod(codigo)
        if silla:
            vals_list.append({'product_id': silla.id, 'sequence': secuencia * 10,
                              'cojin_ids': _por_preferencia(prod, cojines)})
    env['enteza.boda.silla'].create(vals_list)


def _sembrar_colecciones(env, colecciones, prod):
    vals_list = []
    for secuencia, c in enumerate(colecciones, start=1):
        piezas = [(0, 0, {'pieza': pieza, 'product_id': prod(codigo).id})
                  for pieza, codigo in c['piezas'].items() if prod(codigo)]
        if piezas:
            vals_list.append({'name': c['name'], 'tipo': c['tipo'], 'sequence': secuencia * 10,
                              'pieza_ids': piezas})
    env['enteza.boda.coleccion'].create(vals_list)


def _sembrar_reglas(env, reglas, prod):
    vals_list = []
    for secuencia, regla in enumerate(reglas, start=1):
        (momento, condicion, destino, objetivo, base, factor,
         margen, duracion, reserva) = regla
        vals = {'momento': momento, 'condicion': condicion, 'destino': destino,
                'base': base, 'factor': factor, 'aplica_margen': margen,
                'factor_duracion': duracion, 'sequence': secuencia * 10,
                'producto_reserva_id': prod(reserva).id}
        if destino == 'producto':
            producto = prod(objetivo)
            if not producto:
                continue
            vals['product_id'] = producto.id
        else:
            vals['pieza'] = objetivo
        vals_list.append(vals)
    env['enteza.boda.regla'].create(vals_list)


def _sembrar_configuracion(env):
    """post_init_hook. Ajustes por compañía; el resto, sin compañía (catálogo común)."""
    from .data import semilla
    prod = _buscador(env)
    Ajustes = env['enteza.boda.ajustes']
    for company in env['res.company'].search([]):
        if not Ajustes.search_count([('company_id', '=', company.id)]):
            Ajustes.create(_vals_ajustes(semilla.AJUSTES, company, prod))
    if env['enteza.boda.formato.mesa'].with_context(active_test=False).search_count([]):
        _logger.info('Asistente de boda: la configuración ya existía; no se siembra.')
        return
    _sembrar_formatos(env, semilla.FORMATOS_MESA, prod)
    _sembrar_sillas(env, semilla.SILLAS, prod)
    _sembrar_colecciones(env, semilla.COLECCIONES, prod)
    _sembrar_reglas(env, semilla.REGLAS, prod)
    _logger.info('Asistente de boda: configuración sembrada.')
