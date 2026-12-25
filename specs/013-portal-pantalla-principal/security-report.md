# Security review — 013-portal-pantalla-principal

Módulo completo `enteza_portal_pedidos` 19.0.4.0.0 (specs 011 y 013). Tercera revisión estática, 2026-12-25,
limitada a los cambios posteriores a la segunda: `models/sale_order_dialogo.py` (avisos) y
`controllers/portal.py` (`_enteza_portal_post_dialogo`). No se ha conectado a ninguna instancia ni se ha
ejecutado ninguna prueba en esta revisión. Lo que no tocan esos cambios se mantiene de las revisiones anteriores.

## Verdict
APPROVED

Sin hallazgos ERROR. Los cambios resuelven N1 y N2 y no abren accesos nuevos. Quedan avisos que no bloquean.

## Findings
| Severity | Rule | File:line | Resolution |
|---|---|---|---|
| ERROR (S1) | Importes visibles con «Mostrar importes» apagado (spec 011 D1 y AC21) | `models/sale_order_dialogo.py:187-215`, `23-36` | **Corregido** (segunda revisión). Apagado, solo salen los mensajes `mt_dialogo` y `mt_cambio`, y los `comment` escritos por la empresa del cliente. `motivo` y el correo de devolución usan el mismo filtro. Prueba en `tests/test_dialogo.py` |
| WARN (S2) | Importes en el correo nativo | `models/sale_order_dialogo.py:16-21`, `23-36` | **Corregido en los mensajes del portal** (segunda revisión). Resto aceptable: lo que el comercial escribe a mano en «Enviar mensaje» se reetiqueta después de publicar, así que su aviso nativo puede llevar el total. Ver pregunta 1 |
| WARN (S3) | Escritura por GET | `controllers/portal.py:55-81`; `views/portal_portada.xml:11-16` | **Corregido** (segunda revisión). Solo POST crea, con `csrf=True` |
| WARN (N1) | Aviso perdido | `models/sale_order_dialogo.py:42-62`, `126-129`, `164-166` | **Corregido.** «Propuesta» y «devuelta» se envían con `siempre=True`. Van solo a `partner_id` y las plantillas no llevan importes. No contradice el ajuste, que solo habla de avisar al comercial. Prueba escrita: `tests/test_dialogo.py:72-77` |
| WARN (N2) | Aviso perdido | `models/sale_order_dialogo.py:235-239` | **Corregido.** En una solicitud devuelta, el mensaje del cliente vuelve a crear la actividad. Una que nunca se ha enviado sigue sin crearla, que es lo correcto. El texto del cliente se escapa en la nota |
| WARN (N3) | Aviso reducido | `models/sale_order_dialogo.py:88-91` | Con la actividad ya abierta, un segundo mensaje la actualiza, pero no se espera otro correo si el responsable no cambia. Aceptable |
| WARN (N4, nuevo) | Aviso perdido (no es fuga de datos) | `models/sale_order_dialogo.py:51-62` | Si el contacto no tiene correo, no recibe aviso de «propuesta» ni de «devuelta»; lo ve al entrar en el portal. Inherente a no tener dirección. Aceptable |
| WARN (S4) | Autoría incorrecta | `models/sale_order_solicitud.py:118-120` | Sigue abierto; no revisado de nuevo. Si envía un compañero, el mensaje se firma con el contacto de la solicitud. Pasar `request.env.user.partner_id` |
| WARN (S5) | Métodos públicos por RPC | `models/sale_order_dialogo.py:104,115,131,142,225,241,257`; `models/sale_order_solicitud.py:50,82,129` | Sigue abierto. No se ha visto un abuso efectivo: las reglas nativas limitan a la empresa y el portal no escribe `sale.order`. Recomendado: prefijo `_` en los que solo usa el controlador |
| WARN (S6) | Sin límite de frecuencia | `controllers/pedidos.py:129-156` | Riesgo bajo, aceptable |
| WARN | `sudo-unjustified` | `controllers/common.py:56` | Correcto: comprueba empresa y estado antes de devolver el pedido. Falta el comentario |
| WARN | `sudo-unjustified` | `controllers/portal.py:65` | Correcto: ficha del propio usuario |
| WARN | `sudo-unjustified` | `models/res_partner.py:41` | Correcto: solo decide si se muestra un aviso |
| WARN | `sudo-unjustified` | `models/sale_order_catalogo.py:73,87,118` | Correcto: compras de la propia empresa, artículos publicados y facetas visibles |
| WARN | `sudo-unjustified` | `models/sale_order_cesto.py:54,106,113` | Correcto: catálogo servido y líneas del pedido ya validado |
| WARN | `sudo-unjustified` | `models/sale_order_dialogo.py:61,82,98,149` | Correcto: envío de plantilla, actividades propias y recuento por contacto |
| WARN | `sudo-unjustified` | `models/sale_order_diff.py:74` | Correcto: solo la categoría de artículos ya mostrados |
| WARN | `sudo-unjustified` | `models/sale_order_solicitud.py:17,18,25,102` | Correcto: el contacto es siempre el usuario conectado; secuencia |
| WARN | `sudo-unjustified` | `tests/common.py:104`, `tests/test_firma.py:101`, `tests/test_portal_http.py:51,71,86` | Solo pruebas |

### Comprobado en esta revisión
- **Propiedad (IDOR):** el detalle del pedido que se pinta tras un error parte de `enteza_get_solicitud`, que exige portal activado, que sea solicitud y que sea de la misma empresa. No se puede abrir así un pedido ajeno ni uno sin solicitud.
- **Contenido:** es la misma página que `/my/pedido/<id>`: respeta «Mostrar importes» y solo enseña los mensajes `mt_cambio`.
- **XSS:** el error y el texto devuelto al formulario se pintan con `t-esc`.
- **Escritura:** en un pedido confirmado, «mensaje» se rechaza antes de publicar nada. Las rutas siguen siendo POST con `csrf=True`.
- **Destinatarios:** `siempre` lo fija el código, nunca la petición.

## Permission model reviewed
- groups: `sales_team.group_sale_salesman`, `stock.group_stock_manager`, `base.group_user`; todos resuelven (`odoo_validate`: 0 ERROR, 0 WARN). Ningún grupo nuevo.
- ACL rows checked: 4 (each new model covered: yes). `enteza.portal.atender`: 1/1/1/0 para ventas, igual que en `## Security`. Nada para portal. Sin cambios desde la segunda revisión.
- record rules: ninguna nueva, como dice la arquitectura; se apoya en las nativas de `sale.order`.
- `odoo_security_scan`: 0 ERROR, 23 WARN, contestados arriba.

No verificado: el código nativo de Odoo 19 no se ha leído. Que el chatter mande `subtype_xmlid` y el redactor completo `subtype_id`, los avisos de actividad y los permisos nativos de portal (S5) se basan en el comportamiento conocido de Odoo. Confirmar en la copia de pruebas, enviando un presupuesto real con los importes apagados.

## Unresolved questions
1. Con los importes apagados, ¿se acepta que el aviso nativo de un mensaje escrito a mano por el comercial lleve el total? No bloquea: D1 solo cubre páginas y rutas.
