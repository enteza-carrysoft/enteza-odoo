/** @odoo-module **/

import { Component } from "@odoo/owl";
import { MAX_FILAS, filaNueva, plazasEnMesas } from "./boda_respuestas";

/** Las mesas del banquete, una tarjeta por fila (spec 015, AC8). */
export class BodaMesas extends Component {
    static template = "enteza_portal_boda.BodaMesas";
    static props = {
        filas: { type: Array }, // reactivo: se edita aquí
        opciones: { type: Array },
        comensales: { type: [Number, Boolean], optional: true },
        disabled: { type: Boolean, optional: true },
    };

    setup() {
        this.maxFilas = MAX_FILAS;
        this._nuevas = 0;
    }

    get repartidas() {
        return plazasEnMesas(this.props.filas);
    }

    texto(opcion) {
        const nota = opcion.servido ? "" : " (lo confirmará tu comercial)";
        return `${opcion.nombre}${nota}`;
    }

    onFormato(fila, ev) {
        const formato = this.props.opciones.find((o) => o.id === Number(ev.target.value));
        fila.formato_id = formato?.id || false;
        fila.comensales = formato?.comensales || 0;
    }

    onNumero(fila, campo, ev) {
        // Lo que el navegador no entiende llega vacío: se marca para que no cuente como 0.
        fila[campo] = ev.target.validity?.badInput ? "x" : ev.target.value;
    }

    onPresidencial(fila, ev) {
        fila.presidencial = ev.target.checked;
    }

    onAnadir() {
        this._nuevas++;
        this.props.filas.push(filaNueva(this.props.opciones[0], `n${Date.now()}_${this._nuevas}`));
    }

    onQuitar(indice) {
        this.props.filas.splice(indice, 1);
    }
}
