# Architecture — 008 Asistente de pedido de alquiler para bodas

Diseño y plan de desarrollo del módulo `enteza_asistente_boda` para la spec 008.
Revisión 2.4 (18-12-2026), alineada con la **revisión 4.1 de la spec** (aprobada el 18-12-2026).
Pendiente de la aprobación de esta arquitectura.

> **Al final hay seis secciones de cambios: revisión 3, 3.1, 4, 4.1, 5 (arquitectura 2.4) y 6
> (D6 y D7 en la copia de pruebas).**
> Mandan sobre el cuerpo de este documento y sobre `guia-implementacion.md`. Entre ellas, manda la
> más reciente.

Documentos que acompañan a este:
- `guia-implementacion.md`: guía de implementación paso a paso, para el agente de programación.
- `test-plan.md`: cada criterio de aceptación con su prueba automática y su prueba en pantalla.
- `semilla_propuesta.py`: la configuración inicial con los 130 códigos de artículo comprobados
  por RPC. Se copia a `data/semilla.py`.

Cambios de la 2.1 respecto a la 2:
- Medidas de mantel con su factor en un O2m (`medida_ids`), en vez de un texto y un factor único.
  La imperial lleva 1,5 manteles de 360X360 pero 1 de 183X76.
- Formato de mesa con uso `velador`, aparte del cóctel.
- Mesas del banquete por filas, cada una con su mantel y su muletón. La presidencial es una fila
  más.
- Reglas con `producto_reserva`, para cuando la colección elegida no tiene la pieza.
- Las colecciones se siembran con piezas fijadas a mano, no se deducen por palabras clave.
- R1 y R2, con evidencia nueva (ver «Riesgos»).

Principios:
- **KISS**: el cliente web estándar, con el mínimo JavaScript.
- **Configuración en datos**: nada de tablas de factores en el código.
- **Reutilización**: el envase y la disponibilidad ya existen en el repositorio.
- **Riesgo cero al instalar**: no se escribe en artículos, pedidos ni clientes.

## Fuentes

| Qué | Fuente | Estado |
|---|---|---|
| Campos de `sale.order`: `warehouse_id`, `pricelist_id`, `is_rental_order`, `rental_start_date`, `rental_return_date`, `event_date`, `place_number` | RPC `fields` en `enteza` | Verificado |
| Campos de `sale.order.line`: `is_rental`, `start_date`, `return_date`, `reservation_begin`, `discount`, `price_unit`, `technical_price_unit`, `display_type`, `sequence` | RPC `fields` en `enteza` | Verificado |
| Colecciones: Monasterio (7 piezas), Liso (sin llano 27Ø), Versalles, Leyre y Baguette (completas), Ducado, Barón y Banquete (con copa de cava). Hay que excluir los artículos «CESTA …», que son de CAJAS-BAULES-CESTAS, y uno basura ([4223] … «(Alquiler) - 3469 uds.Q») | RPC `search` | Verificado |
| Envase: `product.template._enteza_envase_uom()` | `rental_custom/models/product_envase.py` | Leído |
| Disponibilidad: `enteza.disponibilidad.consultar(producto_ids, almacen_id, desde, hasta, cantidades)`. Devuelve una lista de dicts con `product_id`, `disponible`, `prestable` y `falta` | `enteza_prestamo_intercompania/models/enteza_disponibilidad.py:63` | Leído |
| Crear líneas de alquiler con `with_context(in_rental_app=True)` | Tests del repositorio (`enteza_portal_pedidos`, `enteza_prestamo_intercompania`) | Patrón usado, **no verificado en pantalla** para líneas creadas desde un asistente |
| Precio manual en la 19 (`technical_price_unit`: precio escrito a mano que no se recalcula) | Odoo 19 Community, `sale` | Campo verificado por RPC. **El comportamiento hay que probarlo** (R1) |
| Código Enterprise de `sale_renting` | — | **No leído**: falló el clon del repositorio privado |
| Los 130 códigos de la semilla: existen una sola vez, activos, `rent_ok`, `consu` y `is_storable` (salvo 3542, servicio), **sin compañía**. 26 tienen envase | RPC, 13-12-2026 | Verificado |
| Líneas [3542] de los últimos 3 meses: 368 de 369 con `is_rental=True`; `technical_price_unit` = 0 y `price_unit` > 0 en todas las que tienen precio | RPC | Verificado: así queda hoy un precio escrito a mano |
| `sale.order.line.start_date` y `return_date`: no almacenados (salen del pedido); `reservation_begin` almacenado y de solo lectura | RPC `fields_get` | Verificado |
| `consultar()` descarta los artículos que no son `is_storable` y no devuelve fila para ellos | `enteza_disponibilidad.py:100` | Leído |
| Crear una línea de alquiler llama a `rental_custom._get_pricelist_price` → `order._rental_set_dates()`, que puede escribir en la cabecera | `rental_custom/models/sale.py:382`; comentario en `enteza_portal_pedidos/models/sale_order.py` | Leído |
| Patrón de creación de líneas de alquiler en código de producción: `with_context(in_rental_app=True).create({..., 'product_uom_id': p.uom_id.id, 'is_rental': True})`. `in_rental_app` **no** pone `is_rental` por defecto | `enteza_portal_pedidos/models/sale_order.py:498-512` | Leído y en producción |
| XML ids: `sale_renting.rental_order_primary_form_view` (vista 1700), `sale_renting.menu_rental_config` (menú 388), `base.view_partner_form` con `group name="sale"` en la página `sales_purchases`, `sales_team.group_sale_salesman` (51) y `group_sale_manager` (53) | RPC | Verificado |
| Patas vintage: mediana de 4 patas bajas [4297] por tablero 180X80 o 180X120 | RPC, 355 pedidos de 12 meses | Verificado |

## Estructura del módulo

```
enteza_asistente_boda/
├── __manifest__.py            depends: sale_renting, rental_custom, enteza_prestamo_intercompania
├── __init__.py                post_init_hook = _sembrar_configuracion
├── hooks.py                   siembra la configuración (una vez, sin tocar artículos)
├── models/
│   ├── config.py              formatos de mesa, sillas, colecciones, reglas, colores
│   ├── res_partner.py         precio por plaza acordado (por compañía)
│   ├── sale_order.py          botón, enlace con el asistente, líneas marcadas
│   ├── asistente.py           el asistente: respuestas, pasos y navegación
│   ├── asistente_calculo.py   cálculo de la propuesta (funciones puras y pequeñas)
│   └── asistente_linea.py     líneas de la propuesta (resumen editable)
├── tools/medidas.py           medida de mantel y servilleta a juego (copia de medidas_referencia.py)
├── views/                     config_views.xml, asistente_views.xml, sale_order_views.xml,
│                              res_partner_views.xml, menus.xml
├── security/                  ir.model.access.csv, asistente_security.xml (reglas multicompañía)
├── data/semilla.py            las tablas de la spec como estructuras Python (las usa hooks.py)
├── tests/                     test_medidas, test_calculo, test_flujo, test_anadir, test_multicompania
└── readme/                    DESCRIPTION.md, USAGE.md, CONFIGURE.md (OCA)
```

Ningún fichero pasa de 500 líneas ni ninguna función de 50.

## Models

### Configuración (persistentes, editables por el responsable de ventas)

Los modelos de configuración llevan `company_id` opcional (vacío = las dos compañías), `active` y
`sequence`.

**`enteza.boda.formato.mesa`**

| Campo | Tipo | Notas |
|---|---|---|
| `name` | Char | «Redonda 180Ø» |
| `product_id` | M2o `product.product` | La mesa |
| `uso` | Selection `banquete` / `coctel` / `velador` | En qué paso aparece |
| `comensales` | Integer | AC12; en cóctel y velador significa «1 mesa por cada N plazas» |
| `medida_ids` | O2m `enteza.boda.formato.medida` | Cada fila: `medida` (Char normalizado, «360X360», «80-120», «180Ø») y `factor` (manteles por mesa, por defecto 1,0) |
| `sin_mantel` | Boolean | Tableros vintage y mesa alta bambú |
| `muleton_ids` | M2m `product.product` | En orden de preferencia; el primero es el propuesto |
| `piezas_extra_ids` | O2m `enteza.boda.formato.extra` | Patas vintage: `product_id` + `por_mesa` |

**`enteza.boda.silla`**

| Campo | Tipo | Notas |
|---|---|---|
| `product_id` | M2o | La silla |
| `cojin_ids` | M2m `product.product` | Orden = preferencia (de la tabla de la spec) |

**`enteza.boda.coleccion`**

| Campo | Tipo | Notas |
|---|---|---|
| `name` | Char | |
| `tipo` | Selection `vajilla` / `cuberteria` / `cristaleria` | |
| `pieza_ids` | O2m `enteza.boda.coleccion.pieza` | Cada pieza: `pieza` (Selection, ver abajo) + `product_id` |

Piezas posibles:
- **Vajilla**: `presentacion`, `llano`, `hondo`, `postre`, `pan`, `plato_cafe`, `taza_cafe`,
  `taza_te`.
- **Cubertería**: `tenedor_mesa`, `cuchillo_mesa`, `cuchara_mesa`, `tenedor_pescado`,
  `pala_pescado`, `tenedor_postre`, `cuchara_postre`, `cuchillo_postre`, `cuchara_moka`.
- **Cristalería**: `copa_agua`, `copa_tinto`, `copa_blanco`, `copa_cava`.

**`enteza.boda.regla`**: el corazón configurable del cálculo.

| Campo | Tipo | Notas |
|---|---|---|
| `momento` | Selection `coctel` / `banquete` / `barra` / `cafe` / `sala` | |
| `condicion` | Selection | `siempre`, `cuchara`, `pescado`, `postre`, `pan`, `te`, `copa_agua`, `copa_tinto`, `copa_blanco`, `copa_cava`, `ceniceros`, `veladores` |
| `destino` | Selection | `producto` (fijo) o `pieza` (sale de la colección elegida) |
| `product_id` | M2o | Si el destino es `producto` |
| `pieza` | Selection | Si el destino es `pieza` |
| `base` | Selection `plaza` / `plato` / `cada_n` / `camarero` / `fija` | |
| `factor` | Float | Factor de la base; en `cada_n`, el valor de N |
| `aplica_margen` | Boolean | |
| `factor_duracion` | Boolean | Barra: se multiplica por el factor de la duración |
| `producto_reserva_id` | M2o `product.product` | Solo con destino `pieza`: se usa si la colección elegida no tiene la pieza. Vacío = la regla se omite y se anota en el resumen |
| `sequence`, `active`, `company_id` | | Comunes a la configuración |

**`enteza.boda.ajustes`**: un registro por compañía, accesible desde el menú de configuración.

| Campo | Notas |
|---|---|
| `servilleta_defecto_id` | [4355] |
| `servilleta_coctel_id` | [4025] |
| `servilleta_coctel_factor` | 1,0 por plaza (pendiente de validar) |
| `producto_plaza_id` | [3542] |
| `margen_defecto` | 10 |
| `duracion_corta` / `duracion_larga` | 0,7 / 1,3 |
| `plazas_por_camarero` | 10 |
| `colores` | Char: «BEIGE,BLANCO,GRIS,MARFIL,NEGRO,VERDE,ROSA,AZUL,TRIGO,ORO,MOSTAZA…» |

Las mesas, sillas, cojines, muletones y servilletas de las tablas de la spec son configuración
**sembrada** (ver «Datos iniciales»), no reglas. Las reglas cubren lo demás: barra, cóctel, sala,
café y piezas de colección.

### `res.partner` (`models/res_partner.py`)

| Campo | Tipo | Notas |
|---|---|---|
| `enteza_precio_plaza` | Float, `company_dependent=True` | «Precio por plaza acordado». Cada compañía tiene el suyo (AC18). Lo editan los responsables de ventas (`groups` en la vista) |

Método `_enteza_precio_plaza_sugerido(company)`:
- devuelve el campo si es > 0;
- si no, el último `price_unit` > 0 de una línea [3542] de un pedido confirmado del cliente en esa
  compañía (`search` con `order='id desc'`, `limit=1`);
- si no hay ninguno, 0.

### `sale.order` y `sale.order.line` (`models/sale_order.py`)

| Campo o método | Notas |
|---|---|
| `sale.order.enteza_boda_asistente_ids` | O2m al asistente (historial) |
| `sale.order.enteza_boda_visible` | Compute no almacenado para el botón: `is_rental_order` y `state in ('draft','sent')` y sin `rental_order_id` (AC1) |
| `action_enteza_asistente_boda()` | Abre el último asistente del pedido o crea uno nuevo, con respuestas precargadas (AC21) |
| `sale.order.line.enteza_boda_asistente_id` | M2o, `copy=False`, `index=True`. Marca las líneas creadas por el asistente (AC16, AC20) |

### El asistente (`models/asistente.py`)

`enteza.boda.asistente` es un **`models.Model` persistente** y no un `TransientModel`. Motivo: AC21
pide recuperar las respuestas al reabrirlo, y los transitorios se borran solos.
- Una tarea programada borra los asistentes de más de 90 días cuyo pedido ya no está en borrador.
- Se puede quitar si se prefiere conservarlos.

Respuestas, una por campo, agrupadas por paso:

| Paso | Campos |
|---|---|
| P1 | `order_id`, `company_id` (related), `plazas` (Integer, obligatorio > 0), `fecha_boda`, `fecha_inicio`, `fecha_fin`, `warehouse_id`, `origen` (`nuevo` / `anterior`), `pedido_anterior_id` (dominio: pedidos de alquiler del cliente con plazas) |
| P2 | `cobro` (`plaza` / `articulo`), `precio_plaza` |
| P3 | `con_coctel`, `con_banquete`, `con_barra`, `con_cafe`, `con_sala` (Boolean, por defecto True) |
| P4 | `mesa_coctel_id` (formato con uso `coctel`, vacío = ninguna), `mantel_coctel_id`, `con_veladores`, `mantel_velador_id`, `con_ceniceros` |
| P5 | `mesa_ids` (O2m `enteza.boda.asistente.mesa`, ver abajo), `silla_id` (M2o `enteza.boda.silla`), `cojin_id`, `color_filtro`, `servilleta_id`, `platos` (1–3), `con_cuchara`, `con_pescado`, `con_postre`, `con_pan`, `vajilla_id`, `cuberteria_id`, `cristaleria_id`, `copa_agua`, `copa_tinto`, `copa_blanco`, `copa_cava` |
| P6 | `duracion_barra` (`corta` / `normal` / `larga`) |
| P7 | `con_te` |
| P8 | `camareros` |
| P9 | `margen` (Selection 0 / 5 / 10 / 15) |
| Navegación | `paso` (Selection `p1`…`p9`, `resumen`); `linea_ids` (O2m `enteza.boda.asistente.linea`); `notas_calculo` (Text, solo lectura: reglas omitidas y por qué) |

**`enteza.boda.asistente.mesa`** (filas de mesas del banquete, `ondelete='cascade'`):

| Campo | Notas |
|---|---|
| `formato_id` | M2o formato con uso `banquete` |
| `comensales` | Integer; por defecto el del formato. Editable (presidencial, mesas de 8 en un salón pequeño) |
| `presidencial` | Boolean, solo informativo en el chatter |
| `plazas` | Integer: plazas que se sientan en esa fila |
| `numero` | Integer: compute almacenado y editable, ⌈plazas ÷ comensales⌉ |
| `mantel_id`, `muleton_id` | Con dominio por fila: `mantel_dominio_ids` (manteles cuya medida está en `formato_id.medida_ids`, filtrados por el `color_filtro` del asistente) y `muleton_dominio_ids` (`formato_id.muleton_ids`) |

Por defecto, al pasar de P1 a P5.1 se crea una sola fila: formato 180Ø con todas las plazas. La
suma de `plazas` de las filas debe ser igual a las plazas del asistente: `_validar_paso` lo
comprueba al salir de P5.1. La silla, el cojín y la servilleta son únicos para todo el banquete.

**Navegación**
- `action_siguiente()` y `action_atras()` calculan el siguiente paso **visible** con una lista
  ordenada y una función `_pasos_activos()`, que salta las ramas no marcadas en P3 y P5.3 si no hay
  cojines.
- Ambas devuelven la acción que reabre el mismo registro en un diálogo (`target='new'`).
- Antes de avanzar, `_validar_paso()` lanza un `UserError` en castellano: por ejemplo, plazas ≤ 0.

**Dependencias entre respuestas (AC7)**
- `@api.onchange('silla_id')` borra `cojin_id` si no está entre los compatibles y propone el
  primero.
- En la fila de mesa, `@api.onchange('formato_id')` borra el mantel y el muletón si ya no
  encajan y propone el primer muletón del formato.
- Al salir de P5.4, la servilleta se propone a partir del mantel de la **primera fila**
  (`tools/medidas.servilleta_a_juego`); si no hay, la de los ajustes.

Los dominios de los campos de opción se calculan con campos `*_dominio_ids` (compute M2m no
almacenados), que es el patrón de la 19 para dominios dinámicos:
- `cojin_dominio_ids`: los `cojin_ids` de la silla.
- `mantel_dominio_ids` (en la fila de mesa): los manteles activos cuya medida normalizada está en
  las medidas del formato, ordenados por uso.
- `silla_dominio_ids`.
- `coleccion_*_dominio_ids`.

**Orden por uso**: `_uso_12_meses(product_ids)` agrupa las líneas de pedidos confirmados de los
últimos 365 días (`read_group` por `product_id`). Se calcula una vez por apertura del asistente.

### Cálculo (`models/asistente_calculo.py`)

Funciones pequeñas y puras sobre las respuestas, fáciles de probar:

```
_cantidad(base, factor, plazas, mesas, platos, camareros, margen, aplica_margen) -> float
_redondear_envase(product, qty) -> int        # techo al múltiplo de N del envase; si no, techo a 1
_mesas_necesarias(plazas, formato) -> int     # ceil(plazas / comensales)
_propuesta() -> list[dict]                    # {momento, product_id, qty, origen}
```

`_propuesta()` encadena:
1. Mesas, sillas, cojines, manteles, muletones, servilletas y extras de mesa, a partir de la
   configuración.
2. Las reglas activas de los momentos marcados cuya `condicion` se cumple. El destino `pieza` se
   resuelve con la colección elegida, y si la colección no tiene esa pieza, la regla se omite y se
   anota.
3. Se agrupa por artículo y momento.
4. Se redondea al envase (AC9).

Modo «boda anterior» (AC11):
- Se escalan las líneas de material del pedido origen. Se excluyen las de servicio
  (`type='service'`), las de faltas y las secciones.
- Luego se redondea al envase.

`action_calcular()` (P9 → resumen):
1. Borra y recrea `linea_ids`.
2. Llama **una vez** a `enteza.disponibilidad.consultar(ids, warehouse_id, fecha_inicio, fecha_fin,
   cantidades)`.
3. Rellena en cada línea `disponible`, `prestable` y `falta`.

### Líneas de la propuesta (`models/asistente_linea.py`)

`enteza.boda.asistente.linea` (persistente, `ondelete='cascade'`):

| Campo | Notas |
|---|---|
| `momento` | Selection |
| `product_id` | Editable; dominio = misma categoría que el original |
| `product_uom_qty` | Editable |
| `envases` | Compute; reutiliza `_enteza_envase_uom` |
| `disponible`, `prestable`, `falta` | Float, solo lectura |
| `estado` | Compute `ok` / `falta`; decoración roja (AC14) |
| `accion_existente` | Selection `dejar` / `sumar` / `sustituir`. Solo visible si el artículo ya está en el pedido en una línea que no es del asistente (AC20) |

Al cambiar la cantidad o el artículo **no** se vuelve a consultar la disponibilidad
automáticamente: hay un botón «Recalcular disponibilidad». Así no se lanza una consulta en cada
pulsación.

### Añadir al pedido (`asistente.action_anadir()`)

Todo en una transacción. Si algo falla, no se crea nada.
1. Comprueba de nuevo que el pedido está en borrador o enviado (AC1).
2. Borra las líneas del pedido con `enteza_boda_asistente_id` de **asistentes de ese pedido**, y las
   secciones que creó: «sus propias líneas se sustituyen» (AC20).
3. Por cada momento con líneas crea una sección (`display_type='line_section'`) y, debajo, las
   líneas, con `sale.order.line.with_context(in_rental_app=True).create(vals)`:
   - `order_id`, `product_id`, `product_uom_qty`;
   - `enteza_boda_asistente_id`;
   - `is_rental=True`;
   - las fechas las hereda del pedido; ver R2.
4. Para las líneas que el comercial ya tenía y en las que marcó `sumar` o `sustituir`: `write` de
   la cantidad. Con `dejar`, no se toca nada.
5. Cobro por plaza (AC17):
   - pone `discount = 100` en las líneas de material creadas;
   - crea o actualiza **una** línea [3542] con `product_uom_qty = plazas` y `price_unit =
     precio_plaza` (precio manual: ver R1).
6. `order.place_number = plazas`; `order.event_date = fecha_boda` si el comercial la cambió. Las
   fechas del alquiler se escriben solo si cambiaron (R2).
7. `message_post` con el resumen de las respuestas, en HTML simple y castellano (AC21).
8. Devuelve `{'type': 'ir.actions.act_window_close'}` y el formulario del pedido se recarga.

Rendimiento: unas 60 líneas por pedido, creadas en **una sola** llamada `create(vals_list)`.

## tools/medidas.py

```
normalizar_medida(nombre) -> str | None
    "MANTEL GRIS 3,60X3,60 CAIRO-LINO 430" -> "360X360"
    "MANTEL NEGRO 1.83X0.76 STRECH"        -> "183X76"
    "MANTEL BLANCO 0,80-120 -3X3 ..."      -> "80-120"
    "MANTEL BEIGE 270X270 ..."             -> "270X270"
servilleta_a_juego(mantel, servilletas, colores) -> clave | None
    Casa por colección: palabras del nombre sin «MANTEL/SERVILLETA», sin la medida y sin los
    colores. Si los dos llevan color y no coincide, no casa. BLANCO = BLANCA. Excluye las de
    aperitivo y prefiere la que no es «(copia)».
```

La implementación de referencia está en `medidas_referencia.py`, en esta carpeta. Se probó el
13-12-2026 con los 124 manteles y las 50 servilletas reales: 118 manteles con medida
(360X360: 79) y 6 sin ella. Se copia tal cual.

## Views

| Vista | Contenido |
|---|---|
| `sale.order` form (hereda la de alquiler `sale_renting.rental_order_primary_form_view`) | Botón «Asistente de boda» en la cabecera, `invisible="not enteza_boda_visible"` |
| `enteza.boda.asistente` form (diálogo) | Un `<group>` por paso con `invisible="paso != 'p1'"`…; barra de pasos con el widget `statusbar` sobre `paso`; botones Atrás / Siguiente / Calcular / Añadir. Sin JS propio |
| Resumen | Lista editable de `linea_ids` agrupada por `momento`, con `decoration-danger="estado == 'falta'"` y columnas de envases, disponible y falta |
| Opciones con imagen | Sillas, manteles y colecciones con el widget `many2one` y `context="{'display_default_code': False}"`. Si en la prueba en pantalla se echa de menos ver la foto, en v2 se usa el widget `kanban` del x2many (sigue sin JS propio) |
| Configuración | Alquiler → Configuración (`sale_renting.menu_rental_config`) → Asistente de boda: Formatos de mesa · Sillas y cojines · Colecciones · Reglas · Ajustes. Listas editables |
| `res.partner` | Campo «Precio por plaza acordado» con xpath `//group[@name='sale']` de `base.view_partner_form` (página `sales_purchases`), `groups="sales_team.group_sale_manager"`. El comercial no lo ve |

## Security

| Modelo | Comercial (`sales_team.group_sale_salesman`) | Responsable (`sales_team.group_sale_manager`) |
|---|---|---|
| Configuración (`enteza.boda.*` salvo el asistente) | Lectura | CRUD |
| `enteza.boda.asistente`, `.linea` y `.mesa` | CRUD | CRUD |

- **Reglas multicompañía** (`ir.rule`) en todos los modelos con `company_id`:
  `['|', ('company_id', '=', False), ('company_id', 'in', company_ids)]`.
- **Lectura del pedido**: el asistente solo se abre desde un pedido que el usuario puede escribir.
  `action_anadir` hace `order.check_access('write')`.
- **Sin `sudo`** salvo en `_uso_12_meses`, que solo devuelve recuentos por artículo, sin datos de
  clientes, y va filtrado por la compañía activa. Se documenta en el código.
- `enteza_precio_plaza` solo es editable por responsables. El comercial puede cambiar `precio_plaza`
  en el asistente, que afecta solo a ese pedido (AC18).

## Datos iniciales (post_init_hook)

`hooks._sembrar_configuracion(env)` se ejecuta **solo al instalar**, así que una actualización no
pisa nada (AC23). Es idempotente: si ya existen los ajustes de una compañía, no hace nada.
- Busca los artículos por `default_code` (las tablas de la spec, en `data/semilla.py`). Si alguno no
  existe o está archivado, lo omite y lo anota en el log. No falla.
- Crea:
  - formatos de mesa con comensales, medidas, factor de mantel y muletones;
  - sillas con sus cojines (tabla de la spec);
  - reglas de barra, cóctel, sala y café con los factores de la tabla de proporciones;
  - reglas de pieza para vajilla, cubertería y cristalería;
  - ajustes por compañía.
- Las colecciones se crean con las piezas **fijadas a mano** en `semilla_propuesta.py`, a partir
  del catálogo real. No se deducen por palabras clave: es más simple y logística lo revisa en
  una tabla. Ya excluyen los «CESTA …», las «(copia)» y el artículo basura de [4223]. En la
  cristalería, agua = la de mayor capacidad sin CAVA y tinto = la siguiente (pendiente de
  validar, spec §Pendiente 4).
- **No escribe en ningún modelo que no sea del módulo**: ni artículos, ni pedidos, ni clientes. Esto
  se comprueba en la revisión de seguridad.

## Manifest

```python
{
    'name': 'Enteza - Asistente de boda para pedidos de alquiler',
    'version': '19.0.1.0.0',
    'category': 'Sales/Rental',
    'author': 'Enteza',
    'license': 'OPL-1',
    'depends': ['sale_renting', 'rental_custom', 'enteza_prestamo_intercompania'],
    'data': ['security/asistente_security.xml', 'security/ir.model.access.csv',
             'views/config_views.xml', 'views/asistente_views.xml',
             'views/sale_order_views.xml', 'views/res_partner_views.xml', 'views/menus.xml',
             'data/cron.xml'],
    'post_init_hook': '_sembrar_configuracion',
    'installable': True,
}
```

Antes de dar por buena la lista de dependencias, comprobar por RPC que los tres módulos están en
`installed`. Lo estaban el 13-12-2026.

## Tests (escritos, no ejecutables en este hosting)

| Fichero | Cubre |
|---|---|
| `test_medidas.py` | `normalizar_medida` con los nombres reales (3,60X3,60 = 360X360; 1.83X0.76; 0,80-120); `coleccion_textil` (Estepa ↔ Servilleta Estepa) — AC5 |
| `test_calculo.py` | Las bases y el margen (AC8); el redondeo al envase, 930 → 950 (AC9); **el ejemplo de 200 plazas** (AC10); el modo mixto de mesas; la presidencial |
| `test_flujo.py` | Pasos activos según P3 (AC3); el cojín se borra al cambiar de silla (AC4, AC7); plazas obligatorias (AC2); botón visible solo en borrador o enviado (AC1) |
| `test_anadir.py` | Secciones y líneas de alquiler (AC16); el pedido sigue en borrador; por plaza: descuento 100 y línea [3542] con el precio (AC17); no duplica y sustituye sus propias líneas (AC20); `place_number`; mensaje en el chatter |
| `test_multicompania.py` | Usuario de Stileum sin `sudo`: configuración, precio por plaza de su compañía y disponibilidad en JER (AC24) |
| `test_semilla.py` | El hook es idempotente y no escribe en `product.*`, `sale.order` ni `res.partner` (AC23) |

La disponibilidad se prueba con `stock.quant` y `action_apply_inventory()`, como en los tests de
`enteza_prestamo_intercompania`.

## Plan de desarrollo (fases)

| Fase | Entrega | Criterio de paso |
|---|---|---|
| D1 | Modelos de configuración, seguridad, menús, `tools/medidas.py` y hook de siembra. Ensayo del hook **en simulación**: un script RPC de solo lectura reproduce lo que sembraría y lo enseña en una tabla para que logística lo valide | Logística valida los formatos, comensales, cojines y colecciones sembrados |
| D2 | Asistente P1–P9 con navegación, dominios dependientes y onchanges | Recorrido completo en pantalla sin errores |
| D3 | Cálculo, resumen con disponibilidad, edición del resumen | El ejemplo de 200 plazas cuadra (AC10) |
| D4 | Añadir al pedido, cobro por plaza, precio acordado en el cliente, chatter, reapertura | AC16–AC21 en un presupuesto de prueba |
| D5 | Validación estática (los tres scripts de validación del repositorio), revisión de seguridad, readme OCA | Validadores en verde; `security-report.md` APPROVED |
| D6 | Despliegue: commit → push (confirmados por separado) → `invoke git-aggregate` → Actualizar lista → Instalar → `state` por RPC | `installed` y configuración sembrada en las dos compañías |
| D7 | Prueba en pantalla con un comercial de cada compañía: 3 bodas reales recientes rehechas con el asistente sobre presupuestos nuevos en borrador, que se borran después | Diferencia de líneas y cantidades frente al pedido real, medida y aceptada |

**Prueba en producción.** No hay entorno de pruebas. D7 crea presupuestos **en borrador** que no
reservan stock ni facturan, y se borran después. **Se pide confirmación** antes de crearlos.

## Riesgos y preguntas para el desarrollador

- **R1 — Precio manual de la plaza.** En la 19, `price_unit` se recalcula con la tarifa salvo que
  sea manual (`technical_price_unit`).
  - Evidencia nueva [RPC]: las 368 líneas [3542] de 3 meses tienen `technical_price_unit` = 0 y
    `price_unit` > 0, y conservan el precio. Es lo que deja hoy escribir el precio a mano.
  - El asistente hace lo mismo: crea la línea **con `price_unit` en los valores del `create`** y
    no toca `technical_price_unit`. Después lo relee y, si no es el escrito, lanza `UserError`
    (la transacción se deshace).
  - Queda por probar en el presupuesto de D4 que sobrevive a cambiar las fechas y los días
    facturables (`rental_custom` llama a `_recompute_rental_prices`). Si no sobrevive, falla
    igual que hoy a mano: se anota y no bloquea la v1.
  - Mismo análisis para `discount = 100`: es un compute de la tarifa en la 19 y se escribe en el
    `create`, como hoy a mano.
- **R2 — Fechas de las líneas.** En la 19 las fechas del alquiler viven en el pedido
  (`rental_start_date` y `rental_return_date`). Evidencia nueva [RPC]: `start_date` y
  `return_date` de la línea **no se almacenan**, así que salen del pedido. `enteza_portal_pedidos`
  crea líneas así en producción con `is_rental=True` explícito, porque `in_rental_app` no lo pone
  solo. Riesgo bajo; se confirma en pantalla en D4.
  - Si el comercial cambia las fechas en P1, se escriben **en el pedido antes** de crear las
    líneas.
- **R3 — Descuento del 100 % y la contabilidad.** Es lo que se hace hoy a mano, así que no cambia
  nada en la facturación ni en `sale_rental_income_account`. Aun así, se revisa una factura de
  prueba con contabilidad antes de D7.
- **R4 — Disponibilidad con muchas líneas.** `consultar` con 60 artículos en una sola llamada. Medir
  el tiempo en D3; si pasa de 3 s, consultar en segundo plano al abrir el resumen.
- **R5 — Nombres sucios en el catálogo** («(copia)», «(Alquiler) - 3469 uds.Q»). La siembra los
  filtra y la configuración permite corregir a mano. Conviene limpiar el catálogo aparte, y no lo
  hace este módulo.
- **R7 — Artículos no almacenables.** `consultar()` no devuelve fila para ellos (3542 es servicio).
  En el resumen, la columna de disponibilidad queda vacía con el texto «sin control de stock» y
  no se marca en rojo.
- **R6 — Albaranes.** Si la gerencia reactiva los albaranes de alquiler, el asistente no cambia: crea
  líneas de pedido y no movimientos. Hay que volver a probar AC13 con el motor de disponibilidad
  (regresión R2 del plan de logística).

## Cambios por la revisión 3 de la spec

Esta sección manda sobre lo anterior y sobre `guia-implementacion.md`.

| AC | Cambio de diseño |
|---|---|
| AC2 | `_validar_paso('p1')` también exige que `warehouse_id.company_id == order.company_id`. Valor inicial de las plazas: la **suma** de las líneas [3542] |
| AC2b | `_escribir_cabecera` guarda `{campo: (antes, después)}` de lo que cambia, y `_resumen_html` lo pinta en una tabla «Cambios en el pedido». Si nada cambió, no se escribe nada salvo `place_number` |
| AC5 | El orden por uso es obligatorio: opción A de la guía (§4.5, `name_search` con contexto). Si la comprobación en Community 19 dice que no es viable, **se para y se pregunta** (ya no vale la opción B sin aprobación) |
| AC6 | El dominio de material añade `('uom_id', '=', ref('uom.product_uom_unit'))`. `_propuesta` descarta, y anota en `notas_calculo`, toda configuración o regla con un artículo archivado o que no cumpla AC6 |
| AC7 | `_al_salir('p1')`: si hay una sola fila de mesas, `fila.plazas = plazas`; los `camareros` se recalculan siempre. `_al_salir('p5_mantel')`: la servilleta se propone de nuevo si cambió el mantel de la primera fila |
| AC11 | Dominio de `pedido_anterior_id`: `order_id.company_id`, `partner_id child_of commercial_partner_id`, `is_rental_order`, `state='sale'`, `rental_order_id=False`, con plazas conocidas. Se muestran los 10 más recientes (`limit=10, order='date_order desc'` en un compute `pedido_anterior_dominio_ids`). **Sin margen**: en ese modo no se pasa por P9 y `con_margen` no se llama. Las líneas omitidas se anotan |
| AC15 | La lista del resumen permite **crear** líneas (`editable="bottom"`). Nueva línea: `momento` obligatorio y `product_id` con el dominio de AC6. Una cantidad editada no se redondea; `envases` muestra decimales y la celda se pinta en naranja (`decoration-warning`) si no es múltiplo, con el mismo criterio que `rental_custom` (`_enteza_envase_error_multiplo`) |
| AC17 | **Antes de nada**, en `action_anadir`: si `cobro == 'plaza'` y el pedido tiene más de una línea del `producto_plaza_id`, `UserError` («El pedido tiene N líneas de precio por plaza; deja una sola y vuelve a añadir»). `_aplicar_existentes` pone `discount = 100` en las líneas manuales con `sumar` o `sustituir` si el cobro es por plaza. Si `order.currency_id != order.company_id.currency_id`, `UserError` en el cobro por plaza. Precio sugerido: siempre de `partner_id.commercial_partner_id` |
| AC17b | Sin código nuevo. Es la prueba P-03 del test-plan, y ahora **bloquea** el visto bueno |
| AC19 | `action_calcular`, con cobro por artículo y una línea [3542] en el pedido: se añade a `notas_calculo` el aviso en rojo (`aviso_plaza` Boolean con `decoration-danger` en la vista). No se borra la línea |
| AC20 | Campo nuevo `sale.order.line.enteza_boda_huella` (Char, `copy=False`): `"qty|price_unit|discount"` en el momento en que el asistente crea la línea. `action_calcular` compara la huella con los valores actuales de las líneas propias. Si alguna difiere, rellena `aviso_modificadas` (Text) con artículo, antes y ahora, y lo muestra en el resumen antes de «Añadir». La agrupación es por `(momento, product_id)`: el mismo artículo en dos momentos da dos líneas |
| AC16 | La línea [3542] se crea con `sequence` = la mínima de las secciones del asistente − 1 |
| AC24c | Dos `ir.rule` más sobre `enteza.boda.asistente`, copiadas de las de `sale.order.line` (verificadas por RPC: «Personal Order Lines» y «All Orders Lines»): grupo `sales_team.group_sale_salesman` con `['|', ('order_id.user_id', '=', user.id), ('order_id.user_id', '=', False)]`, y grupo `sales_team.group_sale_salesman_all_leads` con `[(1, '=', 1)]`. Las mismas para `.mesa` y `.linea`, a través de `asistente_id.order_id`. La regla multicompañía sigue siendo global |
| AC24b | Todos los dominios de opciones usan `self.company_id` (la del pedido), nunca `self.env.company`. La prueba: usuario con las dos compañías y la activa en Stileum, abriendo un pedido de Vimaple |
| Concurrencia | Aceptada (spec, Constraints): sin bloqueo. `action_anadir` relee el estado del pedido al empezar (AC1) |
| Cron | Se mantiene (spec, Constraints). `ondelete='set null'` en `enteza_boda_asistente_id`: al borrar el asistente, sus líneas pasan a ser manuales. Borra los asistentes de más de 90 días cuyo pedido ya no está ni en borrador ni enviado |

### Cambios por la revisión 3.1

Si algo choca con la tabla anterior, mandan estas filas.

| AC | Cambio de diseño |
|---|---|
| AC21 / AC2b | `action_enteza_asistente_boda` reutiliza el último asistente, pero **siempre** vuelve a cargar P1 desde el pedido (`_cargar_desde_pedido()`: plazas como en AC2, `fecha_boda`, fechas y almacén). Guarda una copia (`cabecera_inicial`, `Json`) con esos valores tal como estaban **al abrir**. `_escribir_cabecera` compara con esa copia |
| AC2b | Después de crear las líneas, se relee la cabecera: si `_rental_set_dates` cambió alguno de los cinco campos, se vuelve a escribir el valor de P1. Lo comprueba `test_cabecera_solo_lo_cambiado` |
| AC19 | `_borrar_propias` incluye la [3542] creada por el asistente (`enteza_boda_asistente_id` puesto). `aviso_plaza` solo salta con una [3542] **sin** `enteza_boda_asistente_id`. Campo nuevo `aviso_descuento` (Text, rojo) con las líneas manuales a `discount = 100` cuando el cobro es por artículo. No se modifican |
| AC17 | P2 calcula `num_lineas_plaza`. Si es > 1, muestra el aviso ya en P2. El `UserError` de `action_anadir` se mantiene |
| AC17 (moneda) | `UserError` y no se crea nada (la spec ya lo dice así) |
| AC4 / AC7 | Campo nuevo `sin_cojin` (Boolean). `_al_salir('p5_silla')` solo propone el primer cojín compatible si la silla cambió (`silla_anterior_id`) o si `cojin_id` no es compatible y `sin_cojin` está a False |
| AC5 | `_es_mantel(producto)`: el nombre en mayúsculas empieza por `"MANTEL "`. `_es_servilleta`: empieza por `"SERVILLETA "` o `"SERVILLETAS "`, y no contiene `25X25` ni `APERITIVO`. Los dominios de mantel y servilleta usan `('name', '=ilike', 'MANTEL %')` más el filtro de medida en Python |
| AC5 (orden) | Opción A corregida: `name_search` con el contexto `enteza_boda_orden_ids` (los ids ya ordenados por uso, calculados por el asistente sobre **todo** el dominio). `name_search` devuelve `browse(ids_ordenados).filtered_domain(args + dominio_del_texto)[:limit]`, sin llamar a `super()` antes de ordenar. Prueba con 12 candidatos y `limit=8` |
| AC11 | `_uso_12_meses`, `_precio_historico` y `_pedidos_anteriores` son los únicos métodos con `sudo()`, todos de lectura y con `company_id` y `commercial_partner_id` en el dominio. Plazas de entonces = `place_number` o la suma de las [3542]. Momento de cada línea copiada = la sección inmediatamente anterior, si su nombre coincide (sin distinguir mayúsculas) con una etiqueta de `MOMENTOS`; si no, `banquete`. Orden: `date_order desc`, `limit=10` |
| AC20 | La huella se toma **después** de `_aplicar_descuento` y de crear la [3542], con `"qty|price_unit|discount"`. Con un artículo en varios momentos, `_aplicar_existentes` agrupa por `product_id`: suma la propuesta de todos los momentos, y aplica la acción una vez a la línea manual |
| AC8b | Muletón solo si `fila.muleton_id`. Servilleta de aperitivo = `plazas × servilleta_coctel_factor`, sin margen |
| AC23 | `_de_compania` lanza `UserError("La compañía X no tiene ajustes del asistente de boda; pide a un responsable que los cree")`. `enteza_boda_visible` es False si no hay ajustes |
| AC24 | E-03 admite `sudo()` en esos tres métodos, cada uno con un comentario que remite a la decisión 13 |
| Tests | Se añade `tests/test_seguridad.py` a la lista de ficheros de pruebas |
| AC17b / R1 | Donde el cuerpo dice que R1 «no bloquea la v1», manda la spec: P-03 se hace tras instalar y antes de usarlo con pedidos reales. Si falla, AC17b queda en *fail* (decisión 14) |
| Seguridad | Donde §Security dice «filtrado por la compañía activa», léase «por la compañía del pedido» (AC24b) |

### Cambios por la revisión 4: perfiles por cliente y tipo (AC25–AC29)

Esta sección amplía las anteriores. Solo contradice la tabla §Security del cuerpo en un punto: los
comerciales sí escriben perfiles de cliente (AC22 y AC29).

**Modelos nuevos** (fichero `models/perfil.py`):

| Modelo | Campos |
|---|---|
| `enteza.boda.perfil` | Hereda de `mail.thread`.<br>Identidad: `name` (req.), `nivel` (Selection `tipo` / `cliente`, req.), `parent_id` (M2o perfil, dominio `nivel = 'tipo'`), `company_id` (M2o, opcional = común), `active`, `notas` (Text).<br>Ajustes, todos con `tracking=True`; vacío o 0 significa «hereda»: `cobro_defecto` (Selection `plaza` / `articulo`), `margen_defecto` (la misma Selection de los ajustes), `duracion_corta`, `duracion_larga` y `servilleta_coctel_factor` (Float, ≥ 0), `plazas_por_camarero` (Integer, ≥ 0), `servilleta_defecto_id` y `servilleta_coctel_id` (M2o producto).<br>Elecciones por defecto, todas opcionales y con tracking: `def_coctel`, `def_banquete`, `def_barra`, `def_cafe` y `def_sala` (Selection `si` / `no`; vacío hereda); `formato_id` (formato con `uso = banquete`), `silla_id`, `cojin_id`, `mantel_id`, `platos`, `def_cuchara`, `def_pescado`, `def_postre` y `def_pan` (Selection `si` / `no`), `vajilla_id`, `cuberteria_id` y `cristaleria_id` (con dominio por tipo).<br>`regla_ids`: O2m `enteza.boda.perfil.regla` |
| `enteza.boda.perfil.regla` | `perfil_id` (req., cascade), `accion` (Selection `modificar` / `excluir` / `anadir`, req.), `regla_id` (M2o `enteza.boda.regla`, obligatorio con `modificar` y `excluir`).<br>Con `modificar`, vacío o 0 hereda: `factor`, `base`, `aplica_margen` y `factor_duracion` (estos dos, Selection `si` / `no`).<br>Con `anadir`: los mismos campos que `enteza.boda.regla` (`momento`, `condicion`, `destino`, `product_id`, `pieza`, `base`, `factor`, `aplica_margen`, `factor_duracion`, `producto_reserva_id`) con sus mismas constraints.<br>`models.Constraint('UNIQUE (perfil_id, regla_id)')` |

**Constraints del perfil:**
- `nivel = 'cliente'` es el único que admite `parent_id`;
- el padre tiene `nivel = 'tipo'`;
- la compañía del padre es vacía o la misma.

**Asignación** (en `res_partner.py`):
- `enteza_boda_perfil_id`: M2o perfil, `company_dependent=True`. Dominio: `active` y
  `company_id in (False, compañía actual)`.
- Se pone en la vista del cliente, en el mismo `//group[@name='sale']` que el precio acordado, pero
  **sin** `groups` de responsable: los comerciales lo editan (decisión 17).
- Los campos `company_dependent` no garantizan el tracking. Por eso `write` publica a mano un
  mensaje en el cliente con el perfil anterior y el nuevo, y la compañía, cuando cambia ese campo.

**Resolución** (mixin `asistente_perfil.py`):
- `perfil_id` del asistente: M2o perfil. Por defecto, el del `commercial_partner_id` con
  `with_company(order.company_id)`, si está activo. Si está archivado, se deja vacío y se rellena
  `aviso_perfil`. Dominio por la compañía del pedido.
- `_valor(campo)`: devuelve `perfil[campo]` si está puesto; si no, `perfil.parent_id[campo]`; si
  no, `ajustes_id[campo]`. **Todo el código que hoy lee `ajustes_id.X`** de los campos de AC26 pasa
  a usar `_valor('X')`.
- `_reglas_efectivas()`: devuelve una lista de diccionarios, no de registros.
  1. Se parte de las reglas generales activas de la compañía.
  2. Se aplican las del padre, y después las del perfil. `excluir` quita la regla; `modificar`
     sustituye los campos no vacíos; `anadir` agrega una regla nueva.
  3. Una regla añadida por el cliente con la misma clave (`momento`, `destino`, `pieza` o
     `product_id`) que una añadida por el tipo la sustituye.

  `_propuesta` itera esos diccionarios.
- `_aplicar_perfil()`: rellena los campos del asistente (P2–P9) con las elecciones por defecto
  resueltas.
  - Cada valor se valida con los mismos dominios de su paso: AC6, cojín compatible, medida del
    formato. Si no es válido, se omite y se añade una línea a `notas_calculo`.
  - Se llama al crear el asistente y en `_al_salir('p1')` cuando `perfil_id` cambia respecto a
    `perfil_aplicado_id` (M2o guardado).
  - Si ya se había pasado de P1 (`paso_max` > p1), antes se muestra `aviso_perfil` («Se volverán a
    proponer las elecciones del perfil X») y se pide pulsar «Siguiente» otra vez para confirmar.
- Con `origen = 'anterior'` no se aplican las elecciones ni las reglas: solo el cobro.
- `_resumen_html` añade el perfil usado y la lista de valores que salieron de él. Para eso,
  `_valor` anota de dónde sale cada valor en `self._origen_valores`.

**Seguridad:**

| Modelo | Comercial (51) | Responsable (53) |
|---|---|---|
| `enteza.boda.perfil` | leer, crear, escribir | todo |
| `enteza.boda.perfil.regla` | leer, crear, escribir y borrar (borrar una fila es editar el perfil; queda en el chatter) | todo |

Regla multicompañía global en el perfil: `['|', ('company_id', '=', False), ('company_id', 'in',
company_ids)]`. En la regla del perfil se aplica a través de `perfil_id.company_id`.

**Trazabilidad de las reglas:** `create`, `write` y `unlink` de `enteza.boda.perfil.regla`
publican en el chatter del perfil qué regla, la acción y los valores antes y después.

**Menú:**
- «Perfiles de cliente» bajo `sale_renting.menu_rental_config`, con `group_ids` =
  `sales_team.group_sale_salesman`.
- **Verificar por RPC en la arquitectura** que un comercial ve el menú padre. Si no lo ve, se
  cuelga del menú raíz de Alquiler.
- Además, un botón inteligente en el cliente («Perfil del asistente»).

**Semilla:** no crea perfiles (AC29). `semilla_propuesta.py` no cambia.

**Tests nuevos** en `tests/test_perfil.py`:
- resolución en tres niveles;
- `excluir`, `modificar` y `anadir`;
- elección inválida omitida;
- cambio de perfil con aviso;
- AC28 con sus números exactos;
- permisos de borrado;
- mensajes de chatter.

### Cambios por la revisión 4.1 (tercera revisión crítica y decisiones 18–21)

Mandan sobre la sección «revisión 4».

| Tema | Cambio de diseño |
|---|---|
| Vacío frente a 0 (AC25) | **Margen**: `margen_defecto` es una Selection con las mismas claves que los ajustes (`'0'`, `'5'`, `'10'`, `'15'`). `False` es vacío (hereda) y `'0'` es un 0 % real. **Duraciones, plazas por camarero, factor de servilleta de cóctel y factor de una regla modificada**: Float o Integer con `@api.constrains` «0 o > 0»; 0 se guarda como «vacío» y significa hereda (no hay un 0 real con sentido). En la vista, `placeholder="hereda"`. **Selections tri-estado** (`si` / `no` / vacío) para los booleanos personalizables. `_valor` trata como vacío: `False`, `None` y el 0 de esos campos numéricos |
| «Sin cojín» y «sin mantel» (AC26) | Campos nuevos en el perfil: `def_sin_cojin` y `def_sin_mantel` (Boolean). Constraint: no a la vez con `cojin_id` / `mantel_id`. `_aplicar_perfil` pone `sin_cojin = True` en el asistente, o deja el mantel de la fila 1 vacío |
| Elecciones = respuestas (AC27) | `_aplicar_perfil` rellena también `silla_anterior_id = silla_id`, para que `_al_salir('p5_silla')` no pise el cojín del perfil. Mantel: solo `mesa_ids[:1].mantel_id`. Formato: la primera fila. La servilleta del perfil se escribe en `servilleta_id`, y se marca `servilleta_de_perfil = True` (Boolean) para que `_al_salir('p5_mantel')` no la sustituya por la de a juego (decisión 20) |
| Cobro (AC26) | `_default_cobro`: `_valor('cobro_defecto')` si está puesto; si no, la regla de P2 actual |
| Identidad de reglas (AC26) | `clave = (momento, condicion, destino, pieza or product_id.id)`. Algoritmo de `_reglas_efectivas()`: (1) diccionario `clave → regla` con las generales activas de la compañía del pedido o comunes; (2) se aplica el tipo y luego el cliente, en este orden: `excluir` quita la clave y la recuerda en `excluidas`; `modificar` sobre una clave en `excluidas` la recupera de la regla general y aplica los cambios; `anadir` pone o sustituye la clave. Una `regla_id` archivada o de otra compañía no se aplica y se anota |
| Al reabrir (AC27, decisión 19) | `perfil_id` y `perfil_aplicado_id` se guardan en el asistente y **no** forman parte de `_cargar_desde_pedido()`. Compute no almacenado `aviso_perfil_cliente`: el perfil asignado ahora al cliente es distinto de `perfil_id`. Cuando no es vacío, P1 lo muestra |
| Tipo archivado (AC25) | `_valor` y `_reglas_efectivas` ignoran `parent_id` si `not parent_id.active`, y lo anotan en `aviso_perfil` |
| Procedencia (AC27) | Campo almacenado `perfil_traza` (Json): `{'ajustes': {campo: valor}, 'reglas': [claves], 'elecciones': {campo: valor}}`. Lo escriben `action_calcular` (ajustes y reglas que se usaron) y `_aplicar_perfil` (elecciones). `_resumen_html` lista las elecciones cuyo valor actual sigue siendo el de `perfil_traza`. Sustituye a `self._origen_valores` |
| Asignación en el cliente (AC25) | El campo y el botón inteligente con `invisible="not is_company and parent_id"`: solo en la empresa cliente. Dominio del M2o: `[('active', '=', True), ('company_id', 'in', [False] + allowed_company_ids)]`. **No** se usa `company_id` del partner. El mensaje del chatter lee el valor anterior con `with_company(self.env.company)` antes de `super().write()` y nombra la compañía |
| Seguridad (decisión 18) | ACL del comercial sobre `enteza.boda.perfil`: leer, crear y escribir, sin borrar. Dos `ir.rule` para el grupo 51, con `perm_read=False`: escribir y crear solo `[('nivel', '=', 'cliente'), ('company_id', 'in', company_ids)]`. Responsable (53): regla `[(1, '=', 1)]`. Las reglas de grupo se suman entre sí (OR), así que el responsable no queda limitado. Para `enteza.boda.perfil.regla` se aplica lo mismo a través de `perfil_id.nivel` y `perfil_id.company_id`. Leer sigue con la regla multicompañía global |
| Borrado (AC29) | `perfil.regla.regla_id`: `ondelete='restrict'`. `active` del perfil con `tracking=True` |
| Permiso en el cliente (AC29) | El módulo **no** añade ACL de escritura en `res.partner`. Verificado por RPC el 13-12-2026: el grupo 51 no escribe en `res.partner`, pero los 12 comerciales actuales sí, por los grupos 26, 53, 62 o 9. P-09 se hace con uno de ellos, y además con un usuario con **las dos compañías activas** para comprobar la compañía del mensaje |
| Verificación en dos tandas (decisión 21) | En VERIFY, primero AC1–AC24 sin perfiles, después AC25–AC29. El test-plan las separa |

### Cambios 5 (arquitectura 2.4, 18-12-2026): menú, orden de AC5 y protección del cobro por plaza

Manda sobre todo lo anterior y sobre `guia-implementacion.md`. La spec no cambia.

**Fuentes nuevas**

| Qué | Fuente | Estado |
|---|---|---|
| `sale_renting.menu_rental_config` (388) solo para `group_ids = [53]`: un comercial (51/52) no lo ve | RPC `enteza`, 18-12-2026 (kb #1) | Verificado |
| Menú raíz de Alquiler: XML id `sale_renting.rental_menu_root`, `groups="sales_team.group_sale_salesman"`. En la instancia es el 378 | EE 18 `sale_renting/views/sale_renting_menus.xml:4-9`; el id 378, del kb #1 | Leído en la 18. Falta confirmar por RPC que el XML id resuelve al 378 (§5.1) |
| `web_name_search(name, specification, domain=None, operator='ilike', limit=100)` llama a `self.name_search(name, domain, operator, limit)` (posicional) y hace `browse` de los ids **en el orden devuelto** | Community 19, `addons/web/models/models.py` | Leído |
| `product.product.name_search(self, name='', domain=None, operator='ilike', limit=100)`, `@api.model`. Con `name` vacío pone primero los favoritos (`is_favorite`) | Community 19, `addons/product/models/product_product.py` | Leído |
| `_recompute_prices`: `lines_to_recompute = self._get_update_prices_lines()` → `invalidate_recordset(['pricelist_item_id'])` → `with_context(force_price_recomputation=True)._compute_price_unit()` → `lines_to_recompute.discount = 0.0` (asignación directa, comentario «we want to overwrite the existing discount») → `_compute_discount()` → `show_update_pricelist = False`. `_get_update_prices_lines` = líneas sin `display_type`. `action_update_prices` llama a `_recompute_prices` | Community 19, `addons/sale/models/sale_order.py` (líneas citadas literalmente) | Leído |
| `_compute_price_unit` (`@api.depends('product_id', 'product_uom_id', 'product_uom_qty')`): salta la línea si `technical_price_unit != price_unit` **salvo** con `force_price_recomputation`. `_add_precomputed_values`: si el `create` trae `price_unit` y no `technical_price_unit`, copia uno en el otro. `write`: escribir `price_unit` solo no toca `technical_price_unit` | Community 19, `addons/sale/models/sale_order_line.py` | Leído |
| `_compute_discount` (mismas dependencias): con tarifa en el pedido, la función de descuentos activa (`res.groups._is_feature_enabled('sale.group_discount_per_so_line')`) y UdM, pone `discount = 0.0`; si `pricelist_item_id` no muestra descuento, se queda en 0 | Community 19, `sale_order_line.py` y `addons/sale/models/product_pricelist_item.py` | Leído |
| Alquiler (EE 18, válido para la 19 por decisión del usuario): `action_update_rental_prices` → `_recompute_rental_prices` → `with_context(rental_recompute_price=True)._recompute_prices()`; `_get_update_prices_lines` se queda solo con las `is_rental`; `_compute_pricelist_item_id` deja `False` en las de alquiler; los onchange de `rental_start_date` y `rental_return_date` solo recalculan el nombre y `show_update_duration` | EE 18 `sale_renting/models/sale_order.py:156-189`, `sale_order_line.py:64-71, 185-203` | Leído (clon de solo lectura, exención del 18-12-2026) |
| `rental_billable_days`: el onchange y el `write` (en borrador o enviado) llaman a `_recompute_rental_prices()` | `rental_custom/models/sale.py:216-237` | Leído |

Donde el cuerpo dice «Código Enterprise de `sale_renting`: No leído», manda esta tabla.

#### 5.1 Menú «Perfiles de cliente» (AC29, P-09)

- Se cuelga, sin condicional, del **menú raíz de Alquiler**: `parent="sale_renting.rental_menu_root"`,
  `group_ids` = `sales_team.group_sale_salesman`, `sequence` 9 (justo antes de «Configuración»,
  que en la 18 es la 10). El responsable lo ve porque su grupo implica el de comercial.
- La acción abre `enteza.boda.perfil` (lista + formulario). Muestra los perfiles de tipo y los de
  cliente: el comercial lee los dos y solo escribe los de cliente (reglas de 4.1).
- El submenú de configuración «Asistente de boda» (formatos, sillas, colecciones, reglas y
  ajustes) se queda bajo `sale_renting.menu_rental_config`, solo para el responsable. Es lo que
  pide AC22.
- **Comprobación de D1, no de diseño:** antes de escribir `menus.xml`, una lectura por RPC de
  `ir.model.data` (`module='sale_renting'`, `name='rental_menu_root'`) tiene que devolver el
  `res_id` 378. Se añade a la lista de XML ids verificados (§6 de la guía). Si no lo devuelve, se
  para y se pregunta: no se busca otro padre.

#### 5.2 AC5: orden por uso con `name_search` (opción A, confirmada)

Sustituye a la fila «AC5 (orden)» de la 3.1 y a §4.5 de la guía.

- En `models/product.py`, `product.product.name_search` con **la firma de la 19**:
  `@api.model def name_search(self, name='', domain=None, operator='ilike', limit=100)`. Sin
  `args`. La llamada a `super()` pasa los cuatro argumentos con el mismo nombre.
- Sin la clave de contexto `enteza_boda_orden_ids` devuelve `super()` tal cual. Así no cambia
  ningún otro desplegable de artículos de la instancia.
- Con la clave (lista de ids ya ordenada por uso, calculada sobre **todo** el dominio de la fila):
  1. Construye el dominio con `Domain(domain or Domain.TRUE) & Domain('id', 'in', orden)`. Si hay
     texto, añade `Domain('display_name', operator, name)`, que pasa por `_search_display_name`
     del artículo (nombre y referencia).
  2. Hace `search` **sin límite**. Respeta las reglas de acceso y `active`.
  3. Recorre `orden` y se queda con los ids encontrados, en ese orden, hasta `limit` (si `limit`
     es `None`, todos).
  4. Devuelve `[(r.id, r.display_name) for r in self.browse(ids)]`.

  No llama a `super()` en esta rama: el `super()` de la 19 pone primero los favoritos y cortaría
  por `limit` antes de ordenar.
- `web_name_search` respeta el orden devuelto (ver «Fuentes nuevas»). «Buscar más…» usa
  `web_search_read` con el orden normal de Odoo, que AC5 permite.
- El campo de la vista lleva `context="{'enteza_boda_orden_ids': mantel_orden_ids}"`.
  `mantel_orden_ids` es un compute Json no almacenado de la fila de mesa.
- La prueba `test_flujo.test_manteles_ordenados_por_uso` no cambia: llama a
  `name_search('', [('id', 'in', ...)], 'ilike', 8)` con el contexto, y además con un texto
  (`'MANTEL'`) para la rama con nombre.

#### 5.3 AC17b: cómo sobrevive el cobro por plaza

**Diagnóstico.** La fila AC17b de la revisión 3 («sin código nuevo») ya no vale. Con el código
leído, el diseño 2.3 **falla AC17b siempre**:

| Acción del comercial | Qué ejecuta Odoo | Precio de la [3542] | 100 % del material |
|---|---|---|---|
| Cambiar la fecha de devolución o de inicio | Onchanges de EE 18: solo nombre de línea y `show_update_duration`; `rental_custom.event_date_change` solo fechas | Se mantiene | Se mantiene |
| Cambiar los días facturables (y volver) | `rental_custom` (onchange y `write`) → `_recompute_rental_prices` → `_recompute_prices` sobre las líneas `is_rental` | **Se pierde**: `force_price_recomputation` lo devuelve a la tarifa (hoy 0) | **Se pierde**: `discount = 0.0` |
| «Actualizar precios» del alquiler (aparece al cambiar fechas) | El mismo camino | Se pierde | Se pierde |
| «Actualizar precios» de la tarifa | `_recompute_prices` sobre todas las líneas | Se pierde | Se pierde |
| Cambiar la cantidad, la UdM o el artículo de una línea de material | `_compute_discount`: en alquiler no hay regla (`pricelist_item_id` vacío), así que queda en 0 si la función de descuentos está activa | — | Se pierde en esa línea |
| Cambiar la cantidad de la [3542] | `_compute_price_unit`. En el diseño 2.3 el `create` llevaba `price_unit`: `_add_precomputed_values` iguala `technical_price_unit` y la línea **no** cuenta como precio manual | Se pierde | — |

Es lo mismo que le pasa hoy al proceso a mano, salvo la última fila: las 368 [3542] de producción
tienen `technical_price_unit` = 0 y sí cuentan como precio manual.

**Diseño.**

1. **Marca en la línea.** Campo nuevo `sale.order.line.enteza_boda_cobro`: Selection `plaza`
   («Precio por plaza») / `material` («Material incluido en la plaza»). `copy=False`, solo
   lectura y fuera de las vistas. Solo lo escribe `action_anadir`, y **solo con cobro por
   plaza**:
   - `material`: en las líneas de material que crea, dentro de los valores del `create`, junto
     a `discount: 100.0` (ya no hay un `write` posterior). También en las líneas manuales con
     `sumar` o `sustituir`, en el mismo `write` que la cantidad y `discount: 100.0`;
   - `plaza`: en la [3542], tanto si la crea como si actualiza la que había.

   Con cobro por artículo no se escribe nunca. Las líneas propias se borran al repetir el
   asistente (AC20), y su marca con ellas. Las manuales que una pasada por plaza marcó conservan
   la marca y su 100 %, como pide la decisión 11.
2. **Tres sobrescrituras** en `models/sale_order.py`, de pocas líneas y sin `sudo()`:
   - `sale.order.line._compute_price_unit`: llama a `super()` solo con las líneas que **no**
     tienen `enteza_boda_cobro = 'plaza'`. El precio de la [3542] no se recalcula nunca, con o sin
     `force_price_recomputation`.
   - `sale.order.line._compute_discount`: llama a `super()` solo con las líneas **sin** marca.
     Las marcadas conservan su descuento. Es el mismo patrón que `_compute_pricelist_item_id` de
     EE 18. El compute nativo también deja registros sin asignar (`continue`) y conservan su
     valor.
   - `sale.order._recompute_prices`: guarda `{línea: discount}` de las líneas marcadas de
     `self.order_line`, llama a `super()` y vuelve a poner el descuento guardado donde haya
     cambiado. Hace falta porque el nativo pone `discount = 0.0` por asignación directa, no por
     el compute. Funciona igual en el onchange (registros nuevos) que en el `write`.

   No se sobrescribe `_get_update_prices_lines`. Si se sacara el material del recálculo, su
   `price_unit` se quedaría en el de 1 día con 1,5 días facturables. Así, el precio del material
   sigue a la tarifa y a los días (informativo, porque el importe es 0 por el descuento), y solo
   se conserva el descuento.
3. **Creación de la [3542]** (sustituye a `_linea_plaza` de la guía §4.4 y a R1):
   - Nueva: se crea **sin** `price_unit` (Odoo calcula la tarifa y la copia en
     `technical_price_unit`) y después
     `write({'price_unit': precio_plaza, 'enteza_boda_cobro': 'plaza'})`. Queda como las 368 de
     producción: `technical_price_unit` distinto de `price_unit`, o sea, precio manual también
     para Odoo sin este módulo. Así no depende del módulo si se desinstala (decisión 14).
   - Existente: un solo `write` con `product_uom_qty`, `price_unit` y la marca.
4. **Comprobación antes de terminar** (`_comprobar_cobro_plaza`, después de crear todo y antes de
   la huella de AC20): `invalidate_recordset` y relectura. Si el precio de la [3542] no es
   `precio_plaza` (con `float_compare` y la precisión `Product Price`) o alguna línea `material`
   no tiene `discount = 100`, `UserError` y se deshace todo (AC16).

**Encaje con la spec.**

| AC / restricción | Por qué se cumple |
|---|---|
| AC16 | La marca va en el mismo `create` o `write`; la comprobación del paso 4 deshace todo si algo no cuadra |
| AC17 | Sin cambios de comportamiento: 100 % en las mismas líneas, una [3542] con plazas × precio |
| AC17b | Días facturables (onchange y `write`) y los dos «Actualizar precios» pasan por `_recompute_prices` y por los computes protegidos. Cambiar fechas no recalcula precios (EE 18). Si la 19 recalculara algo al cambiar fechas, también pasaría por `_compute_price_unit` o `_compute_discount`, que ya están protegidos. Solo escaparía una asignación directa de `discount` fuera de `_recompute_prices`: eso lo caza P-03 |
| AC19 | Con cobro por artículo no hay marca: Odoo calcula precio y descuento como siempre. Una prueba de control lo demuestra |
| AC20 | La huella se toma después de la comprobación. Si luego cambian los días facturables, el `price_unit` del material cambia y la siguiente pasada lo avisa como «recálculo de Odoo», que es lo que pide AC20 |
| Constraints («en los pedidos solo modifica…») | La marca solo se pone en las líneas que el asistente puede modificar: las suyas, las manuales con `sumar` o `sustituir` y la [3542]. Las sobrescrituras solo cambian el comportamiento de las marcadas. Las demás líneas, del mismo pedido o de otros, se recalculan exactamente igual que sin el módulo |
| AC24 (sin `sudo()` en escrituras) | Las sobrescrituras corren con el usuario que cambia el pedido. E-03 no cambia |

**Lo que nota el comercial** (va al `readme/USAGE.md`): en las líneas del cobro por plaza,
«Actualizar precios» y los cambios de cantidad no tocan el descuento, ni el precio de la [3542].
Para cambiarlos se escribe a mano, porque la escritura directa nunca se bloquea, o se repite el
asistente por artículo.

**Duplicar un pedido.** Con `copy=False`, las líneas copiadas no llevan marca. En la copia, el
cobro por plaza se comporta como hoy a mano: la [3542] conserva el precio manual, pero «Actualizar
precios» o los días facturables lo pierden. Es lo que permite la spec, porque una copia no la ha
creado el asistente (ver preguntas).

**Riesgos que quedan**
- EE 19 frente a EE 18. Lo aceptó el usuario. P-03 sigue siendo **bloqueante**.
- En el onchange, las líneas son registros nuevos que leen la marca de `_origin`, que es el
  comportamiento estándar. Lo comprueba P-03b en pantalla.
- `sale_order_discount_all`, si está instalado, escribe el descuento directamente. No pasa por
  computes y no se bloquea, que es lo correcto porque lo pide el usuario.
- La columna nueva en `sale_order_line` es nullable y sin valor por defecto, así que es inmediata.
  Al ser una instalación nueva, no aplica la trampa de `prefetch=False` de las actualizaciones.

**Pruebas.** Fichero nuevo `tests/test_cobro_plaza.py`. En `setUpClass` activa
`sale.group_discount_per_so_line` para el grupo de usuarios internos: sin la función de
descuentos activa, el camino de `_compute_discount` no se ejercita. Las filas concretas están en
`test-plan.md` (AC17 y AC17b). P-03 no cambia. Se añade **P-03b**, que no bloquea AC17b: cambiar
cantidades y pulsar los dos «Actualizar precios».

**Plan.** D4 suma el campo, las tres sobrescrituras, `_comprobar_cobro_plaza` y
`test_cobro_plaza.py`. La lista de ficheros de la guía añade `tests/test_cobro_plaza.py`.
`models/product.py` deja de ser opcional.

### Cambios 6 (20-12-2026): D6 y D7 en la copia de pruebas

Decisión del usuario al aprobar la arquitectura (registro #4). Manda sobre la tabla «Plan de
desarrollo» y sobre «Prueba en producción».

- Ya existe una copia de producción en otro servidor (base `enteza_pruebas`, neutralizada, sin
  salida a internet) con el mismo código de Odoo 19 Enterprise.
- **D6** se hace en la copia: se instala con `-i enteza_asistente_boda` y se ejecutan las pruebas
  automáticas (`--test-enable --test-tags /enteza_asistente_boda`). El nivel A del test-plan pasa
  de «escrita, no ejecutada» a pasa / no pasa.
- **D7** y todas las pruebas en pantalla (P-01 a P-09) se hacen en la copia, con presupuestos en
  borrador.
- **Producción**, al final y con confirmación aparte: commit → push → `invoke git-aggregate` →
  Actualizar lista → Instalar → `state` por RPC.
- Confirmado el 20-12-2026 con el código EE 19 de la copia y por RPC: lo leído en EE 18 en
  «Cambios 5» se mantiene (menú raíz 378, configuración 388 solo para responsables, onchanges de
  fechas solo recalculan el nombre, `_compute_pricelist_item_id` vacío en alquiler).

## Reports

no reports needed

(El asistente no imprime nada. El resumen va al chatter del pedido en HTML: ver AC21.)

## Tours

no tours needed

(Formularios y listas nativos sin JavaScript propio. Las pruebas de pantalla P-01 a P-09 se hacen a
mano en la copia de pruebas.)

## Demo data

no demo data

(La configuración inicial la siembra `post_init_hook` con datos reales, no demo. Las pruebas crean
sus propios artículos en `tests/common.py`.)

## Documentation

En castellano, fragmentos OCA en `readme/`:
- `DESCRIPTION.md`: qué hace el asistente (9 pasos, resumen con disponibilidad, añadir al pedido,
  cobro por plaza, perfiles) y qué no hace (no confirma pedidos, no toca artículos ni el catálogo).
- `CONFIGURE.md`: menú de configuración del responsable (formatos, sillas y cojines, colecciones,
  reglas, ajustes por compañía), precio por plaza acordado en el cliente y perfiles de cliente y de
  tipo.
- `USAGE.md`: recorrido del comercial, qué pasa al repetir el asistente, el aviso de líneas
  modificadas y lo de «Lo que nota el comercial» de «Cambios 5» sobre el cobro por plaza.
- `HISTORY.md`: `19.0.1.0.0`, spec 008, con el resultado real de las pruebas en la copia.
