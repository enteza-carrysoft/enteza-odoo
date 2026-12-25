/** @odoo-module **/

import { Component, useRef, onMounted, onWillUpdateProps, onWillUnmount, useExternalListener, useState } from "@odoo/owl";
import { formatQty, parseQty } from "../services/parse_qty";

const DEBOUNCE_AVISO_MS = 300;

/**
 * Celda de cantidad de la rejilla (PRP §7, §9.5; PRP v2 §5.1, F2).
 *
 * 🔴 Input NO controlado: es la causa directa de uno de los tres síntomas reportados
 * ("se renderiza otra vez mientras introduzco unidades"). Con `t-att-value="state.texto"`
 * ligado a estado reactivo, Owl volvía a escribir el valor en el DOM en cada tecla y el
 * cursor saltaba al final -insertar un dígito en medio de "100" era imposible. Aquí el
 * valor del `<input>` lo lee/escribe el DOM directamente (`t-ref`); Owl solo entra a
 * tocarlo cuando la fila NO está en edición (`onWillUpdateProps`), es decir, cuando el
 * cambio viene de fuera (el servidor confirmó otra cantidad, o se pulsó un redondeo).
 *
 * El aviso de caja ya no se recalcula en cada `onInput`: se difiere 300 ms tras la última
 * tecla y siempre se confirma en `blur`, así que no aparece y desaparece bajo el input
 * letra a letra. Es solo un aviso (spec 006): se pinta en ámbar, a la izquierda del campo y
 * fuera del flujo, para no mover la fila ni tapar el campo de la siguiente.
 */
export class QtyCell extends Component {
    static template = "enteza_portal_pedidos.QtyCell";
    static props = {
        productId: { type: Number },
        qty: { type: Number },
        box: { type: Number, optional: true },
        label: { type: String, optional: true },
        disabled: { type: Boolean, optional: true },
        onChange: { type: Function },
    };

    setup() {
        this.inputRef = useRef("input");
        this.formatQty = formatQty;
        this.state = useState({ aviso: null });
        this._editando = false;
        this._avisoTimer = null;

        onMounted(() => {
            this._pintar(this.props.qty);
        });
        onWillUpdateProps((siguiente) => {
            // Si es la cantidad que acaba de escribir el cliente no se repinta: borraría el
            // aviso de caja que se le está enseñando.
            if (!this._editando && siguiente.qty !== parseQty(this.inputRef.el?.value)) {
                this._pintar(siguiente.qty);
            }
        });
        onWillUnmount(() => clearTimeout(this._avisoTimer));
        // Un solo panel abierto: al pasar a otra cantidad queda la marca ámbar.
        useExternalListener(document, "focusin", (ev) => {
            if (this.state.aviso && ev.target !== this.inputRef.el
                    && ev.target.classList.contains("enteza_qty_input")) {
                this.state.aviso = null;
            }
        });
    }

    _pintar(qty) {
        if (this.inputRef.el) {
            this.inputRef.el.value = this._formatear(qty);
        }
        this.state.aviso = null;
    }

    _formatear(qty) {
        return qty ? formatQty(qty) : "";
    }

    get box() {
        return this.props.box || 0;
    }

    /** La cantidad guardada no llena cajas: marca discreta, aunque el panel esté cerrado. */
    get fueraDeCaja() {
        return Boolean(this._calcularAviso(this.props.qty));
    }

    _calcularAviso(qty) {
        if (!this.box || !qty) {
            return null;
        }
        const cajasCercano = Math.round(qty / this.box);
        if (Math.abs(cajasCercano * this.box - qty) < 1e-6) {
            return null;
        }
        const cajasAbajo = Math.floor(qty / this.box);
        const cajasArriba = Math.ceil(qty / this.box);
        return {
            abajo: cajasAbajo * this.box,
            arriba: cajasArriba * this.box,
            cajasAbajo,
            cajasArriba,
        };
    }

    onFocus() {
        this._editando = true;
        this.state.aviso = this._calcularAviso(parseQty(this.inputRef.el.value));
    }

    onInput(ev) {
        // Solo dígitos, coma y punto (PRP §9.5): rechaza el resto en vez de aceptarlo y
        // fallar más tarde al parsear. Se corrige el propio DOM, no un estado reactivo.
        const limpio = ev.target.value.replace(/[^0-9.,]/g, "");
        if (limpio !== ev.target.value) {
            ev.target.value = limpio;
        }
        clearTimeout(this._avisoTimer);
        this._avisoTimer = setTimeout(() => {
            this.state.aviso = this._calcularAviso(parseQty(this.inputRef.el.value));
        }, DEBOUNCE_AVISO_MS);
    }

    onBlur() {
        this._editando = false;
        clearTimeout(this._avisoTimer);
        this._confirmar();
    }

    onKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            this._confirmar();
            this._moverFila(1);
        } else if (ev.key === "Escape") {
            ev.preventDefault();
            this._pintar(this.props.qty);
            ev.target.blur();
        } else if (ev.key === "ArrowDown") {
            ev.preventDefault();
            this._confirmar();
            this._moverFila(1);
        } else if (ev.key === "ArrowUp") {
            ev.preventDefault();
            this._confirmar();
            this._moverFila(-1);
        }
    }

    _confirmar() {
        const qty = parseQty(this.inputRef.el.value);
        this.inputRef.el.value = this._formatear(qty);
        this.state.aviso = this._calcularAviso(qty);
        if (qty !== this.props.qty) {
            this.props.onChange(this.props.productId, qty);
        }
    }

    /** Navegación de teclado ↑/↓ (PRP §9.5): a la fila visible anterior/siguiente. */
    _moverFila(delta) {
        const fila = document.activeElement && document.activeElement.closest("tr");
        if (!fila) {
            return;
        }
        const destino = delta > 0 ? fila.nextElementSibling : fila.previousElementSibling;
        const input = destino && destino.querySelector(".enteza_qty_input");
        if (input) {
            input.focus();
            input.select();
        }
    }

    aplicarRedondeo(valor) {
        this._pintar(valor);
        this.props.onChange(this.props.productId, valor);
    }
}
