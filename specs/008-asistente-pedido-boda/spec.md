# 008 — Asistente de pedido de alquiler para bodas

Metodología: **SDD** (odoo-sdd: spec → arquitectura → código → verificación, con aprobación humana en
cada puerta). Se descarta ODD porque es un **módulo nuevo** con varios modelos, datos semilla, una
interfaz por pasos y escrituras en pedidos de producción. ODD está pensado para cambios pequeños de
riesgo bajo.

| | |
|---|---|
| Estado | **Revisión 4.1** (13-12-2026). La 4.1 recoge la tercera revisión crítica (2 bloqueantes, 10 importantes, 6 menores) y las decisiones 18–21. La 3 recogió la primera revisión crítica (4 bloqueantes, 15 importantes, 14 menores) y las decisiones 7–10. La 3.1 recogió la segunda revisión (2 bloqueantes, 7 importantes, 14 menores) y las decisiones 11–14. La 4 añade los **perfiles por cliente y por tipo de cliente** (AC25–AC29, decisiones 15–17) |
| Registro | Registrada en `.sdd` como spec activa, en READ_SPEC. La 007 está aparcada |
| Diseño técnico | `architecture.md` (en esta carpeta) |
| Planteamiento | `planteamiento.pdf` · Configuración y crecimiento del catálogo: `configuracion-asistente.pdf` |
| Para el desarrollo | `guia-implementacion.md` (pasos, código de referencia y puertas), `test-plan.md` (la prueba de cada AC), `medidas_referencia.py` (probado con los 124 manteles reales) |
| **Anexo A** | `semilla_propuesta.py`: la configuración inicial. Forma parte de esta spec y se aprueba con ella (AC23) |

Etiquetas de evidencia:
- **[RPC]**: leído en `enteza` en solo lectura el 13-12-2026.
- **[Repo]**: código de este repositorio.
- **[Usuario]**: decisión del usuario el 13-12-2026.
- **[Pendiente]**: sin confirmar.

## Context

### Qué se quiere

Hoy el comercial crea cada pedido de boda línea a línea. Un banquete tiene una mediana de 50 líneas
y unas 5.000 unidades. Se quiere un **asistente** que:
- haga al comercial unas pocas preguntas encadenadas, en las que cada respuesta decide la pregunta
  siguiente y sus opciones;
- proponga la mayoría de los artículos de la boda, con las cantidades calculadas y redondeadas al
  envase, y muestre su disponibilidad;
- deje revisar la propuesta y la añada al pedido.

El pedido sigue siendo un pedido de alquiler nativo, en borrador, que se termina a mano.

### Decisiones del usuario [Usuario]

| # | Pregunta | Decisión |
|---|---|---|
| 1 | Cómo se ponen a 0 las líneas en los pedidos por plaza | A mano, y se añade el precio de la plaza según el acuerdo con cada catering. **El asistente lo automatiza** (AC17–AC18) |
| 2 | Comensales por mesa | **Configurables** en el sistema, por formato de mesa |
| 3 | Compatibilidades silla ↔ cojín, mesa ↔ mantel | **Deducirlas de los pedidos**. Hecho: ver «Compatibilidades deducidas» |
| 4 | Otros momentos (recena, infantil…) | El asistente se centra en **bodas**. Los momentos son los del banquete de boda |
| 5 | Número de plazas | **Se pide al inicio**: es lo primero que pregunta el asistente y se guarda en `place_number` |
| 6 | Compañías | **Ambas desde el principio**: Vimaple (SEV) y Stileum (JER) |
| 7 | En cobro por plaza, una línea manual que el comercial manda «sumar» o «sustituir» | También queda con **100 % de descuento**. Las que se «dejan» no se tocan |
| 8 | ¿El comercial ve el precio por plaza acordado? | **Sí, en el asistente**, como valor propuesto que puede cambiar solo para ese pedido. En la ficha del cliente lo ve y lo edita solo el responsable |
| 9 | Pedido con más de una línea [3542] | **Avisar y parar**: no se añade nada hasta que quede una sola |
| 10 | Margen al partir de una boda anterior | **No se aplica**: aquel pedido ya llevaba su margen |
| 11 | Repetir el asistente con cobro por artículo en un pedido que tiene líneas manuales al 100 % de una pasada anterior por plaza | **Avisar en rojo y no tocarlas**: decide el comercial |
| 12 | Cambios que pida logística en la configuración inicial | Los valores marcados PENDIENTE del anexo A **se pueden corregir antes del despliegue (D6)**, con la aprobación del usuario anotada en el kb de la spec |
| 13 | Comercial con «solo mis documentos» | El asistente **lee todo el histórico del cliente** (solo lectura, filtrado por compañía y empresa cliente) para proponer el último precio por plaza y la lista de bodas anteriores |
| 14 | Si falla la prueba en pantalla del cobro por plaza (AC17b) | **No se usa el cobro por plaza**: se avisa a los comerciales hasta que se corrija, y el usuario decide si se desinstala |
| 15 | Configuración por cliente | Cada cliente habitual tiene condiciones casi propias (pendiente de revisar con los comerciales). El asistente admite **perfiles** que personalizan: los **ajustes y condiciones**, las **proporciones (reglas)** y las **elecciones por defecto**. El catálogo limitado por cliente queda fuera de la v1 |
| 16 | Niveles | **Cliente y tipo de cliente.** Un perfil de tipo lo comparten varios clientes. El perfil propio de un cliente hereda de su tipo. Orden: cliente → tipo → configuración general |
| 17 | Quién edita los perfiles | **También los comerciales**, no solo el responsable de ventas. Por eso cada cambio queda registrado (AC29) |
| 18 | Perfiles de tipo y comunes a las dos compañías | **Solo el responsable de ventas** los crea y edita. Los comerciales editan los perfiles de cliente de su compañía |
| 19 | Al reabrir, si el perfil del cliente cambió entre medias | **Se conserva el de la pasada anterior**, con sus respuestas; P1 avisa y el comercial decide |
| 20 | Servilleta del perfil frente a la servilleta a juego del mantel | **Manda la del perfil**; el comercial puede cambiarla |
| 21 | ¿Perfiles en la 008 o en una spec aparte? | **Dentro de la 008**. Se verifica primero con «General» y después con perfiles |

### Lo que dicen los pedidos [RPC]

Muestras:
- **3 meses:** pedidos de alquiler confirmados, sin pedidos de faltas, con inicio entre el 13-09-2026
  y el 13-12-2026. Son 609 pedidos, 25.354 líneas y 40 clientes.
- **12 meses**, para las compatibilidades: 1.980 pedidos.

Hallazgos:
- **Los clientes son caterings.** Cinco reúnen más del 60 % de los pedidos.
- **El 55 % de los pedidos es un banquete completo**, con las seis familias: sillas, mesas,
  mantelería, vajilla, cristalería y cubertería. Ningún campo distingue una boda de otro banquete.
- **Plazas:**
  - `place_number` («Número Plazas», de `rental_custom`) está vacío en el 100 % de los pedidos
    [RPC][Repo];
  - hoy las plazas solo se ven en la cantidad de la línea de servicio **[3542] PRECIO POR PLAZA**
    (`product.product` 538), presente en el 60 % de los pedidos;
  - mediana de 209 invitados (p25 155, p75 280).
- **Cobro por plaza:**
  - el material de esos pedidos va con **descuento del 100 %** (16.990 líneas), no con precio 0;
  - el precio de la plaza **no está en ninguna tarifa** (0 reglas para el artículo 538, precio de
    venta 0): se escribe a mano;
  - es estable por cliente: en 12 meses, la mediana coincide con el máximo en casi todos (Delfín
    16,50; Lola Eventos 14,97; Antonio Bort 16,97; Alda y Terry 12,00; Alfardos 13,35…);
  - las 368 líneas [3542] de 3 meses tienen `is_rental=True`, `technical_price_unit` = 0 y
    `price_unit` > 0: así queda hoy el precio escrito a mano.
- **Fechas:** `event_date` está relleno en el 100 %. En el 67 % de los pedidos el alquiler empieza
  el día antes del evento y se devuelve el día después. `rental_custom` ya pone el inicio =
  evento − 1 [Repo]. Las fechas de cada línea (`start_date` y `return_date`) no se almacenan:
  salen del pedido.
- **Envases:** 162 artículos tienen envase. Una cantidad que no es múltiplo del envase se marca en
  naranja (spec 007) [Repo].
- **Catálogo:** es común a las dos compañías (`company_id` vacío), y las dos trabajan en EUR. Los 130
  artículos del anexo A tienen como unidad «Unidades».

### Concentración de clientes [RPC, 13-12-2026]

En 12 meses hubo 989 pedidos de alquiler confirmados con precio por plaza [3542], de **32
clientes**:
- 6 caterings suman el **75 %** (Delfín Delicatessen 19 %, Bajoplato, Trevión, Alda y Terry, Lola
  Eventos, Alfardos);
- 11 clientes suman el 91 %.

En Odoo no hay ninguna clasificación de clientes que reutilizar: las etiquetas de contacto son de
empleados, salvo «CATERING». El tipo de cliente se modela, por tanto, como un perfil compartido
(AC25).

### Proporciones por invitado [RPC]

Mediana en los 348 pedidos con plazas. El % es la parte de esos pedidos en la que aparece el artículo.

| Momento | Artículo | Por invitado | % |
|---|---|---|---|
| Barra | [2626] VASO MACETA MAXI 50CL (25) | 4,65 | 96 |
| Barra | [2646] VASO CHUPITO ABIERTO 34CL (64) | 1,07 | 87 |
| Barra | [2623] COPA CATAVINO 15,5CL (49) | 0,62 | 81 |
| Barra | [2648] VASO TUBO 31CL (49) | 0,48 | 71 |
| Barra | [2629] COPA COMBINADO 62CL (16) | 0,24 | 67 |
| Barra | [3557] CUBITERA | 0,033 | 95 |
| Barra | [2843] PINZA HIELO | 0,052 | 94 |
| Barra | [3540] CUBO FIESTA OVAL | 0,044 | 82 |
| Barra | [3383] PONCHERA 36CM | 0,031 | 74 |
| Barra | [2649] JARRA CRISTAL | 0,046 | 76 |
| Cóctel | [2980] MESA ALTA POLIETILENO 80Ø | 0,048 (1 por 21) | 91 |
| Cóctel | [2557] VELADOR 121X61 | 0,052 (1 por 19) | 83 |
| Cóctel | [2567] CENICERO PORCELANA (25) | 0,166 | 90 |
| Sala | [2920] BANDEJA FORMICA 37X48 | 0,107 | 54–80 |
| Sala | [2826] BANDEJA CAMARERO Ø | 0,092 | 54–80 |
| Sala | [3552] SOPORTE 40CM | 0,106 | 54–80 |
| Sala | [3453] LITO CAMARERO | 0,139 | 54–80 |
| Sala | [3500] CUBRE BANDEJA Ø | 0,10 | 54–80 |
| Banquete | Sillas (todas) | 1,2 | — |
| Banquete | Cojín de la silla | 1,0 | — |
| Banquete | PLATO MONASTERIO 32Ø / 27Ø / HONDO 27Ø / PAN 16Ø / POSTRE 21Ø | 1,03 / 2,0 / 1,03 / 1,19 / 0,5 | 36–60 |
| Banquete | Cubiertos de mesa (Versalles: tenedor, postre) | 1,09 | 22–28 |
| Banquete | Copas (Ducado 44, Ducado cava, Barón 24/40/52) | 1,1–1,85 | 27–37 |
| Banquete | SERVILLETA 60X60 | 1,0 | 41 |
| Café | TAZA + PLATO CAFÉ | 0,88 / 0,91 | 30–58 |
| Café | CUCHARA MOKA | 1,0 | 58 |
| Café | LECHERA | 0,10 | 37 |
| Café | CAFETERA | 0,045 | 30 |

Cómo leer la tabla:
- Lo que se alquila a uno por invitado sale a **1,1**: el margen de reposición habitual es del
  **10 %**.
- Las sillas salen a **1,2 por invitado** porque se suman las del banquete y las del cóctel. El
  asistente propone una por plaza; las del cóctel se añaden a mano.

### Compatibilidades deducidas de los pedidos [RPC, 12 meses]

**Cojín → silla.** Cada cojín se empareja con la silla de cantidad más parecida en el mismo pedido.
Entre paréntesis, el número de pedidos.

| Silla | Cojines y fundas compatibles |
|---|---|
| [4181] SILLA BAMBU | [4608] Cojín Bambú/Forja beige (424) · [4609] Cojín Forja/Bambú blanca (54) · [4250] Funda Bambú beige punto (102) |
| [3927] FORJA MODERATO NEGRA · [3928] FORJA PENTAGRAMA BEIGE | [4608] (81 / 50) · [4609] (50 / 14) · [4006] Funda Forja beige lazo (13 / 3) · [4467] Funda Forja beige cinta (9 / 3) |
| [3171] ALCORA BLANCA · [3364] ALCORA ORO · [3514] ALCORA TRANSPARENTE | [4402] Cojín Alcora blanco (118 / 56 / 14) · [4730] Alcora beige · [3725] y [4515] Fundas Alcora punto gordo |
| [4248] ALCORA MADERA SEVILLA | [4730] Alcora beige (46) · [2698] Alcora bronce (15) · [2685] Alcora vainilla (12) |
| [4204] ALCORA MADERA JEREZ | [4401] Alcora Jerez beige (17) |
| [4636] CROSSBACK CAFÉ · [4637] CROSSBACK ENVEJECIDA | [4756] Cojín Canadá/Crossback polipiel (66 / 46) · [4755] Crossback burdeos (9 / 8) |
| [4284] CROSSBACK BLANCA DECAPADA · [4283] CROSSBACK OSCURA | [4413] Cojín Crossback gris (50 / 47) · [4287] Funda Crossback gris (48 / 44) |
| [4050] BECQUER MADERA BLANCA | [4736] Cojín Becquer beige (96) |
| [4205] NAPOLEON MADERA BLANCA DECAPADA | [4374] Cojín Napoleón blanco (64) |
| [4566] SILLA GIJON | [4758] Cojín Canadá/Crossback rattan (47) |

Una silla configurada sin cojines (por ejemplo, la Colonial oscura) se propone **sin cojín**.

**Mesa → mantel y muletón.** Se cruza la medida que figura en el nombre del mantel con el tipo de
mesa, en los pedidos con un solo tipo de mesa y en el emparejamiento por cantidad.

| Mesa | Mantel (medida) | Muletón | Evidencia |
|---|---|---|---|
| [2552] MESA 180Ø | 360X360 (y 380X380) · 1 por mesa | [4008] 200-180Ø elástico (132) o [3749] 200X200 (74) | Fuerte |
| [3602] MESA 200Ø | 360X360, 380X380, 400X400 · 1 por mesa | [3749] 200X200 | Media |
| [3082] MESA 150Ø · [2558] MESA 120Ø | 360X360 o 0,80-120 3X3 · 1 por mesa | [3749] 200X200 | Media |
| [3588] MESA 183X76 AJUSTABLE (imperial) | 360X360 · **1,5 por mesa** (mediana); 183X76 · 1 por mesa | — | Media: el factor 1,5 se valida |
| [3728] TABLERO 200X120 | 360X360 · 1 por mesa | [3749] 200X200 · 1 por mesa (249) | Fuerte |
| [2980] MESA ALTA POLIETILENO 80Ø (cóctel) | 360X360 o 380X380 · 1 por mesa | — | Fuerte (51 %) |
| [3508] MESA 0,80Ø (cóctel) | 270X270 (96) · 0,80-120 3X3 | — | Fuerte |
| [2557] VELADOR 121X61 | 121X61 (163) o 183X76 (211) · 1 por mesa | — | Fuerte |
| [3508] MESA 0,80Ø (cóctel), además | 250X250 · 1 por mesa | — | [Pendiente] deducido del nombre («0,80 -2,50X2,50») |
| [4501] MESA ALTA BAMBU 75X75 (cóctel) | Sin mantel | — | [Pendiente] valor de partida |
| Tableros vintage 180X80 [4296] y 180X120 [4105] | Sin mantel en el 78 % de los pedidos · **4 patas bajas [4297] por tablero** (294 pedidos) | — | Fuerte |

**Servilleta → mantel.**
- Se propone la servilleta de la **misma colección y el mismo color** que el mantel elegido, si
  existe: Estepa, Pabna, Andorra, Handei, Arties, Roterdam, Portree, Calcuta, Coria, Antequera,
  Soga, Trigo…
- Si no la hay, se propone la más usada: **[4355] SERVILLETA BEIGE 60X60 LINO NAVAL**, presente en
  471 pedidos.
- Para el cóctel, [4025] SERVILLETA 25X25 LINO (aperitivo).

**Comensales por mesa** (configurables, AC12). Valores de partida:

| Mesa | Comensales | Origen |
|---|---|---|
| 180Ø | 10 | Mediana de 10 en los pedidos [RPC] |
| 200Ø | 12 | [Pendiente] validar |
| 150Ø | 8 | [Pendiente] validar |
| 120Ø | 6 | [Pendiente] validar |
| 183X76 | 6 | [Pendiente] los pedidos dan 4,2 (solo 16 pedidos) |
| Tablero 200X120 | 8 | [Pendiente] validar |
| Tablero vintage 180X80 | 8 | [Pendiente] validar |
| Tablero vintage 180X120 | 10 | [Pendiente] validar |

### Lo que ya trae Odoo 19 y por qué no basta [RPC]

- **Plantillas de presupuesto** (`sale.order.template`, instalado, 0 en uso): ponen cantidades
  fijas, no escalan por invitados y no ramifican según las respuestas.
- **Combos** (`product.combo`): agrupan un precio de venta. No calculan cantidades de alquiler.
- **Configurador de producto**: variantes y opcionales de **un** artículo.

### Código del repositorio que se reutiliza [Repo]

- `rental_custom`:
  - `sale.order.event_date` y `place_number`;
  - el envase de un artículo: `product.template._enteza_envase_uom()` y `relative_factor`
    (spec 005).
- `enteza_prestamo_intercompania`: el motor de disponibilidad, `enteza.disponibilidad.consultar(...)`.
  Es el único motor de disponibilidad: **no se crea otro**.

### Fuentes no revisadas

El 13-12-2026 el código Enterprise de alquiler no se pudo leer porque falló el clon del
repositorio privado. **Actualizado el 18-12-2026:** el clon disperso de `sale_renting` y
`sale_stock_renting` (Enterprise 18) ya funciona, y el usuario ha decidido que el alquiler de la 18
es el mismo que el de la 19 y se da por bueno (spec 009, decisión #3 de su registro). La
arquitectura lo usa para lo que dependa de métodos privados del alquiler, en especial el
recálculo del precio al cambiar fechas (AC17b). AC17b se sigue comprobando además en pantalla.

## Flujo de preguntas

Una pregunta por pantalla (progressive disclosure). «Atrás» conserva las respuestas. Cada paso
muestra solo las opciones compatibles con las respuestas anteriores.

```
P1 Plazas, evento y perfil ─► P2 Cobro ─► P3 Momentos de la boda (varios)
                                      │
     ┌────────────┬───────────────────┼───────────────┬──────────────┐
     ▼            ▼                   ▼               ▼              ▼
 P4 Cóctel   P5 Banquete          P6 Barra libre   P7 Café       P8 Servicio de sala
             P5.1 Mesas (filas: formato, comensales, plazas) ─► P5.2 Silla ─► P5.3 Cojín compatible
             P5.4 Mantel por fila (solo de la medida del formato) ─► servilleta a juego ─► muletón
             P5.5 Menú ─► P5.6 Vajilla ─► P5.7 Cubertería ─► P5.8 Cristalería
                                      │
                                      ▼
                     P9 Margen ─► RESUMEN editable ─► Añadir al pedido

«Partir de una boda anterior» (en P1): P1 ─► P2 ─► RESUMEN
```

| Paso | Pregunta | Opciones | Qué decide |
|---|---|---|---|
| **P1** | **¿Cuántas plazas?** (lo primero) · fecha de la boda · fechas del alquiler · almacén | Plazas obligatorias (> 0). Fecha, fechas del alquiler y almacén, desde el pedido. Opción: **partir de una boda anterior del cliente** | Base de todos los cálculos; fechas (evento − 1 / evento + 1, editables); almacén de la disponibilidad |
| **P2** | ¿Cómo se cobra? | **Por plaza** (propuesto si hay precio acordado o histórico > 0) / Por artículo. Con «por plaza», el precio propuesto, editable solo para este pedido | Por plaza: línea [3542] × plazas al precio, y material con un 100 % de descuento |
| **P3** | Momentos de la boda | Cóctel de bienvenida · Banquete · Barra libre · Café · Servicio de sala. Por defecto, todos marcados | Ramas P4–P8 |
| **P4** | Cóctel | Mesa alta (los formatos de cóctel configurados, o ninguna) con su mantel; veladores (sí / no) con su mantel; ¿ceniceros? | 1 mesa alta cada N plazas (21) y 1 velador cada N (19); manteles por medida; ceniceros 0,166 por plaza; servilleta de aperitivo |
| **P5.1** | Mesas del banquete | Una o varias filas: formato, comensales, plazas de la fila, presidencial (sí / no) | Mesas de cada fila = ⌈plazas de la fila ÷ comensales⌉ |
| **P5.2** | Silla | Las sillas configuradas, ordenadas por uso | Sillas = plazas |
| **P5.3** | Cojín | Los compatibles con la silla, más «sin cojín». Se salta si la silla no tiene ninguno | 1 por silla |
| **P5.4** | Mantel y muletón de cada fila | Manteles de **las medidas del formato de esa fila**, ordenados por uso, con filtro por color; los muletones del formato | Manteles = mesas × factor de la medida; servilleta a juego (o la de por defecto) × plazas; muletón = 1 por mesa |
| **P5.5** | Menú | Platos principales (1–3) · entrante de cuchara · pescado · postre emplatado · pan | Qué piezas entran |
| **P5.6** | Vajilla | Colecciones configuradas (Monasterio, Liso…) | Presentación 1; llano 1 por plato; hondo si hay cuchara; postre si hay postre; pan si hay pan |
| **P5.7** | Cubertería | Colecciones (Versalles, Leyre, Baguette…) | Tenedor y cuchillo por plato; cuchara si hay cuchara; pescado si hay pescado; postre si hay postre |
| **P5.8** | Cristalería | Colecciones (Ducado, Barón, Banquete…) y copas (agua, vino tinto, vino blanco, cava) | 1 por plaza y copa marcada |
| **P6** | Barra libre | Duración: corta / normal / larga | Factor 0,7 / 1,0 / 1,3 [Pendiente] sobre las proporciones de barra |
| **P7** | Café | ¿Café? ¿Té? | Tazas y platos (de la vajilla de P5.6 si los tiene; si no, los más usados), cucharas moka, lecheras, cafeteras |
| **P8** | Servicio de sala | Nº de camareros: por defecto ⌈plazas ÷ plazas por camarero (10, configurable)⌉ | Bandejas, litos, cubrebandejas, soportes |
| **P9** | Margen de reposición | 0 / 5 / **10** / 15 % | Solo en lo marcado con margen (AC8) |

**Ejemplo ilustrativo.** 200 plazas, mesas 180Ø de 10, banquete con 2 platos, barra normal, margen
del 10 %. El margen se aplica a servilletas, platos y copas; la barra no lleva margen porque su
factor ya incluye la rotación de vasos. Es un extracto: el caso exacto y completo es el de AC10.

| Concepto | Cálculo | Propuesto |
|---|---|---|
| Mesas 180Ø | ⌈200 ÷ 10⌉ | 20 |
| Mantel 360X360 + muletón 200-180Ø | 20 × 1 + 20 | 20 + 20 |
| Silla bambú + cojín [4608] | 200 + 200 | 200 + 200 |
| Servilleta beige 60X60 | 200 × 1,10 = 220; sin envase | 220 |
| Plato Monasterio 27Ø | 2 × 200 × 1,10 | 440 |
| Copa Ducado 44 cl (envase de 25) | 200 × 1,10 = 220, al envase | **225** |
| Vaso maceta maxi (envase de 25) | 200 × 4,65 = 930, al envase | **950** |
| PRECIO POR PLAZA (por plaza, cliente Delfín) | 200 × 16,50 € | 3.300,00 € |

## Acceptance Criteria

**Entrada**
- [ ] AC1: El botón «Asistente de boda» aparece en el formulario de un pedido de alquiler **en
  borrador o enviado**, de cualquiera de las dos compañías. No aparece en pedidos confirmados,
  cancelados, de faltas (`rental_order_id`) ni de venta normal.
  - Solo lo puede usar quien puede modificar el pedido.
  - Si el pedido deja de estar en borrador o enviado con el asistente abierto (otro usuario lo
    confirma), «Añadir al pedido» se niega con un mensaje y no crea nada.
- [ ] AC2: El primer paso pide **el número de plazas** y no deja avanzar sin un valor > 0.
  - Valor inicial: `place_number`, si es > 0; si no, la suma de las cantidades de las líneas [3542]
    del pedido; si no hay ninguna, vacío.
  - También pide la fecha de la boda (desde `event_date`), las fechas del alquiler (desde el
    pedido; al cambiar la fecha de la boda se proponen evento − 1 y evento + 1) y el almacén (el
    del pedido, solo almacenes de la compañía del pedido).
  - No deja avanzar si faltan las fechas del alquiler, si el inicio no es anterior al fin o si
    falta el almacén.
  - Si el pedido tiene más de una línea [3542], P2 ya lo avisa (y AC17 impide añadir).
  - Al añadir al pedido, las plazas se guardan en `place_number`.
- [ ] AC2b: **Cambios en la cabecera del pedido.** Al añadir, el asistente solo escribe en la
  cabecera del pedido estos campos:
  - `place_number`, siempre;
  - `event_date`, `rental_start_date`, `rental_return_date` y `warehouse_id`, solo si el comercial
    los cambió en P1.

  Se escriben **antes** de crear las líneas, y el mensaje del chatter recoge el valor anterior y el
  nuevo de cada uno.
  - «Cambiar» se mide contra el valor que tenía el pedido **al abrir el asistente** (AC21), no
    contra una pasada anterior.
  - Las escrituras que haga Odoo por su cuenta al crear las líneas (`_rental_set_dates` de
    `rental_custom`) no deben cambiar ninguno de esos valores: después de añadir, los cinco campos
    tienen el valor elegido en P1.

**Preguntas encadenadas**
- [ ] AC3: Solo se pregunta por las ramas marcadas en P3. Con «partir de una boda anterior» se pasa
  de P2 al resumen.
- [ ] AC4: En P5.3 solo aparecen los cojines configurados como compatibles con la silla elegida,
  más la opción «sin cojín». Si la silla no tiene ninguno, se salta el paso. La elección «sin
  cojín» se respeta mientras no cambie la silla.
- [ ] AC5: En P5.4, cada fila de mesas solo ofrece los manteles cuya medida está entre las de su
  formato.
  - Son **manteles** los artículos que cumplen AC6 y cuyo nombre empieza por «MANTEL ». Son
    **servilletas** los que empiezan por «SERVILLETA » o «SERVILLETAS », sin las de aperitivo
    (25X25 o «APERITIVO» en el nombre). Muletones, fundas y demás no son manteles aunque lleven
    una medida en el nombre.
  - La medida se saca del nombre del mantel: «3,60X3,60» y «360X360» son la misma; «0,80-120» es
    80-120; «180Ø» es 180Ø.
  - Un mantel sin medida en el nombre no se ofrece en ninguna fila. Se puede añadir en el resumen
    (AC15).
  - Se ordenan por el número de pedidos de alquiler confirmados de los últimos 12 meses en la
    compañía del pedido. En el **autocompletado** del desplegable, el primero es el más usado de
    **todos** los que cumplen el filtro, aunque haya más candidatos de los que caben en la lista.
    «Buscar más…» puede usar el orden normal de Odoo.
  - El filtro de color busca la palabra completa, sin distinguir mayúsculas, con BLANCO = BLANCA y
    NEGRO = NEGRA.
- [ ] AC6: Las opciones y las propuestas solo incluyen artículos **activos**, de alquiler y físicos
  (`rent_ok`, `type='consu'`), visibles para la compañía del pedido y con unidad de medida
  «Unidades».
  - Una configuración o regla cuyo artículo no cumpla esto se omite al calcular y se anota en el
    resumen.
- [ ] AC7: «Atrás» conserva las respuestas. Al cambiar una respuesta, las que dependen de ella
  reaccionan así (lista cerrada):

  | Cambia | Reacción |
  |---|---|
  | Plazas | Con una sola fila de mesas, la fila toma las nuevas plazas. Con varias, P5.1 obliga a cuadrarlas. Los camareros se recalculan |
  | Silla | El cojín se borra si ya no es compatible y se propone el primero compatible. Si no cambia la silla, se respeta el cojín elegido, también «sin cojín» |
  | Formato de una fila de mesas | Los comensales pasan a ser los del formato; el mantel se borra si su medida ya no encaja; se propone el primer muletón del formato |
  | Mantel de la primera fila | Se propone de nuevo la servilleta a juego, salvo que el perfil fije una servilleta (AC26) |
  | Perfil (P1) | Ver AC27: con aviso, se vuelven a proponer los ajustes y elecciones del nuevo perfil, o los generales con «General» |
  | Momentos de P3 | Las ramas desmarcadas no se preguntan ni se calculan; sus respuestas se conservan por si se vuelven a marcar |
  | Origen (nuevo / boda anterior) | Cambia el recorrido (AC3); las respuestas del otro modo se conservan pero no se usan |

  La comprobación se repite en el servidor al avanzar de paso, no solo en pantalla.

**Cálculo**
- [ ] AC8: **Reglas.** Cada regla calcula su cantidad con una de estas bases:
  - plazas × factor;
  - plazas × nº de platos principales × factor;
  - ⌈plazas ÷ N⌉;
  - camareros × factor;
  - una cantidad fija.

  El orden de cálculo es este:
  1. La base.
  2. × factor de duración, solo en las reglas de barra marcadas.
  3. × (1 + margen), solo en las reglas marcadas con margen.
  4. Suma de las cantidades del mismo artículo dentro del mismo momento.
  5. Redondeo (AC9).

  Una regla de pieza toma el artículo de la colección elegida. Si la colección no lo tiene, usa el
  artículo de reserva de la regla; si tampoco hay, la regla se omite y se anota en el resumen.
- [ ] AC8b: **Mesas, sillas y mantelería** salen de los formatos y sillas configurados, no de
  reglas.
  - Cada fila de mesas da:
    - ⌈plazas de la fila ÷ comensales⌉ mesas;
    - manteles = mesas × factor de la medida del mantel elegido en su formato, si hay mantel;
    - un muletón por mesa, si la fila tiene muletón elegido;
    - las piezas extra del formato × mesas (por ejemplo, 4 patas [4297] por tablero vintage).
  - La suma de las plazas de las filas debe ser igual a las plazas del asistente.
  - La fila presidencial es una fila más.
  - Sillas = plazas y cojines = sillas, sin margen.
  - Servilletas = plazas, con el margen de P9.
  - En el cóctel: ⌈plazas ÷ N⌉ mesas altas y veladores, sus manteles, y la servilleta de aperitivo
    = plazas × el factor de servilleta de cóctel de los ajustes (AC22).
- [ ] AC9: Con envase de N unidades, la cantidad se redondea **hacia arriba al múltiplo de N**. Sin
  envase, hacia arriba a la unidad. El ruido de coma flotante no hace saltar un múltiplo
  (220,0000001 con envase de 25 → 225).
- [ ] AC10: **Caso de referencia.** Se usa esta configuración de prueba (detallada en
  `test-plan.md`, pero la que manda es esta):
  - formato 180Ø de 10 comensales, medida 360X360 con factor 1, muletón [T4008];
  - silla bambú con cojín [T4608];
  - colección «Monasterio test» con llano [T4457], sin envase; colección «Ducado test» con copa
    de tinto [T3860], con envase de 25;
  - reglas:
    - plato llano: base plato, factor 1, con margen;
    - copa de tinto: base plaza, factor 1, con margen;
    - vaso maceta [T2626], con envase de 25: base plaza, factor 4,65, sin margen, con duración;
  - ajustes: servilleta por defecto [T4355], artículo de plaza [T3542], margen por defecto 10.

  Las respuestas son:
  - 200 plazas; cobro por plaza a 16,50 €;
  - solo banquete y barra;
  - una fila de mesas 180Ø de 10, con 200 plazas, mantel [T4039] y muletón [T4008];
  - silla bambú con cojín [T4608];
  - 2 platos, sin cuchara, pescado, postre ni pan;
  - vajilla «Monasterio test»; cristalería «Ducado test», solo con copa de tinto; sin cubertería;
  - barra normal; margen del 10 %.

  La propuesta contiene **solo** estas líneas:

  | Artículo | Cantidad |
  |---|---|
  | Mesa 180Ø | 20 |
  | Mantel | 20 |
  | Muletón | 20 |
  | Silla | 200 |
  | Cojín | 200 |
  | Servilleta [T4355] | 220 |
  | Plato llano | 440 |
  | Copa 44 cl | 225 |
  | Vaso maceta | 950 |

  Tras añadir, el pedido tiene además una línea [3542] de 200 × 16,50 €, y su `amount_untaxed` es
  **3.300,00 €**.
- [ ] AC11: **Partir de una boda anterior.**
  - Se puede elegir entre los 10 pedidos de alquiler confirmados más recientes por fecha del
    pedido (`date_order`), de la **misma empresa cliente** (`commercial_partner_id`) y la **misma
    compañía**, lleve quien lleve el pedido (decisión 13). No entran los pedidos de faltas, y
    tienen que tener las plazas conocidas.
  - Plazas de entonces: `place_number` si es > 0; si no, la suma de las cantidades de sus líneas
    [3542].
  - Se escala cada línea de material en la proporción plazas nuevas ÷ plazas de entonces, con el
    redondeo de AC9. **No se aplica margen.**
  - Cada línea va al momento de la sección en la que estaba, si su nombre coincide con un momento
    («Cóctel», «Banquete»…). Si no, va a «Banquete».
  - Solo se copian las líneas de artículos que cumplen AC6. Las demás (servicios, secciones,
    artículos archivados) se omiten, y las de material omitidas se anotan en el resumen.
- [ ] AC12: Los comensales por mesa, los factores, las compatibilidades, las colecciones y los
  ajustes se leen de la configuración, no del código.

**Resumen**
- [ ] AC13: El resumen agrupa por momento. Por línea muestra el artículo, la cantidad, el nº de
  envases y la disponibilidad.
  - La disponibilidad se obtiene de `enteza.disponibilidad.consultar`, en una sola llamada, con las
    **fechas y el almacén elegidos en P1**.
  - Se calcula para la **cantidad total del artículo**, sumada entre momentos.
  - Un artículo sin control de stock (no almacenable) muestra «sin control de stock» y no se marca
    en rojo.
- [ ] AC14: Una línea que supera lo disponible se marca en rojo, con lo que falta y lo prestable de
  la otra sociedad. **No bloquea.**
- [ ] AC15: En el resumen se puede:
  - cambiar la cantidad, que no se vuelve a redondear y, si no es múltiplo del envase, se marca en
    naranja como en la spec 007;
  - cambiar el artículo de una línea propuesta por otro de la misma categoría de producto que
    cumpla AC6;
  - quitar la línea;
  - añadir una línea nueva, eligiendo su momento y cualquier artículo que cumpla AC6, sin
    restricción de categoría.

  Un botón vuelve a consultar la disponibilidad de lo editado.

**Añadir al pedido**
- [ ] AC16: «Añadir al pedido» lo hace todo en **una sola transacción**: si algo falla, no se crea
  ni se cambia nada.
  - Crea líneas de alquiler (`is_rental`) con las fechas del pedido, en una sección por momento
    («Cóctel», «Banquete»…).
  - Un mismo artículo puede estar en dos secciones distintas.
  - **No confirma el pedido.**
  - Las líneas y secciones quedan marcadas como creadas por el asistente.
- [ ] AC17: **Cobro por plaza.**
  - Pone **un 100 % de descuento** en las líneas de material que crea y en las líneas manuales que
    el comercial manda «sumar» o «sustituir» (AC20). Las que manda «dejar» no se tocan.
  - Añade **una** línea [3542], antes de la primera sección, o actualiza la que ya hubiera. Lleva
    cantidad = plazas y precio = el precio de P2.
  - Si el pedido tiene **más de una** línea [3542], no añade nada y avisa para que quede una sola.
  - Precio de P2:
    - se propone el precio acordado de la empresa cliente (`commercial_partner_id`) en la compañía
      del pedido;
    - si no lo hay, el último precio > 0 que pagó por plaza en esa compañía;
    - si no hay ninguno, P2 no deja avanzar con «por plaza» sin un precio > 0.
  - El precio se escribe en la moneda de la compañía. Si la tarifa del pedido usa otra moneda,
    «Añadir» se niega con un mensaje y no crea nada. El comercial puede repetir con cobro por
    artículo.
- [ ] AC17b: **El cobro por plaza se mantiene.** Tras añadir, se guarda el pedido, se cambia la
  fecha de devolución, se cambian los días facturables y se vuelve atrás. Después de todo eso:
  - la línea [3542] mantiene su precio;
  - las líneas de material mantienen el 100 % de descuento.

  No hay entorno de pruebas, así que se verifica en pantalla (P-03) **tras instalar y antes de
  usar el asistente con pedidos reales**, sobre un presupuesto de prueba en borrador. Si falla:
  - AC17b queda en *fail*;
  - se avisa a los comerciales de que no usen el cobro por plaza hasta que se corrija;
  - el usuario decide si se desinstala (decisión 14).
- [ ] AC18: El precio por plaza acordado se guarda en la **empresa cliente, por compañía**.
  - En la ficha del cliente, **por la interfaz**, solo lo ve y lo edita un responsable de ventas.
    El campo no se protege a nivel de modelo, porque el asistente tiene que leerlo para un
    comercial: por RPC o importación, un comercial podría escribirlo. Se acepta.
  - El comercial lo ve en el asistente como valor propuesto, y cambiarlo allí solo afecta a ese
    pedido.
- [ ] AC19: **Cobro por artículo.** El asistente no toca precios ni descuentos: los calcula Odoo con
  la tarifa del pedido.
  - La línea [3542] que creó una pasada anterior del asistente se borra con el resto de sus líneas
    (AC20).
  - Si el pedido tiene una línea [3542] **puesta a mano**, el resumen lo avisa en rojo (riesgo de
    cobrar la plaza y además el material) y el asistente no la borra.
  - Si una línea manual tiene un 100 % de descuento (por ejemplo, de una pasada anterior por
    plaza), el resumen la avisa en rojo y el asistente no la cambia (decisión 11).
- [ ] AC20: **Líneas que ya estaban en el pedido.**
  - Si un artículo propuesto ya está en el pedido en una línea manual, no se duplica. Se elige
    sumar, sustituir o dejar como está; por defecto, dejar.
  - Si el mismo artículo está en varios momentos y hay una sola línea manual, la acción se aplica
    **una vez**, con la cantidad total propuesta para ese artículo.
  - Al repetir el asistente en el mismo pedido, sus propias líneas y secciones se **sustituyen**.
    Antes, el resumen avisa de las líneas del asistente cuya cantidad, precio o descuento difiere
    del que dejó el asistente al terminar la pasada anterior, sea por un cambio a mano o por un
    recálculo de Odoo.
  - Las líneas que el comercial añadió a mano no se borran nunca. Si estaban dentro de una sección
    del asistente, al sustituirla pueden quedar bajo otra sección: se acepta.
- [ ] AC21: Queda un resumen de las respuestas en el chatter del pedido, con los cambios de
  cabecera de AC2b. Al reabrir el asistente se cargan las últimas respuestas, **salvo las de P1**
  (plazas, fecha de la boda, fechas del alquiler y almacén). Esas se vuelven a leer siempre del
  pedido, como en AC2. El **perfil** se conserva de la pasada anterior (AC27).

**Configuración, seguridad y compañías**
- [ ] AC22: Un responsable de ventas (`sales_team.group_sale_manager`) puede editar sin desarrollo:
  - formatos de mesa (uso, comensales, medidas de mantel con su factor, muletones y piezas por
    mesa);
  - sillas con sus cojines;
  - colecciones con sus piezas;
  - reglas con sus factores y su artículo de reserva;
  - los ajustes de cada compañía: servilleta por defecto y de cóctel con su factor, artículo de
    precio por plaza, margen por defecto, factores de duración de la barra, plazas por camarero y
    colores.

  Los comerciales (`sales_team.group_sale_salesman`) solo los leen, salvo los perfiles de cliente
  (AC29). Cada registro de configuración
  se puede archivar y limitar a una compañía.
- [ ] AC23: La configuración inicial se crea **una sola vez al instalar**:
  - con el contenido del **anexo A** (`semilla_propuesta.py`, en la versión aprobada con esta spec);
  - con un registro de ajustes por cada compañía;
  - los códigos que no existan o estén archivados se omiten y se anotan en el log, sin fallar.

  Una actualización del módulo no pisa lo que se haya cambiado. La instalación **no modifica ningún
  artículo, pedido ni cliente**.
  - Los valores marcados PENDIENTE del anexo A se pueden corregir **antes del despliegue (D6)**,
    con lo que valide logística en G1 y la aprobación del usuario anotada en el kb de la spec
    (decisión 12). Lo demás del anexo no cambia sin una spec nueva.
  - Una compañía creada después de instalar no tiene ajustes: el asistente lo dice con un mensaje
    claro y no se abre hasta que un responsable los cree (AC22).
- [ ] AC24: Un usuario de Stileum usa el asistente con los artículos, la disponibilidad (almacén
  JER) y los precios por plaza de su compañía.
  - El código del módulo no usa `sudo()`, salvo en estas tres **lecturas**, filtradas por la
    compañía del pedido (decisión 13):
    1. el recuento de uso por artículo (AC5), que solo devuelve recuentos;
    2. el último precio por plaza pagado por la empresa cliente (AC17);
    3. la lista de pedidos anteriores de la empresa cliente con sus plazas y sus líneas de material
       (AC11).

    Ninguna escritura usa `sudo()`.
  - Lo que haga por dentro `enteza.disponibilidad.consultar` queda fuera de este criterio.
- [ ] AC24b: Un usuario con **las dos compañías activas** que abre el asistente en un pedido de
  Vimaple solo ve la configuración común y la de Vimaple, el precio por plaza de Vimaple y los
  almacenes de Vimaple, sea cual sea su compañía activa.
- [ ] AC24c: Un usuario solo ve y usa los asistentes de los pedidos que puede leer. Con «solo mis
  documentos», no ve los asistentes de los pedidos de otro comercial, ni por la interfaz ni por
  RPC.

**Perfiles por cliente y por tipo de cliente (decisiones 15–21)**

La 008 se verifica en dos tandas: primero todo con «General», sin perfiles (AC1–AC24 no dependen
de ellos), y después AC25–AC29. Un fallo en los perfiles no invalida lo demás (decisión 21).

- [ ] AC25: Existe el **perfil del asistente**, una configuración con nombre que solo guarda lo que
  cambia respecto a la configuración general.
  - Un perfil es de **tipo** (lo comparten varios clientes, p. ej. «Catering grande») o de
    **cliente**. Un perfil de cliente puede tener un perfil de tipo como padre; un perfil de tipo no
    tiene padre. Solo hay esos dos niveles.
  - Un perfil puede ser de una compañía o común a las dos.
  - Cada empresa cliente (`commercial_partner_id`) tiene, **por compañía**, un perfil asignado o
    ninguno. Puede ser un perfil de cliente o directamente uno de tipo, y un mismo perfil puede
    asignarse a varios clientes.
    - Se asigna en la ficha de la empresa cliente, junto al precio por plaza acordado. El campo no
      aparece en los contactos y direcciones hijos.
    - Solo se ofrecen los perfiles activos de esa compañía y los comunes.
  - **Resolución** de cada valor: el del perfil de cliente si lo tiene; si no, el de su perfil de
    tipo; si no, el de la configuración general. Un perfil de tipo **archivado** no se hereda, y
    P1 lo avisa.
  - **Vacío y cero.** Un campo **vacío** hereda. Un valor puesto se aplica, **también 0**: por
    ejemplo, un margen del 0 %. En los campos donde 0 no tiene sentido (duraciones de la barra,
    plazas por camarero, factor de servilleta de cóctel, factor de una regla) no se admite 0: o
    están vacíos o son mayores que 0.
- [ ] AC26: Un perfil puede personalizar esta **lista cerrada**; lo demás no se personaliza:
  - **Ajustes y condiciones**:
    - cobro por defecto (por plaza o por artículo);
    - margen por defecto;
    - factores de duración de la barra;
    - plazas por camarero;
    - servilleta y servilleta de cóctel con su factor.

    El **cobro** del perfil manda sobre la regla de P2. Si dice «por plaza» y no hay precio, P2 no
    avanza sin un precio mayor que 0 (AC17). La **servilleta** del perfil se impone a la servilleta
    a juego del mantel (decisión 20); la general sigue siendo solo la de reserva (AC5).
  - **Proporciones**:
    - Una regla se identifica por su **momento, condición, destino y pieza o artículo**.
    - Para una regla general se puede: cambiar su factor, su base, si aplica margen o si aplica
      duración; o **excluirla**.
    - También se pueden **añadir** reglas propias, con los mismos campos que las generales. Una
      regla añadida con la misma identidad que una general la **sustituye**; no se suma.
    - Si el perfil de tipo y el de cliente tocan la misma regla, manda el de cliente. Modificar en
      el cliente una regla que el tipo excluyó la **vuelve a incluir** con esos valores.
  - **Elecciones por defecto**:
    - momentos de la boda;
    - formato de mesa, silla, y cojín o «sin cojín»;
    - mantel o «sin mantel», en la **primera fila** de mesas;
    - menú (número de platos y entrante de cuchara, pescado, postre y pan);
    - colección de vajilla, de cubertería y de cristalería.

    No se personalizan las copas, el cóctel (P4), el té ni la duración de la barra. No se
    personaliza el catálogo: un perfil no oculta artículos ni colecciones.
- [ ] AC27: El asistente aplica el perfil:
  - En P1 se ve el **perfil aplicado** (el asignado al cliente en la compañía del pedido, o
    «General»). El comercial puede elegir para este pedido otro perfil activo de la compañía del
    pedido o común, o «General».
  - Las elecciones del perfil cuentan como respuestas del comercial a efectos de AC7: no se
    recalculan al salir de un paso si no cambia aquello de lo que dependen.
  - Una elección o regla del perfil que no se puede aplicar **no se aplica**: se usa la propuesta
    general y se anota en el cálculo. Es el caso de:
    - un artículo archivado o que no cumple AC6;
    - una silla, formato o colección de la otra compañía;
    - un formato con otro uso;
    - un cojín no compatible con la silla;
    - un mantel de una medida que no es del formato;
    - una regla general archivada o de la otra compañía.
  - **Cambio de perfil.** Si se cambia después de haber pasado por otros pasos, se avisa y se
    vuelven a proponer los ajustes y elecciones del nuevo perfil, o los generales si se elige
    «General», en los pasos siguientes. Las plazas, fechas y almacén de P1 no cambian.
  - **Al reabrir** (AC21) se conserva el perfil de la pasada anterior con sus respuestas (decisión
    19). Si el asignado al cliente es ahora otro, P1 lo avisa, y solo se cambia si el comercial lo
    elige.
  - Con «Partir de una boda anterior» (AC11) el perfil no cambia las cantidades, porque se copian
    las de aquel pedido. Solo se aplica su cobro por defecto.
  - **Chatter.** El resumen y el mensaje del chatter (AC21) dicen qué perfil se usó, qué ajustes y
    reglas del perfil intervinieron en el cálculo final, y qué elecciones del perfil se mantuvieron
    sin cambios.
- [ ] AC28: **Ejemplo comprobable.** Con la configuración de AC10 y un perfil de cliente «Catering
  prueba»:
  - con la copa de tinto a factor 2 y el margen por defecto a 0;
  - sin padre;
  - asignado al cliente de prueba en la compañía A;
  - con las mismas respuestas de AC10, **salvo P9, que se deja en el 0 % que propone el perfil**;

  el asistente propone:
  - 400 copas de tinto (200 × 2, ya múltiplo de 25), en lugar de 225;
  - 400 platos llanos (2 × 200, sin margen), en lugar de 440;
  - 200 servilletas (sin margen), en lugar de 220;
  - el resto igual que en AC10: 20 mesas, 20 manteles, 20 muletones, 200 sillas, 200 cojines y
    950 vasos maceta (su regla no lleva margen).

  El precio por plaza (200 × 16,50) no cambia. Con «General» en P1 sale exactamente AC10.
- [ ] AC29: **Edición y trazabilidad** (decisiones 17 y 18):
  - **Comerciales**: crean, editan y archivan perfiles de **cliente** de una compañía (las suyas).
  - **Solo un responsable de ventas** crea, edita y archiva perfiles de **tipo** y perfiles
    **comunes** a las dos compañías, y solo un responsable **borra** un perfil.
  - Cualquier comercial puede editar los perfiles de cliente de su compañía, también los de
    clientes que lleva otro comercial. Se acepta: el control es el historial.
  - Asignar el perfil de un cliente exige permiso para modificar la ficha del cliente. El módulo no
    lo concede. [RPC, 13-12-2026] Los 12 usuarios comerciales actuales lo tienen por otros grupos;
    un usuario con solo el grupo de comercial no podría asignarlo.
  - Cada cambio queda en el historial (chatter) del perfil o del cliente, con quién, cuándo, el
    valor anterior y el nuevo. Incluye:
    - los campos del perfil, también archivar y desarchivar;
    - sus reglas;
    - la asignación de un cliente, con la compañía.
  - Una regla general a la que apunta un perfil no se puede borrar; se archiva.
  - Un perfil archivado no se ofrece. Un cliente con un perfil archivado usa la configuración
    general, y el asistente lo avisa en P1.
  - La instalación **no crea ningún perfil**.

## Constraints

- **Módulo nuevo `enteza_asistente_boda`**. Depende de `sale_renting`, `rental_custom` y
  `enteza_prestamo_intercompania`.
  - No usa albaranes: los de alquiler siguen **desactivados** desde el 07-10-2026, hasta que lo
    autorice la gerencia.
- No crea ni modifica motores de disponibilidad.
- No confirma pedidos, no crea albaranes y no toca existencias ni tarifas.
- En los pedidos solo modifica:
  - las líneas y secciones que ha creado él;
  - las líneas manuales que el comercial elige sumar o sustituir (AC20), incluido su descuento en
    cobro por plaza (AC17);
  - la línea [3542];
  - los campos de cabecera de AC2b.
- El asistente no escribe en el cliente. La asignación del perfil y el precio acordado los cambia
  una persona desde la ficha del cliente (AC18, AC29).
- Un asistente por pedido, compartido. Si dos usuarios lo usan a la vez, manda el último que pulsa
  «Añadir al pedido». Se acepta para la v1.
- Los asistentes de más de 90 días cuyo pedido ya no está en borrador ni enviado se borran con una
  tarea diaria. Si el pedido vuelve después a borrador, sus líneas ya no cuentan como del asistente
  y se tratan como manuales (AC20).
- Textos en castellano directamente en el código.
- Las pruebas automatizadas se escriben, pero no se pueden ejecutar en este hosting. Se entregan
  validadas por sintaxis y **no ejecutadas**.
- `enteza` es producción: nada se despliega sin la confirmación del usuario. Camino de despliegue:
  1. commit;
  2. push;
  3. `invoke git-aggregate`;
  4. «Actualizar lista de aplicaciones»;
  5. instalar;
  6. comprobar el `state` por RPC.

## Fuera de alcance (v1)

- Eventos que no son boda; recena, zona infantil, *candy bar*, carpas, maquinaria y decoración.
- Sillas del cóctel (se añaden a mano).
- Proponer alternativas cuando falta stock (en la v1 solo se marca).
- Portal de clientes y la app externa de pedidos.
- Servicios de transporte y montaje, y sobreventas por familia: siguen a mano.
- Otras monedas distintas de EUR en el cobro por plaza (AC17).
- Limitar por cliente el catálogo que se ofrece (colecciones, sillas, mesas): decisión 15.
- Más de dos niveles de perfil, y perfiles por tipo de evento.
- Crear los perfiles a partir del histórico del cliente de forma automática.

## Pendiente de validar con logística o comercial (no bloquea la arquitectura)

1. Los comensales por mesa marcados como [Pendiente] (configurables).
2. El factor de mantel en la mesa imperial 183X76 (1,5 según los pedidos).
3. Los factores de duración de la barra (0,7 / 1,0 / 1,3).
4. Qué copa de cada colección es la de agua, la de vino y la de cava. Propuesta: la de mayor
   capacidad para el agua, la siguiente para el vino y la que lleva «CAVA» en el nombre para el
   cava.
5. La servilleta de aperitivo: 1 por plaza.
6. Las medidas 390X390 y 180Ø en la mesa 180Ø (deducidas del nombre, no de los pedidos).
7. **Con los comerciales**: qué tipos de cliente hay, qué condiciones tiene cada cliente habitual
   (empezando por los 6 que suman el 75 %), y si con lo que permite AC26 basta. Los perfiles se
   crean desde la configuración después de instalar; no hace falta desarrollo.

## Target Odoo Version

19.0 Enterprise. Instancia: `enteza` (producción). Compañías: Visueña de Material Plegable (SEV) y
Stileum (JER).
