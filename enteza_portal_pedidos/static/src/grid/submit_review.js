/** @odoo-module **/

import { Component } from "@odoo/owl";
import { formatQty } from "../services/parse_qty";
import { fechaCorta } from "./event_dates";

/** Repaso antes de enviar (spec 011, AC16): lo guardado en el servidor, no lo que hay a medias. */
export class SubmitReview extends Component {
    static template = "enteza_portal_pedidos.SubmitReview";
    static props = {
        order: { type: Object },
        articulos: { type: Array }, // [{id, name, qty, color}]
        avisos: { type: Array },
        total: { type: String, optional: true },
        nota: { type: String },
        enviando: { type: Boolean },
        onNota: { type: Function },
        onConfirmar: { type: Function },
        onVolver: { type: Function },
    };

    setup() {
        this.formatQty = formatQty;
        this.fechaCorta = fechaCorta;
    }

    /** Solo los que no están disponibles del todo; el comercial los revisa. */
    get conFalta() {
        return this.props.articulos.filter((a) => a.color === "red" || a.color === "amber");
    }
}
