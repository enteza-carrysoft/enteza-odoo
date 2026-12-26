/** @odoo-module **/

import { Component } from "@odoo/owl";
import { coincide, filtrosVacios } from "../services/catalog_filter";
import { searchWords } from "../services/catalog_index";

// Filas que se pintan de una vez (PRP v2 §7.2): el catálogo pasa de mil artículos.
export const FILAS = 60;

/**
 * Filtros y filas visibles de la rejilla. Base de `RequestGrid`, que pone el estado, el índice de
 * texto y `_pedirColores`.
 */
export class GridFiltros extends Component {
    get _contexto() {
        return {
            filters: this.state.filters,
            words: searchWords(this.state.filters.text),
            textIndex: this.textIndex,
            lines: this.state.lines,
            availability: this.state.availability,
        };
    }

    _filtrar({ conservarVentana = false } = {}) {
        const contexto = this._contexto;
        this.state.visibleProductIds = this.state.products
            .filter((producto) => coincide(producto, contexto))
            .map((producto) => producto.id);
        if (!conservarVentana) {
            this.state.renderWindow = FILAS;
        }
        this._pedirColores();
    }

    cambiarFiltro(clave, valor) {
        this._cambiarFiltros({ [clave]: valor });
    }

    _cambiarFiltros(cambios) {
        this.state.filters = { ...this.state.filters, ...cambios };
        this._filtrar();
    }

    onFacetChange(facetId, ids) {
        this._cambiarFiltros({
            facetTagIds: { ...this.state.filters.facetTagIds, [facetId]: ids },
        });
    }

    onClearAllFilters() {
        this._cambiarFiltros({ categoryIds: [], facetTagIds: {} });
    }

    onVerTodoElCatalogo() {
        this._cambiarFiltros(filtrosVacios());
    }

    /** «Verlas» (AC19): todo lo que tiene cantidad, sin ningún otro filtro. */
    onVerConCantidad() {
        this._cambiarFiltros({ ...filtrosVacios(), onlyWithQty: true });
    }

    onMostrarMas() {
        this.state.renderWindow += FILAS;
        this._pedirColores();
    }

    categoryOptionCount(categoryId) {
        const contexto = this._contexto;
        return this.state.products.filter((p) => p.category_id === categoryId
            && coincide(p, contexto, { categoria: true })).length;
    }

    facetOptionCount(facetId, tagId) {
        const contexto = this._contexto;
        return this.state.products.filter((p) => p.tag_ids.includes(tagId)
            && coincide(p, contexto, { facetId })).length;
    }

    get renderedProductIds() {
        return this.state.visibleProductIds.slice(0, this.state.renderWindow);
    }

    get filasRestantes() {
        return Math.max(this.state.visibleProductIds.length - this.state.renderWindow, 0);
    }

    get siguientesFilas() {
        return Math.min(FILAS, this.filasRestantes);
    }

    get hayFiltros() {
        const f = this.state.filters;
        return Boolean(f.text || f.categoryIds.length || f.onlyHabitual || f.onlyWithQty
            || f.hideUnavailable || Object.values(f.facetTagIds).some((ids) => ids.length));
    }

    get idsConCantidad() {
        return Object.keys(this.state.lines).map(Number).filter((id) => this.productsById.has(id));
    }

    get ocultasConCantidad() {
        const visibles = new Set(this.state.visibleProductIds);
        return this.idsConCantidad.filter((id) => !visibles.has(id)).length;
    }
}
