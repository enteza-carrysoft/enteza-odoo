/** @odoo-module **/

import { cestoDesdeLineas } from "../services/cesto";
import { GridFiltros } from "./grid_filtros";

/**
 * Panel de una extensión en lugar de la lista (spec 015). Base de `RequestGrid`, que pone el
 * estado y el guardado. Se guarda todo antes de abrirlo y no hay autoguardado mientras; lo que
 * el panel escriba en el servidor manda sobre el cesto de pantalla, porque el guardado envía el
 * cesto entero y borraría lo que no tenga.
 */
export class GridPanel extends GridFiltros {
    async abrirPanel(extension) {
        this.state.mensaje = null;
        this.state.ocupado = true;
        const guardado = await this._guardarTodo();
        this.state.ocupado = false;
        if (guardado) {
            this.state.panel = extension;
            window.scrollTo({ top: 0 });
        }
    }

    /** `incierto`: el panel no sabe si el servidor llegó a escribir. */
    async cerrarPanel({ incierto = false } = {}) {
        this.state.panel = null;
        this.state.ocupado = true;
        if (incierto) {
            this._descartarBorrador();
        }
        const alDia = await this._sincronizar();
        this.state.ocupado = false;
        if (!alDia && incierto) {
            this.state.error = "No se ha podido comprobar cómo ha quedado tu solicitud. "
                + "Recarga la página antes de seguir.";
        }
    }

    /** El panel ha añadido material: `order` llega sin moneda, así que se combina. */
    async aplicarPanel({ order, lines, omitidos = [] }) {
        this._ponerCesto(lines);
        this._descartarBorrador();
        this.state.estadoGuardado = "guardado";
        this._aplicarOrder({ ...this.state.order, ...order });
        this.state.mensaje = omitidos.length
            ? {
                tipo: "warning",
                texto: `Material añadido. No se ha podido añadir: ${omitidos.join(", ")}.`,
            }
            : { tipo: "success", texto: "Material añadido. Puedes cambiar las cantidades." };
        this.state.panel = null;
        window.scrollTo({ top: 0 });
        this.state.ocupado = true;
        // Los importes, por la ruta de siempre; si falla, el cesto ya es el bueno.
        await this._sincronizar();
        this.state.ocupado = false;
    }

    _descartarBorrador() {
        this.state.borrador = null;
        this.borradorLocal.borrar();
    }

    _ponerCesto(lineas) {
        this.state.lines = cestoDesdeLineas(lineas);
        this._version++;
        this._filtrar({ conservarVentana: true });
    }

    /** Relee el estado del servidor (un guardado sin cambios). Dice si ha ido bien. */
    async _sincronizar() {
        const resultado = await this.service.guardar({});
        if (resultado.relevado) {
            return true;
        }
        if (!resultado.ok) {
            this._avisarError(resultado);
            return false;
        }
        this._ponerCesto(resultado.lines);
        this._anotarGuardadas(resultado);
        this._aplicarOrder(resultado.order);
        return true;
    }
}
