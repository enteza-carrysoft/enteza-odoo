/** @odoo-module **/

import { onMounted, onPatched, onWillUnmount } from "@odoo/owl";

/**
 * Mide la banda fija y deja su alto en `--enteza-sticky-h`: la cabecera de la tabla se pega justo
 * debajo y ese alto cambia (errores, filtros en varias líneas).
 */
export function useAltoBanda(rootRef, bandaRef) {
    let observador = null;
    let observada = null;

    function medir() {
        const banda = bandaRef.el;
        // La banda desaparece durante la carga y el repaso, y vuelve como otro elemento.
        if (banda === observada || typeof ResizeObserver === "undefined") {
            return;
        }
        observador?.disconnect();
        observada = banda;
        if (banda) {
            observador = new ResizeObserver(() => {
                const alto = Math.ceil(banda.getBoundingClientRect().height);
                rootRef.el?.style.setProperty("--enteza-sticky-h", `${alto}px`);
            });
            observador.observe(banda);
        }
    }

    onMounted(medir);
    onPatched(medir);
    onWillUnmount(() => observador?.disconnect());
}
