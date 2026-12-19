"""Marcas de exención de la congelación (Python puro, sin modelos).

Una marca es un objeto centinela: su identidad no se puede fabricar desde RPC/JSON, que solo
manda texto, números, listas y diccionarios. Por eso la comprobación es de identidad
(`ctx.get(CLAVE) is MARCA`) y una marca solo existe si este módulo la ha puesto dentro del
flujo nativo. Cada marca tiene una clave propia para que una no pise a otra.
"""


class _Marca(str):
    """Subclase de `str`: si el contexto acaba serializado a JSON (una acción que vuelve al
    navegador), sale como texto normal y no rompe la llamada. Al volver del cliente llega como
    un `str` cualquiera, distinto de este objeto: la comprobación de identidad falla cerrada."""
    __slots__ = ()

    def __repr__(self):
        return '<MarcaEnteza %s>' % str.__str__(self)


MARCA_RETRASO = _Marca('enteza-marca-retraso')
MARCA_VALIDACION = _Marca('enteza-marca-validacion')
MARCA_RECOGIDA = _Marca('enteza-marca-recogida')
MARCA_DESBLOQUEO = _Marca('enteza-marca-desbloqueo')

CLAVE_RETRASO = 'enteza_exento_retraso'
CLAVE_VALIDACION = 'enteza_exento_validacion'
CLAVE_RECOGIDA = 'enteza_exento_recogida'
CLAVE_DESBLOQUEO = 'enteza_desbloqueo'

CAMPOS_CABECERA = (
    'partner_id', 'rental_start_date', 'rental_return_date', 'event_date',
    'warehouse_id', 'partner_shipping_id', 'company_id')
CAMPOS_LINEA = ('product_id', 'product_uom_qty', 'product_uom_id')


def valor_cambia(registro, campo, valor):
    """¿Escribir `valor` (como llega en `vals`) en `campo` cambia `registro[campo]`?

    Convierte el valor igual que el ORM (`convert_to_cache` + `convert_to_record`): los
    Many2one se comparan por registro, las fechas ya parseadas y los Float redondeados a sus
    dígitos. Escribir el mismo valor que ya tiene NO es un cambio: hay flujos nativos que
    reescriben valores iguales.
    """
    registro.ensure_one()
    field = registro._fields[campo]
    nuevo = field.convert_to_record(field.convert_to_cache(valor, registro), registro)
    actual = registro[campo]
    if field.type == 'float':
        digitos = field.get_digits(registro.env)
        precision = digitos[1] if digitos else 6
        return round((nuevo or 0.0) - (actual or 0.0), precision) != 0
    return nuevo != actual
