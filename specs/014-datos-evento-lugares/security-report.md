# Security review — 014-datos-evento-lugares

Fecha: 2026-12-25, segunda pasada. Revisión **estática**: escáner, validador y lectura del código. No se ha ejecutado
ninguna prueba ni se ha comparado con una instancia. Sin `git diff`: se ha leído el estado actual de los ficheros.

- Primera pasada: los cinco módulos originales.
- Segunda pasada: correcciones de los dos LOW en `rental_custom` y ampliación a `enteza_prestamo_intercompania` y
  `enteza_venta_intercompania`. Los otros cuatro módulos originales **no** se han vuelto a revisar.

## Verdict
APPROVED

## Findings

`odoo_security_scan`, segunda pasada: 0 ERROR; WARN: `rental_custom` 2, `enteza_prestamo_intercompania` 48,
`enteza_venta_intercompania` 17. `odoo_validate`: 0 ERROR en los tres. Ningún hallazgo bloquea.

| Severity | Rule | File:line | Resolution |
|---|---|---|---|
| LOW | Firma falsificable al crear | `rental_custom/models/enteza_lugar_traspaso.py:78-87` | **Corregido.** `create` solo admite `name` y `linea_ids`, y comprueba estado y firma del registro creado, lo que cubre los `default_*` del contexto. Con prueba escrita |
| LOW | Campo calculado escribible por RPC | `rental_custom/models/enteza_lugar.py:136-158` | **Corregido.** `clave` se descarta en `create`, en `write` y como `default_clave`. Con prueba escrita |
| MEDIUM | Aprobación de préstamo eludible por RPC (ajeno a los cambios pedidos) | `enteza_prestamo_intercompania/models/enteza_stock_loan.py:74`; `enteza_stock_loan_line.py:39`; `security/ir.model.access.csv:2,4` | Abierto, no bloquea la 014. `group_prestamo_usuario` tiene escritura y no hay control en `write` sobre `state` ni `qty_approved`: puede ponerlos sin pasar por `action_aprobar`. Escribirlos no crea albaranes por sí solo, pero una cantidad así firmada entra en ellos en la siguiente sincronización. Recomendado: tratarlo en una tarea propia |
| LOW | Reutilización sin comprobar el sentido | `enteza_prestamo_intercompania/models/stock_warehouse.py:52-57` | Abierto. Busca por almacén y prefijo (`PREOUT`/`PREIN`), no por `code`. Un tipo creado a mano con ese prefijo y otro sentido se reactivaría y cambiaría de ubicaciones. Recomendado: añadir `code` al dominio |
| INFO | `sudo` en `stock.move` | `enteza_prestamo_intercompania/models/enteza_disponibilidad.py:360` | Aceptado. Ver «Uso de sudo» |
| INFO | Ampliación no recogida en la arquitectura | `architecture.md`, `## Security` | No menciona los dos módulos añadidos ni sus `sudo`. No bloquea: los cambios revisados no necesitan grupos, ACL ni reglas nuevas |
| INFO | `sudo` del traspaso no previsto en la arquitectura | `rental_custom/models/enteza_lugar_traspaso.py:178,258` | Aceptado. Ver «Uso de sudo» |
| INFO | Nombre y localidad alcanzables por el portal | `enteza_factura_agrupada/models/account_move.py:73`; `enteza_panel_eventos/models/sale_order.py:158,264` | Aceptado (primera pasada). Solo nombre y localidad, en documentos que el usuario ya puede leer; no contacto, metre, teléfonos ni observaciones (AC6) |
| WARN | sudo-unjustified (2) | `rental_custom/models/sale.py:186`; `rental_custom/wizard/rental_order_rename_wizard.py:20` | Aceptado. Acotados y ajenos a la spec 014 |
| WARN | sudo-unjustified (3) | `enteza_prestamo_intercompania/models/enteza_disponibilidad.py:360`; `stock_warehouse.py:41,67` | Aceptado. Código de los cambios revisados; ver «Uso de sudo» |
| WARN | sudo-unjustified (45) | `enteza_prestamo_intercompania`, resto | Fuera del cambio: 41 en modelos y asistentes, 4 en pruebas. No auditados uno a uno |
| WARN | sudo-unjustified (17) | `enteza_venta_intercompania/models/` | Fuera del cambio, que según el encargo solo toca pruebas. No auditados uno a uno |
| WARN | sudo-unjustified (9) | `enteza_panel_eventos/models/sale_order.py:390`; pruebas de `enteza_factura_agrupada` (6) y `enteza_logistica` (2) | Aceptado (primera pasada) |

### Comprobaciones de la primera pasada

- **Portal (AC6): correcto por lectura.** Sin ACL de portal ni público en los modelos nuevos; lugar, tipo, resumen y
  avisos llevan `groups=base.group_user`.
- **Permisos y archivado (AC5): correcto por lectura.** `create` y `write` exigen responsable para archivar.
- **Borrado en uso (AC5): correcto por lectura.** Comprobación en todas las compañías y `ondelete='restrict'`.
- **Traspaso (AC17): correcto por lectura.** Grupo y compañías comprobados en el servidor; bloqueo y relectura del
  estado al aplicar y deshacer.
- **CSV y XSS.** Adjunto no público, celdas de fórmula neutralizadas, textos de usuario escapados.
- **Ampliaciones.** `write` rechaza por RPC cambiar los cinco datos propios.

### Comprobaciones de la segunda pasada

- **`sale_order_line.py`.** La corrección del disponible usa el mismo motor y solo escribe cifras calculadas.
- **`_prepare_merge_moves_distinct_fields`.** Solo añade un campo al criterio de unión de movimientos; no toca permisos.
- **`enteza_venta_intercompania/tests`.** Sin `sudo`, SQL, `commit`, credenciales ni llamadas externas.

### Uso de sudo

- **`_salidas_de_prestamo`.** Método privado, no invocable por RPC. Dominio fijo con producto, almacén y fecha; no
  acepta dominios del usuario. Solo devuelve un total, nunca movimientos. Mismo criterio que `_prestado_a_terceros`.
- **`_enteza_tipo_prestamo`.** Método privado. Se llega desde `action_aprobar`, que exige el responsable de préstamos, y
  desde el asistente de devolución, cuya ACL es solo de ese grupo. Limitado al almacén del préstamo, con valores del
  servidor.
- **Traspaso de lugares.** Escribe estado y firma tras comprobar permiso, bloqueo y estado. Restringe en vez de ampliar:
  permite que `write` rechace esos campos a cualquier usuario. No se propaga a lugares ni pedidos.

## Permission model reviewed
- groups: `base.group_user`, `sales_team.group_sale_salesman`, `sales_team.group_sale_manager`; en préstamos, los ya
  existentes `group_prestamo_usuario` y `group_prestamo_responsable`. Todos resuelven según el validador.
- ACL rows checked: 8 de la spec (each new model covered: yes, 5 de 5), sin nada más permisivo que `## Security`; más
  las 10 de `enteza_prestamo_intercompania`. Los cambios revisados no añaden modelos.
- record rules: ninguna en la spec, por decisión expresa (catálogo común). En préstamos, las dos multicompañía, que
  dejan ver el préstamo a prestamista y receptora.

## Unresolved questions
Ninguna bloqueante. Pendiente fuera de esta revisión:

- Ejecutar las pruebas en la instancia de pruebas con el código actual. La última ejecución registrada (entrada 3 del
  registro) terminó con fallos, entre ellos `test_ac6`, y es anterior a la ampliación de alcance.
- Comparar las ACL con la instancia cuando el módulo esté instalado.
- Decidir si se limita por servidor la escritura de `state` y `qty_approved` en los préstamos.
