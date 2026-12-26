/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { BodaMesas } from "./boda_mesas";
import { tieneColor } from "./boda_respuestas";

/** Pinta una pregunta según su tipo y guarda la respuesta en `valores` (spec 015, AC8). */
export class BodaPregunta extends Component {
    static template = "enteza_portal_boda.BodaPregunta";
    static components = { BodaMesas };
    static props = {
        pregunta: { type: Object },
        valores: { type: Object }, // reactivo: se edita aquí
        colores: { type: Array, optional: true },
        comensales: { type: [Number, Boolean], optional: true },
        disabled: { type: Boolean, optional: true },
    };

    setup() {
        // El color solo filtra lo que se ve: no se envía ni se guarda.
        this.state = useState({ color: "" });
    }

    get nombre() {
        return this.props.pregunta.nombre;
    }

    get valor() {
        return this.props.valores[this.nombre];
    }

    get oculta() {
        return this.nombre === "mantel_velador_id" && this.props.valores.con_veladores === false;
    }

    /** El mantel de la mesa alta depende de la mesa elegida. */
    get opciones() {
        const { opciones = [] } = this.props.pregunta;
        if (this.nombre !== "mantel_coctel_id") {
            return opciones;
        }
        const mesa = this.props.valores.mesa_coctel_id;
        return opciones.filter((opcion) => opcion.formatos.includes(mesa));
    }

    manteles(fila) {
        return this.props.pregunta.opciones.filter(
            (opcion) => opcion.formatos.includes(fila.formato_id)
                && (opcion.id === fila.mantel_id || tieneColor(opcion.nombre, this.state.color)));
    }

    texto(opcion) {
        const nota = opcion.servido === false ? " (lo confirmará tu comercial)" : "";
        return `${opcion.nombre}${nota}`;
    }

    onBool(ev) {
        this.props.valores[this.nombre] = ev.target.checked;
        if (this.nombre === "sin_cojin" && ev.target.checked) {
            this.props.valores.cojin_id = false;
        }
    }

    onOpcion(ev) {
        this.props.valores[this.nombre] = Number(ev.target.value) || false;
        if (this.nombre === "cojin_id" && ev.target.value) {
            this.props.valores.sin_cojin = false;
        } else if (this.nombre === "mesa_coctel_id") {
            this.props.valores.mantel_coctel_id = false;
        }
    }

    onSeleccion(ev) {
        this.props.valores[this.nombre] = ev.target.value;
    }

    onEntero(ev) {
        this.props.valores[this.nombre] = ev.target.validity?.badInput ? "x" : ev.target.value;
    }

    onColor(ev) {
        this.state.color = ev.target.value;
    }

    onMantel(fila, ev) {
        fila.mantel_id = Number(ev.target.value) || false;
    }
}
