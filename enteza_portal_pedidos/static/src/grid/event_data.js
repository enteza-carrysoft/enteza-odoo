/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { VenuePicker } from "./venue_picker";

const MAX_COMENSALES = 100000;

/** Tipo, comensales, horas y lugar del evento (spec 015, AC1). La fecha va en `EventDates`. */
export class EventData extends Component {
    static template = "enteza_portal_pedidos.EventData";
    static components = { VenuePicker };
    static props = {
        order: { type: Object },
        eventTypes: { type: Array },
        disabled: { type: Boolean, optional: true },
        onGuardar: { type: Function }, // (evento) => Promise<boolean>
        buscar: { type: Function },
    };

    setup() {
        this.state = useState({
            errorComensales: "",
            horas: Boolean(this.props.order.hora_entrega || this.props.order.hora_recogida),
        });
    }

    onTipo(ev) {
        this.props.onGuardar({ tipo_id: Number(ev.target.value) || null });
    }

    onComensales(ev) {
        const texto = ev.target.value.trim();
        const numero = Number(texto);
        // Un valor mal puesto no se envía: haría fallar el guardado del resto.
        if (ev.target.validity?.badInput
                || (texto && !(Number.isInteger(numero) && numero >= 1
                    && numero <= MAX_COMENSALES))) {
            this.state.errorComensales = `Escribe un número entero entre 1 y ${MAX_COMENSALES}.`;
            return;
        }
        this.state.errorComensales = "";
        this.props.onGuardar({ comensales: texto ? numero : null });
    }

    onHora(campo, ev) {
        this.props.onGuardar({ [campo]: ev.target.value || null });
    }

    onVerHoras() {
        this.state.horas = true;
    }
}
