{
    'name': 'Enteza - Portal de pedidos de alquiler',
    'version': '19.0.5.0.0',
    'category': 'Sales/Rental',
    'summary': "Solicitudes de alquiler hechas por el cliente desde el portal",
    'description': """
Portal de pedidos de alquiler
==============================

Permite a los clientes de alquiler, con sus credenciales del portal, montar su propia
solicitud de material para un evento: una rejilla densa tipo hoja de cálculo (pensada para
pedidos de 80-100 líneas), con filtros por categoría y por las dimensiones de búsqueda que el
propio negocio configure (marca, modelo, color...), disponibilidad orientativa por semáforo de
color y control de cajas cerradas (múltiplos de unidades por caja).

La solicitud es un `sale.order` de alquiler en borrador: al enviarla, el comercial asignado
recibe un aviso (chatter + actividad) y decide si la confirma, propone cambios o la devuelve. El
cliente solo puede firmar cuando hay una propuesta del comercial.

La pantalla principal separa «Solicitudes» y «Pedidos», con filtros, y permite pedir un cambio
con un mensaje al comercial, que lo aplica a mano.

No instala `website` ni `website_sale`: usa exclusivamente `portal`. No hay pago online.

Diseño: `specs/011-portal-pedidos-v3` y los `PRP-PORTAL-PEDIDOS-*.md` de la raíz del repositorio.
""",
    'author': 'Enteza',
    'license': 'OPL-1',
    'depends': [
        'portal',
        'mail',
        'sales_team',
        'sale_management',
        'sale_renting',
        'sale_stock_renting',   # el motor de disponibilidad vive aquí, no en sale_renting
        'stock',
        'rental_custom',        # aporta event_date y rental_billable_days
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/mail_activity_data.xml',
        'data/mail_message_subtype_data.xml',
        'data/mail_template_data.xml',
        'data/mail_template_cambios_data.xml',
        'wizard/enteza_portal_devolver_views.xml',
        'wizard/enteza_portal_atender_views.xml',
        'views/sale_order_views.xml',
        'views/sale_order_evento_views.xml',
        'views/sale_order_cambios_views.xml',
        'views/product_facet_views.xml',
        'views/product_template_views.xml',
        'views/res_partner_views.xml',
        'views/res_config_settings_views.xml',
        'views/portal_templates.xml',
        'views/portal_portada.xml',
        'views/portal_pedido.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'enteza_portal_pedidos/static/src/**/*',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
