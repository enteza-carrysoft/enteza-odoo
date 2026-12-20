{
    'name': 'Enteza - Asistente de boda para pedidos de alquiler',
    'version': '19.0.1.2.0',
    'category': 'Sales/Rental',
    'summary': 'Preguntas encadenadas que proponen el material de una boda',
    'author': 'Enteza',
    'license': 'OPL-1',  # depende de módulos Enterprise
    # Spec 008. La lista de `data` crece por fases (D1: configuración; D2: asistente).
    'depends': ['sale_renting', 'rental_custom', 'enteza_prestamo_intercompania'],
    'data': [
        'security/asistente_security.xml',
        'security/ir.model.access.csv',
        'views/config_views.xml',
        'views/asistente_views.xml',
        'views/sale_order_views.xml',
        'views/res_partner_views.xml',
        'views/menus.xml',
        'data/cron.xml',
    ],
    'post_init_hook': '_sembrar_configuracion',
    'installable': True,
    'application': False,
    'auto_install': False,
}
