/** @odoo-module **/

/**
 * Lo que el asistente hace en el navegador sin pantalla ni servidor (spec 015, AC8): preparar las
 * respuestas de un paso y filtrar por color. Sin importaciones: se prueba con `node --test`.
 */
export const MAX_FILAS = 20;
export const MAX_POR_MESA = 1000;
export const MAX_PLAZAS = 100000;
export const MAX_CAMAREROS = 1000;

const PALABRA = /[A-ZÁÉÍÓÚÑÜ0-9]+/g;
const COLOR_CANONICO = { BLANCA: "BLANCO", NEGRA: "NEGRO" };

/** Entero entre 0 y `maximo`; vacío es 0 y lo mal escrito, `null`. */
export function aEntero(valor, maximo) {
    if (valor === "" || valor === false || valor === null || valor === undefined) {
        return 0;
    }
    const numero = Number(valor);
    return Number.isInteger(numero) && numero >= 0 && numero <= maximo ? numero : null;
}

/** `{nombre: valor}` de un paso. Las filas se copian y llevan una `clave` para pintarlas. */
export function valoresIniciales(preguntas) {
    return Object.fromEntries(preguntas.map((pregunta) => {
        const conFilas = pregunta.tipo === "mesas" || pregunta.tipo === "manteles";
        const valor = conFilas
            ? pregunta.valor.map((fila) => ({ ...fila, clave: `f${fila.id}` }))
            : pregunta.valor;
        return [pregunta.nombre, valor];
    }));
}

export function filaNueva(formato, clave) {
    return {
        clave,
        formato_id: formato?.id || false,
        comensales: formato?.comensales || 0,
        plazas: 0,
        presidencial: false,
    };
}

export function plazasEnMesas(filas) {
    return filas.reduce((total, fila) => total + (aEntero(fila.plazas, MAX_PLAZAS) || 0), 0);
}

/**
 * Lo que se envía de un paso. Un número mal escrito va como 0 y se señala en `invalido`, para
 * que «Siguiente» avise y «Atrás» guarde lo demás.
 */
export function construirRespuestas(preguntas, valores) {
    let invalido = false;
    const entero = (valor, maximo) => {
        const numero = aEntero(valor, maximo);
        invalido = invalido || numero === null;
        return numero ?? 0;
    };
    const mesa = (fila) => ({
        ...(fila.id ? { id: fila.id } : {}),
        formato_id: fila.formato_id || false,
        comensales: entero(fila.comensales, MAX_POR_MESA),
        plazas: entero(fila.plazas, MAX_PLAZAS),
        presidencial: Boolean(fila.presidencial),
    });
    const convertir = {
        mesas: (valor) => valor.map(mesa),
        manteles: (valor) => valor.map(
            (fila) => ({ id: fila.id, mantel_id: fila.mantel_id || false })),
        bool: (valor) => Boolean(valor),
        entero: (valor) => entero(valor, MAX_CAMAREROS),
        opcion: (valor) => valor || false,
        seleccion: (valor) => valor,
    };
    const respuestas = Object.fromEntries(preguntas.map(
        ({ nombre, tipo }) => [nombre, convertir[tipo](valores[nombre])]));
    return { respuestas, invalido };
}

function palabras(texto) {
    return ((texto || "").toUpperCase().match(PALABRA) || [])
        .map((palabra) => COLOR_CANONICO[palabra] || palabra);
}

/** Como `tiene_color` del servidor: palabra completa y BLANCO = BLANCA. */
export function tieneColor(nombre, color) {
    const delNombre = new Set(palabras(nombre));
    return palabras(color).every((palabra) => delNombre.has(palabra));
}
