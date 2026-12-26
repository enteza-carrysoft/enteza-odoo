{
    'name': 'Enteza - Asistente de boda en el portal de pedidos',
    'version': '19.0.1.0.0',
    'category': 'Sales/Rental',
    'summary': "El cliente calcula el material de su boda desde la solicitud del portal",
    'author': 'Enteza',
    'license': 'OPL-1',  # depende de módulos Enterprise
    # Spec 015. Puente: el portal funciona sin él y el asistente interno no cambia.
    'depends': ['enteza_portal_pedidos', 'enteza_asistente_boda'],
    'data': [],
    'assets': {
        'web.assets_frontend': [
            'enteza_portal_boda/static/src/**/*',
        ],
    },
    'installable': True,
    'application': False,
    # Instalarlo es decisión de una persona (spec 015, D7).
    'auto_install': False,
}
