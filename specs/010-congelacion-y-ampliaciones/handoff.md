# Handoff — 010-congelacion-y-ampliaciones

**Summary:** Spec 010: código completo en enteza_logistica 19.0.2.0.0 con controles estáticos en verde; sin comitear, sin instalar y con las pruebas sin ejecutar.
**Final phase:** WRITE_CODE · **Verdict:** none · **Mode:** create
**Generated:** 2026-12-19T19:04:38.529Z

> ⚠️ This run is NOT verified (phase WRITE_CODE). Do not present it as done.

## Acceptance criteria
| AC | Status |
|----|--------|
| AC1 | pending |
| AC2 | pending |
| AC3 | pending |
| AC4 | pending |
| AC5 | pending |
| AC6 | pending |
| AC7 | pending |
| AC8 | pending |
| AC9 | pending |
| AC10 | pending |
| AC11 | pending |
| AC12 | pending |
| AC13 | pending |
| AC14 | pending |
| AC15 | pending |
| AC16 | pending |
| AC17 | pending |
| AC18 | pending |
| AC19 | pending |
| AC20 | pending |
| AC21 | pending |
| AC22 | pending |
| AC23 | pending |
| AC24 | pending |
| AC25 | pending |
| AC26 | pending |

## Approvals
- READ_SPEC: mcp-elicitation at 2026-12-18T23:00:59.669Z
- ARCHITECTURE: mcp-elicitation at 2026-12-18T23:20:30.186Z

## Decisions, blockers and diagnoses
- **evidence** (2026-12-18T22:54:02.546Z): Community 19 leído LITERALMENTE (raw.githubusercontent.com/odoo/odoo/19.0, 2026-12-18). stock/models/stock_move.py: _key_assign_picking (l.1541) agrupa por (reference_ids, location_id, location_dest_id, picking_type_id), y añade partner solo si no hay referencias; _search_picking_for_assignation_domain (l.1550) busca albarán con reference_ids = las del movimiento, mismas ubicaciones y tipo, printe
- **decision** (2026-12-18T22:56:20.655Z): Respuestas del usuario 2026-12-18 a la revisión crítica: (1) albarán impreso: la ampliación entra en el mismo albarán aunque esté impreso, se marca «Ampliado: volver a imprimir» y se avisa en el historial; (2) la congelación dura hasta rental_return_date (después el pedido se puede corregir); (3) la fecha base es la anterior de event_date y la fecha local de rental_start_date; (4) no se puede canc
- **evidence** (2026-12-18T23:10:13.013Z): Lectura literal para la arquitectura del 010 (2026-12-19). Community 19 (copias en el scratchpad c19/so.py, stock_move.py y raw GitHub stock_picking.py/sale_stock stock.py): (a) sale_stock sale.order._action_cancel (so.py l.263-278) cancela ENTEROS self.picking_ids no hechos, y picking_ids es One2many por stock.picking.sale_id; (b) stock.picking.sale_id es un calculado almacenado = move_ids.sale_l
- **decision** (2026-12-18T23:19:07.283Z): Respuestas a las preguntas abiertas de la arquitectura (2026-12-19). Del usuario: (P3) los Responsables logísticos tendrán «Ventas: Todos los documentos» (configuración de usuarios, no código; va en el USAGE); (P1) volver a congelar pide motivo obligatorio, con el mismo asistente; (P2) la recogida de más unidades en un pedido congelado se permite (exención con marca sobre rental.order.wizard.line.
- **evidence** (2026-12-19T19:04:38.165Z): 2026-12-19 WRITE_CODE completo (sin comitear, sin instalar). Reutilizado lo de ayer (res_company +50, enteza_marcas). Nuevos: sale_order_congelacion.py (288 l.), sale_order_ampliacion.py, sale_order_line_congelacion.py, stock_picking.py, wizard rental_order_wizard.py y enteza_logistica_desbloqueo.py, vistas sale_order/stock_picking/desbloqueo, informes con filas de ampliación, 7 ficheros de prueba
- **decision** (2026-12-19T19:04:38.338Z): Implementación (orquestador, 2026-12-19): las marcas de exención son instancias de una subclase de str (no object) para que, si el contexto se serializa a JSON en una acción devuelta al cliente, no rompa la llamada. Sigue sin poder falsificarse: la comprobación es de identidad y por RPC llega un str normal (falla cerrada). La sustitución del término ('printed','=',False) se hace por ('printed','in

## Checkpoints (rollback targets)
- cp-mxtmfsy0 (active)

## Data journal
| Checkpoint | # | Op | Model | Status | Ids |
|---|---|---|---|---|---|
| - | - | - | - | - | - |

## Configuration in effect
autonomy=supervised · requireSpecForChanges=true · requireCheckpointBeforeMutation=true · securityReviewRequired=true · documentationPolicy=required · executeAllowlist=[]

## Next steps
- El usuario revisa y confirma el commit (solo ficheros de enteza_logistica del spec 010); el push se confirma aparte
- VERIFY bloqueado igual que el 009: hace falta una copia de pruebas para instalar, ejecutar las pruebas [T] y repetir a mano las [P]
- Antes de desplegar: las 5 verificaciones de la arquitectura (sobre todo que sale_renting 19 conserva _generate_delay_line y rental.order.wizard.line._apply, y la prueba de recogida test_recogida_nativa, que usa action_open_pickup de EE18)
- Configuración tras instalar: dar «Ventas: Todos los documentos» a los Responsables logísticos y activar la congelación por compañía (sale desactivada)
- Spec 008: aprobar la arquitectura 2.4

Commits are never automatic: review and commit following the project's rules.
