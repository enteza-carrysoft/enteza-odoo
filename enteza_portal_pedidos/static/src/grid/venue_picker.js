/** @odoo-module **/

import { Component, onWillUnmount, useState } from "@odoo/owl";

const DEBOUNCE_BUSQUEDA_MS = 300;

/** Lugar del evento (spec 015, AC3 y AC4): buscador del catálogo, ficha o lugar escrito. */
export class VenuePicker extends Component {
    static template = "enteza_portal_pedidos.VenuePicker";
    static props = {
        order: { type: Object },
        disabled: { type: Boolean, optional: true },
        onGuardar: { type: Function }, // (evento) => Promise<boolean>
        buscar: { type: Function }, // (texto) => Promise<{ok, lugares}>
    };

    setup() {
        this.state = useState({
            texto: "",
            resultados: null, // null = sin búsqueda
            error: "",
            cambiando: false,
            escribiendo: false,
            nombre: this.props.order.lugar_libre?.nombre || "",
            localidad: this.props.order.lugar_libre?.localidad || "",
        });
        this._timer = null;
        this._consulta = 0;
        onWillUnmount(() => clearTimeout(this._timer));
    }

    get libre() {
        return this.state.escribiendo || (!this.state.cambiando && !!this.props.order.lugar_libre);
    }

    get buscando() {
        return !this.libre && (this.state.cambiando || !this.props.order.lugar);
    }

    onBuscar(ev) {
        this.state.texto = ev.target.value;
        clearTimeout(this._timer);
        const consulta = ++this._consulta;
        if (this.state.texto.trim().length < 2) {
            this.state.resultados = null;
            return;
        }
        this._timer = setTimeout(async () => {
            const resultado = await this.props.buscar(this.state.texto);
            // Una respuesta lenta no pisa a la de un texto posterior.
            if (consulta !== this._consulta) {
                return;
            }
            this.state.error = resultado.ok ? "" : resultado.error;
            this.state.resultados = resultado.ok ? resultado.lugares : null;
        }, DEBOUNCE_BUSQUEDA_MS);
    }

    async onElegir(lugar) {
        if (await this.props.onGuardar({ lugar_id: lugar.id })) {
            Object.assign(this.state, {
                texto: "", resultados: null, cambiando: false, nombre: "", localidad: "",
            });
        }
    }

    onCambiar() {
        this.state.cambiando = true;
    }

    onCancelarCambio() {
        this.state.cambiando = false;
    }

    onNoEncuentro() {
        this.state.escribiendo = true;
        this.state.cambiando = false;
    }

    onLibre(campo, ev) {
        this.state[campo] = ev.target.value;
        const { nombre, localidad } = this.state;
        this.props.onGuardar({ lugar_libre: { nombre, localidad } });
    }

    async onVolverALaLista() {
        if (this.props.order.lugar_libre
                && !(await this.props.onGuardar({ lugar_libre: false }))) {
            return;
        }
        Object.assign(this.state, {
            escribiendo: false, cambiando: !!this.props.order.lugar, nombre: "", localidad: "",
        });
    }
}
