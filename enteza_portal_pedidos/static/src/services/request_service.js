/** @odoo-module **/

import { rpc } from "@web/core/network/rpc";

/**
 * Llamadas al servidor (PRP v2 §2.2; spec 011, AC9 y AC18).
 *
 * El servidor reconcilia el cesto completo, así que repetir una llamada no duplica nada. Solo hay
 * una escritura en vuelo: lo que llega mientras tanto se COMBINA en una sola siguiente (cabecera
 * con cabecera, el último cesto, el último comentario) y nunca se descarta.
 *
 * Ningún método lanza: devuelven `{ok: true, ...}` o `{ok: false, error, error_code}`.
 */
const DEBOUNCE_DISPONIBILIDAD_MS = 400;
const LOTE_DISPONIBILIDAD = 50;
const ERROR_RED = "No se ha podido conectar con el servidor. Comprueba tu conexión e "
    + "inténtalo de nuevo.";

/**
 * Los datos del evento se combinan campo a campo (spec 015): tipo, comensales, horas y lugar se
 * guardan sueltos. Lugar del catálogo y lugar libre se excluyen: manda el último.
 */
export function combinarEvento(anterior, nuevo) {
    if (!anterior || !nuevo) {
        return nuevo ?? anterior ?? null;
    }
    const evento = { ...anterior, ...nuevo };
    if (nuevo.lugar_id) {
        delete evento.lugar_libre;
    } else if (nuevo.lugar_libre?.nombre || nuevo.lugar_libre?.localidad) {
        delete evento.lugar_id;
    }
    return evento;
}

/** El último cambio de fechas manda entero: mezclar un ajuste viejo con un evento nuevo, no. */
export function combinar(anterior, nuevo) {
    const payload = {
        header: nuevo.header ?? anterior?.header ?? null,
        lines: nuevo.lines ?? anterior?.lines ?? null,
        customer_note: nuevo.customer_note ?? anterior?.customer_note ?? null,
    };
    const evento = combinarEvento(anterior?.evento, nuevo.evento);
    if (evento) {
        payload.evento = evento;
    }
    return payload;
}

export class RequestService {
    constructor(orderId, llamar = rpc) {
        this.orderId = orderId;
        this._llamar = llamar;
        this._enVuelo = null; // escritura en curso
        this._siguiente = null; // {payload, promesa} que saldrá cuando termine
        this._consulta = null; // {items, promesa, resolver, timer} de disponibilidad
    }

    async _rpcSeguro(ruta, params = {}) {
        try {
            const resultado = await this._llamar(`/enteza_portal/solicitud/${ruta}`, {
                order_id: this.orderId, ...params,
            });
            if (resultado?.error) {
                return { ok: false, error: resultado.error, error_code: resultado.error_code };
            }
            return { ok: true, ...resultado };
        } catch (excepcion) {
            console.error(excepcion); // eslint-disable-line no-console
            return { ok: false, error: ERROR_RED, error_code: "red" };
        }
    }

    /** Consulta suelta, fuera de la cola de escrituras (buscador de lugares, módulos puente). */
    llamar(ruta, params) {
        return this._rpcSeguro(ruta, params);
    }

    catalogo() {
        return this._rpcSeguro("catalogo");
    }

    cancelar() {
        return this._rpcSeguro("cancelar");
    }

    guardar({ header, evento, lines, customerNote } = {}) {
        const payload = combinar(null, { header, evento, lines, customer_note: customerNote });
        if (!this._enVuelo) {
            return this._escribir("guardar", payload);
        }
        if (this._siguiente) {
            this._siguiente.payload = combinar(this._siguiente.payload, payload);
        } else {
            const siguiente = { payload };
            siguiente.promesa = this._enVuelo.then(() => {
                if (this._siguiente !== siguiente) {
                    return siguiente.relevo; // lo ha recogido un envío
                }
                this._siguiente = null;
                return this._escribir("guardar", siguiente.payload);
            });
            this._siguiente = siguiente;
        }
        return this._siguiente.promesa;
    }

    /** Espera a la escritura en curso y se lleva lo que estuviera pendiente. */
    async enviar({ header, evento, lines, customerNote } = {}) {
        let payload = combinar(null, { header, evento, lines, customer_note: customerNote });
        const pendiente = this._siguiente;
        let relevar = () => {};
        if (pendiente) {
            payload = combinar(pendiente.payload, payload);
            pendiente.relevo = new Promise((resolve) => (relevar = resolve));
            this._siguiente = null;
        }
        while (this._enVuelo) {
            await this._enVuelo;
        }
        const resultado = await this._escribir("enviar", payload);
        relevar({ ok: false, relevado: true, error: resultado.error });
        return resultado;
    }

    _escribir(ruta, payload) {
        const llamada = this._rpcSeguro(ruta, payload).then((resultado) => {
            if (this._enVuelo === llamada) {
                this._enVuelo = null;
            }
            return resultado;
        });
        this._enVuelo = llamada;
        return llamada;
    }

    /**
     * Semáforo. Las peticiones seguidas se acumulan en una sola consulta y todas reciben el
     * resultado: cambiar de filtro o de fila no deja a nadie sin respuesta.
     *
     * @param {Array} items `[{productId, qty}]`, con la cantidad que hay en pantalla
     */
    disponibilidad(items) {
        if (!this._consulta) {
            const consulta = { items: new Map() };
            consulta.promesa = new Promise((resolve) => (consulta.resolver = resolve));
            this._consulta = consulta;
        }
        const consulta = this._consulta;
        for (const { productId, qty } of items) {
            consulta.items.set(productId, qty);
        }
        clearTimeout(consulta.timer);
        consulta.timer = setTimeout(async () => {
            this._consulta = null;
            consulta.resolver(await this._consultar(consulta.items));
        }, DEBOUNCE_DISPONIBILIDAD_MS);
        return consulta.promesa;
    }

    async _consultar(pedidos) {
        const items = [...pedidos].map(([product_id, qty]) => ({ product_id, qty }));
        const colors = {};
        for (let i = 0; i < items.length; i += LOTE_DISPONIBILIDAD) {
            const resultado = await this._rpcSeguro("disponibilidad", {
                items: items.slice(i, i + LOTE_DISPONIBILIDAD),
            });
            if (!resultado.ok) {
                return resultado;
            }
            Object.assign(colors, resultado.colors);
        }
        // `pedidos` dice con qué cantidad se calculó cada color.
        return { ok: true, colors, pedidos };
    }
}
