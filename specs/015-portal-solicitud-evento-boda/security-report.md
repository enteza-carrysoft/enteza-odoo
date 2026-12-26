# Security review — 015-portal-solicitud-evento-boda

Fecha: 2026-12-26. Revisión de código y análisis estático. No se ha consultado ninguna instancia (orden expresa)
y no se ha ejecutado ninguna prueba: en `test-plan.md` siguen todas en `pending`.

## Verdict

APPROVED

0 ERROR en `odoo_security_scan` y `odoo_validate` de los cuatro módulos. Quedan una observación media y tres bajas,
que no bloquean.

## Findings

| Severity | Rule | File:line | Resolution |
|---|---|---|---|
| MEDIUM | Propuesta interna alcanzable desde el portal (AC9) | `enteza_portal_boda/models/asistente_escribir.py:97`, `asistente_portal.py:29` | Abierta, recomendada. `aplicar` solo exige `paso == 'resumen'`, comensales y fecha iguales. El registro es el mismo que usa el comercial: si este lo dejó en el resumen con la solicitud en preparación, una llamada directa a `boda/aplicar` sin pasar por `abrir` añade su propuesta y devuelve sus cantidades, incluso si salió de una boda anterior (`origen='anterior'`). Alcance: solo la empresa propia, solo artículos servidos, sin precios. La pantalla no lo hace, siempre llama antes a `abrir`. Propuesta: marcar en el registro que la propuesta la calculó el portal y exigirlo en `aplicar`; como mínimo, exigir `origen == 'nuevo'` |
| LOW | Campos del asistente sin `groups` en la línea | `enteza_asistente_boda/models/sale_order.py:54-63` | Abierta, recomendada. `enteza_boda_asistente_id`, `enteza_boda_cobro` y `enteza_boda_huella` no llevan `groups`. Con el acceso nativo del portal a sus líneas (no comprobado aquí en la instancia), se leerían por RPC en pedidos propios: marca de cobro y «cantidad\|precio\|descuento». Las rutas nuevas no los devuelven. `## Security` solo pide restringir los de `sale.order`, así que no incumple el diseño. Propuesta: `groups='base.group_user'`, comprobando antes los cálculos que los leen |
| LOW | Catálogo sin filtro de compañía | `enteza_portal_pedidos/models/sale_order_cesto.py:44-55` | Anterior a esta spec. `_enteza_portal_dominio_catalogo` no filtra por compañía del pedido. En el asistente no afecta: `_material` y `_material_valido` sí filtran |
| LOW | Cobertura de pruebas | `enteza_portal_boda/tests/test_boda_http.py` | Falta una prueba de `aplicar` sobre un asistente que el comercial dejó en `resumen` |
| WARN | `sudo-unjustified`, 23 en `enteza_portal_pedidos` | `controllers/common.py:56` | Aceptado. Es el punto de control: lee el pedido y compara empresa y tipo antes de devolverlo |
| | | `controllers/portal.py:65`, `models/sale_order_solicitud.py:17,18,25` | Aceptado. Parten del contacto conectado, con permiso del portal ya comprobado; almacén y compañía salen de su ficha |
| | | `models/sale_order_solicitud.py:106` | Aceptado. Solo pide el siguiente número de una secuencia fija, después de comprobar estado y datos |
| | | `models/sale_order_catalogo.py:74,88,120` | Aceptado. Artículos servidos, etiquetas visibles y habituales de la propia empresa |
| | | `models/sale_order_cesto.py:54,106,113` | Aceptado. Artículos servidos y líneas del pedido ya comprobado. El guardado exige antes «En preparación»; «Repetir» escribe en la solicitud en curso del contacto conectado |
| | | `models/sale_order_dialogo.py:61,82,98,149`, `models/sale_order_diff.py:74`, `models/res_partner.py:41` | Aceptado. Plantilla fija, actividades del propio pedido, recuento, familia de artículos y aviso interno. Sin dominios del usuario |
| | | `tests/common.py:121`, `tests/test_firma.py:102`, `tests/test_portal_http.py:51,71,86` | Aceptado. Solo pruebas |
| WARN | `sudo-unjustified`, 4 en `enteza_asistente_boda` | `models/asistente_calculo.py:201`, `models/asistente_dominios.py:94,169,187` | Aceptado. Lecturas de la spec 008, justificadas en su docstring y acotadas a la compañía del pedido o al pedido elegido de esa lista. El precio histórico y la lista de bodas se guardan en el registro interno y no salen en las respuestas del portal, salvo lo indicado en la observación MEDIUM |
| WARN | `sudo-unjustified`, 2 en `rental_custom` | `models/sale.py:186`, `wizard/rental_order_rename_wizard.py:20` | Aceptado. Anteriores a esta spec y sin relación con el portal: albaranes del propio pedido y recuento de nombres repetidos |
| WARN | `v15-command`, 6 en `rental_custom` | `views/rental_loss_report_views.xml:59-61,73-75` | Aceptado. Estilo, sin efecto en seguridad; anterior a esta spec |

### Comprobado leyendo el código

- **Rutas**: `lugares`, `guardar`, `enviar` y las tres de boda son `auth='user'` y empiezan por `enteza_get_solicitud`
  (permiso del portal, misma empresa, es solicitud). Lo ajeno responde igual que lo inexistente.
- **Estado**: `lugares`, `guardar` y las tres de boda exigen «En preparación» antes de buscar, leer o crear nada.
  `enviar` fuera de ese estado no escribe y devuelve solo referencia y enlace (AC15, nota de arquitectura).
- **Transacción**: `enteza_json_endpoint` deshace lo escrito si la llamada falla.
- **Lugares**: `_enteza_portal_ficha` es la única conversión y tiene claves fijas. No salen contacto, metre, teléfonos,
  correo, observaciones de acceso ni excepciones. La búsqueda y la escritura exigen `active`. Los avisos del evento solo
  llevan horas, franjas y antelación máxima. `enteza_lugar_resumen`, que sí lleva teléfonos, es solo interno.
- **Entrada**: claves del evento en lista blanca; tipos, rangos y longitudes comprobados; `%` y `_` escapados en la
  búsqueda. En el asistente, `PREGUNTAS` limita los campos por paso y los ids a los ofrecidos; las filas de mesas tienen
  que ser del propio asistente. No hay `write(vals)` con datos directos del navegador.
- **Salida del asistente**: campo a campo, sin cobro, precio, margen ni existencias. `aplicar` quita moneda e importes.
  `_rehacer_propuesta` no consulta disponibilidad.
- **Cobro por plaza**: con línea de plaza o marca de cobro, el asistente no se ofrece y las tres llamadas fallan antes de
  crear el registro. La escritura del portal no lee ni cambia `cobro` ni `precio_plaza`.
- **Compañía**: con `sudo` no actúan las reglas, y formatos, sillas, colecciones, reglas, ajustes y artículos del
  asistente se filtran por la compañía del pedido o sin compañía.
- **HTML**: sin `t-raw`, `innerHTML` ni `markup()` en el código del portal. `Markup` solo con parámetros escapados. La
  nota con lo omitido usa `mail.mt_note`, que `_enteza_portal_mensajes` no enseña.
- **RPC**: los métodos nuevos del portal empiezan por `_`. No se añaden secretos ni parámetros de configuración.

## Permission model reviewed

- groups: ninguno nuevo; los usados (`base.group_user`, `sales_team.*`, `stock.group_stock_manager`) se resuelven.
- ACL rows checked: 40 (24 en `enteza_asistente_boda`, 4 en `enteza_portal_pedidos`, 12 en `rental_custom`). Ninguna da
  acceso al portal ni al público. No hay modelos nuevos, así que el puente no necesita fichero de ACL
  (each new model covered: yes, 0 nuevos).
- record rules: ninguna nueva, como dice el diseño. Las del asistente (compañía y comercial del pedido) cubren los
  registros nacidos en el portal.
- campos: `enteza_portal_lugar_*`, `enteza_boda_asistente_ids` y `enteza_boda_visible` llevan `groups='base.group_user'`.
- comparación con la instancia: no hecha, por orden expresa.

## Unresolved questions

- ¿Se cierra la observación MEDIUM antes de desplegar en producción? Recomendado: sí, es un cambio pequeño.
- AC15 y AC16 tienen prueba escrita, pero hay que ejecutarlas en la copia antes de darlas por cumplidas.
