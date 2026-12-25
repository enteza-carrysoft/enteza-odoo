# Architecture — 014 Datos del evento y catálogo de lugares

## Resumen

- `rental_custom` aporta todo lo común: catálogo, tipos, campos del pedido, avisos, traspaso y el parte de
  recogida. **No depende de ningún otro módulo del alcance.**
- Los otros cuatro solo **leen** el lugar mediante un método de `rental_custom`; la dependencia va siempre hacia
  él.
- `enteza_logistica` aporta la regla de las ampliaciones sobrescribiendo dos métodos de enganche.

### Fuentes y lo que no está verificado

| Dato | Fuente |
|---|---|
| Código de los cinco módulos | Leído en el repositorio (25-12-2026) |
| Formulario, menús, calendario, búsqueda y parte de recogida de alquiler | `sale_renting` 19 EE, copia local extraída del servidor de pruebas |
| `UniqueIndex` admite `WHERE`; un `Float` vacío se lee como 0.0; `res.partner` no tiene `mobile`; el portal tiene lectura sobre `sale.order`; la ventana del calendario evalúa `invisible` por registro | Community 19.0 en GitHub |
| 484 de 2.037 alquileres y unos 180 contactos | spec.md; no recontado |

**No verificado** (se comprueba al implementar, en la instancia de pruebas):

- N1. La introspección de la instancia no está configurada: no se han leído por RPC campos, permisos ni versiones
  instaladas. Las versiones de abajo salen de los manifiestos.
- N2. Que al crear la columna Odoo rellene los pedidos existentes con el valor por defecto (`_init_column`). Es el
  comportamiento conocido, pero no se ha leído su código en la 19. Lo prueba AC9.
- N3. Que las vistas heredadas por otros módulos de terceros no alteren las anclas del parte de recogida. Se
  confirma leyendo el `arch` combinado antes de escribir el xpath.
- N4. El nombre exacto del método de bloqueo de fila de la 19 (`lock_for_update`) usado al aplicar el traspaso.

## Models

### Decisiones

| # | Decisión | Motivo |
|---|---|---|
| D1 | Las horas son `Char` «HH:MM», no `Float` | Un `Float` vacío se lee 0.0: sería imposible distinguir vacío de 00:00 (AC8, AC9) |
| D2 | La ampliación **no guarda copia**: muestra los datos del principal | No hay nada que sincronizar ni que pueda descuadrarse (AC16) |
| D3 | Unicidad con clave normalizada almacenada e índice único parcial | Resiste altas simultáneas, cubre desarchivar y sirve para buscar coincidencias en el traspaso (AC1, AC18) |
| D4 | Los avisos son un campo calculado sin guardar | Se actualizan antes de guardar, siguen al reabrir y no bloquean (AC13-AC15) |
| D5 | El traspaso es un documento persistente, no un asistente temporal | Hace falta para la relación descargable y para deshacer (AC18, AC19) |
| D6 | Los detalles del lugar se muestran en un único campo HTML calculado | Evita más de 14 campos relacionados en `sale.order`, cada uno una posible fuga al portal (AC6, AC11) |

### `rental_custom`

Ficheros nuevos, cada uno por debajo de 500 líneas: `models/enteza_horas.py` (Python puro),
`models/enteza_lugar.py`, `models/enteza_tipo_evento.py`, `models/sale_order_evento.py`,
`models/enteza_lugar_traspaso.py`. Se importan todos en `models/__init__.py`.

**`enteza_horas`** (funciones puras): normalizar («9», «9:30» y «09:30» dan «HH:MM»), validar 00:00-23:59, pasar a
minutos, y comprobar si una hora está en una franja con límites incluidos y cruce de medianoche. Un texto no válido
devuelve «sin dato» al calcular avisos; el error lo da la restricción.

**`enteza.lugar`** (`_order = name, localidad`). Sin `company_id`, sin enlace a `res.partner` (AC1).

| Campo | Tipo | Notas |
|---|---|---|
| `name` | Char, obligatorio | No admite solo espacios |
| `direccion`, `codigo_postal`, `localidad` | Char | |
| `metre`, `contacto`, `email`, `telefono_fijo`, `telefono_movil` | Char | Datos personales: ver Security |
| `latitud`, `longitud` | Float (10,7) | 0 y 0 = sin ubicación |
| `vehiculo_max` | Selection | `trailer`, `camion_rigido`, `furgon_grande`, `furgoneta`, `sin_definir` (por defecto) |
| `observaciones_acceso`, `excepciones_horario` | Text | |
| `entrega_desde`, `entrega_hasta`, `recogida_desde`, `recogida_hasta` | Char «HH:MM» | |
| `antelacion_max_horas` | Float | 0 = sin límite; admite medias horas |
| `active` | Boolean | |
| `clave` | Char calculado y almacenado | Nombre y localidad sin espacios sobrantes ni mayúsculas, unidos por un separador que no puede aparecer en ellos |
| `pedido_count` | Integer calculado | `groups` comercial; cuenta con los permisos del usuario, sin `sudo` |

- Índice único parcial sobre `clave` con `WHERE active IS TRUE` y mensaje en castellano. Localidad vacía cuenta como
  valor porque la clave siempre se rellena.
- Restricciones: horas válidas; franja completa o vacía; inicio distinto de fin; antelación no negativa; latitud y
  longitud en rango; y las dos a 0 o las dos distintas de 0. Una coordenada exactamente 0 con la otra informada
  se rechaza, como pide AC2.
- `display_name` = «Nombre · Localidad» (solo nombre si no hay localidad). **Es el formato único de AC12.**
  Búsqueda por `name` y `localidad` (`_rec_names_search`).
- `write` y `create` rechazan cambiar `active` a quien no sea responsable de ventas (AC5, también por RPC).
  `action_archive` y `action_unarchive` pasan por `write`.
- Borrado: el permiso es solo del responsable. `ondelete='restrict'` en el pedido lo impide si está en uso en
  cualquier compañía o estado; una comprobación previa con `sudo` da el mensaje en castellano.
- Botones: abrir mapa (Google Maps con latitud y longitud, otra pestaña) y abrir pedidos.

**`enteza.tipo.evento`**: `name` obligatorio, `sequence`, `active`. Mismo tratamiento de borrado en uso.

**`sale.order`** (en `sale_order_evento.py`):

| Campo | Tipo | Notas |
|---|---|---|
| `enteza_lugar_id` | M2O `enteza.lugar` | `ondelete='restrict'`, índice `btree_not_null`, `prefetch=False`, `groups=base.group_user` |
| `enteza_tipo_evento_id` | M2O `enteza.tipo.evento` | Igual |
| `enteza_hora_evento` | Char | Por defecto «14:00», `prefetch=False` |
| `enteza_hora_entrega`, `enteza_hora_recogida` | Char | `copy=False`, `prefetch=False` |
| `enteza_lugar_evento` | Char calculado | `display_name` del lugar efectivo; `groups=base.group_user` |
| `enteza_lugar_resumen` | Html calculado | AC11, solo las líneas con dato y siempre escapadas; `groups=base.group_user` |
| `enteza_avisos_evento` | Text calculado | AC13-AC15; `groups=base.group_user` |

- El valor «14:00» se guarda en todos los pedidos, también en los que no son de alquiler, donde no se ve. Un
  pedido creado con la hora vacía de forma explícita se respeta.
- **Enganches** para otros módulos:
  - `_enteza_pedido_evento()`: pedido del que salen los datos. Aquí devuelve el propio pedido.
  - `_enteza_lugar_evento()`: lugar de ese pedido, leído con `sudo`. **Es lo único que usan los demás módulos.**
  - `_enteza_dominio_traspaso()`: alquileres no cancelados.
- `copy_data`: copia lugar, tipo y hora del evento desde `_enteza_pedido_evento()`, así que duplicar una
  ampliación lleva lo que se veía en ella. Quita lugar o tipo archivados. Respeta los valores que lleguen en
  `default`.
- No se toca `_prepare_missing_sale_order_vals`: un pedido de faltas no es de alquiler y no lleva estos datos.
- Ningún onchange ni compute existente depende de los campos nuevos: no cambian fechas, precios, líneas,
  albaranes ni la dirección de entrega.

**Avisos.** Un texto por aviso, en líneas separadas; vacío si no procede o el pedido no es de alquiler.

1. Entrega fuera de franja: necesita hora de entrega y franja de entrega. Igual para la recogida.
2. Antelación: necesita lugar con antelación mayor que 0, `event_date`, hora del evento, `rental_start_date` y hora
   de entrega. Día de entrega = `rental_start_date` pasado a `Europe/Madrid`, sin su hora. Los dos momentos se
   construyen con zona horaria, de modo que los cambios de hora de marzo y octubre se cuentan bien. Avisa solo si
   la diferencia es **mayor** que el máximo; una entrega posterior al evento da negativo y no avisa.

La zona es fija, `Europe/Madrid`, y no la del usuario (Constraint «hora de España»).

**`enteza.lugar.traspaso`**: `name`, `state` (`borrador`, `aplicado`, `deshecho`), usuario y fechas de aplicación y
deshecho, `linea_ids`, `asignacion_ids`. Un borrador **es** la simulación.

**`enteza.lugar.traspaso.linea`**: contacto, nombre y localidad propuestos (editables), `es_lugar` (desmarcado al
principio), nº de pedidos, nº sin lugar, `accion` calculada (`crear`, `reutilizar`, `archivado`), `lugar_id`
(`ondelete='set null'`) y `creado`.

**`enteza.lugar.traspaso.asignacion`**: pedido (`set null`) y su número en texto, lugar (`set null`) y su nombre en
texto, y `estado` (`asignado`, `deshecho`, `cambiado`).

Flujo:

1. **Simular.** Agrupa los pedidos del dominio por cliente y dirección, y descarta en Python las parejas iguales
   (un dominio no compara dos campos). Propone el nombre y la localidad del contacto. Solo escribe en los modelos del
   traspaso. `accion` se recalcula al editar; dos líneas con igual clave salen como «crear» y «reutilizar».
2. **Aplicar.** Bloquea la fila del traspaso y exige `borrador`. Antes de escribir nada, si hay líneas marcadas sin
   nombre se para y las enumera. Por cada línea marcada: (a) lugar ya traspasado desde ese contacto en un traspaso
   aplicado y no deshecho; (b) lugar activo con la misma clave; (c) uno nuevo. En (a) y (b) no se tocan sus datos.
   Si (a) está archivado, la línea se salta y se indica: ni se asigna un archivado ni se duplica. Los pedidos
   se buscan **en ese momento** con el dominio, esa dirección, distinta del cliente, y sin lugar. Todo va en una
   transacción.
3. **Deshacer.** Exige `aplicado`. Vacía el lugar de los pedidos que conservan el asignado; el resto queda como
   `cambiado` y se lista. Archiva los lugares creados por este traspaso sin ningún pedido en ninguna compañía ni
   estado. Volver a traspasar exige una simulación nueva.

En la 19 el contacto solo tiene `phone`: va a móvil si, sin prefijo +34, empieza por 6 o 7, y a fijo en
caso contrario. `direccion` une `street` y `street2`.

Un traspaso aplicado o deshecho no se puede borrar ni editar.

### `enteza_calendario_eventos`

`event_calendar_label` usa el lugar si lo hay y, si no, la dirección de entrega como hoy. Se le añade
`groups=base.group_user`: es una etiqueta interna y así tampoco llega al portal.

### `enteza_panel_eventos`

La clave `lugar` de `_enteza_panel_datos_pedidos` usa el lugar si lo hay. Pantalla y parte del día la comparten, así
que no cambian ni JS ni plantillas.

### `enteza_factura_agrupada`

Método público nuevo que devuelve el nombre y la localidad **si todos** los pedidos de alquiler de la factura tienen el
mismo lugar. Un pedido sin lugar o dos lugares distintos devuelven vacío, y la factura sale como hoy.

### `enteza_logistica`

- Sobrescribe `_enteza_pedido_evento()` (devuelve el principal, con `sudo`), `_enteza_dominio_traspaso()` (excluye
  ampliaciones) y los tres computes, para añadir dependencias del principal. `enteza_avisos_evento` queda vacío en
  una ampliación.
- Cinco campos relacionados sin guardar, de solo lectura, con los valores del principal. Lugar y tipo, con
  `groups=base.group_user`.
- `write` rechaza cambiar los cinco datos propios de una ampliación, también por RPC.
- **`CAMPOS_CABECERA` y `CAMPOS_COPIADOS` no cambian.** Por eso los datos se editan en un pedido congelado y con
  ampliaciones confirmadas (AC16).
- La consolidación añade a cada sección el lugar y su dirección, y decide si muestra la entrega.

## Views

Todas heredan; ninguna se sustituye.

| Módulo | XML id | Qué hace |
|---|---|---|
| `rental_custom` | `view_enteza_lugar_form`, `_list`, `_search` | Catálogo. Botones «Ver en el mapa» y «Pedidos». Búsqueda por nombre y localidad, filtro por cada vehículo máximo y archivados |
| | `view_enteza_tipo_evento_list`, `_search` | Lista editable con orden manual y archivados |
| | `view_enteza_lugar_traspaso_form`, `_list` | Líneas editables, «Marcar todas», «Aplicar», «Deshacer» con confirmación y «Descargar relación»; pestañas de asignados y cambiados |
| | `view_order_form` (existente) | Los cinco campos tras `place_number`; el resumen y los avisos |
| `enteza_calendario_eventos` | `view_sale_order_calendar_evento` (existente) | «Lugar del evento» tras el cliente; la dirección de entrega se oculta si hay lugar |
| `enteza_logistica` | `view_order_form_enteza_evento` (hereda `sale_renting.rental_order_primary_form_view`, prioridad 20) | En ampliaciones oculta los cinco campos propios y muestra los del principal |

Tipos de vista: lugares, form + list + search (hacen falta los filtros de AC4); tipos, list + search; traspaso,
form + list only. Sin kanban, mapa, pivot, gráfico, calendario ni actividad: nadie los ha pedido.

En el pedido:

- Todo lleva `invisible="not is_rental_order"`. Va en el formulario de Alquiler, igual que `event_date` hoy. **Un
  alquiler abierto desde la aplicación Ventas no los muestra**, como ya ocurre con la fecha del evento.
- Los avisos salen en una banda amarilla arriba, solo si hay alguno. El resumen sale bajo la cabecera, solo con lugar.
- El lugar se crea desde el pedido abriendo su ficha, no con creación rápida solo por nombre. El tipo solo se elige.
- Las horas son campos de texto con el ejemplo «HH:MM». No hace falta JavaScript.

Menús, bajo `sale_renting.rental_menu_root` (ya restringido a comerciales): `menu_enteza_lugares` («Lugares»), tras
«Material no devuelto». Bajo `sale_renting.menu_rental_config` (ya restringido al responsable):
`menu_enteza_tipos_evento` y `menu_enteza_lugar_traspaso`.

«Pedidos» de un lugar abre `sale.order` con la lista y el formulario de alquiler, `in_rental_app` y sin `sudo`:
manda lo que el usuario puede ver y las compañías que tiene activas.

## Security

Sin grupos nuevos.

| Modelo | Grupo | Leer | Escribir | Crear | Borrar |
|---|---|---|---|---|---|
| `enteza.lugar` | `base.group_user` | 1 | 0 | 0 | 0 |
| | `sales_team.group_sale_salesman` | 1 | 1 | 1 | 0 |
| | `sales_team.group_sale_manager` | 1 | 1 | 1 | 1 |
| `enteza.tipo.evento` | `base.group_user` | 1 | 0 | 0 | 0 |
| | `sales_team.group_sale_manager` | 1 | 1 | 1 | 1 |
| `enteza.lugar.traspaso` | `sales_team.group_sale_manager` | 1 | 1 | 1 | 1 |
| `enteza.lugar.traspaso.linea` | `sales_team.group_sale_manager` | 1 | 1 | 0 | 0 |
| `enteza.lugar.traspaso.asignacion` | `sales_team.group_sale_manager` | 1 | 0 | 0 | 0 |

- **Reglas de registro: ninguna.** El catálogo es común a las dos compañías por requisito (AC1) y el traspaso
  exige acceso a ambas.
- **Portal y público**: sin permiso sobre ningún modelo nuevo. Como el portal sí lee `sale.order`, los campos de
  lugar, tipo, resumen y avisos llevan `groups=base.group_user`. Las tres horas no llevan datos personales y
  quedan legibles.
- **Archivar**: comprobación en `create`/`write`, porque un permiso de escritura no distingue campos.
- **Traspaso**: crear, simular, aplicar y deshacer comprueban en el servidor el grupo y que el usuario tenga
  asignadas todas las compañías con alquileres no cancelados. Trabajan con todas ellas, estén o no activas en el
  selector.

`sudo()` previstos, todos acotados:

| Dónde | Por qué |
|---|---|
| Lectura del lugar efectivo | Informes y calendario los abren usuarios que pueden no ver el pedido principal. Solo salen nombre, localidad y dirección, salvo en el resumen, que es interno |
| Uso de un lugar o tipo antes de borrar o archivar | Hay que contar pedidos de todas las compañías |
| Compañías exigidas en el traspaso | Para saber cuáles faltan |
| Alta de líneas y asignaciones del traspaso | Son un registro de lo hecho: nadie las crea a mano. Va después de comprobar el permiso |

La asignación a los pedidos **no** usa `sudo`. El HTML del resumen y el fichero descargable escapan el texto
introducido por usuarios; en el fichero también las celdas que empiezan por `=`, `+`, `-` o `@`.

## Manifest

| Módulo | Versión | Cambios |
|---|---|---|
| `rental_custom` | 19.0.1.22.0 → **19.0.1.23.0** | `depends` sin cambios |
| `enteza_calendario_eventos` | 19.0.1.2.0 → **19.0.1.3.0** | Ya depende de `rental_custom` |
| `enteza_panel_eventos` | 19.0.5.0.0 → **19.0.5.1.0** | Ya depende |
| `enteza_factura_agrupada` | 19.0.2.0.0 → **19.0.2.1.0** | Añade `rental_custom`. Ya usaba `event_date` sin declararlo |
| `enteza_logistica` | 19.0.2.0.0 → **19.0.2.1.0** | Ya depende. Añade su vista tras `views/sale_order_views.xml` |

Orden de `data` en `rental_custom`: `security/ir.model.access.csv`, `data/enteza_tipo_evento_data.xml`, las vistas de
lugar, tipo y traspaso, `views/res_company_views.xml`, `views/sale_order_views.xml`, y el resto como hoy. Los
menús van al final de cada fichero de vistas nuevo.

Los cuatro tipos se cargan con `noupdate="1"`: renombrarlos o archivarlos se respeta. Si uno se **borra**, la siguiente
actualización lo vuelve a crear; por eso se recomienda archivar.

### Despliegue sin romper lecturas

`prefetch=False` protege las lecturas normales, pero **no** estas tres cosas entre que se carga el código y se
actualiza `rental_custom`:

1. Crear o duplicar pedidos: la hora por defecto intenta escribir una columna que aún no existe.
2. El calendario y el panel: leen el lugar de forma explícita.
3. Lecturas por RPC de `sale.order` sin indicar campos.

Por eso el despliegue va en dos entregas: primero `rental_custom`, actualizado nada más reiniciar y fuera de horario;
después los demás. La segunda ya no tiene ese riesgo.

El árbol de trabajo tiene cambios sin comitear de `enteza_portal_pedidos` ajenos a esta spec: no deben entrar en
estos commits.

## Reports

| Informe | Formato y lanzador | Cambio |
|---|---|---|
| Parte de recogida y devolución | PDF nativo, desde el pedido (`rental_custom`) | Hereda `sale_renting.report_rental_order_document`. Con lugar, «Lugar del evento» en el bloque de datos y sin dirección de envío. La dirección de facturación se mantiene si es distinta del cliente |
| Parte del día | PDF, desde el panel | Columna «Lugar», sin tocar la plantilla |
| Consolidación | PDF, desde pedido u oleada (`enteza_logistica`) | «Lugar del evento» con dirección. «Entrega» si no hay lugar o si es distinta del cliente |
| Factura agrupada | PDF, desde la factura | «Lugar del evento» con nombre y localidad en vez de «Lugar de entrega». No imprime dirección ni datos de contacto: es un documento del cliente |
| Relación del traspaso | CSV (`;`, UTF-8 con BOM), botón del traspaso | Se genera al aplicar, como adjunto del traspaso: no depende del permiso de exportación |

`visuena_document_format` cambia el PDF del presupuesto y sigue mostrando la dirección de envío: AC12 no lo incluye.

## Tours

no tours needed

## Demo data

no demo data

## Documentation

En castellano, en los fragmentos existentes:

- `rental_custom/readme`: DESCRIPTION, USAGE (lugares, datos del evento, avisos), CONFIGURE (tipos, traspaso y
  deshacer, despliegue en dos entregas) y HISTORY.
- `enteza_logistica/readme`: USAGE e HISTORY.
- `README.md` de calendario, panel y factura agrupada: de dónde sale el lugar.
- Skill `odoo19-dev`: `catalogo-modulos.md` y la nota de que un `Float` no distingue vacío de 0.
