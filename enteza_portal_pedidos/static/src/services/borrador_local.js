/** @odoo-module **/

/**
 * Copia del cesto en el navegador: red de seguridad del guardado diferido.
 *
 * Sin almacenamiento (modo privado, cuota llena) no pasa nada: el servidor manda igual.
 */
export class BorradorLocal {
    constructor(orderId) {
        this.clave = `enteza_portal_solicitud_${orderId}`;
    }

    leer() {
        try {
            return JSON.parse(localStorage.getItem(this.clave));
        } catch {
            return null;
        }
    }

    escribir(lines) {
        try {
            localStorage.setItem(this.clave, JSON.stringify(lines));
        } catch {
            // no-op
        }
    }

    borrar() {
        try {
            localStorage.removeItem(this.clave);
        } catch {
            // no-op
        }
    }
}
