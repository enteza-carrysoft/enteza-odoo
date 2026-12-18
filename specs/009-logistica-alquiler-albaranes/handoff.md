# Handoff — 009-logistica-alquiler-albaranes

**Summary:** enteza_logistica 19.0.1.0.0 escrito y verde en estático (seguridad APROBADA); bloqueado a la espera de copia de pruebas para ejecutar 22 AC.
**Final phase:** BLOCKED · **Verdict:** FAILED (2026-12-18T22:07:34.203Z) · **Mode:** create
**Generated:** 2026-12-18T22:08:49.939Z

> ⚠️ This run is NOT verified (phase BLOCKED). Do not present it as done.

## Acceptance criteria
| AC | Status |
|----|--------|
| AC1 | pass (security.xml: privilegio + 2 grupos, Responsable implica Puesto; ir.model.access.csv 6 filas = nave, lavado, 2 asistentes; reglas rule_nave_multicompania y rule_lavado_multicompania con company_id in company_ids; odoo_validate 0 ERROR 0 WARN) |
| AC2 | pending |
| AC3 | pending (parte [E] conforme: regla rule_lavado_almacen_puesto con user.enteza_warehouse_ids, _enteza_comprobar_almacenes en hoja_zona.py:17, consolidacion_evento.py:22, devolucion.py:14; parte [T] prueba escrita, no ejecutada: sin instancia: test_seguridad.py test_puesto_con_almacenes_asignados_solo_ve_los_suyos, test_puesto_sin_almacenes_ve_los_de_su_compania, test_responsable_con_almacenes_ve_todos_los_de_su_compania, test_usuario_de_otra_compania_no_lee_por_id, test_informes_exigen_grupo_y_almacen) |
| AC4 | currency sin resultados en todos los *.xml y en report/*.py; parte [T] prueba escrita, no ejecutada: sin instancia: test_informes.py test_vistas_sin_importes) |
| AC5 | pending |
| AC6 | pass (grep: 3 sudo en codigo: sale_order_line.py:85, enteza_logistica_lavado.py:121 y :144; el resto solo en tests/; las 3 llamadas a _enteza_escribir (l.166, 198/202, 240) van tras _enteza_comprobar_permiso (l.157, 181, 229); author_id=env.user.partner_id.id l.146; odoo_security_scan 0 hallazgos) |
| AC7 | pending |
| AC8 | pending |
| AC9 | pending |
| AC10 | pending |
| AC11 | pending |
| AC12 | pending |
| AC13 | pending (parte [E] conforme por lectura de product_product.py: OR en misma busqueda via _search, filtros state/is_rental/producto/ignored/warehouse, > y < (<= si from==to), rental_pivot_date devuelve super; parte [T] prueba escrita, no ejecutada: sin instancia: test_disponibilidad.py test_active_rental_lines_sin_duplicados_e_ignorando_linea, test_en_el_instante_exacto_ya_esta_libre, test_pivot_date_igual_que_el_nativo) |
| AC14 | pass (grep def: solo _get_rented_quantities (sale_order_line.py:97) y _get_active_rental_lines (product_product.py:7), ambos con super(); ningun def de _get_unavailable_qty/_compute_qty_at_date/_get_virtual_unavailable_qty_in_rent ni _inherit enteza.disponibilidad; serie: devuelve nativo en ambos) |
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
| AC25 | pass (grep en todo el modulo sin .pyc: ningun record de stock.*, ni group_rental_stock_picking en XML/security; no existen data/ ni migrations/; sin post_init_hook; depends = stock, stock_picking_batch, sale_stock_renting, rental_custom, enteza_prestamo_intercompania; las unicas apariciones estan en comentarios, readme y tests/test_instalacion/common) |
| AC26 | pending |

## Approvals
- READ_SPEC: mcp-elicitation at 2026-12-18T21:38:24.629Z
- ARCHITECTURE: mcp-elicitation at 2026-12-18T21:55:46.825Z

## Decisions, blockers and diagnoses
- **evidence** (2026-12-18T21:24:13.236Z): Leído el código Enterprise 18.0 (repo privado del cliente, clon disperso de sale_renting y sale_stock_renting en el scratchpad; NO es la 19, falta confirmar en enteza). Hallazgos: (1) Con albaranes activos, la devolución sale de rental_loc a warehouse.lot_stock_id: está fijado en _create_procurements y en la regla route_rental (picking_type = in_type_id). No hay ajuste para cambiar el destino. (2)
- **evidence** (2026-12-18T21:30:59.459Z): Verificado en Community 19.0 (addons/stock/models/product.py, raw GitHub, 2026-12-18): con warehouse_id en el contexto, _get_domain_locations usa warehouse.view_location_id, y _get_domain_locations_new incluye TODAS las descendientes por CTE recursiva sobre location_id, sin filtrar por usage. Consecuencia: una zona de lavado bajo el almacén (SEV/Retorno o SEV/Stock/Lavado) cuenta en qty_available 
- **decision** (2026-12-18T21:33:05.563Z): Decisión del usuario (2026-12-18): "la funcionalidad de alquiler en odoo 18 enterprise es la misma que la odoo 19, así que usa lo que necesites de odoo 18 dandolo como bueno para odoo 19". El código EE 18 de sale_renting y sale_stock_renting se toma como referencia válida para la 19. Excepción: los renombres generales de la 19 ya verificados en enteza (p. ej. sale.order.line.product_uom → product_
- **decision** (2026-12-18T21:53:46.492Z): Respuestas del usuario a las preguntas de arquitectura (2026-12-18). Q1: se exige el grupo Puesto de almacén para validar devoluciones de familias que retienen, sin sudo. Q3: las categorías las configura quien ya puede editarlas (no se amplía al Responsable). Q6: el Responsable no queda limitado por enteza_warehouse_ids, solo por compañía. Q5: dato nuevo del usuario: «la empresa stileum tiene la n
- **blocker** (2026-12-18T22:07:34.215Z): security-report REJECTED (AC3): rule_lavado_almacen_puesto usa user.enteza_warehouse_ids, que no invalida la caché de reglas al escribir res.users; quitar un almacén a un Puesto no se refleja en lista/pivote/read hasta vaciar caché. QA estático: AC1, AC6, AC14, AC25 pass; resto pending (sin instancia).
- **decision** (2026-12-18T22:07:54.594Z): FIX_LOOP intento 1: hallazgo de seguridad (caché de reglas con user.enteza_warehouse_ids). Arreglo en enteza_logistica/models/res_users.py: write() vacía la caché del registro (self.env.registry.clear_cache()) cuando cambia enteza_warehouse_ids. Verificado solo estáticamente; la prueba test_seguridad.py lo cubre pero no se ha ejecutado. Añadido a readme/USAGE.md el aviso LOW: un Puesto con almacen
- **blocker** (2026-12-18T22:08:44.125Z): Sin instancia de pruebas: enteza es producción y no hay copia. Estático verde (odoo_validate 0/0, odoo_security_scan 0/0, security-report APPROVED tras el arreglo de caché). AC1, AC6, AC14, AC25 pass; AC3, AC4, AC13 con parte estática conforme; 19 AC [T]/[P] con prueba escrita y no ejecutada. Se desbloquea al crear la copia aislada de Doodba y configurar el plugin contra ella.

## Checkpoints (rollback targets)
- cp-mxtj1yo8 (active)

## Data journal
| Checkpoint | # | Op | Model | Status | Ids |
|---|---|---|---|---|---|
| - | - | - | - | - | - |

## Configuration in effect
autonomy=supervised · requireSpecForChanges=true · requireCheckpointBeforeMutation=true · securityReviewRequired=true · documentationPolicy=required · executeAllowlist=[]

## Next steps
- Crear la copia aislada de enteza en Doodba (correo, cobros e integraciones desactivados) y configurarla en el plugin (odoo_setup scaffold + authorize).
- En la copia: confirmar por RPC stock_picking_batch instalado y rental_custom >= 19.0.1.21.0 (desplegar primero rental_custom).
- Instalar enteza_logistica en la copia y ejecutar tests/ (odoo_run_tests); cerrar AC3, AC4, AC13 y los 19 [T]/[P].
- Comprobaciones de seguridad en copia: test_seguridad.py:39-46 (caché de reglas), una sola búsqueda de líneas en _get_active_rental_lines de la 19, lectura de pedidos por el usuario de inventario.
- Spec funcional aparte: activar Transferencias de alquiler, entrega en 2 pasos, naves como sububicaciones y naves por defecto (Sevilla/Vimaple, Jerez/Stileum); regresión de Registrar/Facturar faltas con albaranes.
- Falta icon.png del módulo (aviso de documentación).
- Commit y push solo cuando el usuario lo pida (ficheros: enteza_logistica/ y specs/009-logistica-alquiler-albaranes/).

Commits are never automatic: review and commit following the project's rules.
