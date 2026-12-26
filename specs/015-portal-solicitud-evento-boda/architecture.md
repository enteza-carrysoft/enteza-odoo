# Architecture — Spec 015

Diseñada leyendo el código del repositorio (portal 19.0.4.0.0, asistente 19.0.1.3.0, `rental_custom`
19.0.1.23.0). No se ha consultado ninguna instancia.

## Resumen

- **`enteza_portal_pedidos`** pide y exige los datos del evento (AC1–AC6). No conoce el asistente; solo ofrece
  un punto de extensión en la rejilla.
- **`enteza_portal_boda`** (nuevo, puente) pone el asistente en el portal (AC7–AC14). Usa el **mismo registro**
  `enteza.boda.asistente` que el interno, el último del pedido: por eso el comercial encuentra las respuestas.
- **`enteza_asistente_boda`** y **`rental_custom`**: dos extracciones de código sin cambio de comportamiento y
  un cierre de permisos.

### Decisiones

| # | Decisión | Motivo |
|---|---|---|
| D1 | «Boda» es el registro `rental_custom.tipo_evento_boda`, no el nombre | Se puede renombrar. Si se borra, el asistente no se ofrece |
| D2 | El puente **no** llama a `action_anadir()`: tiene su propia escritura | La interna crea secciones y una línea por momento, borra y recrea líneas y puede cobrar por plaza |
| D3 | La escritura del portal nunca lee `cobro` ni `precio_plaza`, y tampoco los cambia | El registro nace con el cobro sugerido por el histórico; se deja para que el comercial lo vea como hoy |
| D4 | Los datos del evento viajan en una clave nueva, `evento`, aparte de `header` | `header` se sustituye entero al combinar guardados; mezclarlos perdería fechas |
| D5 | Lo que falta lo dice el servidor (`order.faltan`) y el navegador solo lo pinta | Una sola regla para AC2 |
| D6 | Mesas, sillas, cojines y colecciones configurados se ofrecen siempre, con «lo confirmará tu comercial» si el portal no sirve el artículo. Manteles y servilletas, que salen de todo el catálogo, solo los servidos | Nadie se queda bloqueado en un paso y AC11 se cumple al añadir |
| D7 | `auto_install=False` en el puente | Instalarlo es decisión de una persona |

### Notas sobre los criterios

- **AC13 y AC7**: si el tipo deja de ser Boda se avisa («calculado para N comensales de una boda») y se dice
  que para repetirlo el tipo tiene que volver a ser Boda. El botón no aparece, porque AC7 lo prohíbe.
- **AC3**: el enlace al mapa sale si el lugar tiene coordenadas, como en la spec 014.
- **AC15**: enviar dos veces sigue sin dar error ni escribir nada (spec 011). Las llamadas nuevas sí fallan.

## Models

### `rental_custom` → 19.0.1.24.0
- `enteza.lugar._enteza_url_mapa()`: devuelve la dirección del mapa o `False`. Se extrae de `action_ver_mapa`,
  que pasa a usarla.

### `enteza_portal_pedidos` → 19.0.5.0.0

**`models/sale_order_evento.py`** (nuevo, `sale.order`). Campos, todos `copy=False`, `prefetch=False` y
`groups='base.group_user'`:

| Campo | Tipo | Uso |
|---|---|---|
| `enteza_portal_lugar_nombre` | Char | Nombre del lugar libre |
| `enteza_portal_lugar_localidad` | Char | Localidad del lugar libre |
| `enteza_portal_lugar_pendiente` | Boolean calculado, sin guardar | Hay nombre libre y `enteza_lugar_id` está vacío. Depende de los dos |

Lo demás va a los campos existentes: `place_number`, `enteza_tipo_evento_id`, `enteza_hora_evento`,
`enteza_hora_entrega`, `enteza_hora_recogida`, `enteza_lugar_id`.

| Método | Qué hace |
|---|---|
| `_enteza_portal_escribir_evento(evento)` | Valida contra lista blanca (`tipo_id`, `comensales`, `hora_evento`, `hora_entrega`, `hora_recogida`, `lugar_id`, `lugar_libre`) y escribe solo las claves que llegan. Vacío se admite (borrador); un valor mal formado, no |
| `_enteza_portal_payload_evento()` | Datos del evento, ficha pública del lugar, `avisos_evento` (líneas de `enteza_avisos_evento`) y `faltan` |
| `_enteza_portal_faltan_evento()` | Lista de textos: tipo, comensales (1–100000), fecha, lugar. Lugar libre incompleto = falta |
| `_enteza_portal_exigir_evento()` | `UserError` con todo lo que falta |
| `_enteza_portal_buscar_lugares(texto)` | Mínimo 2 letras, cada palabra en nombre o localidad, solo activos, máximo 20 |
| `_enteza_portal_copiar_evento(origen)` | Para «Repetir» |

Reglas:
- `lugar_id` y `tipo_id` tienen que existir y estar **activos**. Comensales: entero, no booleano.
- Elegir un lugar del catálogo vacía el libre, y al revés. Nombre y localidad libres: sin espacios sobrantes y
  120 caracteres como máximo.
- Si el lugar o el tipo guardado se archiva después, el portal lo trata como no indicado: no lo devuelve y lo pide.
- «Repetir» copia del origen tipo, comensales y lugar (catálogo activo o libre) cuando tienen valor; ni fechas
  ni horas. El origen se lee con `_enteza_pedido_evento()`, por las ampliaciones.

**`models/enteza_lugar.py`** (nuevo, hereda `enteza.lugar`): `_enteza_portal_ficha()` con claves fijas: `id`,
`nombre`, `localidad`, `direccion`, `mapa`, `entrega`, `recogida`, `vehiculo`. Es el **único** sitio del portal
que convierte un lugar en datos. «Sin definir» no se envía.

**Cambios en ficheros existentes:**
- `sale_order_cesto.py`: `_enteza_portal_guardar(..., evento=None)`.
- `sale_order_catalogo.py`: la cabecera incluye el evento, y el catálogo la lista `event_types` (tipos activos).
- `sale_order_solicitud.py`: `action_enteza_portal_submit(..., evento=None)` guarda, exige evento, exige fechas y
  comprueba líneas, en ese orden. Repetir copia el evento. El aviso al comercial añade tipo, comensales y lugar.

**Rutas** (`controllers/api.py`, `jsonrpc`, `auth='user'`): `guardar` y `enviar` aceptan `evento`. Nueva
`/enteza_portal/solicitud/lugares` (`order_id`, `texto`).

### `enteza_asistente_boda` → 19.0.1.4.0
- `action_calcular()` se parte: `_rehacer_propuesta()` (borra, calcula y crea `linea_ids` y las notas) y, después,
  la disponibilidad como hoy. El puente usa solo la primera: no consulta existencias.
- `sale.order.enteza_boda_asistente_ids` y `enteza_boda_visible` llevan `groups='base.group_user'` (AC16).

### `enteza_portal_boda` 19.0.1.0.0 (nuevo)

Un campo nuevo, en `enteza.boda.asistente`: `enteza_portal_aplicado` (Json, solo lectura, `copy=False`): foto de
la última pasada, `{plazas, cantidades: {product_id: cantidad}}`. Sirve para AC12 (cambios que se perderían,
incluidos artículos borrados) y AC13. Ningún modelo nuevo.

**`models/sale_order.py`** (`sale.order`)
- `_enteza_portal_boda_disponible()`: tipo Boda, fecha, comensales, `enteza_boda_visible` y ningún cobro por plaza.
- Cobro por plaza = alguna línea con el artículo de plaza de los ajustes **o** con `enteza_boda_cobro` informado.
- `_enteza_portal_boda_exigir()`: `_enteza_portal_check_composing()` y lo anterior, o `UserError`. **Primera línea
  de las tres rutas**, antes de leer o crear el asistente.
- `_enteza_portal_payload_cabecera()`: añade `boda: {disponible, calculado_para, desfasado}`.
- `action_enteza_portal_repetir()`: tras `super()`, quita en el destino las marcas del asistente y la foto. El
  material copiado cuenta como puesto a mano.

**`models/asistente_portal.py`** (`enteza.boda.asistente`): navegación
- Pasos = `_pasos_activos()` menos `p1`, `p2`, `p9` y `resumen`; al final, la propuesta.
- Abrir: último asistente del pedido o uno nuevo; `_cargar_desde_pedido()`; `origen='nuevo'`; `color_filtro` vacío.
  Si cambiaron las plazas, `_al_salir('p1')` (ajusta la fila única de mesas y los camareros).
- Avanzar: guarda las respuestas del paso, `_validar_paso()`, `_al_salir()`, `_al_entrar()`. Retroceder: guarda lo
  que sea válido y no exige completar. Se reutilizan los métodos de la spec 008 sin tocarlos.
- El margen es el del registro (por defecto, el de los ajustes); no se pregunta ni se envía.

**`models/asistente_preguntas.py`**: tabla paso → preguntas (`nombre`, `tipo`, `etiqueta`, opciones). Es a la vez lo
que se pinta y la **lista blanca** de lo que se acepta: un campo fuera de su paso, o un id que no está entre las
opciones ofrecidas, se rechaza. Todas las opciones se filtran por la compañía del pedido o sin compañía.

| Paso | Preguntas |
|---|---|
| `p3` | Cinco momentos |
| `p4` | Mesa alta, su mantel, veladores, su mantel, ceniceros |
| `p5_mesas` | Filas (máx. 20): formato, comensales por mesa, plazas, presidencial. Se actualizan por id |
| `p5_silla`, `p5_cojin` | Silla; cojín o sin cojín |
| `p5_mantel` | Mantel por fila y servilleta. El muletón se propone solo. El color se filtra en el navegador |
| `p5_menu` | Platos, cuchara, pescado, postre, pan |
| `p5_vajilla`, `p5_cuberteria`, `p5_cristaleria` | Colección; en cristalería, además las copas |
| `p6`, `p7`, `p8` | Duración de la barra; té; camareros |

**`models/asistente_escribir.py`**: propuesta y escritura
- Propuesta: suma `linea_ids` por artículo. Cada fila: `product_id`, nombre, cantidad propuesta, envase, y si se
  conserva la cantidad del cliente, cuál es. Además `omitidos` (no servidos), `notas` y `se_perderan` (cantidad
  actual distinta de la foto). Se lista campo a campo; nunca se vuelca el registro.
- Escribir, en una transacción:
  1. Exigir `paso == 'resumen'` y que comensales y fecha del pedido sigan siendo los del cálculo; si no, error.
  2. Volver a filtrar por `_enteza_portal_productos_servidos()`.
  3. Artículo con línea sin marca del asistente: no se toca. Si además hubiera línea marcada, esa se borra.
  4. Artículo con línea marcada: se **escribe la cantidad** en la primera y se borran las sobrantes. Si el precio
     era manual o había descuento, se conservan.
  5. Artículo nuevo: una línea con `_enteza_portal_vals_linea()` y la marca, sin sección.
  6. Líneas y secciones marcadas que ya no se proponen: se borran.
  7. Actualizar `enteza_boda_huella` y la foto; nota interna (`mail.mt_note`) con comensales, omitidos y notas.
- Repetir la llamada deja el mismo resultado.
- `action_anadir()`: `super()` y, si el pedido es del portal, rehace la foto con las líneas marcadas.

**`controllers/boda.py`**, `jsonrpc`, `auth='user'`, con `enteza_json_endpoint` y `enteza_get_solicitud`:

| Ruta | Devuelve |
|---|---|
| `/enteza_portal/solicitud/boda/abrir` | Primer paso con sus respuestas |
| `/enteza_portal/solicitud/boda/paso` (`paso`, `sentido`, `respuestas`) | El paso siguiente o anterior, o la propuesta |
| `/enteza_portal/solicitud/boda/aplicar` | Cabecera, `lines` solo con artículo y cantidad, y omitidos. **Sin importes** |

## Views

Sin modelos nuevos: ningún modelo necesita vistas, menús ni acciones propias. «form + list only» no aplica.

**Backend**, `enteza_portal_pedidos/views/sale_order_evento_views.xml`: `sale_order_view_form_portal_evento`, hereda
`enteza_portal_pedidos.sale_order_view_form_portal`. Añade, antes de las líneas, un aviso visible con
`enteza_portal_lugar_pendiente`: «Lugar por dar de alta: nombre · localidad».

**Páginas del portal**: `portal_solicitud_resumen` añade tipo, comensales, hora y lugar a «Datos del evento».

**Rejilla (OWL), `enteza_portal_pedidos`:**
- `grid/event_data.{js,xml}`: tipo, comensales, hora y lugar. Horas de entrega y recogida, plegadas.
- `grid/venue_picker.{js,xml}`: buscador, ficha del lugar y «No encuentro el lugar» (nombre y localidad).
- `request_service.js`: `evento` se combina campo a campo con lo pendiente; `llamar(ruta, params)` público.
- `submit_review`: muestra los datos del evento. `onRepasar` usa `order.faltan`.
- **Punto de extensión**: categoría de registro `enteza_portal_solicitud`, con `{Acceso, Panel}`. La rejilla pinta
  `Acceso` bajo los datos del evento y, si se abre, `Panel` en lugar de la lista. Vacía, no cambia nada.
- `request_grid.js` está ya en 500 líneas: antes de añadir nada, sacar el bloque de filtros a otro fichero.

**Asistente (OWL), `enteza_portal_boda/static/src/boda/`:** `boda_acceso` (botón y aviso de AC13), `boda_panel`
(navegación), `boda_pregunta` (pinta cada tipo de pregunta), `boda_mesas`, `boda_propuesta` (lista y confirmación)
y `boda.scss`. Una pregunta por pantalla, una columna a 390 px, botones fijos abajo.

**Orden obligatorio en el navegador**, para que un guardado no borre lo añadido:
1. Guardar todo y esperar antes de abrir el panel; si falla, no se abre.
2. Con el panel abierto no hay autoguardado.
3. Tras aplicar, el cesto en pantalla pasa a ser `lines` de la respuesta y se borra el borrador local.
4. `guardar({})` refresca los importes por la ruta normal. Si falla, el cesto ya es correcto.

## Security

**Grupos**: ninguno nuevo. **`ir.model.access.csv`**: sin cambios y sin fichero en el puente (no hay modelos).

| Modelo | Portal | Comercial | Responsable |
|---|---|---|---|
| `enteza.lugar`, `enteza.tipo.evento` | nada | como spec 014 | como spec 014 |
| `enteza.boda.*` | nada | como spec 008 | como spec 008 |

**Reglas de registro**: ninguna nueva. Las del asistente (compañía y comercial del pedido) ya cubren los registros
que nacen desde el portal, porque dependen del pedido.

**Rutas**: todas `auth='user'`. Orden fijo: `enteza_get_solicitud()` (permiso del portal, empresa y que sea
solicitud) → `_enteza_portal_check_composing()` → en boda, además, disponibilidad. Lo ajeno responde igual que lo
inexistente. `enteza_json_endpoint` deshace todo si algo falla.

**`sudo()`**: no se añade ninguno antes de esas comprobaciones. El pedido ya sale con `sudo` de
`enteza_get_solicitud`, y lugares, tipos y asistente se leen desde su entorno. Hace falta porque el portal no
tiene permisos sobre ellos. Como `sudo` salta las reglas, cada búsqueda filtra **de forma explícita** por activo y
por compañía del pedido. Los métodos nuevos empiezan por `_`: no se pueden llamar por RPC.

**Salida de datos**: siempre por lista de claves. No salen contacto, metre, teléfonos, correo, observaciones de
acceso, excepciones de horario, cobro, precio, margen, bodas anteriores ni existencias.

**Entrada de datos**: tipos, rangos, longitudes y pertenencia a las opciones, en el servidor. OWL y QWeb escapan el
texto del cliente; las notas del chatter se montan con `Markup` y parámetros.

**Campos**: los de lugar libre y los dos del asistente en `sale.order`, solo para usuarios internos.

## Manifest

`enteza_portal_boda/__manifest__.py`: versión 19.0.1.0.0, `OPL-1`, `auto_install=False`, `application=False`.
- `depends`: `['enteza_portal_pedidos', 'enteza_asistente_boda']`.
- `data`: `[]`.
- `assets`: `web.assets_frontend` → `enteza_portal_boda/static/src/**/*`.

`enteza_portal_pedidos`: mismas dependencias; en `data`, `views/sale_order_evento_views.xml` detrás de
`views/sale_order_views.xml`. `rental_custom` y `enteza_asistente_boda`: solo versión.

Sin migraciones: las columnas nuevas pueden estar vacías.

### Fases

1. **F1, evento**: `rental_custom` y `enteza_portal_pedidos` (AC1–AC6), con las pruebas existentes adaptadas.
   Se entrega y se prueba sola.
2. **F2, asistente en el servidor**: `enteza_asistente_boda` y el puente con sus rutas (AC7, AC9–AC16).
3. **F3, asistente en pantalla**: componentes OWL y prueba en móvil (AC8).
4. **F4, cierre**: instalación limpia con y sin asistente, documentación (AC17).

Pruebas existentes que hay que adaptar, porque enviar exige más datos: `tests/common.py` (`enviada`),
`test_submit_flow.py`, `test_fechas.py`, `test_firma.py` y `test_portal_http.py`. Las que esperan un error al enviar
tienen que mandar el evento completo, para que fallen por su motivo.

## Reports

no reports needed

## Tours

no tours needed. No consta que la copia de pruebas tenga Chrome. El servidor se prueba con `TransactionCase` y
`HttpCase`, y las pantallas, a mano en la copia, también a 390 px.

## Demo data

no demo data. Las pruebas crean sus propios datos.

## Documentation

En castellano, sin traducciones.
- `enteza_portal_boda/readme/`: `DESCRIPTION`, `USAGE`, `CONFIGURE` (ajustes por compañía), `CONTRIBUTORS`, `HISTORY`.
- `enteza_portal_pedidos/readme/`: `USAGE` (datos del evento, lugar por dar de alta) e `HISTORY`.
- `rental_custom/readme/HISTORY.md`.
- `.claude/skills/odoo19-dev/references/catalogo-modulos.md`: el módulo nuevo.
