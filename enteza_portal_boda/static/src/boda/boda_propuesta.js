/** @odoo-module **/

import { Component } from "@odoo/owl";
import { formatQty } from "@enteza_portal_pedidos/services/parse_qty";

/** La lista que el cliente ve antes de añadir (spec 015, AC10-AC12). Sin importes. */
export class BodaPropuesta extends Component {
    static template = "enteza_portal_boda.BodaPropuesta";
    static props = {
        propuesta: { type: Object },
    };

    setup() {
        this.formatQty = formatQty;
    }
}
