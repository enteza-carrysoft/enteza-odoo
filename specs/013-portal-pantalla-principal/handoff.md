# Handoff — 013-portal-pantalla-principal

**Summary:** 19.0.4.0.0 en la copia de pruebas: 118/118 en actualización e instalación limpia, seguridad APPROVED, 15/20 criterios en pass; falta comprobación en pantalla. Sin commit ni producción.
**Final phase:** VERIFY · **Verdict:** FAILED (2026-12-25T15:42:23.546Z) · **Mode:** create
**Generated:** 2026-12-25T15:54:54.946Z

> ⚠️ This run is NOT verified (phase VERIFY). Do not present it as done.

## Acceptance criteria
| AC | Status |
|----|--------|
| AC1 | pending (parte automática cubierta: test_cada_registro_en_una_sola_pestana y test_contadores_de_las_pestanas, 013_1544_upd y 013_1544_limpia2 0/0 de 118; falta solo [P]) |
| AC2 | pass (test_que_entra_en_pedidos, test_lo_ajeno_no_existe, test_cancelado_y_faltas_no_son_pedidos y test_contadores_de_las_pestanas, 013_1544 0/0 de 118; el pedido de otro contacto se prueba en la lista, y contador, detalle, Repetir y petición usan el mismo dominio por lectura del código) |
| AC3 | pending (parte automática cubierta: test_portada_y_repetir y test_no_hay_otros_botones, 013_1544 0/0 de 118; falta solo [P]) |
| AC4 | pass (test_detalle, test_detalle_de_un_pedido_nacido_en_el_portal, test_no_hay_otros_botones y test_resumen_de_una_confirmada_redirige, 013_1544 0/0 de 118) |
| AC5 | pass (test_lo_ajeno_no_existe, test_companero, test_companero_abre_y_edita y test_sin_portal_se_redirige, 013_1544 0/0 de 118; la redirección se prueba en las rutas de la spec 013, en las demás de solicitud se comprobó por lectura del código) |
| AC6 | pass (test_filtro_por_fecha y test_formulario_con_fecha_da_todos, 013_1544 0/0 de 118; probado en Solicitudes, el filtro de fecha es el mismo código en Pedidos) |
| AC7 | pass (test_periodo_y_orden en ambas pestañas y test_hoy_es_el_de_espana, 013_1544 0/0 de 118) |
| AC8 | pass (test_filtro_de_estado_y_cambio, 013_1544 0/0 de 118; la combinación con «En revisión» no tiene aserción propia, sí con «Enviada») |
| AC9 | pass (test_pendiente_de_mi, 013_1544 0/0 de 118) |
| AC10 | pass (test_buscador, 013_1544 0/0 de 118) |
| AC11 | pending (parte automática cubierta: test_paginas_y_filtros y test_paginas_con_filtros_combinados, 013_1544 0/0 de 118; falta solo [P]: «Atrás» y recargar) |
| AC12 | pass (test_quien_admite_un_cambio, test_texto, test_pedir_un_cambio, test_sin_formulario_cuando_no_toca, test_cancelada_no_admite_cambios, test_cinco_mil_caracteres, test_aviso_de_plazo_en_la_pagina y test_pedir_cambios, 013_1544 0/0 de 118) |
| AC13 | pass (test_quien_admite_un_cambio, test_sin_formulario_cuando_no_toca, test_rechazo_sin_cambio_no_deja_mensaje, test_dialogo_rechazado_en_un_pedido, test_escribir_no_marca_y_en_pedido_no_existe y test_destinatario, 013_1544 0/0 de 118; el caso sin fecha se prueba en el modelo) |
| AC14 | pass (test_aviso_de_plazo y test_aviso_de_plazo_en_la_pagina, 013_1544 0/0 de 118) |
| AC15 | pass (test_peticion, 013_1544 0/0 de 118; del correo comprueba 2 envíos y ninguno al cliente, no afirma que el destinatario sea el comercial) |
| AC16 | pass (test_destinatario, 013_1544 0/0 de 118) |
| AC17 | pending (parte automática cubierta: test_atender, test_asistente_con_una_peticion_mas_nueva, test_que_quita_la_marca y test_filtro_cambio_solicitado_de_la_lista, 013_1544 0/0 de 118; falta solo [P]) |
| AC18 | pass (test_el_texto_es_literal, test_pedir_un_cambio, test_lo_interno_no_llega_al_cliente y test_detalle, 013_1544 0/0 de 118; en el pedido lo interno queda fuera por el filtro de subtipo, probado con un comentario normal) |
| AC19 | pending (no comprobado en pantalla) |
| AC20 | pass (013_1527: actualización desde 19.0.3.0.0, versión confirmada por consulta a la BD según el orquestador, con una aserción fallida corregida después; 013_1544_upd: -u 0/0 de 118; 013_1544_limpia2: instalación en clon sin el módulo 0/0 de 118) |

## Approvals
- READ_SPEC: mcp-elicitation at 2026-12-25T15:12:49.302Z
- ARCHITECTURE: mcp-elicitation at 2026-12-25T15:19:27.971Z

## Decisions, blockers and diagnoses
- **evidence** (2026-12-25T15:26:53.182Z): WRITE_CODE 013 terminado en enteza_portal_pedidos 19.0.4.0.0: estaticos en verde (validar_modulo, validar_vistas, odoo_validate 0/0, security_scan 0 ERROR). Nada ejecutado en ninguna instancia (ni instalacion ni pruebas). Pruebas nuevas: test_portada.py, test_cambios.py, test_portada_http.py. Pendiente en la copia: comprobar que no hay solicitudes closed en borrador anteriores, actualizar desde 19
- **blocker** (2026-12-25T15:30:36.156Z): Copia de pruebas 2026-12-25: 103/104 (log 013_1527.log), falla test_lo_ajeno_no_existe por aserción mal escrita (mapped devuelve [False,False,False]). Seguridad REJECTED: S1 la conversación de la solicitud puede mostrar el total con «Mostrar importes» apagado; S3 /my/solicitud/nueva crea por GET.
- **blocker** (2026-12-25T15:37:01.895Z): 105/105 pruebas y seguridad APPROVED, pero N1 (cliente sin correo de propuesta/devolución con importes y correos apagados, rompe AC23 de spec 011) y N2 (comercial sin aviso de mensajes en solicitud devuelta).
- **blocker** (2026-12-25T15:42:23.550Z): 106/106 sin fallos, pero QA deja sin cubrir AC1-AC5, AC11-AC14 y AC17 (faltan aserciones), AC19 pendiente en pantalla y AC20 sin evidencia de instalación limpia.
- **diagnosis** (2026-12-25T15:43:12.319Z): ## Root cause No es un fallo de diseño: se cerraba la verificación con «0 fallos» sin revisar cada fila del test-plan (AC1-5, 11-14 y 17 sin aserciones). Intentos previos: aserción mal escrita + S1/S3; efectos secundarios N1/N2 del arreglo de S1; cobertura incompleta. AC14 no es un defecto; falta la prueba. Defecto probable AC4/AC13: _enteza_portal_post_dialogo (controllers/portal.py) pinta el res
- **evidence** (2026-12-25T15:44:31.813Z): FIX_LOOP 013: añadidas pruebas para AC1-AC5, AC11-AC14 y AC17 (nuevo tests/test_portada_paginas.py y una en test_cambios.py; PortalHttpMixin en common.py). Corregido controllers/portal.py: /mensaje, /aceptar o /cambios rechazados en un pedido confirmado pintan el detalle del pedido, no el resumen con «Escribir». AC14 no era bug. Estáticos en verde; pruebas nuevas SIN ejecutar.

## Checkpoints (rollback targets)
- cp-my34z93f (active)

## Data journal
| Checkpoint | # | Op | Model | Status | Ids |
|---|---|---|---|---|---|
| - | - | - | - | - | - |

## Configuration in effect
autonomy=supervised · requireSpecForChanges=true · requireCheckpointBeforeMutation=true · securityReviewRequired=true · documentationPolicy=required · executeAllowlist=[]

## Next steps
- El usuario comprueba en pantalla AC1, AC3, AC11, AC17 y AC19 en enteza19.enteza.es
- El usuario decide si el correo nativo de un mensaje manual del comercial puede llevar el total con importes apagados
- Con las 20 filas en pass, sdd_phase succeed
- Commit y push cuando el usuario lo pida (incluye la 011 sin comitear)
- Antes de abrir el portal, poner comercial por defecto en Vimaple y Stileum
- En la copia quedan la base enteza_pruebas_pre_013 y ~/copias_013

Commits are never automatic: review and commit following the project's rules.
