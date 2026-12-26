/** @odoo-module **/

import { Component, onMounted, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { BodaAcceso } from "./boda_acceso";
import { BodaPregunta } from "./boda_pregunta";
import { BodaPropuesta } from "./boda_propuesta";
import { construirRespuestas, valoresIniciales } from "./boda_respuestas";

/**
 * El asistente, un paso por pantalla (spec 015, AC8). El paso actual lo lleva el servidor: aquí
 * solo se pinta y se le mandan las respuestas. Ocupa el sitio de la lista de la rejilla, que
 * guarda todo antes de abrirlo y no autoguarda mientras tanto.
 */
export class BodaPanel extends Component {
    static template = "enteza_portal_boda.BodaPanel";
    static components = { BodaPregunta, BodaPropuesta };
    static props = {
        order: { type: Object },
        service: { type: Object },
        onAplicado: { type: Function }, // ({order, lines, omitidos})
        onCerrar: { type: Function }, // ({incierto})
    };

    setup() {
        this.rootRef = useRef("root");
        this.state = useState({
            ocupado: true,
            error: "",
            paso: null, // {paso, titulo, pasos, indice, preguntas, colores}
            valores: {},
            propuesta: null,
        });
        // Se perdió la respuesta al añadir: el servidor pudo haber escrito.
        this.incierto = false;
        onMounted(() => this.abrir());
    }

    async _llamar(ruta, params) {
        this.state.ocupado = true;
        this.state.error = "";
        const resultado = await this.props.service.llamar(`boda/${ruta}`, params);
        this.state.ocupado = false;
        if (!resultado.ok) {
            this.state.error = resultado.error;
        }
        return resultado;
    }

    _mostrar(resultado) {
        if (resultado.paso === "resumen") {
            this.state.propuesta = resultado.propuesta;
            this.state.paso = null;
        } else {
            this.state.valores = valoresIniciales(resultado.preguntas);
            this.state.paso = resultado;
            this.state.propuesta = null;
        }
        this.rootRef.el?.scrollIntoView({ block: "start" });
    }

    async abrir() {
        const resultado = await this._llamar("abrir");
        if (resultado.ok) {
            this._mostrar(resultado);
        }
    }

    _respuestas() {
        return construirRespuestas(this.state.paso.preguntas, this.state.valores);
    }

    async _mover(sentido, respuestas) {
        const paso = this.state.propuesta ? "resumen" : this.state.paso.paso;
        const resultado = await this._llamar("paso", { paso, sentido, respuestas });
        if (resultado.ok) {
            this._mostrar(resultado);
        }
    }

    onSiguiente() {
        const { respuestas, invalido } = this._respuestas();
        if (invalido) {
            this.state.error = "Revisa los números: tienen que ser enteros y no negativos.";
            return;
        }
        this._mover("siguiente", respuestas);
    }

    onAtras() {
        if (this.state.propuesta) {
            this._mover("atras", {});
        } else if (this.state.paso.indice === 0) {
            this.onSalir();
        } else {
            this._mover("atras", this._respuestas().respuestas);
        }
    }

    /** Antes de salir se guarda lo contestado en el paso, sin exigir que esté completo. */
    async onSalir() {
        if (this.state.paso) {
            const { respuestas } = this._respuestas();
            await this._llamar("paso", {
                paso: this.state.paso.paso, sentido: "atras", respuestas,
            });
        }
        this.props.onCerrar({ incierto: this.incierto });
    }

    async onAnadir() {
        const resultado = await this._llamar("aplicar");
        if (resultado.ok) {
            this.incierto = false;
            await this.props.onAplicado(resultado);
        } else if (resultado.error_code === "red") {
            this.incierto = true;
        }
    }
}

registry.category("enteza_portal_solicitud").add("enteza_portal_boda", {
    Acceso: BodaAcceso,
    Panel: BodaPanel,
});
