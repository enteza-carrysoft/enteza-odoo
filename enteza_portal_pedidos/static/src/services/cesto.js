/** @odoo-module **/

/**
 * Qué cesto queda tras la respuesta de un guardado (spec 011, AC8).
 *
 * Si el cliente ha seguido tecleando mientras se guardaba, la respuesta habla de un cesto que ya
 * es viejo: manda lo que hay en pantalla y queda pendiente de guardar.
 *
 * @param {Object} local cesto en pantalla, `{productId: qty}`
 * @param {number} versionLocal versión del cesto en pantalla
 * @param {number} versionEnviada versión que se envió
 * @param {Array} lineasServidor `[{product_id, qty}]`
 * @returns {{lines: Object, alDia: boolean}}
 */
export function cestoTrasGuardar(local, versionLocal, versionEnviada, lineasServidor) {
    if (versionLocal !== versionEnviada) {
        return { lines: local, alDia: false };
    }
    return { lines: cestoDesdeLineas(lineasServidor), alDia: true };
}

export function cestoDesdeLineas(lineas) {
    return Object.fromEntries(lineas.map((linea) => [linea.product_id, linea.qty]));
}

/** Compara dos cestos sin depender del orden en que se añadieron los artículos. */
export function mismoCesto(a, b) {
    const claves = Object.keys(a);
    return claves.length === Object.keys(b).length && claves.every((k) => a[k] === b[k]);
}
