/** @odoo-module **/

import { Component, useState } from "@odoo/owl";

const DIAS = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];

/** «2027-05-15» → «sáb 15/05/2027» */
export function fechaCorta(iso) {
    if (!iso) {
        return "";
    }
    const [y, m, d] = iso.split("-");
    return `${DIAS[new Date(y, m - 1, d).getDay()]} ${d}/${m}/${y}`;
}

/**
 * Fechas de la solicitud (spec 011, AC7): se pide la del evento y se deducen entrega y retirada.
 * Cambiar el evento manda solo el evento, y el servidor vuelve a las automáticas.
 */
export class EventDates extends Component {
    static template = "enteza_portal_pedidos.EventDates";
    static props = {
        order: { type: Object },
        disabled: { type: Boolean, optional: true },
        onGuardar: { type: Function }, // (header) => Promise<boolean>
    };

    setup() {
        this.fechaCorta = fechaCorta;
        this.state = useState({ ajustando: false, pickup: "", return: "" });
    }

    onEvento(ev) {
        const valor = ev.target.value;
        // Al teclear el año, el navegador avisa con «0002», «0020»... antes de acabar.
        if (valor && valor < "2000") {
            return;
        }
        this.state.ajustando = false;
        this.props.onGuardar({ event_date: valor || null });
    }

    onAjustar() {
        this.state.pickup = this.props.order.pickup_date || "";
        this.state.return = this.props.order.return_date || "";
        this.state.ajustando = true;
    }

    onCancelarAjuste() {
        this.state.ajustando = false;
    }

    async onAplicar() {
        const guardado = await this.props.onGuardar({
            event_date: this.props.order.event_date,
            pickup_date: this.state.pickup || null,
            return_date: this.state.return || null,
        });
        this.state.ajustando = !guardado;
    }

    async onAutomaticas() {
        this.state.ajustando = false;
        await this.props.onGuardar({
            event_date: this.props.order.event_date, fechas_auto: true,
        });
    }
}
