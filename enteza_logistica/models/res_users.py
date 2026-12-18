from odoo import fields, models
from odoo.exceptions import AccessError


class ResUsers(models.Model):
    _inherit = 'res.users'

    # Sin `groups=`: lo lee la regla de registro (`user.enteza_warehouse_ids`). Solo lo
    # escribe quien puede escribir usuarios (no está en SELF_WRITEABLE_FIELDS).
    enteza_warehouse_ids = fields.Many2many(
        'stock.warehouse', 'enteza_logistica_users_warehouse_rel', 'user_id', 'warehouse_id',
        string="Almacenes de logística",
        help="Si el usuario tiene el grupo «Logística: Puesto de almacén», solo ve el material "
             "en lavado y los informes de estos almacenes. Vacío: los de sus compañías.")

    def write(self, vals):
        """Vacía la caché de reglas al cambiar los almacenes de logística.

        `rule_lavado_almacen_puesto` evalúa `user.enteza_warehouse_ids` y Odoo guarda en caché el
        dominio de cada regla; `res.users.write` solo la invalida con ciertos campos (grupos,
        compañías…). Sin esto, quitar un almacén no se notaría hasta reiniciar el servidor.
        `clear_cache()` avisa también a los demás procesos.
        """
        res = super().write(vals)
        if 'enteza_warehouse_ids' in vals:
            self.env.registry.clear_cache()
        return res

    def _enteza_comprobar_almacenes(self, warehouses):
        """`AccessError` si el usuario no puede ver documentos de esos almacenes.

        (a) alguna compañía de los almacenes no es de las del usuario; (b) no es
        Responsable, tiene almacenes asignados y alguno no está entre ellos. Definición
        única de «puede ver este almacén» (informes y acciones de liberación).
        """
        self.ensure_one()
        if warehouses.company_id - self.company_ids:
            raise AccessError(self.env._("No tienes acceso a las compañías de ese almacén."))
        es_responsable = self.has_group('enteza_logistica.group_logistica_responsable')
        if (not es_responsable and self.enteza_warehouse_ids
                and warehouses - self.enteza_warehouse_ids):
            raise AccessError(self.env._("Ese almacén no está entre tus almacenes de logística."))
