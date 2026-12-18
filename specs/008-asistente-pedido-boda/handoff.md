# Handoff — 008-asistente-pedido-boda

**Summary:** Spec 008 en ARCHITECTURE: revisión 2.4 escrita (menú, AC5 opción A, protección del cobro por plaza); pendiente de 2 respuestas del usuario y su aprobación.
**Final phase:** ARCHITECTURE · **Verdict:** none · **Mode:** create
**Generated:** 2026-12-18T23:26:09.448Z

> ⚠️ This run is NOT verified (phase ARCHITECTURE). Do not present it as done.

## Acceptance criteria
| AC | Status |
|----|--------|
| AC1 |  |
| AC2 |  |
| AC3 |  |
| AC4 |  |
| AC5 |  |
| AC6 |  |
| AC7 |  |
| AC8 |  |
| AC9 |  |
| AC10 |  |
| AC11 |  |
| AC12 |  |
| AC13 |  |
| AC14 |  |
| AC15 |  |
| AC16 |  |
| AC17 |  |
| AC18 |  |
| AC19 |  |
| AC20 |  |
| AC21 |  |
| AC22 |  |
| AC23 |  |
| AC24 |  |
| AC25 |  |
| AC26 |  |
| AC27 |  |
| AC28 |  |
| AC29 |  |

## Approvals
- READ_SPEC: mcp-elicitation at 2026-12-18T22:28:06.450Z

## Decisions, blockers and diagnoses
- **evidence** (2026-12-18T22:29:46.452Z): Comprobaciones de arquitectura (2026-12-18). (1) RPC enteza: el menú sale_renting.menu_rental_config (id 388) tiene group_ids=[53] (Ventas / Administrador): un comercial (51/52) NO lo ve → «Perfiles de cliente» se cuelga del menú raíz de Alquiler (378), como preveía la arquitectura. (2) Opción A de AC5 viable: en Community 19 web_name_search llama a name_search del modelo (addons/web/models/models
- **evidence** (2026-12-18T22:37:59.025Z): Arquitectura 2.4 (cambios 5, 18-12-2026). Fuentes leídas literalmente. (1) Community 19, sale/models/sale_order.py, _recompute_prices: _get_update_prices_lines() → invalidate pricelist_item_id → with_context(force_price_recomputation=True)._compute_price_unit() → lines.discount = 0.0 (asignación directa) → _compute_discount(). (2) sale_order_line.py: _compute_price_unit y _compute_discount depende

## Checkpoints (rollback targets)
- none

## Data journal
| Checkpoint | # | Op | Model | Status | Ids |
|---|---|---|---|---|---|
| - | - | - | - | - | - |

## Configuration in effect
autonomy=supervised · requireSpecForChanges=true · requireCheckpointBeforeMutation=true · securityReviewRequired=true · documentationPolicy=required · executeAllowlist=[]

## Next steps
- Preguntar al usuario: ¿la copia de un pedido por plaza pierde la protección (copy=False)?
- Preguntar: ¿le vale al comercial que Actualizar precios y los cambios de cantidad no toquen las líneas por plaza?
- Presentar la arquitectura 2.4 completa y pedir aprobación (advance WRITE_CODE)

Commits are never automatic: review and commit following the project's rules.
