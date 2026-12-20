# Test plan — 008 Asistente de pedido de alquiler para bodas

Cada criterio de aceptación de `spec.md` tiene aquí su prueba. Hay tres niveles:

| Nivel | Dónde | Quién | Estado posible |
|---|---|---|---|
| **A** Automática | `enteza_asistente_boda/tests/` (`TransactionCase`, `tagged('post_install', '-at_install')`) | El agente la escribe | Pasa / no pasa, **ejecutada en la copia de pruebas** (`-i enteza_asistente_boda --test-enable --test-tags /enteza_asistente_boda`) |
| **E** Estática | `validar_modulo.py`, `validar_vistas.py`, `py_compile`, revisión de código | El agente | Pasa / no pasa |
| **P** En pantalla | **Copia de pruebas** (`enteza_pruebas`), presupuesto **en borrador** de prueba, con confirmación previa del usuario | El usuario o un comercial, guiado | Pasa / no pasa, con captura o id del pedido |

Decisión del 20-12-2026 (registro #4): D6 y D7 se hacen en la copia de pruebas, no en producción.
Donde este documento dice «`enteza`», «producción» o «no ejecutada» para los niveles A y P, léase la
copia. Producción llega solo al final, con todo en verde y con confirmación aparte.

Ninguna prueba P se lanza sin que el usuario lo autorice en ese momento. Los presupuestos de prueba
se crean en borrador, no se confirman y se borran al terminar.

## Resumen por criterio

Índice de la sección «Criterios, prueba a prueba», que es donde está qué comprueba cada prueba.
Las pruebas en pantalla (P-xx) se hacen en la copia de pruebas.

| AC | Scenario | Layer (static/server/rpc/ui/tests/manual) | Status |
|----|----------|--------------------------------------------|--------|
| AC1 | `test_flujo.test_boton_visible_solo_borrador_alquiler`; `test_anadir.test_anadir_rechaza_pedido_confirmado` · en pantalla en la copia: P-01 (detalle en «Criterios, prueba a prueba») | tests + manual | pending |
| AC2 | `test_flujo.test_plazas_obligatorias`; `test_flujo.test_plazas_iniciales`; `test_anadir.test_guarda_place_number`; `test_flujo.test_plazas_iniciales_suma_varias`; `test_flujo.test_p1_valida_fechas_y_almacen` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC2b | `test_flujo.test_reabrir_relee_p1_del_pedido`; `test_anadir.test_cabecera_solo_lo_cambiado` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC3 | `test_flujo.test_pasos_activos_segun_momentos` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC4 | `test_flujo.test_cojin_solo_compatibles`; `test_flujo.test_sin_cojin_se_respeta` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC5 | `test_medidas.*`; `test_flujo.test_manteles_por_medida_y_color`; `test_flujo.test_manteles_ordenados_por_uso`; `test_flujo.test_que_es_mantel_y_servilleta`; `test_flujo.test_color_palabra_completa` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC6 | `test_flujo.test_opciones_solo_material_de_alquiler`; `test_calculo.test_regla_con_articulo_archivado` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC7 | `test_flujo.test_cambiar_silla_borra_cojin`; `test_flujo.test_atras_conserva_respuestas`; `test_flujo.test_dependencias_lista_cerrada` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC8 | `test_calculo.test_bases`; `test_calculo.test_margen_solo_en_reglas_marcadas`; `test_calculo.test_orden_duracion_margen_suma_redondeo`; `test_calculo.test_pieza_reserva_y_omitida` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC8b | `test_calculo.test_mesas_mixtas_presidencial_y_extras`; `test_calculo.test_coctel` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC9 | `test_calculo.test_redondeo_envase`; `test_calculo.test_redondeo_sin_ruido_float` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC10 | `test_calculo.test_ejemplo_200_plazas` (detalle en «Caso de referencia AC10») | tests | pending |
| AC11 | `test_calculo.test_partir_de_boda_anterior`; `test_calculo.test_boda_anterior_excluye_faltas`; `test_calculo.test_boda_anterior_misma_compania_y_10`; `test_calculo.test_boda_anterior_sin_margen_y_omitidos`; `test_calculo.test_boda_anterior_plazas_y_momentos`; `test_seguridad.test_historico_de_otro_comercial` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC12 | `test_calculo.test_configuracion_manda` · estática: Revisión (detalle en «Criterios, prueba a prueba») | tests + static | pending |
| AC13 | `test_calculo.test_resumen_agrupa_y_consulta`; `test_calculo.test_disponibilidad_real`; `test_calculo.test_disponibilidad_suma_momentos_y_sin_control` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC14 | `test_calculo.test_falta_no_bloquea` · en pantalla en la copia: P-04 (detalle en «Criterios, prueba a prueba») | tests + manual | pending |
| AC15 | `test_calculo.test_editar_resumen`; `test_calculo.test_resumen_anadir_linea_y_naranja` · en pantalla en la copia: P-04 (detalle en «Criterios, prueba a prueba») | tests + manual | pending |
| AC16 | `test_anadir.test_secciones_y_lineas_de_alquiler`; `test_anadir.test_todo_o_nada`; `test_anadir.test_mismo_articulo_dos_secciones` · en pantalla en la copia: P-02 (detalle en «Criterios, prueba a prueba») | tests + manual | pending |
| AC17 | `test_anadir.test_cobro_por_plaza`; `test_anadir.test_cobro_por_plaza_actualiza_linea_existente`; `test_anadir.test_precio_sugerido`; `test_anadir.test_varias_lineas_plaza_para`; `test_anadir.test_descuento_en_manuales_sumadas`; `test_anadir.test_precio_de_la_empresa_cliente`; `test_anadir.test_otra_moneda_no_cobra_por_plaza`; `test_cobro_plaza.test_marca_solo_en_lineas_permitidas`; `test_cobro_plaza.test_3542_queda_como_precio_manual`; `test_cobro_plaza.test_comprobacion_revierte` · en pantalla en la copia: P-03b (detalle en «Criterios, prueba a prueba») | tests + manual | pending |
| AC17b | `test_cobro_plaza.test_dias_facturables_ida_y_vuelta`; `test_cobro_plaza.test_cambiar_fecha_devolucion`; `test_cobro_plaza.test_actualizar_precios_alquiler_y_tarifa`; `test_cobro_plaza.test_cambiar_cantidades` · en pantalla en la copia: P-03, bloqueante (detalle en «Criterios, prueba a prueba») | tests + manual | pending |
| AC18 | `test_multicompania.test_precio_plaza_por_compania`; `test_anadir.test_comercial_no_cambia_precio_acordado`; `test_anadir.test_comercial_ve_precio_en_asistente` · estática: Revisión de vista (detalle en «Criterios, prueba a prueba») | tests + static | pending |
| AC19 | `test_cobro_plaza.test_control_sin_marca_recalcula`; `test_anadir.test_cobro_por_articulo_no_toca_precios`; `test_anadir.test_por_articulo_avisa_linea_plaza`; `test_anadir.test_cambio_plaza_a_articulo` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC20 | `test_anadir.test_no_duplica_linea_manual`; `test_anadir.test_aviso_lineas_propias_modificadas`; `test_anadir.test_manual_en_dos_momentos`; `test_anadir.test_repetir_sustituye_lo_propio` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC21 | `test_anadir.test_chatter_y_reapertura` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC22 | `test_seguridad.test_comercial_lee_responsable_escribe` · en pantalla en la copia: P-05 (detalle en «Criterios, prueba a prueba») | tests + manual | pending |
| AC23 | `test_semilla.test_hook_idempotente`; `test_semilla.test_hook_no_escribe_fuera`; `test_semilla.test_hook_tolera_codigos_ausentes` · en la copia: instalación D6 y configuración sembrada en las dos compañías (detalle en «Criterios, prueba a prueba») | tests + manual | pending |
| AC24 | `test_multicompania.test_usuario_b_sin_sudo` · estática: E-03 (detalle en «Criterios, prueba a prueba») | tests + static | pending |
| AC24b | `test_multicompania.test_dos_companias_activas` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC24c | `test_seguridad.test_asistente_solo_pedidos_propios` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC25 | `test_perfil.test_tipo_archivado_no_se_hereda`; `test_perfil.test_resolucion_tres_niveles`; `test_perfil.test_constraints_niveles`; `test_perfil.test_asignacion_por_compania` · estática: Revisión de vista (detalle en «Criterios, prueba a prueba») | tests + static | pending |
| AC26 | `test_perfil.test_cobro_del_perfil_manda`; `test_perfil.test_servilleta_del_perfil_manda`; `test_perfil.test_sin_cojin_y_sin_mantel`; `test_perfil.test_identidad_y_reinclusion`; `test_perfil.test_reglas_modificar_excluir_anadir`; `test_perfil.test_elecciones_por_defecto` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC27 | `test_perfil.test_reabrir_conserva_perfil`; `test_perfil.test_regla_de_otra_compania_se_omite`; `test_perfil.test_traza_sobrevive`; `test_perfil.test_eleccion_invalida_se_omite`; `test_perfil.test_cambiar_perfil_avisa`; `test_perfil.test_boda_anterior_ignora_perfil`; `test_perfil.test_chatter_dice_perfil` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC28 | `test_perfil.test_ejemplo_200_plazas_con_perfil` (detalle en «Criterios, prueba a prueba») | tests | pending |
| AC29 | `test_perfil.test_comercial_no_edita_tipo_ni_comun`; `test_perfil.test_regla_general_referenciada_no_se_borra`; `test_perfil.test_comercial_edita_no_borra`; `test_perfil.test_trazabilidad`; `test_perfil.test_perfil_archivado`; `test_semilla.test_hook_no_crea_perfiles` · en pantalla en la copia: P-09 (detalle en «Criterios, prueba a prueba») | tests + manual | pending |

## Datos de prueba de las pruebas automáticas

Las pruebas **no dependen del catálogo de producción**: crean sus propios artículos, como hacen
los tests de `enteza_prestamo_intercompania` (`tests/test_disponibilidad.py:35-110`).

`tests/common.py` → clase `AsistenteBodaCase(TransactionCase)` con `setUpClass`:

| Registro | Valores |
|---|---|
| Compañía A | `self.env.company` con su almacén `wh_a` |
| Compañía B | `res.company` nueva «Stileum Test» con su almacén `wh_b` |
| UdM envase | `uom.uom` «Caja 25» con `relative_uom_id = uom_unit`, `relative_factor = 25` (mismo patrón que los tests de `rental_custom` de la spec 005) |
| Mesa 180Ø | `product.product` `rent_ok`, `type='consu'`, `is_storable`, código `T2552` |
| Muletón | `T4008` |
| Silla bambú, Silla colonial | `T4181`, `T4508` |
| Cojín bambú | `T4608` |
| Manteles | «MANTEL BEIGE 3,60X3,60 PARIS» (`T4039`), «MANTEL GRIS 360X360 ESTEPA» (`T4607`), «MANTEL BEIGE 121X61 PUNTO GORDO» (`T3986`) |
| Servilletas | «SERVILLETA BEIGE 60X60 LINO NAVAL» (`T4355`), «SERVILLETA GRIS ESTEPA» (`T2630`) |
| Plato 27Ø | `T4457` sin envase |
| Copa 44 cl | `T3860` con `uom_ids = [Caja 25]` |
| Vaso maceta | `T2626` con `uom_ids = [Caja 25]` |
| Precio por plaza | `T3542`, `type='service'`, `rent_ok` |
| Configuración | Formato 180Ø (10 comensales, medidas 360X360 ×1, muletón T4008), silla bambú con cojín T4608, silla colonial sin cojín, colección «Monasterio test» (llano T4457), «Ducado test» (tinto T3860), regla barra T2626 4,65 plaza sin margen con duración, reglas llano (plato, margen) y copa_tinto (plaza, margen), ajustes de A y de B |
| Cliente | `res.partner` «Catering Test» con `enteza_precio_plaza` = 16,50 en A y 12,00 en B |
| Pedido | `sale.order.with_context(in_rental_app=True).create(...)` en A, borrador, `is_rental_order=True`, `rental_start_date` = evento − 1, `rental_return_date` = evento + 1, `event_date` = hoy + 60 |

Las pruebas que necesitan existencias las cargan con `stock.quant` + `action_apply_inventory()`.

## Criterios, prueba a prueba

### Entrada

| AC | Nivel | Prueba | Comprueba |
|---|---|---|---|
| AC1 | A | `test_flujo.test_boton_visible_solo_borrador_alquiler` | `enteza_boda_visible` True en borrador y en enviado; False en confirmado, cancelado, de faltas (`rental_order_id` puesto) y en una venta normal (`is_rental_order=False`) |
| AC1 | A | `test_anadir.test_anadir_rechaza_pedido_confirmado` | Confirmar el pedido con el asistente abierto: `action_anadir` lanza `UserError` y no crea líneas |
| AC1 | P | P-01 | El botón se ve en un presupuesto de alquiler de cada compañía y no en uno confirmado |
| AC2 | A | `test_flujo.test_plazas_obligatorias` | `action_siguiente` en P1 con `plazas = 0` lanza `UserError`; con 200 avanza a P2 |
| AC2 | A | `test_flujo.test_plazas_iniciales` | Sin `place_number` y con una línea T3542 de 180: el asistente abre con 180. Con `place_number = 150`: abre con 150 |
| AC2 | A | `test_anadir.test_guarda_place_number` | Tras `action_anadir`, `order.place_number == plazas` |
| AC2 | A | `test_flujo.test_plazas_iniciales_suma_varias` | Dos líneas T3542 de 100 y 80: el asistente abre con 180 |
| AC2 | A | `test_flujo.test_p1_valida_fechas_y_almacen` | Sin fecha de fin, con inicio ≥ fin o con el almacén de la otra compañía: `UserError` |
| AC2b | A | `test_flujo.test_reabrir_relee_p1_del_pedido` | Primera pasada con fecha de fin D1. Se cambia a mano el pedido a D2. Al reabrir, el asistente muestra D2 y «Añadir» sin tocar P1 no vuelve a escribir D1 |
| AC2b | A | `test_anadir.test_cabecera_solo_lo_cambiado` | Sin cambios en P1: solo cambia `place_number`. Con la fecha de fin cambiada: el pedido la tiene **antes** de crear las líneas, y el mensaje del chatter contiene el valor anterior y el nuevo |

### Preguntas encadenadas

| AC | Nivel | Prueba | Comprueba |
|---|---|---|---|
| AC3 | A | `test_flujo.test_pasos_activos_segun_momentos` | Con solo banquete marcado, `_pasos_activos()` = p1, p2, p3, p5…(subpasos), p9, resumen; sin p4, p6, p7, p8 |
| AC4 | A | `test_flujo.test_cojin_solo_compatibles` | `cojin_dominio_ids` con silla bambú = {T4608}; con silla colonial = vacío y el paso P5.3 no está en `_pasos_activos()` |
| AC5 | A | `test_medidas.*` | Ver «Pruebas de `tools/medidas.py`» |
| AC5 | A | `test_flujo.test_manteles_por_medida_y_color` | En la fila 180Ø, `mantel_dominio_ids` = {T4039, T4607} (no T3986). Con `color_filtro = 'GRIS'`: {T4607} |
| AC5 | A | `test_flujo.test_manteles_ordenados_por_uso` | Con 3 pedidos confirmados que llevan T4607 y 1 que lleva T4039: `name_search('', domain, 'ilike', 8)` (firma de la 19, sin `args`) con el contexto de orden devuelve T4607 primero. Con 12 manteles candidatos, `limit=8` y el más usado creado el último (id mayor): sale el primero. Con `name='MANTEL'` se mantiene el orden. Sin el contexto, el resultado es el de `super()` |
| AC5 | A | `test_flujo.test_que_es_mantel_y_servilleta` | «MULETON 180Ø» y «FUNDA 200X200» no salen como manteles. «SERVILLETA APERITIVO …» y una de 25X25 no salen como servilletas |
| AC4 | A | `test_flujo.test_sin_cojin_se_respeta` | Silla bambú, se elige «sin cojín», se va atrás y adelante por P5.2: `cojin_id` sigue vacío. Se cambia la silla: se propone el primer compatible |
| AC5 | A | `test_flujo.test_color_palabra_completa` | Con el filtro `'blanca'`, aparece «MANTEL BLANCO …» y no aparece «MANTEL BLANCOS…» ni «… BLANQUECINO» |
| AC6 | A | `test_flujo.test_opciones_solo_material_de_alquiler` | Un mantel archivado, uno sin `rent_ok`, un servicio y uno con UdM distinta de Unidades no aparecen en ningún dominio |
| AC6 | A | `test_calculo.test_regla_con_articulo_archivado` | Se archiva el artículo de una regla: la propuesta no lo incluye y `notas_calculo` lo menciona |
| AC7 | A | `test_flujo.test_cambiar_silla_borra_cojin` | Silla bambú + cojín T4608 → cambiar a colonial: `cojin_id` vacío |
| AC7 | A | `test_flujo.test_atras_conserva_respuestas` | P5 → `action_atras` ×2 → `action_siguiente` ×2: las respuestas siguen igual |
| AC7 | A | `test_flujo.test_dependencias_lista_cerrada` | Una prueba por fila de la tabla de AC7: cambiar plazas con una fila (la fila se ajusta) y con dos (P5.1 lo bloquea); formato (comensales, mantel y muletón); mantel de la primera fila (servilleta); momentos (se conservan las respuestas); origen (cambia el recorrido) |

### Cálculo

| AC | Nivel | Prueba | Comprueba |
|---|---|---|---|
| AC8 | A | `test_calculo.test_bases` | `_cantidad`: plaza 200 × 0,166 = 33,2; plato 2 × 200 × 1 = 400; cada_n ⌈200 ÷ 21⌉ = 10; camarero 20 × 1,07 = 21,4; fija 3 = 3 |
| AC8 | A | `test_calculo.test_margen_solo_en_reglas_marcadas` | Margen 10: regla con `aplica_margen` 200 → 220; sin él, 200 |
| AC8 | A | `test_calculo.test_orden_duracion_margen_suma_redondeo` | Regla de barra con factor 0,62, duración larga 1,3 y margen 10 % sin marcar: 200 × 0,62 × 1,3 = 161,2. Dos reglas del mismo artículo y momento se suman antes de redondear |
| AC8 | A | `test_calculo.test_pieza_reserva_y_omitida` | Colección sin `taza_cafe`: se usa la reserva. Sin reserva: se omite y queda en `notas_calculo` |
| AC8b | A | `test_calculo.test_mesas_mixtas_presidencial_y_extras` | Dos filas: 180Ø con 190 plazas (19 mesas) y presidencial 183X76 con 10 de 10 (1 mesa, mantel 360X360 × 1,5 → 1,5 → 2). Tablero vintage de 80 plazas a 8: 10 tableros y 40 patas. Las plazas de las filas no suman las del asistente: `UserError` en P5.1 |
| AC8b | A | `test_calculo.test_coctel` | Cóctel con 200 plazas: 10 mesas altas (cada 21), 11 veladores (cada 19) con sus manteles, y 200 servilletas de aperitivo |
| AC9 | A | `test_calculo.test_redondeo_envase` | Con envase 25: 930 → 950; 220 → 225; 225 → 225; 0,5 → 25. Sin envase: 33,2 → 34; 220 → 220 |
| AC9 | A | `test_calculo.test_redondeo_sin_ruido_float` | 220,00000001 con envase 25 → 225, no 250; 25 × 9 = 225 exacto → 225 (usar `float_round`/`float_compare`, nunca `math.ceil` a pelo sobre floats) |
| **AC10** | A | `test_calculo.test_ejemplo_200_plazas` | **Ver «Caso de referencia AC10»** |
| AC11 | A | `test_calculo.test_partir_de_boda_anterior` | Pedido anterior de 100 plazas con 100 platos T4457, 50 copas T3860, una línea T3542 y una sección. Nuevo de 200 plazas: platos 200, copas 100 (ya múltiplo de 25); no copia la T3542 ni la sección |
| AC11 | A | `test_calculo.test_boda_anterior_excluye_faltas` | Un pedido de faltas del cliente (`rental_order_id`) no aparece en el dominio de `pedido_anterior_id` |
| AC11 | A | `test_calculo.test_boda_anterior_misma_compania_y_10` | 12 pedidos del cliente en A y 1 en B: se ofrecen los 10 más recientes de A y ninguno de B |
| AC11 | A | `test_calculo.test_boda_anterior_sin_margen_y_omitidos` | Con margen 10 marcado, las cantidades escaladas no llevan margen. Una línea de un artículo archivado se omite y se anota |
| AC11 | A | `test_calculo.test_boda_anterior_plazas_y_momentos` | Pedido anterior sin `place_number` y con dos T3542 de 60 y 40: plazas de entonces = 100. Una línea bajo la sección «Cóctel» va al cóctel; una sin sección, al banquete |
| AC11 | A | `test_seguridad.test_historico_de_otro_comercial` | Un comercial con «solo mis documentos» ve en la lista el pedido anterior del cliente que llevó otro comercial y su precio por plaza (decisión 13), pero sigue sin poder abrir ese pedido |
| AC12 | A | `test_calculo.test_configuracion_manda` | Cambiar los comensales del formato a 8 → 200 plazas dan 25 mesas sin tocar código |
| AC12 | E | Revisión | `grep` de números mágicos en `asistente_calculo.py`: ningún factor del negocio fijado en el código |

### Resumen

| AC | Nivel | Prueba | Comprueba |
|---|---|---|---|
| AC13 | A | `test_calculo.test_resumen_agrupa_y_consulta` | `action_calcular` llama **una vez** a `consultar` (se parchea con `patch.object` y se cuentan las llamadas) y rellena `disponible`, `prestable` y `falta` |
| AC13 | A | `test_calculo.test_disponibilidad_real` | Con 100 platos en `wh_a` y 440 propuestos: `disponible = 100`, `falta = 340` |
| AC14 | A | `test_calculo.test_falta_no_bloquea` | Con falta, `estado = 'falta'` y `action_anadir` sí crea las líneas |
| AC14 | P | P-04 | La línea con falta sale en rojo con la falta y lo prestable de la otra sociedad |
| AC15 | A | `test_calculo.test_editar_resumen` | Cambiar cantidad, cambiar artículo (dominio = misma categoría) y borrar una línea: `action_anadir` respeta los cambios |
| AC13 | A | `test_calculo.test_disponibilidad_suma_momentos_y_sin_control` | Mantel 360X360 en cóctel (10) y en banquete (20): `consultar` recibe 30 para ese artículo. Un artículo no almacenable sale con `sin_control` y sin rojo. Las fechas y el almacén que se pasan son los de P1, no los del pedido |
| AC15 | A | `test_calculo.test_resumen_anadir_linea_y_naranja` | Una línea añadida a mano en el resumen se crea en el pedido. Una cantidad editada a 220 con envase de 25 no se redondea y queda marcada como no múltiplo |
| AC15 | P | P-04 | «Recalcular disponibilidad» actualiza la fila editada |

### Añadir al pedido

| AC | Nivel | Prueba | Comprueba |
|---|---|---|---|
| AC16 | A | `test_anadir.test_secciones_y_lineas_de_alquiler` | Una sección por momento con líneas (`display_type='line_section'`, nombre «Banquete»…), líneas con `is_rental=True`, `enteza_boda_asistente_id` puesto, `start_date`/`return_date` = los del pedido, y el pedido sigue en `draft` |
| AC16 | P | P-02 | En pantalla, las líneas salen como líneas de alquiler con el periodo del pedido (R2) |
| AC17 | A | `test_anadir.test_cobro_por_plaza` | Material creado con `discount = 100`; **una** línea T3542 con `product_uom_qty = 200` y `price_unit = 16,50`; `amount_untaxed == 3300` |
| AC17 | A | `test_anadir.test_cobro_por_plaza_actualiza_linea_existente` | Con una T3542 previa a 15 € × 150: queda una sola, 16,50 € × 200 |
| AC17 | A | `test_anadir.test_precio_sugerido` | Cliente sin precio acordado y con un pedido confirmado anterior con T3542 a 13,35: el asistente propone 13,35. Sin ninguno: 0 y `_validar_paso` de P2 obliga a escribir uno > 0 |
| AC16 | A | `test_anadir.test_todo_o_nada` | Se fuerza un error en la creación de la línea [3542] (`patch`): el pedido queda exactamente como estaba (mismas líneas, mismos campos de cabecera) |
| AC16 | A | `test_anadir.test_mismo_articulo_dos_secciones` | Mantel 360X360 en cóctel y en banquete: dos líneas, una en cada sección |
| AC17 | A | `test_anadir.test_varias_lineas_plaza_para` | Pedido con dos líneas T3542: `action_anadir` lanza `UserError` y no cambia nada |
| AC17 | A | `test_anadir.test_descuento_en_manuales_sumadas` | Por plaza: línea manual con `sumar` → `discount = 100`; con `dejar` → descuento intacto |
| AC17 | A | `test_anadir.test_precio_de_la_empresa_cliente` | Pedido a nombre de un contacto hijo del catering: se propone el precio acordado de la empresa |
| AC17 | A | `test_anadir.test_otra_moneda_no_cobra_por_plaza` | Tarifa en USD en un pedido de A (EUR): `UserError` al añadir con cobro por plaza |
| AC17b | A | `test_cobro_plaza.test_dias_facturables_ida_y_vuelta` | Tras una pasada por plaza (caso AC10): `order.write({'rental_billable_days': 1.5})` y luego `1.0`, y lo mismo con `Form(order)` (onchange). La T3542 sigue a 16,50 y todo el material con `discount = 100`; `amount_untaxed == 3300` |
| AC17b | A | `test_cobro_plaza.test_cambiar_fecha_devolucion` | Se cambia `rental_return_date` con `Form(order)` y se guarda: T3542 a 16,50 y material al 100 % |
| AC17b | A | `test_cobro_plaza.test_actualizar_precios_alquiler_y_tarifa` | `action_update_rental_prices()` y `action_update_prices()`: T3542 a 16,50 y material al 100 %. El `price_unit` del material sí sigue a la tarifa |
| AC17b | A | `test_cobro_plaza.test_cambiar_cantidades` | Con `sale.group_discount_per_so_line` activo: cambiar la cantidad de una línea de material la deja al 100 %; cambiar la cantidad de la T3542 deja el precio en 16,50 |
| AC17 | A | `test_cobro_plaza.test_marca_solo_en_lineas_permitidas` | Por plaza: `enteza_boda_cobro = 'material'` en el material creado y en la manual con `sumar`; `'plaza'` en la T3542; ninguna marca en la manual con `dejar`. Por artículo: ninguna línea con marca |
| AC17 | A | `test_cobro_plaza.test_3542_queda_como_precio_manual` | Tras añadir, en la T3542 `technical_price_unit != price_unit`, como las de producción |
| AC17 | A | `test_cobro_plaza.test_comprobacion_revierte` | Se parchea la creación para que una línea de material quede con `discount = 0`: `action_anadir` lanza `UserError` y el pedido queda como estaba |
| AC19 | A | `test_cobro_plaza.test_control_sin_marca_recalcula` | Una línea manual con `dejar` al 100 % y las líneas de una pasada por artículo: tras `action_update_rental_prices()`, su descuento vuelve a 0 y el precio a la tarifa, igual que sin el módulo |
| AC17b | P | P-03 | **Bloqueante.** El precio de la plaza y el 100 % de descuento siguen igual tras guardar, cambiar la fecha de devolución, cambiar los días facturables y volver atrás |
| AC17 | P | P-03b | No bloquea AC17b. En el mismo presupuesto: cambiar la cantidad de una línea de material y la de la [3542], y pulsar «Actualizar precios» (el del alquiler y, si aparece, el de la tarifa) |
| AC18 | A | `test_multicompania.test_precio_plaza_por_compania` | 16,50 en A y 12,00 en B para el mismo cliente |
| AC18 | A | `test_anadir.test_comercial_no_cambia_precio_acordado` | Cambiar `precio_plaza` en el asistente no modifica `partner.enteza_precio_plaza` |
| AC18 | E | Revisión de vista | El campo del cliente lleva `groups="sales_team.group_sale_manager"` |
| AC19 | A | `test_anadir.test_cobro_por_articulo_no_toca_precios` | Con `cobro = 'articulo'`: `discount = 0`, sin línea T3542 y `price_unit` el de la tarifa (igual al de una línea creada a mano con el mismo artículo) |
| AC20 | A | `test_anadir.test_no_duplica_linea_manual` | Línea manual de T4457 × 50. `accion_existente`: `dejar` → 50 y la propuesta de T4457 no se crea; `sumar` → 50 + 440 = 490; `sustituir` → 440. La línea sigue sin `enteza_boda_asistente_id` |
| AC18 | A | `test_anadir.test_comercial_ve_precio_en_asistente` | Un comercial (sin grupo responsable) abre el asistente y `precio_plaza` trae el acordado |
| AC19 | A | `test_anadir.test_por_articulo_avisa_linea_plaza` | Con cobro por artículo y una T3542 **manual** en el pedido: `aviso_plaza` activo; tras añadir, la T3542 sigue ahí |
| AC19 | A | `test_anadir.test_cambio_plaza_a_articulo` | Primera pasada por plaza con una línea manual «sumar». Segunda por artículo: la T3542 del asistente desaparece sin aviso, `aviso_descuento` lista la línea manual al 100 % y su descuento sigue en 100 |
| AC20 | A | `test_anadir.test_aviso_lineas_propias_modificadas` | Tras una pasada, se cambia a mano la cantidad de una línea del asistente. La siguiente `action_calcular` rellena `aviso_modificadas` con ese artículo y su valor anterior y actual |
| AC20 | A | `test_anadir.test_manual_en_dos_momentos` | Mantel 360X360 propuesto 10 en cóctel y 20 en banquete, con una línea manual de 5. Con `sumar`: 35, no 55. Con `sustituir`: 30 |
| AC20 | A | `test_anadir.test_repetir_sustituye_lo_propio` | Ejecutar `action_anadir` dos veces con 200 y luego 150 plazas: ni duplicados ni secciones repetidas; las cantidades son las de 150; las líneas manuales siguen intactas |
| AC21 | A | `test_anadir.test_chatter_y_reapertura` | `message_ids` tiene un mensaje con «200 plazas»; `action_enteza_asistente_boda` devuelve el mismo `res_id` del último asistente |

### Configuración y compañías

| AC | Nivel | Prueba | Comprueba |
|---|---|---|---|
| AC22 | A | `test_seguridad.test_comercial_lee_responsable_escribe` | Usuario del grupo comercial: lee los formatos y `write` lanza `AccessError`. Responsable: crea, escribe y borra |
| AC22 | P | P-05 | Un responsable cambia los comensales de 180Ø y la propuesta siguiente lo refleja |
| AC23 | A | `test_semilla.test_hook_idempotente` | Llamar dos veces a `_sembrar_configuracion(env)` no duplica nada (mismo `search_count` de cada modelo) |
| AC23 | A | `test_semilla.test_hook_no_escribe_fuera` | Se parchean `write` y `create` de `product.template`, `product.product`, `sale.order`, `sale.order.line` y `res.partner` para que fallen; el hook termina sin errores |
| AC23 | A | `test_semilla.test_hook_tolera_codigos_ausentes` | Con códigos que no existen, el hook no falla y omite esos registros |
| AC23 | P | D6 | Tras instalar, por RPC: recuentos de la configuración en las dos compañías y `write_date` de artículos, pedidos y clientes sin cambios desde antes de instalar |
| AC24 | A | `test_multicompania.test_usuario_b_sin_sudo` | Usuario solo de la compañía B: abre el asistente en un pedido de B, ve la configuración común y la suya (no la de A), la disponibilidad sale de `wh_b` y el precio es 12,00. Ninguna escritura con `sudo()` en el recorrido (ver E-03) |
| AC24 | E | E-03 | `grep -n "sudo()"` en el módulo: solo en `_uso_12_meses`, `_precio_historico` y `_pedidos_anteriores` (lecturas, decisión 13), cada uno con un comentario que lo justifica |
| AC24b | A | `test_multicompania.test_dos_companias_activas` | Usuario con A y B activas y B como actual, en un pedido de A: los dominios de opciones, el precio (16,50) y los almacenes son los de A |
| AC24c | A | `test_seguridad.test_asistente_solo_pedidos_propios` | Dos comerciales con «solo mis documentos»: el segundo no puede leer (`AccessError` o búsqueda vacía) el asistente del pedido del primero; un usuario con «todos los documentos» sí |

### Perfiles por cliente y tipo (revisión 4.1)

**Segunda tanda** (decisión 21): estas pruebas se registran aparte, después de dar por buenos
AC1–AC24 con «General». Un fallo aquí no invalida la primera tanda.

| AC | Nivel | Prueba | Comprueba |
|---|---|---|---|
| AC25 | A | `test_perfil.test_tipo_archivado_no_se_hereda` | Cliente con padre tipo (margen 5); se archiva el tipo: el margen sale 10 (general) y `aviso_perfil` lo dice |
| AC25 | E | Revisión de vista | El campo del perfil y el botón inteligente llevan `invisible="not is_company and parent_id"`; el dominio usa `allowed_company_ids`, no `company_id` del partner |
| AC26 | A | `test_perfil.test_cobro_del_perfil_manda` | Cliente con precio acordado 16,50 y perfil con cobro «por artículo»: P2 propone «por artículo». Perfil «por plaza» sin precio: P2 no avanza con precio 0 |
| AC26 | A | `test_perfil.test_servilleta_del_perfil_manda` | Mantel con servilleta a juego y perfil con servilleta T4355: se propone T4355; cambiar el mantel no la sustituye |
| AC26 | A | `test_perfil.test_sin_cojin_y_sin_mantel` | Perfil con «sin cojín» y «sin mantel»: el asistente abre con `sin_cojin = True` y la fila 1 sin mantel; al salir de P5.2 el cojín sigue vacío |
| AC26 | A | `test_perfil.test_identidad_y_reinclusion` | Tipo excluye la copa de tinto; cliente la modifica a factor 2: vuelve a estar, con factor 2. Un `anadir` con la misma clave (incluida la condición) que una general la sustituye y no se suma. Dos `anadir` de la misma pieza con condiciones distintas conviven |
| AC27 | A | `test_perfil.test_reabrir_conserva_perfil` | Primera pasada con el perfil X; se asigna Y al cliente; al reabrir, P1 muestra X con el aviso de que el cliente tiene Y, y las respuestas siguen |
| AC27 | A | `test_perfil.test_regla_de_otra_compania_se_omite` | Un `modificar` que apunta a una regla de la otra compañía, o archivada, no se aplica y se anota |
| AC27 | A | `test_perfil.test_traza_sobrevive` | `action_calcular` y `action_anadir` en dos transacciones (`invalidate_model` entre medias): el chatter lista los valores del perfil que se usaron |
| AC29 | A | `test_perfil.test_comercial_no_edita_tipo_ni_comun` | Un comercial no responsable: `write` en un perfil de tipo o en uno común lanza `AccessError`; en uno de cliente de su compañía funciona; en uno de cliente de la otra compañía, `AccessError` |
| AC29 | A | `test_perfil.test_regla_general_referenciada_no_se_borra` | Borrar una regla general a la que apunta un perfil: error; archivarla sí se puede |
| AC25 | A | `test_perfil.test_resolucion_tres_niveles` | Tipo con margen 5 y cliente con margen vacío y padre = tipo → 5. Cliente con margen 0 → 0. Sin perfil → 10 (general). Con `duracion_larga = 0` en el cliente, se hereda |
| AC25 | A | `test_perfil.test_constraints_niveles` | Un perfil de tipo con padre, un cliente cuyo padre es de cliente, o un padre de otra compañía: `ValidationError` |
| AC25 | A | `test_perfil.test_asignacion_por_compania` | El mismo cliente con el perfil X en A y el Y en B: el asistente de un pedido de B propone Y |
| AC26 | A | `test_perfil.test_reglas_modificar_excluir_anadir` | Tipo excluye la regla de ceniceros y añade 1 jarra por cada 8 plazas; cliente modifica la copa de tinto a factor 2. `_reglas_efectivas` no tiene ceniceros, tiene la jarra y la copa a 2. Cliente añade la jarra con factor 1/6: sustituye a la del tipo |
| AC26 | A | `test_perfil.test_elecciones_por_defecto` | Perfil con silla bambú, cojín T4608, sin café: el asistente abre con esos valores y `con_cafe = False`; el comercial los cambia y se respetan |
| AC27 | A | `test_perfil.test_eleccion_invalida_se_omite` | Perfil con un mantel archivado y un cojín no compatible: no se aplican, se usa la propuesta general y `notas_calculo` los menciona |
| AC27 | A | `test_perfil.test_cambiar_perfil_avisa` | En P5, volver a P1 y cambiar el perfil: el primer «Siguiente» rellena `aviso_perfil` sin avanzar; el segundo aplica las elecciones del nuevo perfil; plazas y fechas no cambian |
| AC27 | A | `test_perfil.test_boda_anterior_ignora_perfil` | Con origen «anterior» y un perfil con copa a factor 2: las cantidades salen escaladas del pedido anterior, no de la regla |
| AC27 | A | `test_perfil.test_chatter_dice_perfil` | El mensaje del pedido contiene el nombre del perfil y los valores que salieron de él |
| **AC28** | A | `test_perfil.test_ejemplo_200_plazas_con_perfil` | Con el perfil «Catering prueba» (copa de tinto ×2, margen `'0'`), con las respuestas de AC10 salvo P9, que queda en el 0 % propuesto: copas T3860 = 400, platos T4457 = 400, servilletas T4355 = 200, el resto igual que AC10 (20/20/20/200/200/950) y T3542 200 × 16,50. Con «General»: exactamente AC10 |
| AC29 | A | `test_perfil.test_comercial_edita_no_borra` | Un comercial crea y escribe un perfil **de cliente** de su compañía y sus reglas; `unlink` del perfil lanza `AccessError`; lo archiva. Un responsable lo borra |
| AC29 | A | `test_perfil.test_trazabilidad` | Cambiar el margen del perfil, modificar una regla y cambiar el perfil asignado a un cliente: hay un mensaje con el valor anterior y el nuevo en el perfil o en el cliente, con el autor |
| AC29 | A | `test_perfil.test_perfil_archivado` | Cliente con perfil archivado: el asistente usa «General» y `aviso_perfil` lo dice |
| AC29 | A | `test_semilla.test_hook_no_crea_perfiles` | Tras el hook, `search_count` de perfiles = 0 |
| AC29 | P | P-09 | Un comercial (no responsable) abre «Perfiles de cliente» desde el menú, crea uno y lo asigna a un cliente de prueba |

## Caso de referencia AC10

Configuración: la de `common.py`. Respuestas:

| Campo | Valor |
|---|---|
| `plazas` | 200 |
| `cobro` | `plaza`, `precio_plaza` = 16,50 |
| Momentos | Banquete y barra (cóctel, café y sala desmarcados para aislar el caso) |
| Mesas | 1 fila: 180Ø, 10 comensales, 200 plazas, mantel T4039, muletón T4008 |
| Silla / cojín | Bambú / T4608 |
| Servilleta | T4355 (propuesta por defecto: T4039 no tiene colección a juego) |
| Menú | `platos = 2`; sin cuchara, pescado, postre ni pan |
| Vajilla / cristalería | «Monasterio test» / «Ducado test», solo `copa_tinto` |
| Cubertería | ninguna |
| Barra | `normal` (factor 1,0) |
| Margen | 10 |

Propuesta esperada, exacta:

| Artículo | Cantidad | Por qué |
|---|---|---|
| T2552 Mesa 180Ø | 20 | ⌈200 ÷ 10⌉ |
| T4039 Mantel | 20 | 20 × 1,0 |
| T4008 Muletón | 20 | 1 por mesa |
| T4181 Silla | 200 | plazas, sin margen |
| T4608 Cojín | 200 | 1 por silla |
| T4355 Servilleta | 220 | 200 × 1,10 |
| T4457 Plato llano | 440 | 2 × 200 × 1,10 |
| T3860 Copa 44 cl | **225** | 200 × 1,10 = 220 → envase de 25 |
| T2626 Vaso maceta | **950** | 200 × 4,65 × 1,0 = 930 → envase de 25; sin margen |
| T3542 Precio por plaza | 200 × 16,50 = **3.300,00 €** | Línea de servicio |

Y el material, todo con `discount = 100`: el `amount_untaxed` del pedido es 3.300,00.

## Pruebas de `tools/medidas.py` (AC5)

`test_medidas.py`, sin base de datos (`BaseCase` o funciones puras). Nombres **reales** del
catálogo (RPC, 13-12-2026):

| Nombre | `normalizar_medida` |
|---|---|
| MANTEL GRIS 3,60X3,60 CAIRO-LINO 430 | `360X360` |
| MANTEL MALVA 3,80X3,80 CAIRO-LINO 430 | `380X380` |
| MANTEL BEIGE 360X360 NAVAL  430 | `360X360` |
| MANTEL BEIGE 380x380 LINO SALAMANCA 430 | `380X380` |
| MANTEL ANTEQUERA BOURGOGNE 360x360 | `360X360` |
| MANTEL NEGRO 1.83X0.76 STRECH | `183X76` |
| MANTEL NEGRO 1.21X0.61 STRECH H.A | `121X61` |
| MANTEL BLANCO 1.83X0.76 STRECH FERIA 250X150 | `183X76` (la primera medida) |
| MANTEL BEIGE 121x61 CANCUN | `121X61` |
| MANTEL BLANCO 0,80-120 -3X3 PUNTO GORDO | `80-120` (antes que «3X3») |
| MANTEL GRIS PLATA 0,80-120Ø CAIRO-LINO H.N | `80-120` |
| MANTEL BEIGE 80-120Ø CANCUN -3X3 | `80-120` |
| MANTEL BLANCO 0,80 -2,50X2,50 PUNTO GORDO | `250X250` |
| MANTEL VERDE PRIMAVERA 1.80Ø SATEN | `180Ø` |
| MANTEL ORO 180Ø PARIS | `180Ø` |
| MANTEL BEIGE 270X270 CAIRO-LINO EXLUSIVO ALDA Y TERRY | `270X270` |
| MANTEL VERDE OSCURO 390X390 CORIA | `390X390` |
| MANTEL MINDELO 600X300 (ALDA) | `600X300` |
| MANTEL ROTERDAM | `None` |
| MANTEL CACHIMIRA | `None` |
| MANTEL AZUL NILO ALEJANDRIA 100% LINO MERCELIZADO | `None` |

`servilleta_a_juego(mantel, servilletas, colores)`:

| Mantel | Servilletas candidatas | Resultado |
|---|---|---|
| MANTEL GRIS 360X360 ESTEPA | SERVILLETA GRIS ESTEPA, SERVILLETA MARFIL ESTEPA, SERVILLETA BEIGE 60X60 LINO NAVAL | GRIS ESTEPA (comparte colección **y** color) |
| MANTEL ORO 360X360 ESTEPA | las mismas | `None`: las de Estepa son de otro color → el llamante usa la de los ajustes |
| MANTEL BLANCO 360X360 ESTEPA | SERVILLETA GRIS ESTEPA, SERVILLETA BLANCA ESTEPA | BLANCA ESTEPA (BLANCO y BLANCA son el mismo color) |
| MANTEL AZUL 360X360 JAEN | SERVILLETA ROSA JAEN, SERVILLETA BEIGE JAEN | `None` (otro color) |
| MANTEL VERDE INGLES 360X360 PABNA | SERVILLETA VERDE PABNA FLECOS, SERVILLETA BEIGE PABNA FLECOS | VERDE PABNA FLECOS |
| MANTEL ANDORRA 360X360 | SERVILLETA ANDORRA, SERVILLETA ANDORRA CORAL | La primera de la lista (la lista llega ordenada por uso): empatan en puntos |
| MANTEL BEIGE 3,60X3,60 PARIS | (ninguna PARIS) | `None` → el llamante usa la de los ajustes |
| MANTEL AGUA MARINA 360X360 CORIA | SERVILLETA AGUA MARINA CORIA, SERVILLETA AGUA MARINA CORIA (copia) | la que no es «(copia)» |
| cualquiera | SERVILLETA 25X25 APERITIVO … | nunca: las de aperitivo se excluyen |

## Pruebas estáticas (E)

| Id | Qué | Comando o método |
|---|---|---|
| E-01 | El módulo importa, el manifiesto es válido, todos los `.py` están importados | `python .claude/skills/odoo19-dev/scripts/validar_modulo.py enteza_asistente_boda` |
| E-02 | Vistas contra el esquema RELAX NG de la 19 | `python .claude/skills/odoo19-dev/scripts/validar_vistas.py enteza_asistente_boda` |
| E-03 | Lo que los validadores no ven | `grep` en el módulo: ningún xpath con `@string`; ningún `attrs=` ni `states=`; ningún `<tree`; ningún `_sql_constraints`; ningún `category_id` en `res.groups`; `sudo()` solo en `_uso_12_meses`, `_precio_historico` y `_pedidos_anteriores` |
| E-04 | Todos los campos usados en `.py` y XML existen en la 19 | Por cada campo de un modelo ajeno (`sale.order`, `sale.order.line`, `product.*`, `res.partner`), `odoo19.py fields <modelo> --filtro <campo>`; lista en `guia-implementacion.md` §6 |
| E-05 | Tamaños | Ningún fichero > 500 líneas ni función > 50 |
| E-06 | Revisión de seguridad | Agente `odoo-sdd:odoo-security-reviewer` → `security-report.md` APPROVED |

## Pruebas en pantalla (P), con confirmación previa

Todas en `enteza`, sobre **presupuestos nuevos en borrador** de un cliente real de cada compañía.
Antes de crear nada se pide permiso al usuario y se anotan los ids creados, para borrarlos al
final.

| Id | Fase | Pasos | Resultado esperado |
|---|---|---|---|
| P-01 | D2 | Abrir un presupuesto de alquiler de Vimaple y otro de Stileum; abrir uno confirmado | Botón visible en los dos primeros, no en el confirmado |
| P-02 | D4 | Recorrer el asistente con 200 plazas, mesas 180Ø, bambú, mantel 360X360, Monasterio, Versalles, Ducado, barra normal, café y sala; «Añadir» | Secciones por momento; líneas de alquiler con el periodo del pedido; pedido en borrador; mensaje en el chatter |
| P-03 | D4 | En ese presupuesto: guardar; cambiar la fecha de devolución; cambiar los días facturables a 1,5; volver a 1 | La línea [3542] mantiene 16,50 € (**R1**); el material sigue con 100 % de descuento. Se hace tras instalar y antes de usarlo con pedidos reales, sobre un presupuesto de prueba en borrador. Si falla: AC17b en *fail*, aviso a los comerciales de no usar el cobro por plaza y decide el usuario (decisión 14) |
| P-03b | D4 | En el presupuesto de P-03, después de P-03: cambiar la cantidad de una línea de material del asistente y la de la [3542]; pulsar «Actualizar precios» del alquiler y, si aparece, el de la tarifa | La [3542] sigue a 16,50 € con las plazas que se pongan; el material sigue al 100 %. Un fallo aquí se anota en AC17 y se lo enseña al usuario; no cambia el veredicto de AC17b |
| P-04 | D3 | En el resumen de P-02, poner una cantidad mayor que el stock y pulsar «Recalcular disponibilidad» | Fila en rojo con la falta y lo prestable; «Añadir» no se bloquea |
| P-05 | D4 | Como responsable, cambiar los comensales de 180Ø a 8 y repetir el asistente en el mismo presupuesto | 25 mesas; las líneas del asistente anterior se sustituyen y las manuales siguen |
| P-06 | D4 | Como comercial sin permiso de responsable, abrir la ficha del cliente | No ve «Precio por plaza acordado» |
| P-07 | D7 | Rehacer 3 bodas reales recientes (una de Stileum) en presupuestos nuevos y comparar con el pedido real | Tabla de diferencias por artículo, revisada con logística |
| P-09 | D7 (antes de P-08) | Con un usuario comercial, no responsable (uno de los 12 actuales, que pueden modificar clientes), y repetido con **las dos compañías activas**: menú «Perfiles de cliente» → crear «Prueba asistente» con la copa de tinto a factor 2 → asignarlo al cliente de prueba de Vimaple → abrir el asistente en el presupuesto de prueba | P1 muestra el perfil; la propuesta lleva las copas al doble; el chatter del perfil y el del cliente registran los cambios, y el del cliente nombra la compañía correcta. Se anotan los ids |
| P-08 | D7 | Borrar los presupuestos de prueba y el perfil «Prueba asistente», y quitar su asignación al cliente | Por RPC, los ids anotados ya no existen y el cliente no tiene perfil |

## Registro de resultados

El agente de QA anota el resultado de cada criterio en la columna «Status» de «Resumen por criterio»
(`pending`, `pass` o `fail`), con el log de la copia de pruebas o el id del pedido de la prueba en
pantalla. AC17b es bloqueante: P-03 en pantalla. P-03b se anota en AC17.
