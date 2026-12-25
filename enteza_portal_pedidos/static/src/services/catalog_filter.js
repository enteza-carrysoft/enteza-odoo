/** @odoo-module **/

import { matchesText } from "./catalog_index";

/** Estado de los filtros sin nada aplicado. */
export function filtrosVacios() {
    return {
        text: "",
        categoryIds: [],
        facetTagIds: {}, // facetId -> [tagId, ...]
        onlyHabitual: false,
        onlyWithQty: false,
        hideUnavailable: false,
    };
}

/**
 * ¿Pasa este artículo los filtros? (PRP §9.3)
 *
 * @param {Object} contexto `{filters, words, textIndex, lines, availability}`
 * @param {Object} excluir dimensión que no se aplica, para contar las opciones de su desplegable
 */
export function coincide(producto, contexto, { categoria = false, facetId = null } = {}) {
    const { filters, words, textIndex, lines, availability } = contexto;
    if (words.length && !matchesText(producto, textIndex, words)) {
        return false;
    }
    if (!categoria && filters.categoryIds.length
            && !filters.categoryIds.includes(producto.category_id)) {
        return false;
    }
    for (const [id, tagIds] of Object.entries(filters.facetTagIds)) {
        if (tagIds.length && id !== String(facetId)
                && !tagIds.some((tagId) => producto.tag_ids.includes(tagId))) {
            return false;
        }
    }
    const conCantidad = lines[producto.id] > 0;
    if (filters.onlyHabitual && !producto.habitual) {
        return false;
    }
    if (filters.onlyWithQty && !conCantidad) {
        return false;
    }
    // Lo que ya está pedido no se esconde: la fila desaparecería mientras se teclea.
    return !(filters.hideUnavailable && !conCantidad && availability[producto.id] === "red");
}
