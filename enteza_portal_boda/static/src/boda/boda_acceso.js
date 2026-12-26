/** @odoo-module **/

import { Component } from "@odoo/owl";

/** Botón del asistente y aviso de material desfasado (spec 015, AC7 y AC13). */
export class BodaAcceso extends Component {
    static template = "enteza_portal_boda.BodaAcceso";
    static props = {
        order: { type: Object },
        disabled: { type: Boolean, optional: true },
        onAbrir: { type: Function },
    };

    // Lo decide el servidor: `order.boda` llega con cada guardado.
    get boda() {
        return this.props.order.boda || {};
    }
}
