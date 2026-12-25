# Handoff — 011-portal-pedidos-v3

**Summary:** Portal de pedidos 19.0.3.0.0 programado; sin instalar ni ejecutar en Odoo porque la máquina de pruebas no responde
**Final phase:** WRITE_CODE · **Verdict:** none · **Mode:** create
**Generated:** 2026-12-24T17:12:00.353Z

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
| AC27 | pending |
| AC28 | pending |
| AC29 | pending |
| AC30 | pending |
| AC31 | pending |
| AC32 | pending |

## Approvals
- READ_SPEC: mcp-elicitation at 2026-12-24T16:54:51.768Z
- ARCHITECTURE: mcp-elicitation at 2026-12-24T16:57:57.729Z

## Decisions, blockers and diagnoses
- **decision** (2026-12-24T16:53:15.216Z): 2026-12-24, usuario: «sí, apruebo el plan con las dos propuestas y la copia». D1: importes ocultos por defecto, con ajuste de compañía. D2: la firma del cliente confirma, solo sobre una propuesta enviada por el comercial. D3: pruebas en la instancia nueva que el usuario ha preparado en la máquina enteza19.enteza.es («con la misma base de datos»); producción sin tocar.
- **blocker** (2026-12-24T17:12:00.137Z): 2026-12-24: código 19.0.3.0.0 escrito. Controles estáticos sin errores, 6/6 pruebas node de servicios y 15/15 comprobaciones de la pantalla OWL con servidor simulado (jsdom, sin maquetación real). Las pruebas de Odoo NO se han ejecutado: enteza19.enteza.es no responde en 22, 443 ni 6722. Antes de instalar allí hay que identificar la instancia y comprobar que su base es una copia.

## Checkpoints (rollback targets)
- cp-my1t3a9s (active)

## Data journal
| Checkpoint | # | Op | Model | Status | Ids |
|---|---|---|---|---|---|
| - | - | - | - | - | - |

## Configuration in effect
autonomy=supervised · requireSpecForChanges=true · requireCheckpointBeforeMutation=true · securityReviewRequired=true · documentationPolicy=required · executeAllowlist=[]

## Next steps
- Recuperar el acceso a enteza19.enteza.es
- Identificar la instancia nueva y comprobar que su base de datos es una copia, no la de producción
- Instalar enteza_portal_pedidos y ejecutar sus pruebas de Odoo
- Revisar en pantalla escritorio y móvil de 390 px, backend y correos
- Pasar a VERIFY con informe de seguridad
- Commit y push cuando el usuario lo pida

Commits are never automatic: review and commit following the project's rules.
