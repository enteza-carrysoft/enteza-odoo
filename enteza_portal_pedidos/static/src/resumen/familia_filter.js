/** @odoo-module **/

/** Deja visibles solo las filas de la familia elegida. Sin familia elegida, todas. */
export function filtrarPorFamilia(raiz, familia) {
    for (const fila of raiz.querySelectorAll("tr[data-familia]")) {
        fila.classList.toggle("d-none", Boolean(familia) && fila.dataset.familia !== familia);
    }
}

// El resumen es una página del servidor: basta con escuchar el selector.
document.addEventListener("change", (ev) => {
    if (ev.target.id === "enteza_familia") {
        // Al filtrar, la lista plegada se abre: si no, parecería que no pasa nada.
        const lista = document.querySelector("#enteza_articulos");
        if (lista && ev.target.value) {
            lista.open = true;
        }
        filtrarPorFamilia(document, ev.target.value);
    }
});
