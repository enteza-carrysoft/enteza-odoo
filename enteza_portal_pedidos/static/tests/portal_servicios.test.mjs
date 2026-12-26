// Pruebas de los servicios de la rejilla, sin navegador ni Odoo:
//   node --test enteza_portal_pedidos/static/tests/portal_servicios.test.mjs
// No forman parte de los assets del módulo.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

async function cargar(nombre) {
    const url = new URL(`../src/services/${nombre}.js`, import.meta.url);
    const codigo = (await readFile(url, "utf-8"))
        .replace(/import \{ rpc \} from "[^"]+";/, "const rpc = null;");
    return import(`data:text/javascript;base64,${Buffer.from(codigo).toString("base64")}`);
}
const { parseQty, formatQty } = await cargar("parse_qty");
const { cestoTrasGuardar, mismoCesto } = await cargar("cesto");
const { RequestService } = await cargar("request_service");

/** Servidor falso: cada llamada espera a que la prueba la resuelva. */
function servidor() {
    const llamadas = [];
    const llamar = (ruta, params) => new Promise((resolve, reject) => {
        llamadas.push({ ruta: ruta.split("/").pop(), params, resolve, reject });
    });
    return { llamadas, service: new RequestService(7, llamar) };
}
const respiro = () => new Promise((resolve) => setImmediate(resolve));

test("AC11: cantidades en formato español", () => {
    const casos = {
        "1.000": 1000, "1.500": 1500, "12,5": 12.5, "1.234,5": 1234.5, "1.234.567": 1234567,
        "1.5": 1.5, " 40 ": 40, "": 0, "abc": 0, "1,2,3": 0, "1.2.3": 0, ".": 0, "-5": 0, "0": 0,
    };
    for (const [texto, esperado] of Object.entries(casos)) {
        assert.equal(parseQty(texto), esperado, `«${texto}»`);
    }
    for (const qty of [1, 999, 1000, 12.5, 1234567]) {
        assert.equal(parseQty(formatQty(qty)), qty, `ida y vuelta de ${qty}`);
    }
});

test("AC8: lo tecleado durante un guardado no se pierde", () => {
    const local = { 1: 10, 2: 5 };
    const servidorViejo = [{ product_id: 1, qty: 10 }];
    assert.deepEqual(cestoTrasGuardar(local, 2, 1, servidorViejo), { lines: local, alDia: false });
    assert.deepEqual(
        cestoTrasGuardar({ 1: 10 }, 1, 1, servidorViejo), { lines: { 1: 10 }, alDia: true });
    assert.ok(mismoCesto({ 1: 10, 2: 5 }, { 2: 5, 1: 10 }));
    assert.ok(!mismoCesto({ 1: 10 }, { 1: 11 }));
});

test("AC9: lo pendiente se combina y sale después", async () => {
    const { llamadas, service } = servidor();
    const primera = service.guardar({ lines: ["a"] });
    const segunda = service.guardar({ header: { event_date: "2027-05-01" } });
    const tercera = service.guardar({ lines: ["b"] });
    const cuarta = service.guardar({ customerNote: "" });
    assert.equal(llamadas.length, 1);
    llamadas[0].resolve({ n: 1 });
    assert.equal((await primera).n, 1);
    await respiro();
    assert.equal(llamadas.length, 2);
    assert.deepEqual(llamadas[1].params, {
        order_id: 7, header: { event_date: "2027-05-01" }, lines: ["b"], customer_note: "",
    });
    llamadas[1].resolve({ n: 2 });
    for (const espera of [segunda, tercera, cuarta]) {
        assert.equal((await espera).n, 2);
    }
});

test("AC9: enviar espera al guardado y arrastra lo pendiente", async () => {
    const { llamadas, service } = servidor();
    service.guardar({ lines: ["a"] });
    const pendiente = service.guardar({ header: { event_date: "2027-05-01" } });
    const envio = service.enviar({ lines: ["c"] });
    await respiro();
    assert.equal(llamadas.length, 1, "no se envía con un guardado en curso");
    llamadas[0].resolve({});
    await respiro();
    assert.equal(llamadas.length, 2);
    assert.equal(llamadas[1].ruta, "enviar");
    assert.deepEqual(llamadas[1].params.header, { event_date: "2027-05-01" });
    assert.deepEqual(llamadas[1].params.lines, ["c"]);
    llamadas[1].resolve({ redirect: "/x" });
    assert.equal((await envio).redirect, "/x");
    assert.ok((await pendiente).relevado);
});

test("spec 015: el evento se combina campo a campo y lugar libre y de lista se excluyen", async () => {
    const { llamadas, service } = servidor();
    service.guardar({ lines: ["a"] });
    service.guardar({ evento: { comensales: 150, lugar_id: 3 } });
    service.guardar({ evento: { tipo_id: 1 } });
    service.guardar({ evento: { lugar_libre: { nombre: "Finca", localidad: "" } } });
    llamadas[0].resolve({});
    await respiro();
    assert.deepEqual(llamadas[1].params.evento, {
        comensales: 150, tipo_id: 1, lugar_libre: { nombre: "Finca", localidad: "" },
    });
    llamadas[1].resolve({});
});

test("un fallo de red no lanza y no bloquea el siguiente guardado", async (t) => {
    t.mock.method(console, "error", () => {});
    const { llamadas, service } = servidor();
    const primera = service.guardar({ lines: ["a"] });
    const segunda = service.guardar({ lines: ["b"] });
    llamadas[0].reject(new Error("sin red"));
    assert.equal((await primera).error_code, "red");
    await respiro();
    llamadas[1].resolve({ n: 2 });
    assert.equal((await segunda).n, 2);
});

test("AC18: las consultas de disponibilidad se acumulan y todas se resuelven", async () => {
    const { llamadas, service } = servidor();
    const una = service.disponibilidad([{ productId: 1, qty: 0 }, { productId: 2, qty: 0 }]);
    const otra = service.disponibilidad([{ productId: 1, qty: 50 }]);
    await new Promise((resolve) => setTimeout(resolve, 450));
    assert.equal(llamadas.length, 1);
    assert.deepEqual(llamadas[0].params.items, [
        { product_id: 1, qty: 50 }, { product_id: 2, qty: 0 },
    ]);
    llamadas[0].resolve({ colors: { 1: "amber", 2: "green" } });
    assert.equal((await una).colors[2], "green");
    const segunda = await otra;
    assert.equal(segunda.colors[1], "amber");
    assert.equal(segunda.pedidos.get(1), 50);
});
