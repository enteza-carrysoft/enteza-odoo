/** @odoo-module **/

/**
 * Recuerda con qué cantidad se pidió cada color, para volver a pedirlo solo cuando cambia
 * (spec 011, AC18), y descarta las respuestas que llegan tarde.
 */
export class Semaforo {
    constructor(service) {
        this.service = service;
        this.pedidos = new Map(); // productId -> cantidad con la que se pidió
    }

    /** Las fechas han cambiado: nada de lo anterior vale. */
    reiniciar() {
        this.pedidos = new Map();
    }

    /** @returns {Promise<Object|null>} `{productId: color}`, o `null` si no hay nada nuevo */
    async pedir(items) {
        const pedidos = this.pedidos;
        const nuevos = items.filter(({ productId, qty }) => pedidos.get(productId) !== qty);
        if (!nuevos.length) {
            return null;
        }
        nuevos.forEach(({ productId, qty }) => pedidos.set(productId, qty));
        const resultado = await this.service.disponibilidad(nuevos);
        if (pedidos !== this.pedidos) {
            return null;
        }
        const vigentes = nuevos.filter(({ productId, qty }) => pedidos.get(productId) === qty);
        if (!resultado.ok) {
            // Es orientativo: se queda sin color y se vuelve a intentar en el próximo cambio.
            vigentes.forEach(({ productId }) => pedidos.delete(productId));
            return null;
        }
        return Object.fromEntries(
            vigentes.map(({ productId }) => [productId, resultado.colors[productId]]));
    }
}
