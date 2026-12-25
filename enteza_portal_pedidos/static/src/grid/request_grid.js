/** @odoo-module **/

import {
    Component, onWillStart, onWillUnmount, useExternalListener, useRef, useState,
} from "@odoo/owl";
import { registry } from "@web/core/registry";
import { RequestService } from "../services/request_service";
import { buildTextIndex, searchWords } from "../services/catalog_index";
import { coincide, filtrosVacios } from "../services/catalog_filter";
import { cestoDesdeLineas, cestoTrasGuardar, mismoCesto } from "../services/cesto";
import { BorradorLocal } from "../services/borrador_local";
import { Semaforo } from "../services/semaforo";
import { formatQty } from "../services/parse_qty";
import { FilterBar } from "../filters/filter_bar";
import { AvailabilityDot } from "./availability_dot";
import { EventDates } from "./event_dates";
import { QtyCell } from "./qty_cell";
import { SubmitReview } from "./submit_review";
import { useAltoBanda } from "./use_alto_banda";

// Filas que se pintan de una vez (PRP v2 §7.2): el catálogo pasa de mil artículos.
const FILAS = 60;
const AUTOSAVE_DEBOUNCE_MS = 2500;

/** Rejilla de solicitud (PRP §9; spec 011). Componente público del portal. */
export class RequestGrid extends Component {
    static template = "enteza_portal_pedidos.RequestGrid";
    static components = { FilterBar, QtyCell, AvailabilityDot, EventDates, SubmitReview };
    static props = {};

    setup() {
        this.orderId = this._leerOrderId();
        this.service = new RequestService(this.orderId);
        this.semaforo = new Semaforo(this.service);
        this.borradorLocal = new BorradorLocal(this.orderId);
        this.formatQty = formatQty;

        // Fuera del estado reactivo a propósito: la plantilla no depende de que cambien.
        this.textIndex = new Map();
        this.productsById = new Map();
        this._version = 0; // sube con cada cambio del cesto
        this._headerSinGuardar = null; // fechas que el servidor aún no ha aceptado
        this._notaGuardada = "";
        this._autosaveTimer = null;

        this.rootRef = useRef("root");
        useAltoBanda(this.rootRef, useRef("stickyTop"));

        this.state = useState({
            cargando: true,
            error: null,
            order: {},
            categories: [],
            facets: [],
            products: [],
            lines: {}, // productId -> cantidad en pantalla
            guardadas: {}, // productId -> {qty, subtotal} según el servidor
            extraLines: [],
            totals: {},
            availability: {}, // productId -> 'green'|'amber'|'red'|'grey'
            avisosFechas: [],
            avisosCesto: [],
            visibleProductIds: [],
            renderWindow: FILAS,
            filters: filtrosVacios(),
            nota: "",
            estadoGuardado: null, // null|'pendiente'|'guardando'|'guardado'|'error'
            ocupado: false, // guardando antes del repaso o enviando
            repasando: false,
            mensaje: null, // {tipo: 'success'|'danger', texto}
            borrador: null, // cesto de una sesión anterior, distinto del servidor
        });

        onWillStart(() => this._cargar());
        onWillUnmount(() => clearTimeout(this._autosaveTimer));
        useExternalListener(window, "beforeunload", (ev) => {
            if (["pendiente", "guardando", "error"].includes(this.state.estadoGuardado)) {
                ev.preventDefault();
            }
        });
    }

    _leerOrderId() {
        const elemento = document.getElementById("enteza_portal_pedidos_data");
        return elemento ? JSON.parse(elemento.textContent).orderId : 0;
    }

    async _cargar() {
        const resultado = await this.service.catalogo();
        this.state.cargando = false;
        if (!resultado.ok) {
            this.state.error = resultado.error;
            return;
        }
        Object.assign(this.state, {
            order: resultado.order,
            categories: resultado.categories,
            facets: resultado.facets,
            products: resultado.products,
            nota: resultado.order.customer_note,
            lines: cestoDesdeLineas(resultado.lines),
        });
        this._notaGuardada = resultado.order.customer_note;
        this._anotarGuardadas(resultado);
        this.productsById = new Map(resultado.products.map((p) => [p.id, p]));
        this.textIndex = buildTextIndex(resultado.products);
        // Para quien repite, sus habituales SON su pedido (PRP v2 §7.1).
        this.state.filters.onlyHabitual = resultado.products.some((p) => p.habitual);
        this._filtrar();

        const borrador = this.borradorLocal.leer();
        if (borrador && !mismoCesto(borrador, this.state.lines)) {
            this.state.borrador = borrador;
        }
    }

    // --- Borrador local: red de seguridad del guardado diferido

    onRecuperarBorrador() {
        const borrador = this.state.borrador;
        this.state.borrador = null;
        this._cambiarCesto({ ...borrador });
        this._filtrar();
    }

    onDescartarBorrador() {
        this.state.borrador = null;
        this.borradorLocal.borrar();
    }

    // --- Filtros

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

    // --- Semáforo (AC18)

    /** Pide el color de lo que se ve o está pedido, si no lo tiene ya para esa cantidad. */
    async _pedirColores() {
        const { semaforo_activo, pickup_date, return_date } = this.state.order;
        if (!semaforo_activo || !pickup_date || !return_date) {
            return;
        }
        const ids = new Set([...this.renderedProductIds, ...this.idsConCantidad]);
        const colores = await this.semaforo.pedir(
            [...ids].map((productId) => ({ productId, qty: this.state.lines[productId] || 0 })));
        if (!colores) {
            return;
        }
        this.state.availability = { ...this.state.availability, ...colores };
        if (this.state.filters.hideUnavailable) {
            this._filtrar({ conservarVentana: true });
        }
    }

    // --- Cabecera y comentario

    /** @returns {Promise<boolean>} si el servidor ha aceptado las fechas */
    async guardarFechas(header) {
        this._headerSinGuardar = header;
        this.state.mensaje = null;
        const resultado = await this.service.guardar({ header });
        if (resultado.relevado) {
            return false;
        }
        if (!resultado.ok) {
            this._avisarError(resultado);
            return false;
        }
        if (this._headerSinGuardar === header) {
            this._headerSinGuardar = null;
        }
        this._aplicarFechas(resultado);
        this._anotarGuardadas(resultado);
        return true;
    }

    _aplicarFechas(resultado) {
        const antes = this.state.order;
        this.state.order = resultado.order;
        this.state.avisosFechas = resultado.date_warnings;
        if (antes.pickup_date !== resultado.order.pickup_date
                || antes.return_date !== resultado.order.return_date) {
            this.semaforo.reiniciar();
            this.state.availability = {};
            this._pedirColores();
        }
    }

    onNota(texto) {
        this.state.nota = texto;
    }

    async onNotaBlur() {
        const nota = this.state.nota;
        if (nota === this._notaGuardada) {
            return;
        }
        const resultado = await this.service.guardar({ customerNote: nota });
        if (resultado.ok) {
            this._notaGuardada = nota;
        } else if (!resultado.relevado) {
            this._avisarError(resultado);
        }
    }

    // --- Cesto

    onQtyChange(productId, qty) {
        const lines = { ...this.state.lines };
        if (qty > 0) {
            lines[productId] = qty;
        } else {
            delete lines[productId];
        }
        this._cambiarCesto(lines);
        if (this.state.filters.onlyWithQty) {
            this._filtrar({ conservarVentana: true });
        } else {
            this._pedirColores();
        }
    }

    _cambiarCesto(lines) {
        this.state.lines = lines;
        this._version++;
        this.borradorLocal.escribir(lines);
        this.state.estadoGuardado = "pendiente";
        clearTimeout(this._autosaveTimer);
        this._autosaveTimer = setTimeout(() => this._guardarCesto(), AUTOSAVE_DEBOUNCE_MS);
    }

    _lineasParaEnviar() {
        return Object.entries(this.state.lines)
            .map(([productId, qty]) => ({ product_id: Number(productId), qty }));
    }

    /** Lo que el servidor tiene: con esto se sabe si un importe sigue siendo el bueno. */
    _anotarGuardadas(resultado) {
        this.state.guardadas = Object.fromEntries(
            resultado.lines.map((linea) => [linea.product_id, linea]));
        this.state.extraLines = resultado.extra_lines;
        this.state.totals = resultado.totals;
    }

    /** Guarda el cesto y, si se le pasan, fechas y comentario. Devuelve si ha ido bien. */
    async _guardarCesto(extra = {}) {
        clearTimeout(this._autosaveTimer);
        const version = this._version;
        this.state.estadoGuardado = "guardando";
        const resultado = await this.service.guardar({ lines: this._lineasParaEnviar(), ...extra });
        if (resultado.relevado) {
            return false;
        }
        if (!resultado.ok) {
            this.state.estadoGuardado = "error";
            this._avisarError(resultado);
            return false;
        }
        const { lines, alDia } = cestoTrasGuardar(
            this.state.lines, this._version, version, resultado.lines);
        this.state.lines = lines;
        this.state.avisosCesto = resultado.warnings;
        this._anotarGuardadas(resultado);
        if (extra.header) {
            this._headerSinGuardar = null;
            this._aplicarFechas(resultado);
        }
        if (extra.customerNote !== undefined) {
            this._notaGuardada = extra.customerNote;
        }
        this.state.estadoGuardado = alDia ? "guardado" : "pendiente";
        if (alDia) {
            this.borradorLocal.borrar();
        }
        return true;
    }

    _guardarTodo() {
        const extra = { customerNote: this.state.nota };
        if (this._headerSinGuardar) {
            extra.header = this._headerSinGuardar;
        }
        return this._guardarCesto(extra);
    }

    _avisarError(resultado) {
        this.state.mensaje = { tipo: "danger", texto: resultado.error };
    }

    get avisos() {
        return [...this.state.avisosFechas, ...this.state.avisosCesto];
    }

    get indicadorGuardado() {
        return {
            pendiente: "Cambios sin guardar",
            guardando: "Guardando…",
            guardado: "Guardado",
            error: "Sin guardar",
        }[this.state.estadoGuardado] || "";
    }

    // --- Guardar, repasar, enviar y cancelar

    async onGuardar() {
        this.state.mensaje = null;
        await this._guardarTodo();
    }

    /** «Enviar solicitud»: guarda y enseña el repaso. Todavía no envía nada. */
    async onRepasar() {
        this.state.mensaje = null;
        this.state.ocupado = true;
        const guardado = await this._guardarTodo();
        this.state.ocupado = false;
        if (!guardado) {
            return;
        }
        if (!this.state.order.event_date) {
            this._avisarError({ error: "Indica qué día es el evento antes de enviar." });
        } else if (!this.idsConCantidad.length) {
            this._avisarError({ error: "Indica alguna cantidad antes de enviar." });
        } else {
            this.state.repasando = true;
            window.scrollTo({ top: 0 });
        }
    }

    get articulosRepaso() {
        return this.idsConCantidad.map((id) => ({
            id,
            name: this.productsById.get(id).name,
            qty: this.state.lines[id],
            color: this.state.availability[id] || "grey",
        }));
    }

    onSeguirEditando() {
        this.state.repasando = false;
        this.state.mensaje = null;
        this.onNotaBlur();
    }

    async onConfirmarEnvio() {
        this.state.ocupado = true;
        this.state.mensaje = null;
        const resultado = await this.service.enviar({
            header: this._headerSinGuardar,
            lines: this._lineasParaEnviar(),
            customerNote: this.state.nota,
        });
        if (!resultado.ok) {
            this._avisarError(resultado);
            this.state.ocupado = false;
            return;
        }
        this._salir(resultado.redirect);
    }

    async onCancelar() {
        // eslint-disable-next-line no-alert
        if (!window.confirm(
                "¿Seguro que quieres descartar esta solicitud? Se perderá lo que hayas montado.")) {
            return;
        }
        clearTimeout(this._autosaveTimer);
        const resultado = await this.service.cancelar();
        if (!resultado.ok) {
            this._avisarError(resultado);
            return;
        }
        this._salir("/my/solicitudes");
    }

    _salir(url) {
        clearTimeout(this._autosaveTimer);
        this.borradorLocal.borrar();
        this.state.estadoGuardado = null;
        window.location.href = url;
    }

    // --- Importes (AC21): siempre los del servidor; «…» mientras no estén al día

    formatoMoneda(valor) {
        const { symbol, position, decimals } = this.state.order.currency;
        const numero = new Intl.NumberFormat("es-ES", {
            minimumFractionDigits: decimals, maximumFractionDigits: decimals,
            useGrouping: "always",
        }).format(valor || 0);
        return position === "before" ? `${symbol}${numero}` : `${numero} ${symbol}`;
    }

    importeLinea(productId) {
        const qty = this.state.lines[productId];
        const guardada = this.state.guardadas[productId];
        if (!qty) {
            return "—";
        }
        return guardada?.qty === qty ? this.formatoMoneda(guardada.subtotal) : "…";
    }

    get importeTotal() {
        const guardadas = cestoDesdeLineas(Object.values(this.state.guardadas));
        return mismoCesto(guardadas, this.state.lines)
            ? this.formatoMoneda(this.state.totals.untaxed) : "…";
    }
}

registry.category("public_components").add("enteza_portal_pedidos.RequestGrid", RequestGrid);
