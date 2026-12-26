// Pruebas de las respuestas del asistente en el navegador, sin Odoo:
//   node --test enteza_portal_boda/static/tests/boda_respuestas.test.mjs
// No forman parte de los assets del módulo.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

const url = new URL("../src/boda/boda_respuestas.js", import.meta.url);
const codigo = await readFile(url, "utf-8");
const { aEntero, construirRespuestas, tieneColor, valoresIniciales } = await import(
    `data:text/javascript;base64,${Buffer.from(codigo).toString("base64")}`);

const PREGUNTAS = [
    { nombre: "mesas", tipo: "mesas", valor: [
        { id: 4, formato_id: 2, comensales: 10, plazas: 150, presidencial: false }] },
    { nombre: "manteles", tipo: "manteles", valor: [
        { id: 4, formato_id: 2, formato: "Redonda", plazas: 150, mantel_id: false }] },
    { nombre: "silla_id", tipo: "opcion", valor: false },
    { nombre: "camareros", tipo: "entero", valor: 8 },
];

test("solo viajan las claves que el servidor admite", () => {
    const valores = valoresIniciales(PREGUNTAS);
    valores.mesas.push({ clave: "n1", formato_id: false, comensales: "", plazas: "5" });
    const { respuestas, invalido } = construirRespuestas(PREGUNTAS, valores);
    assert.equal(invalido, false);
    assert.deepEqual(respuestas, {
        mesas: [
            { id: 4, formato_id: 2, comensales: 10, plazas: 150, presidencial: false },
            { formato_id: false, comensales: 0, plazas: 5, presidencial: false },
        ],
        manteles: [{ id: 4, mantel_id: false }],
        silla_id: false,
        camareros: 8,
    });
});

test("un número mal escrito se señala y no se envía tal cual", () => {
    for (const malo of ["x", "-1", "1.5", "1001"]) {
        const valores = { ...valoresIniciales(PREGUNTAS), camareros: malo };
        const { respuestas, invalido } = construirRespuestas(PREGUNTAS, valores);
        assert.equal(invalido, true, malo);
        assert.equal(respuestas.camareros, 0);
    }
    assert.equal(aEntero("", 10), 0);
    assert.equal(aEntero("10", 10), 10);
});

test("el color se busca como en el servidor", () => {
    assert.ok(tieneColor("MANTEL ALGODÓN BLANCA 2X2", "BLANCO"));
    assert.ok(tieneColor("MANTEL NEGRO", ""));
    assert.ok(!tieneColor("MANTEL AZULÓN", "AZUL"));
});
