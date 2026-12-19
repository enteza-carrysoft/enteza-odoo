from odoo import models

from ..models.enteza_marcas import CLAVE_RECOGIDA, MARCA_RECOGIDA


class RentalOrderWizardLine(models.TransientModel):
    _inherit = 'rental.order.wizard.line'

    def _apply(self, *args, **kwargs):
        """Recogida o devolución nativa en un pedido congelado (AC3, D2): si se recogen más
        unidades de las pedidas, el nativo sube `product_uom_qty`; esa escritura está exenta.
        La línea de retraso que se crea dentro lleva su propia marca."""
        return super(RentalOrderWizardLine, self.with_context(
            **{CLAVE_RECOGIDA: MARCA_RECOGIDA}))._apply(*args, **kwargs)
