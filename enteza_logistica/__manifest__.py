{
    'name': 'Enteza - Logística de alquiler: lavado, hojas de almacén, congelación y ampliaciones',
    'version': '19.0.2.1.0',
    'category': 'Inventory/Inventory',
    'summary': 'Material devuelto en lavado con fecha de liberación y hojas de almacén',
    'author': 'Enteza',
    'license': 'OPL-1',  # depende de módulos Enterprise
    # `rental_custom` >= 19.0.1.21.0 (envases y `qty_lost`): el manifiesto no admite versión
    # mínima; se documenta en readme/CONFIGURE.md y se instala antes.
    # `stock_picking_batch` (oleadas) lo exigen las hojas por zona y de consolidación.
    # Sin los módulos que calculan disponibilidad por su cuenta (AC25).
    'depends': [
        'stock',
        'stock_picking_batch',
        'sale_stock_renting',
        'rental_custom',
        'enteza_prestamo_intercompania',
    ],
    'data': [
        'security/enteza_logistica_security.xml',
        'security/ir.model.access.csv',
        'wizard/enteza_logistica_liberar_parte_views.xml',
        'wizard/enteza_logistica_cambiar_fecha_views.xml',
        'wizard/enteza_logistica_desbloqueo_views.xml',
        'views/enteza_logistica_lavado_views.xml',
        'views/enteza_logistica_nave_views.xml',
        'views/product_category_views.xml',
        'views/res_company_views.xml',
        'views/res_users_views.xml',
        'views/sale_order_views.xml',
        'views/sale_order_evento_views.xml',
        'views/stock_picking_views.xml',
        'report/hoja_zona_templates.xml',
        'report/consolidacion_evento_templates.xml',
        'report/devolucion_templates.xml',
        'report/enteza_logistica_reports.xml',
        'views/enteza_logistica_menus.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
