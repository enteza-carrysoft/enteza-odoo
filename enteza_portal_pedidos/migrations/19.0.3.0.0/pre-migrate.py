"""Las plantillas de correo son `noupdate`: al venir de una versión anterior se borran para que la
carga de datos las vuelva a crear con el texto y los enlaces nuevos (spec 011, AC29)."""

PLANTILLAS = (
    'mail_template_portal_solicitud_comercial',
    'mail_template_portal_contrapropuesta',
    'mail_template_portal_devuelta',
)


def migrate(cr, version):
    cr.execute("""
        DELETE FROM mail_template WHERE id IN (
            SELECT res_id FROM ir_model_data
             WHERE module = 'enteza_portal_pedidos' AND model = 'mail.template' AND name IN %s)
    """, [PLANTILLAS])
    cr.execute("""
        DELETE FROM ir_model_data
         WHERE module = 'enteza_portal_pedidos' AND model = 'mail.template' AND name IN %s
    """, [PLANTILLAS])
