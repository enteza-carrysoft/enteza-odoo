/** @odoo-module **/

/**
 * Cantidad tecleada en formato español (spec 011, AC11): el punto separa miles y la coma,
 * decimales. «1.000» son mil. Un punto que no separa grupos de tres cifras («1.5») se lee como
 * decimal, porque hay teclados numéricos que no tienen coma.
 *
 * @returns {number} 0 si el texto no es una cantidad positiva
 */
export function parseQty(texto) {
    let limpio = (texto || "").trim();
    if (/^\d{1,3}(\.\d{3})+(,\d*)?$/.test(limpio)) {
        limpio = limpio.replaceAll(".", "");
    }
    limpio = limpio.replace(",", ".");
    if (!/^(\d+\.?\d*|\.\d+)$/.test(limpio)) {
        return 0;
    }
    return parseFloat(limpio);
}

/** Cantidad para enseñar: 1200 → «1.200», 12.5 → «12,5». */
export function formatQty(qty) {
    const [entera, decimal] = String(Math.round((qty || 0) * 100) / 100).split(".");
    const miles = entera.replace(/\B(?=(\d{3})+$)/g, ".");
    return decimal ? `${miles},${decimal}` : miles;
}
