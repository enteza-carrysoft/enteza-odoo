# Handoff — 010-congelacion-y-ampliaciones

**Summary:** Spec 010 aprobado (26 AC) y arquitectura aprobada; en WRITE_CODE sin código escrito. Pausa a petición del usuario.
**Final phase:** WRITE_CODE · **Verdict:** none · **Mode:** create
**Generated:** 2026-12-18T23:26:09.063Z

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

## Checkpoints (rollback targets)
- none

## Data journal
| Checkpoint | # | Op | Model | Status | Ids |
|---|---|---|---|---|---|
| - | - | - | - | - | - |

## Configuration in effect
autonomy=supervised · requireSpecForChanges=true · requireCheckpointBeforeMutation=true · securityReviewRequired=true · documentationPolicy=required · executeAllowlist=[]

## Next steps
- Lanzar odoo-developer para enteza_logistica 19.0.2.0.0 según architecture.md (decisiones del registro #4), con checkpoint previo
- No desplegar: igual que el 009, bloqueado hasta tener copia de pruebas
- Comprobar en la copia las 5 verificaciones previas de la arquitectura
- Spec 008: responder las 2 preguntas de la arquitectura 2.4 (duplicar pedido por plaza; Actualizar precios) y aprobarla
- Nada de esto está comiteado: specs/010, CLAUDE.md (restricción 6) y cambios de specs/008

Commits are never automatic: review and commit following the project's rules.
