"""Configuración inicial del asistente de boda (spec 008).

Destino: copiar tal cual a `enteza_asistente_boda/data/semilla.py`. Lo usa `hooks.py`.

Origen de cada valor (13-12-2026, solo lectura en `enteza`):
- Códigos de artículo: resueltos por RPC. Todos existen, están activos, son `rent_ok`,
  `type='consu'`, `is_storable=True` (salvo 3542, servicio) y **sin compañía** (catálogo
  compartido por Vimaple y Stileum).
- Proporciones: mediana por invitado en los 348 pedidos con [3542] de los últimos 3 meses.
- Compatibilidades: 1.980 pedidos de 12 meses (ver spec.md).
- Lo marcado `# PENDIENTE` es un valor de partida que logística valida en la fase D1.

Las referencias van por `default_code` (texto), nunca por id: los ids solo se anotan en
comentarios para quien depure contra producción.
"""

# ---------------------------------------------------------------------------
# Ajustes por compañía (enteza.boda.ajustes). Se crea uno para cada compañía.
# ---------------------------------------------------------------------------
AJUSTES = {
    'servilleta_defecto': '4355',   # id 553 · SERVILLETA BEIGE 60X60 LINO NAVAL (471 pedidos)
    'servilleta_coctel': '4025',    # id 983 · SERVILLETA 25X25 LINO (APERITIVO)
    'servilleta_coctel_factor': 1.0,  # PENDIENTE: por plaza, sin mediana en los pedidos
    'producto_plaza': '3542',       # id 538 · PRECIO POR PLAZA (servicio, list_price 0)
    'margen_defecto': '10',         # Selection: '0', '5', '10', '15'
    'duracion_corta': 0.7,          # PENDIENTE
    'duracion_larga': 1.3,          # PENDIENTE
    'plazas_por_camarero': 10,
    'colores': (
        'BEIGE,BLANCO,BLANCA,GRIS,PLATA,MARFIL,NEGRO,NEGRA,VERDE,ROSA,AZUL,TRIGO,ORO,'
        'MOSTAZA,NATURAL,AVELLANA,MALVA,TURQUESA,TEJA,TOSTADO,ARENA,CORAL,OLIVA,'
        'GARBANZO,AGUA,MARINA,BURDEOS,VIOLETA,PIEDRA,AQUA,SOGA,LINO,OSCURO,OSCURA,INGLES,'
        'ROJO,ROJA,BUGANVILLA,PRIMAVERA,CREAM,AOVE,BOURGOGNE,CELESTE,TOPO,CARAMELO'
    ),
}

# ---------------------------------------------------------------------------
# Formatos de mesa (enteza.boda.formato.mesa)
#   medidas: lista de (medida normalizada, mantel por mesa). Ver tools/medidas.py.
#   muletones: por orden de preferencia; el primero es el propuesto.
#   extras: piezas que acompañan a cada mesa (patas de los tableros vintage).
#   uso 'coctel': `comensales` significa «1 mesa por cada N plazas».
# ---------------------------------------------------------------------------
FORMATOS_MESA = [
    # Banquete
    {'name': 'Redonda 180Ø', 'producto': '2552', 'uso': 'banquete', 'comensales': 10,
     'medidas': [('360X360', 1.0), ('380X380', 1.0),
                 ('390X390', 1.0),   # PENDIENTE: deducido del nombre (Coria), no de pedidos
                 ('180Ø', 1.0)],     # PENDIENTE: deducido del nombre (Paris 180Ø)
     'muletones': ['4008', '3749'], 'sin_mantel': False, 'extras': [], 'sequence': 10},
    {'name': 'Redonda 200Ø', 'producto': '3602', 'uso': 'banquete', 'comensales': 12,  # PENDIENTE
     'medidas': [('360X360', 1.0), ('380X380', 1.0), ('400X400', 1.0)],
     'muletones': ['3749'], 'sin_mantel': False, 'extras': [], 'sequence': 20},
    {'name': 'Redonda 150Ø', 'producto': '3082', 'uso': 'banquete', 'comensales': 8,  # PENDIENTE
     'medidas': [('360X360', 1.0), ('80-120', 1.0)],
     'muletones': ['3749'], 'sin_mantel': False, 'extras': [], 'sequence': 30},
    {'name': 'Redonda 120Ø', 'producto': '2558', 'uso': 'banquete', 'comensales': 6,  # PENDIENTE
     'medidas': [('360X360', 1.0), ('80-120', 1.0)],
     'muletones': ['3749'], 'sin_mantel': False, 'extras': [], 'sequence': 40},
    {'name': 'Imperial 183X76 ajustable', 'producto': '3588', 'uso': 'banquete',
     'comensales': 6,  # PENDIENTE: los pedidos dan 4,2 (solo 16 pedidos)
     'medidas': [('360X360', 1.5),   # PENDIENTE: mediana 1,5 manteles por mesa
                 ('183X76', 1.0)],
     'muletones': [], 'sin_mantel': False, 'extras': [], 'sequence': 50},
    {'name': 'Tablero 200X120', 'producto': '3728', 'uso': 'banquete', 'comensales': 8,  # PENDIENTE
     'medidas': [('360X360', 1.0)],
     'muletones': ['3749'],  # 249 pedidos
     'sin_mantel': False, 'extras': [], 'sequence': 60},
    {'name': 'Tablero vintage 180X80', 'producto': '4296', 'uso': 'banquete',
     'comensales': 8,  # PENDIENTE
     'medidas': [], 'muletones': [], 'sin_mantel': True,  # sin mantel en el 78 % de los pedidos
     'extras': [('4297', 4.0)],  # PATA VINTAGE BAJA 0,66 M: mediana 4 por tablero (294 pedidos)
     'sequence': 70},
    {'name': 'Tablero vintage 180X120', 'producto': '4105', 'uso': 'banquete',
     'comensales': 10,  # PENDIENTE
     'medidas': [], 'muletones': [], 'sin_mantel': True,
     'extras': [('4297', 4.0)], 'sequence': 80},
    # Cóctel
    {'name': 'Mesa alta polietileno 80Ø', 'producto': '2980', 'uso': 'coctel',
     'comensales': 21,  # 1 por cada 21 plazas (mediana 0,048 por invitado)
     'medidas': [('360X360', 1.0), ('380X380', 1.0)],
     'muletones': [], 'sin_mantel': False, 'extras': [], 'sequence': 110},
    {'name': 'Mesa 0,80Ø', 'producto': '3508', 'uso': 'coctel',
     'comensales': 21,  # PENDIENTE: sin mediana propia, se usa la de la mesa alta
     # PENDIENTE: 250X250 deducido del nombre del artículo, sin pedidos que lo confirmen
     'medidas': [('270X270', 1.0), ('80-120', 1.0), ('250X250', 1.0)],
     'muletones': [], 'sin_mantel': False, 'extras': [], 'sequence': 120},
    {'name': 'Mesa alta bambú 75X75', 'producto': '4501', 'uso': 'coctel',
     'comensales': 21,  # PENDIENTE
     'medidas': [], 'muletones': [], 'sin_mantel': True, 'extras': [], 'sequence': 130},
    {'name': 'Velador 121X61', 'producto': '2557', 'uso': 'velador',
     'comensales': 19,  # 1 por cada 19 plazas (mediana 0,052 por invitado)
     'medidas': [('121X61', 1.0), ('183X76', 1.0)],
     'muletones': [], 'sin_mantel': False, 'extras': [], 'sequence': 140},
]

# ---------------------------------------------------------------------------
# Sillas y cojines (enteza.boda.silla). Cojines por orden de preferencia (nº de pedidos).
# Las sillas sin cojín deducido también se siembran: aparecen en P5.2 y saltan P5.3.
# ---------------------------------------------------------------------------
SILLAS = [
    ('4181', ['4608', '4609', '4250']),          # BAMBU: 424 / 54 / 102
    ('3927', ['4608', '4609', '4006', '4467']),  # FORJA MODERATO NEGRA
    ('3928', ['4608', '4609', '4006', '4467']),  # FORJA PENTAGRAMA BEIGE
    ('3171', ['4402', '4730', '3725', '4515']),  # ALCORA BLANCA
    ('3364', ['4402', '4730', '3725', '4515']),  # ALCORA ORO
    ('3514', ['4402', '4730', '3725', '4515']),  # ALCORA TRANSPARENTE
    ('4248', ['4730', '2698', '2685']),          # ALCORA MADERA SEVILLA
    ('4204', ['4401']),                          # ALCORA MADERA JEREZ
    ('4636', ['4756', '4755']),                  # CROSSBACK CAFE
    ('4637', ['4756', '4755']),                  # CROSSBACK ENVEJECIDA
    ('4284', ['4413', '4287']),                  # CROSSBACK BLANCA DECAPADA
    ('4283', ['4413', '4287']),                  # CROSSBACK OSCURA
    ('4050', ['4736']),                          # BECQUER MADERA BLANCA
    ('4205', ['4374']),                          # NAPOLEON MADERA BLANCA DECAPADA
    ('4566', ['4758']),                          # GIJON
    # Sin cojín deducido
    ('4508', []),   # COLONIAL OSCURA
    ('4567', []),   # CANADA
    ('4037', []),   # NAPOLEON MADERA BEIGE
    ('4135', []),   # LORCA BLANCA
    ('4141', []),   # LORCA WENGUE
    ('3481', []),   # ALCORA PLATA
    ('3512', []),   # ALCORA NEGRA
    ('4743', []),   # FORJA CALATRAVA ORO
    ('4202', []),   # LIFETIME BLANCA
    ('3006', []),   # MADERA PLEGABLE BLANCA
]

# ---------------------------------------------------------------------------
# Colecciones (enteza.boda.coleccion). Piezas fijadas a mano a partir del catálogo real:
# no se infieren por palabras clave en el hook (más simple y revisable).
# Excluidos a propósito: «CESTA …» (CAJAS-BAULES-CESTAS), «(copia)» y el artículo sin código
# «[4223] COPA BARON 24 CL CAVA (36) (Alquiler) - 3469 uds.Q».
# ---------------------------------------------------------------------------
COLECCIONES = [
    {'name': 'Monasterio', 'tipo': 'vajilla', 'piezas': {
        'presentacion': '4458',  # PLATO MONASTERIO 32Ø
        'llano': '4457',         # PLATO MONASTERIO 27Ø
        'hondo': '4459',         # PLATO MONASTERIO PASTA/HONDO 27Ø
        'postre': '4456',        # PLATO MONASTERIO 21Ø POSTRE (30)
        'pan': '4455',           # PLATO MONASTERIO 16Ø PAN (46)
        'plato_cafe': '4460',    # PLATO MONASTERIO CAFE (57)
        'taza_cafe': '4461',     # TAZA MONASTERIO CAFE (36)
    }},
    {'name': 'Liso', 'tipo': 'vajilla', 'piezas': {
        # Sin llano ni presentación en el catálogo: esas reglas se omiten y se anota en el resumen
        'hondo': '4113',         # PLATO LISO HONDO
        'plato_cafe': '3615',    # PLATO LISO CAFE (57)
        'taza_cafe': '3616',     # TAZA LISA CAFE 110 CC (36)
        'taza_te': '4170',       # TAZA LISA TE 150 CC (25)
    }},
    {'name': 'Versalles', 'tipo': 'cuberteria', 'piezas': {
        'tenedor_mesa': '3458', 'cuchillo_mesa': '3456', 'cuchara_mesa': '3463',
        'tenedor_pescado': '3459', 'pala_pescado': '3465',
        'tenedor_postre': '3460', 'cuchara_postre': '3462', 'cuchillo_postre': '3457',
        'cuchara_moka': '3464',
    }},
    {'name': 'Leyre', 'tipo': 'cuberteria', 'piezas': {
        'tenedor_mesa': '4601', 'cuchillo_mesa': '4597', 'cuchara_mesa': '4594',
        'tenedor_pescado': '4602', 'pala_pescado': '4600',
        'tenedor_postre': '4603', 'cuchara_postre': '4596', 'cuchillo_postre': '4598',
        'cuchara_moka': '4595',
    }},
    {'name': 'Baguette', 'tipo': 'cuberteria', 'piezas': {
        'tenedor_mesa': '2656', 'cuchillo_mesa': '2670', 'cuchara_mesa': '2651',
        'tenedor_pescado': '2657', 'pala_pescado': '2658',
        'tenedor_postre': '2655', 'cuchara_postre': '2652', 'cuchillo_postre': '2653',
        'cuchara_moka': '2654',
    }},
    # Cristalería: agua = la de mayor capacidad sin CAVA; tinto = la siguiente. PENDIENTE (spec §4)
    {'name': 'Ducado', 'tipo': 'cristaleria', 'piezas': {
        'copa_agua': '3859',     # COPA DUCADO 58CL (20)
        'copa_tinto': '3860',    # COPA DUCADO 44CL (25)
        'copa_cava': '3858',     # COPA DUCADO 21CL CAVA (36)
    }},
    {'name': 'Barón', 'tipo': 'cristaleria', 'piezas': {
        'copa_agua': '4222',     # COPA BARON 52 CL (20)
        'copa_tinto': '4221',    # COPA BARON 40 CL (25)
        'copa_cava': '4223',     # COPA BARON 24 CL CAVA (36)
    }},
    {'name': 'Banquete', 'tipo': 'cristaleria', 'piezas': {
        'copa_agua': '2643',     # COPA BANQUETE 58CL (20)
        'copa_tinto': '2642',    # COPA BANQUETE 47CL (25)
        'copa_blanco': '2641',   # COPA BANQUETE 35CL (25)
        'copa_cava': '2640',     # COPA BANQUETE CAVA 16CL (36)
    }},
]

# ---------------------------------------------------------------------------
# Reglas (enteza.boda.regla)
#   (momento, condicion, destino, producto o pieza, base, factor, aplica_margen,
#    factor_duracion, producto_reserva)
#   base: 'plaza' (plazas × f) · 'plato' (plazas × platos × f) · 'cada_n' (⌈plazas / f⌉)
#         · 'camarero' (camareros × f) · 'fija' (f)
#   producto_reserva: si destino='pieza' y la colección elegida no tiene esa pieza, se usa
#   este artículo; si es None, la regla se omite y se anota en el resumen.
# ---------------------------------------------------------------------------
REGLAS = [
    # Barra libre: sin margen (el factor ya incluye la rotación); vasos × duración
    ('barra', 'siempre', 'producto', '2626', 'plaza', 4.65, False, True, None),
    ('barra', 'siempre', 'producto', '2646', 'plaza', 1.07, False, True, None),
    ('barra', 'siempre', 'producto', '2623', 'plaza', 0.62, False, True, None),
    ('barra', 'siempre', 'producto', '2648', 'plaza', 0.48, False, True, None),
    ('barra', 'siempre', 'producto', '2629', 'plaza', 0.24, False, True, None),
    ('barra', 'siempre', 'producto', '3557', 'plaza', 0.033, False, False, None),
    ('barra', 'siempre', 'producto', '2843', 'plaza', 0.052, False, False, None),
    ('barra', 'siempre', 'producto', '3540', 'plaza', 0.044, False, False, None),
    ('barra', 'siempre', 'producto', '3383', 'plaza', 0.031, False, False, None),
    ('barra', 'siempre', 'producto', '2649', 'plaza', 0.046, False, False, None),
    # Cóctel (las mesas y sus manteles salen de los formatos, no de reglas)
    ('coctel', 'ceniceros', 'producto', '2567', 'plaza', 0.166, False, False, None),
    # Servicio de sala: por camarero (ratio por invitado × 10 plazas por camarero)
    ('sala', 'siempre', 'producto', '2920', 'camarero', 1.07, False, False, None),
    ('sala', 'siempre', 'producto', '2826', 'camarero', 0.92, False, False, None),
    ('sala', 'siempre', 'producto', '3552', 'camarero', 1.06, False, False, None),
    ('sala', 'siempre', 'producto', '3453', 'camarero', 1.39, False, False, None),
    ('sala', 'siempre', 'producto', '3500', 'camarero', 1.00, False, False, None),
    # Banquete · vajilla
    ('banquete', 'siempre', 'pieza', 'presentacion', 'plaza', 1.0, True, False, None),
    ('banquete', 'siempre', 'pieza', 'llano', 'plato', 1.0, True, False, None),
    ('banquete', 'cuchara', 'pieza', 'hondo', 'plaza', 1.0, True, False, None),
    ('banquete', 'postre', 'pieza', 'postre', 'plaza', 1.0, True, False, None),
    ('banquete', 'pan', 'pieza', 'pan', 'plaza', 1.0, True, False, None),
    # Banquete · cubertería
    ('banquete', 'siempre', 'pieza', 'tenedor_mesa', 'plato', 1.0, True, False, None),
    ('banquete', 'siempre', 'pieza', 'cuchillo_mesa', 'plato', 1.0, True, False, None),
    ('banquete', 'cuchara', 'pieza', 'cuchara_mesa', 'plaza', 1.0, True, False, None),
    ('banquete', 'pescado', 'pieza', 'tenedor_pescado', 'plaza', 1.0, True, False, None),
    ('banquete', 'pescado', 'pieza', 'pala_pescado', 'plaza', 1.0, True, False, None),
    ('banquete', 'postre', 'pieza', 'tenedor_postre', 'plaza', 1.0, True, False, None),
    ('banquete', 'postre', 'pieza', 'cuchara_postre', 'plaza', 1.0, True, False, None),
    # Banquete · cristalería
    ('banquete', 'copa_agua', 'pieza', 'copa_agua', 'plaza', 1.0, True, False, None),
    ('banquete', 'copa_tinto', 'pieza', 'copa_tinto', 'plaza', 1.0, True, False, None),
    ('banquete', 'copa_blanco', 'pieza', 'copa_blanco', 'plaza', 1.0, True, False, None),
    ('banquete', 'copa_cava', 'pieza', 'copa_cava', 'plaza', 1.0, True, False, None),
    # Café (pieza de la vajilla/cubertería elegida; si no la tiene, la más usada)
    ('cafe', 'siempre', 'pieza', 'taza_cafe', 'plaza', 0.88, False, False, '3616'),
    ('cafe', 'siempre', 'pieza', 'plato_cafe', 'plaza', 0.91, False, False, '3615'),
    ('cafe', 'siempre', 'pieza', 'cuchara_moka', 'plaza', 1.0, False, False, '4177'),
    ('cafe', 'siempre', 'producto', '4034', 'plaza', 0.10, False, False, None),   # LECHERA 1 L
    ('cafe', 'siempre', 'producto', '2874', 'plaza', 0.045, False, False, None),  # CAFETERA 1L
    ('cafe', 'te', 'pieza', 'taza_te', 'plaza', 0.11, False, False, '4170'),
    ('cafe', 'te', 'producto', '3627', 'plaza', 0.057, False, False, None),       # TETERA
]
