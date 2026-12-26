{
    'name': 'Crear Orden de Venta desde Albarán',
    'version': '19.0.1.24.0',
    'category': 'Sales/Sales',
    'summary': 'Permite crear órdenes de venta a partir de albaranes',
    'author': 'Francisco Jose Carrion',
    'license': 'AGPL-3',
    'depends': [
        'sale_management',
        'sale_renting',
        'sale_stock_renting',
        'stock',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/enteza_tipo_evento_data.xml',
        'views/enteza_lugar_views.xml',
        'views/enteza_tipo_evento_views.xml',
        'views/enteza_lugar_traspaso_views.xml',
        'views/res_company_views.xml',
        'views/sale_order_views.xml',
        'report/rental_order_report_templates.xml',
        'wizard/rental_order_rename_wizard_view.xml',
        'wizard/sale_order_missing_import_wizard_view.xml',
        'wizard/rental_missing_wizard_view.xml',
        'views/stock_picking_views.xml',
        'views/rental_loss_report_views.xml',
    ],
    # Solo el widget de «Registrar faltas»: static/src/js y static/src/widgets no se cargan.
    'assets': {
        'web.assets_backend': [
            'rental_custom/static/src/rental_missing_lines/*',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
