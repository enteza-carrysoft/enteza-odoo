"""Las preguntas del asistente en el portal (spec 015, AC8, AC9 y D6).

`PREGUNTAS` es a la vez lo que se pinta y la lista blanca de lo que se acepta: un campo fuera de
su paso, o un id que no está entre las opciones ofrecidas, se rechaza. Mesas, sillas, cojines y
colecciones configurados se ofrecen siempre (con `servido` a falso si el portal no sirve el
artículo); manteles y servilletas, que salen de todo el catálogo, solo los servidos.
"""
from odoo import Command, _, models
from odoo.exceptions import UserError

from odoo.addons.enteza_portal_pedidos.models.sale_order_evento import MAX_COMENSALES

MAX_FILAS = 20
MAX_POR_MESA = 1000
MAX_CAMAREROS = 1000


def _lista(tipo, *campos):
    return [(nombre, tipo, etiqueta) for nombre, etiqueta in campos]


PREGUNTAS = {
    'p3': _lista('bool', ('con_coctel', 'Cóctel de bienvenida'), ('con_banquete', 'Banquete'),
                 ('con_barra', 'Barra libre'), ('con_cafe', 'Café'),
                 ('con_sala', 'Servicio de sala')),
    'p4': [('mesa_coctel_id', 'opcion', 'Mesa alta'),
           ('mantel_coctel_id', 'opcion', 'Mantel de la mesa alta'),
           ('con_veladores', 'bool', 'Veladores'),
           ('mantel_velador_id', 'opcion', 'Mantel de los veladores'),
           ('con_ceniceros', 'bool', 'Ceniceros')],
    'p5_mesas': [('mesas', 'mesas', 'Mesas del banquete')],
    'p5_silla': [('silla_id', 'opcion', 'Silla')],
    'p5_cojin': [('cojin_id', 'opcion', 'Cojín'), ('sin_cojin', 'bool', 'Sin cojín')],
    'p5_mantel': [('manteles', 'manteles', 'Mantel de cada mesa'),
                  ('servilleta_id', 'opcion', 'Servilleta')],
    'p5_menu': [('platos', 'seleccion', 'Platos principales')] + _lista(
        'bool', ('con_cuchara', 'Entrante de cuchara'), ('con_pescado', 'Pescado'),
        ('con_postre', 'Postre emplatado'), ('con_pan', 'Pan')),
    'p5_vajilla': [('vajilla_id', 'opcion', 'Vajilla')],
    'p5_cuberteria': [('cuberteria_id', 'opcion', 'Cubertería')],
    'p5_cristaleria': [('cristaleria_id', 'opcion', 'Cristalería')] + _lista(
        'bool', ('copa_agua', 'Copa de agua'), ('copa_tinto', 'Copa de vino tinto'),
        ('copa_blanco', 'Copa de vino blanco'), ('copa_cava', 'Copa de cava')),
    'p6': [('duracion_barra', 'seleccion', 'Duración de la barra')],
    'p7': [('con_te', 'bool', 'Té')],
    'p8': [('camareros', 'entero', 'Camareros')],
}
COLECCIONES = {'vajilla_id': 'vajilla', 'cuberteria_id': 'cuberteria',
               'cristaleria_id': 'cristaleria'}


def _error():
    return UserError(_("Hay una respuesta que no es válida. Vuelve a abrir el asistente."))


def _vacio(valor):
    return valor is None or valor is False or valor == ''


def _leer_bool(valor):
    if not isinstance(valor, bool):
        raise _error()
    return valor


def _leer_entero(valor, maximo):
    if _vacio(valor):
        return 0
    if not isinstance(valor, int) or isinstance(valor, bool) or not 0 <= valor <= maximo:
        raise _error()
    return valor


def _leer_opcion(valor, ids):
    if _vacio(valor):
        return False
    if not isinstance(valor, int) or isinstance(valor, bool) or valor not in ids:
        raise _error()
    return valor


class Asistente(models.Model):
    _inherit = 'enteza.boda.asistente'

    # ------------------------------------------------------------------ opciones ofrecidas
    def _enteza_portal_configurados(self, modelo, dominio=()):
        return self.env[modelo].search(
            [('company_id', 'in', [False, self.company_id.id])] + list(dominio))

    def _enteza_portal_solo_servidos(self, productos):
        return productos & self.order_id._enteza_portal_productos_servidos(productos.ids)

    def _enteza_portal_manteles(self, formato):
        return self._enteza_portal_solo_servidos(self._manteles_de(formato))

    def _enteza_portal_opciones(self, nombre):
        """Registros que se pueden elegir en una pregunta de tipo `opcion`."""
        if nombre == 'mesa_coctel_id':
            return self._enteza_portal_configurados(
                'enteza.boda.formato.mesa', [('uso', '=', 'coctel')])
        if nombre == 'mantel_coctel_id':
            return self._enteza_portal_manteles(self.mesa_coctel_id)
        if nombre == 'mantel_velador_id':
            return self._enteza_portal_manteles(self._formato_velador())
        if nombre == 'silla_id':
            return self._enteza_portal_configurados('enteza.boda.silla')
        if nombre == 'cojin_id':
            return self.silla_id.cojin_ids.product_id.filtered(self._material_valido)
        if nombre == 'servilleta_id':
            return self._enteza_portal_solo_servidos(self._servilletas())
        return self._enteza_portal_configurados(
            'enteza.boda.coleccion', [('tipo', '=', COLECCIONES[nombre])])

    # ------------------------------------------------------------------ lo que se pinta
    def _enteza_portal_nombre(self, registro):
        if registro._name == 'product.product':
            return registro.with_context(display_default_code=False).display_name
        if registro._name == 'enteza.boda.silla':
            return self._enteza_portal_nombre(registro.product_id)
        return registro.name

    def _enteza_portal_articulos(self, registro):
        """Artículos que hay detrás de una opción configurada."""
        if registro._name == 'product.product':
            return registro
        if registro._name == 'enteza.boda.coleccion':
            return registro.pieza_ids.product_id
        return registro.product_id

    def _enteza_portal_opcion(self, registro):
        articulos = self._enteza_portal_articulos(registro)
        opcion = {'id': registro.id, 'nombre': self._enteza_portal_nombre(registro),
                  'servido': self._enteza_portal_solo_servidos(articulos) == articulos}
        if registro._name == 'enteza.boda.formato.mesa':
            opcion['comensales'] = registro.comensales
        return opcion

    def _enteza_portal_opciones_mantel(self, formatos):
        """Manteles servidos, cada uno con los formatos en los que encaja."""
        encajan = {}
        for formato in formatos:
            for mantel in self._enteza_portal_manteles(formato):
                encajan.setdefault(mantel, []).append(formato.id)
        return [dict(self._enteza_portal_opcion(mantel), formatos=ids)
                for mantel, ids in encajan.items()]

    def _enteza_portal_pregunta(self, nombre, tipo, etiqueta):
        pregunta = {'nombre': nombre, 'tipo': tipo, 'etiqueta': etiqueta}
        if tipo == 'mesas':
            formatos = self._enteza_portal_configurados(
                'enteza.boda.formato.mesa', [('uso', '=', 'banquete')])
            pregunta['opciones'] = [self._enteza_portal_opcion(f) for f in formatos]
            pregunta['valor'] = self._enteza_portal_filas(formatos)
        elif tipo == 'manteles':
            pregunta['opciones'] = self._enteza_portal_opciones_mantel(self.mesa_ids.formato_id)
            pregunta['valor'] = self._enteza_portal_filas_mantel()
        elif nombre == 'mantel_coctel_id':
            pregunta['opciones'] = self._enteza_portal_opciones_mantel(
                self._enteza_portal_opciones('mesa_coctel_id'))
            ids = [opcion['id'] for opcion in pregunta['opciones']]
            pregunta['valor'] = self[nombre].id if self[nombre].id in ids else False
        elif tipo == 'opcion':
            opciones = self._enteza_portal_opciones(nombre)
            pregunta['opciones'] = [self._enteza_portal_opcion(o) for o in opciones]
            pregunta['valor'] = self[nombre].id if self[nombre] in opciones else False
        else:
            if tipo == 'seleccion':
                pregunta['opciones'] = [
                    {'id': clave, 'nombre': texto}
                    for clave, texto in self._fields[nombre]._description_selection(self.env)]
            pregunta['valor'] = self[nombre]
        return pregunta

    def _enteza_portal_filas(self, formatos):
        return [{
            'id': fila.id,
            'formato_id': fila.formato_id.id if fila.formato_id in formatos else False,
            'comensales': fila.comensales,
            'plazas': fila.plazas,
            'presidencial': fila.presidencial,
        } for fila in self.mesa_ids]

    def _enteza_portal_filas_mantel(self):
        filas = []
        for fila in self.mesa_ids:
            valido = fila.mantel_id in self._enteza_portal_manteles(fila.formato_id)
            filas.append({
                'id': fila.id, 'formato_id': fila.formato_id.id,
                'formato': fila.formato_id.name, 'plazas': fila.plazas,
                'sin_mantel': fila.formato_id.sin_mantel,
                'mantel_id': fila.mantel_id.id if valido else False,
            })
        return filas

    def _enteza_portal_payload_paso(self):
        self.ensure_one()
        pasos = self._enteza_portal_pasos()
        nombres = dict(self._fields['paso']._description_selection(self.env))
        payload = {
            'paso': self.paso,
            'titulo': nombres[self.paso],
            'pasos': pasos,
            'indice': pasos.index(self.paso),
            'preguntas': [self._enteza_portal_pregunta(*p) for p in PREGUNTAS[self.paso]],
        }
        if self.paso == 'p5_mantel':
            # El color se filtra en el navegador.
            payload['colores'] = sorted(self.ajustes_id._lista_colores())
        return payload

    # ------------------------------------------------------------------ lo que se acepta
    def _enteza_portal_responder(self, paso, respuestas):
        """Guarda las respuestas de `paso`, en el orden de la tabla."""
        preguntas = PREGUNTAS[paso]
        if not isinstance(respuestas, dict) \
                or set(respuestas) - {nombre for nombre, _tipo, _etiqueta in preguntas}:
            raise _error()
        servilleta = self.servilleta_id
        for nombre, tipo, _etiqueta in preguntas:
            if nombre not in respuestas:
                continue
            valor = respuestas[nombre]
            if tipo == 'mesas':
                self._enteza_portal_responder_mesas(valor)
            elif tipo == 'manteles':
                self._enteza_portal_responder_manteles(valor)
            else:
                self[nombre] = self._enteza_portal_leer(nombre, tipo, valor)
        if respuestas.get('cojin_id') and not respuestas.get('sin_cojin'):
            self.sin_cojin = False
        # La servilleta que elige el cliente no la pisa la propuesta automática.
        if self.servilleta_id and self.servilleta_id != servilleta:
            self.mantel_base_id = self.mesa_ids[:1].mantel_id

    def _enteza_portal_leer(self, nombre, tipo, valor):
        if tipo == 'bool':
            return _leer_bool(valor)
        if tipo == 'entero':
            return _leer_entero(valor, MAX_CAMAREROS)
        if tipo == 'seleccion':
            if valor not in self._fields[nombre].get_values(self.env):
                raise _error()
            return valor
        return _leer_opcion(valor, self._enteza_portal_opciones(nombre).ids)

    def _enteza_portal_filas_recibidas(self, filas, claves):
        """`(fila guardada o vacía, respuesta)` de cada fila; un id ajeno o repetido falla."""
        if not isinstance(filas, list) or len(filas) > MAX_FILAS:
            raise _error()
        guardadas = {fila.id: fila for fila in self.mesa_ids}
        pares = []
        for fila in filas:
            if not isinstance(fila, dict) or set(fila) - claves:
                raise _error()
            id_fila = _leer_opcion(fila.get('id'), guardadas)
            guardada = guardadas.pop(id_fila) if id_fila else self.mesa_ids.browse()
            pares.append((guardada, fila))
        return pares

    def _enteza_portal_responder_mesas(self, filas):
        formatos = self._enteza_portal_configurados(
            'enteza.boda.formato.mesa', [('uso', '=', 'banquete')])
        pares = self._enteza_portal_filas_recibidas(
            filas, {'id', 'formato_id', 'comensales', 'plazas', 'presidencial'})
        comandos = []
        for secuencia, (guardada, fila) in enumerate(pares):
            vals = {'sequence': secuencia}
            if 'formato_id' in fila:
                vals['formato_id'] = _leer_opcion(fila['formato_id'], formatos.ids)
            if 'comensales' in fila:
                vals['comensales'] = _leer_entero(fila['comensales'], MAX_POR_MESA)
            if 'plazas' in fila:
                vals['plazas'] = _leer_entero(fila['plazas'], MAX_COMENSALES)
            if 'presidencial' in fila:
                vals['presidencial'] = _leer_bool(fila['presidencial'])
            if vals.get('formato_id') and not vals.get('comensales'):
                vals['comensales'] = formatos.browse(vals['formato_id']).comensales
            comandos.append(Command.update(guardada.id, vals) if guardada
                            else Command.create(vals))
        conservadas = {guardada.id for guardada, _fila in pares}
        comandos += [Command.delete(f.id) for f in self.mesa_ids if f.id not in conservadas]
        self.write({'mesa_ids': comandos})

    def _enteza_portal_responder_manteles(self, filas):
        for guardada, fila in self._enteza_portal_filas_recibidas(filas, {'id', 'mantel_id'}):
            if not guardada:
                raise _error()
            if 'mantel_id' in fila:
                guardada.mantel_id = _leer_opcion(
                    fila['mantel_id'], self._enteza_portal_manteles(guardada.formato_id).ids)
