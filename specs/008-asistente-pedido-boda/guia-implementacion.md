# Guía de implementación — 008 Asistente de pedido de alquiler para bodas

Guía para el **agente de programación** que va a construir `enteza_asistente_boda`. Recoge todo lo
que hace falta para escribir el módulo sin volver a investigar. Lo que aquí no esté, se pregunta;
no se supone.

- Fecha: 13-12-2026.
- Spec: **revisión 4.1**. Arquitectura: **revisión 2.4**, con sus cinco secciones finales de
  cambios (3, 3.1, 4, 4.1 y 5). Entre ellas, manda la más reciente.

> **Arquitectura 2.4 (cambios 5, 18-12-2026).** Tres cambios que esta guía ya recoge en §1, §4.4,
> §4.5, §5.3 y §6:
> - «Perfiles de cliente» cuelga de `sale_renting.rental_menu_root` (menú 378), no de
>   Configuración.
> - AC5 usa la opción A con la firma de la 19:
>   `name_search(self, name='', domain=None, operator='ilike', limit=100)`.
> - El cobro por plaza se protege con la marca `enteza_boda_cobro` y tres sobrescrituras
>   (`_compute_price_unit`, `_compute_discount` y `_recompute_prices`). Sin ellas, AC17b falla
>   siempre. El detalle está en `architecture.md` §5.3.

> **Revisión 4: perfiles por cliente y tipo (AC25–AC29).** El diseño completo está en
> `architecture.md`, en la sección «Cambios por la revisión 4». Hay que tenerlo en cuenta **antes de
> escribir `asistente_calculo.py`**:
> - todo acceso a `ajustes_id.X` de los campos personalizables pasa por `_valor('X')`;
> - las reglas se leen con `_reglas_efectivas()`, que devuelve diccionarios.
>
> Fase nueva **D3b (perfiles)**, entre el cálculo y «Añadir».

> **Importante.** Las revisiones 3 y 3.1 de la spec cambiaron varios detalles después de escribir
> esta guía. Están en las tablas «Cambios por la revisión 3 de la spec» y «Cambios por la revisión
> 3.1», al final de `architecture.md`, y **mandan sobre esta guía** donde la contradigan (la 3.1
> sobre la 3). La 3.1 añade:
> - P1 se relee siempre del pedido al reabrir;
> - la [3542] propia se borra y los avisos en rojo `aviso_plaza` y `aviso_descuento`;
> - `sin_cojin`;
> - el criterio de mantel y servilleta por el nombre;
> - el orden por uso sobre todo el dominio;
> - tres lecturas con `sudo()` (uso, precio histórico y pedidos anteriores).
>
> La revisión 3 afecta a estas secciones:
> - §3.4: campo `enteza_boda_huella`.
> - §3.5: validación del almacén; dominio de la boda anterior.
> - §4.2: boda anterior sin margen.
> - §4.3: avisos `aviso_plaza` y `aviso_modificadas`.
> - §4.4: varias [3542] → parar; descuento en las líneas manuales sumadas o sustituidas; moneda;
>   cambios de cabecera en el chatter.
> - §4.5: la opción B ya no vale sin aprobación.
> - §5.1: reglas por comercial sobre el asistente.
> - §6: `uom.product_uom_unit` (id 1) y `sales_team.group_sale_salesman_all_leads` (52),
>   verificados por RPC.
- (`handoff.md` lo genera el flujo SDD con `sdd_handoff`; por eso esta guía va aparte.)

## 0. Antes de escribir una línea

### Lectura obligatoria, en este orden

| # | Documento | Para qué |
|---|---|---|
| 1 | `CLAUDE.md` de la raíz del repositorio | Producción sin staging, Doodba, sin pruebas ejecutables |
| 2 | `.claude/skills/odoo19-dev/SKILL.md` y `references/convenciones-modulo.md` | Sintaxis de la 19 y fallos ya pagados (los 🔴) |
| 3 | `spec.md` (esta carpeta) | Qué se pide: AC1–AC24 |
| 4 | `architecture.md` | Cómo: modelos, flujo, seguridad, riesgos |
| 5 | Este documento | Orden de trabajo, código de referencia y puertas |
| 6 | `test-plan.md` | Qué prueba cada AC y el caso exacto de AC10 |
| 7 | `semilla_propuesta.py` y `medidas_referencia.py` | Se copian al módulo |

Código del repositorio que hay que leer antes de imitarlo:

| Fichero | Qué se toma |
|---|---|
| `rental_custom/models/product_envase.py:25-60` | `_enteza_envase_uom()` en plantilla y variante: el envase de un artículo |
| `rental_custom/models/sale.py:204-237, 347-405` | `event_date` → fechas; `create`/`write` de línea; `_get_pricelist_price` (llama a `_rental_set_dates`) |
| `enteza_prestamo_intercompania/models/enteza_disponibilidad.py:63-140` | `consultar()`: firma, formato de vuelta, descarta lo no almacenable |
| `enteza_portal_pedidos/models/sale_order.py:480-515` | Patrón de creación de líneas de alquiler que ya funciona en producción |
| `enteza_prestamo_intercompania/security/prestamo_security.xml` | Grupos y `ir.rule` multicompañía en la 19 (sin `category_id`, sin `global`) |
| `enteza_prestamo_intercompania/data/prestamo_data.xml:75-83` | `ir.cron` en la 19 |
| `enteza_prestamo_intercompania/tests/test_disponibilidad.py:30-110` | Montaje de tests: compañías, almacenes, `stock.quant`, pedido con `in_rental_app` |
| `rental_custom/tests/test_envases.py:20-40` | UdM de envase en tests (`relative_uom_id`, `relative_factor`) |

### Reglas que no se negocian

1. **`enteza` es producción.** El agente **no escribe por RPC** en ningún momento. Las consultas
   por RPC son solo de lectura (`search_read`, `read`, `fields_get`, `get_views`, `_read_group`),
   con `odoo19.py`.
2. **No se despliega ni se hace commit o push.** El agente deja el módulo en el árbol de trabajo y
   lo entrega. Commit y push los confirma el usuario **por separado**, y solo con los ficheros del
   módulo y de esta carpeta. En el árbol hay ficheros ajenos modificados: no se tocan.
3. **Todo campo de un modelo ajeno se comprueba por RPC antes de usarlo**:
   `python .claude/skills/odoo19-dev/scripts/odoo19.py fields <modelo> --filtro <campo>`. La lista
   ya verificada está en §6. Un campo nuevo que no esté ahí se verifica y se añade a la lista.
4. **Las pruebas se escriben pero no se ejecutan** (no hay `--test-enable`). Al entregar se dice
   «validadas por sintaxis, **no ejecutadas**».
5. **Castellano** en textos de interfaz, mensajes, comentarios y docstrings. Los nombres técnicos
   también, como en la arquitectura.
6. **Nada de motores de disponibilidad nuevos**: solo `enteza.disponibilidad.consultar`.
7. Ningún fichero de más de 500 líneas; ninguna función de más de 50.
8. Si algo de la arquitectura resulta imposible o ambiguo al programarlo, **se para y se
   pregunta**. La spec no se cambia: es inmutable tras su aprobación.

### Flujo SDD y puertas humanas

- La 007 está aparcada y la 008 ya está registrada y es la activa (13-12-2026). `.sdd/` solo se
  toca con `sdd_phase`, `sdd_kb` y `sdd_checkpoint`, porque un hook bloquea lo demás.
- La 008 se registra con `sdd_phase` en modo `create`, después de que el usuario apruebe
  `spec.md`, y luego `architecture.md` + `test-plan.md`. La aprobación la da el usuario por el
  servidor; el agente **nunca se aprueba a sí mismo**.
- Se hace un `sdd_checkpoint` al cerrar cada fase, de D1 a D5.

Puertas en las que el agente **se detiene y espera al usuario**:

| Puerta | Cuándo | Qué se enseña |
|---|---|---|
| G1 | Fin de D1 | Tabla de lo que sembraría el hook (salida del simulador de §5, D1), para que la valide logística |
| G2 | Fin de D3 | El caso AC10 calculado con las funciones puras (script local, sin Odoo) |
| G3 | Fin de D5 | Validadores en verde, `security-report.md` APPROVED y lista de ficheros para el commit |
| G4 | Antes de cualquier prueba en pantalla (D4: P-02 a P-06; D7) | Qué se va a crear en producción, en qué compañía y cómo se borra |

## 1. Estructura final del módulo

```
enteza_asistente_boda/
├── __init__.py                  from . import models, tools; from .hooks import _sembrar_configuracion
├── __manifest__.py
├── hooks.py
├── data/
│   ├── __init__.py              (vacío: semilla.py se importa desde hooks.py)
│   ├── semilla.py               ← copia de semilla_propuesta.py
│   └── cron.xml
├── tools/
│   ├── __init__.py              from . import medidas
│   └── medidas.py               ← copia de medidas_referencia.py
├── models/
│   ├── __init__.py              importa TODOS los .py de abajo (fallo silencioso si falta uno)
│   ├── config.py                formato.mesa, formato.medida, formato.extra, silla, coleccion, coleccion.pieza, regla
│   ├── ajustes.py               enteza.boda.ajustes
│   ├── res_partner.py
│   ├── product.py               name_search ordenado por uso (opción A de §4.5, obligatoria)
│   ├── sale_order.py            sale.order y sale.order.line, con la protección del cobro por plaza (arquitectura §5.3)
│   ├── asistente.py             campos y navegación
│   ├── asistente_dominios.py    computes *_dominio_ids y _uso_12_meses (mixin del asistente)
│   ├── asistente_calculo.py     funciones puras + _propuesta + action_calcular
│   ├── asistente_anadir.py      action_anadir y ayudantes (mixin del asistente)
│   ├── asistente_mesa.py        enteza.boda.asistente.mesa
│   └── asistente_linea.py       enteza.boda.asistente.linea
├── security/
│   ├── asistente_security.xml   reglas multicompañía
│   └── ir.model.access.csv
├── views/
│   ├── config_views.xml
│   ├── asistente_views.xml
│   ├── sale_order_views.xml
│   ├── res_partner_views.xml
│   └── menus.xml
├── tests/
│   ├── __init__.py
│   ├── common.py
│   ├── test_medidas.py
│   ├── test_calculo.py
│   ├── test_flujo.py
│   ├── test_anadir.py
│   ├── test_cobro_plaza.py      AC17b: días facturables, fechas, «Actualizar precios», cantidades
│   ├── test_seguridad.py
│   ├── test_multicompania.py
│   └── test_semilla.py
└── readme/
    ├── DESCRIPTION.md
    ├── CONFIGURE.md
    └── USAGE.md
```

Los mixins (`asistente_dominios`, `asistente_calculo` y `asistente_anadir`) son
`_inherit = 'enteza.boda.asistente'` en ficheros separados, para no pasar de 500 líneas.

## 2. Manifiesto

```python
{
    'name': 'Enteza - Asistente de boda para pedidos de alquiler',
    'version': '19.0.1.0.0',
    'category': 'Sales/Rental',
    'summary': 'Preguntas encadenadas que proponen el material de una boda',
    'author': 'Enteza',
    'license': 'OPL-1',
    'depends': ['sale_renting', 'rental_custom', 'enteza_prestamo_intercompania'],
    'data': [
        'security/asistente_security.xml',
        'security/ir.model.access.csv',
        'views/config_views.xml',
        'views/asistente_views.xml',
        'views/sale_order_views.xml',
        'views/res_partner_views.xml',
        'views/menus.xml',
        'data/cron.xml',
    ],
    'post_init_hook': '_sembrar_configuracion',
    'installable': True,
    'application': False,
    'auto_install': False,
}
```

Las tres dependencias estaban `installed` el 13-12-2026 (RPC): `sale_renting` 19.0.1.0,
`rental_custom` 19.0.1.21.0 y `enteza_prestamo_intercompania` 19.0.10.1.0. Se vuelve a comprobar
antes de G3.

## 3. Modelos: definición exacta

Convenciones para todos:
- `_description` en castellano.
- Los modelos de configuración llevan:
  - `company_id`: M2o `res.company`, opcional; vacío = las dos compañías.
  - `active`: por defecto True.
  - `sequence`: por defecto 10.
  - `_order = 'sequence, id'`.
- Las restricciones van con `models.Constraint(...)`, **nunca** con `_sql_constraints`: la 19 lo
  ignora sin avisar.
- Dominio de artículo de material, reutilizable (AC6):
  `MATERIAL = [('rent_ok', '=', True), ('type', '=', 'consu')]`. Donde haya compañía se añade
  `('company_id', 'in', [False, company.id])`.

### 3.1 `config.py`

```python
class FormatoMesa(models.Model):
    _name = 'enteza.boda.formato.mesa'
    _description = 'Asistente de boda: formato de mesa'
    _order = 'sequence, id'

    name = fields.Char('Nombre', required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', 'Compañía')
    product_id = fields.Many2one('product.product', 'Mesa', required=True,
                                 domain=[('rent_ok', '=', True), ('type', '=', 'consu')])
    uso = fields.Selection([('banquete', 'Banquete'), ('coctel', 'Cóctel'),
                            ('velador', 'Velador')], required=True, default='banquete')
    comensales = fields.Integer('Comensales', required=True, default=10,
                                help='En cóctel y velador: 1 mesa por cada N plazas.')
    sin_mantel = fields.Boolean('Sin mantel')
    medida_ids = fields.One2many('enteza.boda.formato.medida', 'formato_id', 'Medidas de mantel')
    muleton_ids = fields.Many2many('product.product', 'enteza_boda_formato_muleton_rel',
                                   'formato_id', 'product_id', 'Muletones')
    extra_ids = fields.One2many('enteza.boda.formato.extra', 'formato_id', 'Piezas por mesa')

    _comensales_positivos = models.Constraint('CHECK (comensales > 0)',
                                              'Los comensales deben ser más de cero.')


class FormatoMedida(models.Model):
    _name = 'enteza.boda.formato.medida'
    _description = 'Asistente de boda: medida de mantel de un formato'
    formato_id = fields.Many2one('enteza.boda.formato.mesa', required=True, ondelete='cascade')
    medida = fields.Char('Medida', required=True, help='Normalizada: 360X360, 80-120, 180Ø.')
    factor = fields.Float('Manteles por mesa', default=1.0, required=True)


class FormatoExtra(models.Model):
    _name = 'enteza.boda.formato.extra'
    _description = 'Asistente de boda: pieza que acompaña a cada mesa'
    formato_id = fields.Many2one('enteza.boda.formato.mesa', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Artículo', required=True)
    por_mesa = fields.Float('Por mesa', default=1.0, required=True)
```

El resto, con el mismo estilo:

| Modelo | Campos (además de `company_id`, `active` y `sequence`) |
|---|---|
| `enteza.boda.silla` | `product_id` (M2o, requerido, dominio de material), `cojin_ids` (M2m `product.product`, tabla `enteza_boda_silla_cojin_rel`), `name` = related `product_id.display_name` |
| `enteza.boda.coleccion` | `name`, `tipo` (Selection `vajilla` / `cuberteria` / `cristaleria`, requerido), `pieza_ids` (O2m) |
| `enteza.boda.coleccion.pieza` | `coleccion_id` (requerido, cascade), `pieza` (Selection con la lista `PIEZAS` de abajo), `product_id` (requerido). `models.Constraint('UNIQUE (coleccion_id, pieza)', ...)` |
| `enteza.boda.regla` | `momento`, `condicion`, `destino`, `product_id`, `pieza`, `base`, `factor`, `aplica_margen`, `factor_duracion`, `producto_reserva_id`. Con `@api.constrains`: si el destino es `producto`, `product_id` es obligatorio; si es `pieza`, `pieza` es obligatorio; y `factor > 0` |

```python
PIEZAS = [
    # vajilla
    ('presentacion', 'Plato de presentación'), ('llano', 'Plato llano'), ('hondo', 'Plato hondo'),
    ('postre', 'Plato de postre'), ('pan', 'Plato de pan'), ('plato_cafe', 'Plato de café'),
    ('taza_cafe', 'Taza de café'), ('taza_te', 'Taza de té'),
    # cubertería
    ('tenedor_mesa', 'Tenedor de mesa'), ('cuchillo_mesa', 'Cuchillo de mesa'),
    ('cuchara_mesa', 'Cuchara de mesa'), ('tenedor_pescado', 'Tenedor de pescado'),
    ('pala_pescado', 'Pala de pescado'), ('tenedor_postre', 'Tenedor de postre'),
    ('cuchara_postre', 'Cuchara de postre'), ('cuchillo_postre', 'Cuchillo de postre'),
    ('cuchara_moka', 'Cuchara de moka'),
    # cristalería
    ('copa_agua', 'Copa de agua'), ('copa_tinto', 'Copa de vino tinto'),
    ('copa_blanco', 'Copa de vino blanco'), ('copa_cava', 'Copa de cava'),
]
# Qué tipo de colección resuelve cada pieza (para elegir vajilla_id, cuberteria_id o cristaleria_id)
TIPO_PIEZA = {p: 'vajilla' for p in ('presentacion', 'llano', 'hondo', 'postre', 'pan',
                                      'plato_cafe', 'taza_cafe', 'taza_te')}
TIPO_PIEZA.update({p: 'cuberteria' for p in ('tenedor_mesa', 'cuchillo_mesa', 'cuchara_mesa',
                   'tenedor_pescado', 'pala_pescado', 'tenedor_postre', 'cuchara_postre',
                   'cuchillo_postre', 'cuchara_moka')})
TIPO_PIEZA.update({p: 'cristaleria' for p in ('copa_agua', 'copa_tinto', 'copa_blanco',
                                               'copa_cava')})
MOMENTOS = [('coctel', 'Cóctel'), ('banquete', 'Banquete'), ('barra', 'Barra libre'),
            ('cafe', 'Café'), ('sala', 'Servicio de sala')]
CONDICIONES = [('siempre', 'Siempre'), ('cuchara', 'Con entrante de cuchara'),
               ('pescado', 'Con pescado'), ('postre', 'Con postre emplatado'),
               ('pan', 'Con pan'), ('te', 'Con té'), ('copa_agua', 'Copa de agua'),
               ('copa_tinto', 'Copa de vino tinto'), ('copa_blanco', 'Copa de vino blanco'),
               ('copa_cava', 'Copa de cava'), ('ceniceros', 'Con ceniceros')]
BASES = [('plaza', 'Por plaza'), ('plato', 'Por plato principal'),
         ('cada_n', '1 por cada N plazas'), ('camarero', 'Por camarero'), ('fija', 'Fija')]
```

### 3.2 `ajustes.py`: `enteza.boda.ajustes`

Hay un registro por compañía: `company_id` es **obligatorio** y va con
`models.Constraint('UNIQUE (company_id)', ...)`.

Campos:
- `servilleta_defecto_id`, `servilleta_coctel_id` y `producto_plaza_id`: M2o `product.product`.
- `servilleta_coctel_factor`: Float.
- `margen_defecto`: Selection `'0'`, `'5'`, `'10'`, `'15'`.
- `duracion_corta` y `duracion_larga`: Float.
- `plazas_por_camarero`: Integer.
- `colores`: Char.

El método de clase `_de_compania(company)` devuelve el registro de esa compañía. Si no existe,
lanza `UserError('Falta configurar el asistente de boda para %s.')`.

### 3.3 `res_partner.py`

```python
enteza_precio_plaza = fields.Float(
    'Precio por plaza acordado', company_dependent=True, digits='Product Price',
    help='Precio que paga este catering por cada plaza en los pedidos de boda de esta compañía.')
```

`_enteza_precio_plaza_sugerido(self, company)` (`ensure_one`):
1. `self.with_company(company).enteza_precio_plaza`, si es mayor que 0 (con `float_compare`).
2. Si no, el `price_unit` de la línea más reciente que cumpla este dominio:

   ```python
   [('product_id', '=', ajustes.producto_plaza_id.id),
    ('order_id.partner_id', 'child_of', self.commercial_partner_id.id),
    ('order_id.state', '=', 'sale'),
    ('order_id.company_id', '=', company.id),
    ('price_unit', '>', 0)]
   ```

   Se busca con `order='id desc', limit=1`.
3. Si no hay ninguna, 0,0.

### 3.4 `sale_order.py`

```python
class SaleOrder(models.Model):
    _inherit = 'sale.order'
    enteza_boda_asistente_ids = fields.One2many('enteza.boda.asistente', 'order_id')
    enteza_boda_visible = fields.Boolean(compute='_compute_enteza_boda_visible')

    @api.depends('is_rental_order', 'state', 'rental_order_id')
    def _compute_enteza_boda_visible(self):
        for order in self:
            order.enteza_boda_visible = (order.is_rental_order
                                         and order.state in ('draft', 'sent')
                                         and not order.rental_order_id)

    def action_enteza_asistente_boda(self):
        self.ensure_one()
        self.check_access('write')
        asistente = self.enteza_boda_asistente_ids.sorted('id')[-1:] \
            or self.env['enteza.boda.asistente'].create({'order_id': self.id})
        asistente.paso = 'p1'
        return asistente._accion_reabrir()


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'
    enteza_boda_asistente_id = fields.Many2one('enteza.boda.asistente', 'Creada por el asistente',
                                               copy=False, index=True, ondelete='set null',
                                               readonly=True)
```

`rental_order_id` es de `rental_custom`: es el enlace del pedido de faltas al de alquiler.
Verificado.

### 3.5 Asistente (`asistente.py`)

`enteza.boda.asistente` es un `models.Model` persistente. No hereda de `mail.thread`: el chatter
va en el pedido.

| Grupo | Campo | Tipo y reglas |
|---|---|---|
| Enlace | `order_id` | M2o `sale.order`, requerido, `ondelete='cascade'`, `index=True` |
| | `company_id` | related `order_id.company_id`, `store=True`: lo usan las reglas multicompañía |
| | `partner_id` | related `order_id.partner_id` |
| | `ajustes_id` | compute: `enteza.boda.ajustes._de_compania(company_id)` |
| P1 | `plazas` | Integer; por defecto `_plazas_iniciales()` (AC2) |
| | `fecha_boda` | Date; por defecto `order_id.event_date` |
| | `fecha_inicio`, `fecha_fin` | Datetime; por defecto `rental_start_date` y `rental_return_date` del pedido |
| | `warehouse_id` | M2o `stock.warehouse`; por defecto `order_id.warehouse_id`; dominio por compañía |
| | `origen` | Selection `nuevo` / `anterior`; por defecto `nuevo` |
| | `pedido_anterior_id` | M2o `sale.order`. Dominio: mismo `commercial_partner_id`, `is_rental_order`, `state = 'sale'`, `rental_order_id = False`, `id != order_id`, y con plazas conocidas (`place_number > 0` o una línea [3542]) |
| P2 | `cobro` | Selection `plaza` / `articulo`; por defecto `plaza` si el precio sugerido es mayor que 0 |
| | `precio_plaza` | Float; por defecto `partner._enteza_precio_plaza_sugerido(company)` |
| P3 | `con_coctel`, `con_banquete`, `con_barra`, `con_cafe`, `con_sala` | Boolean; por defecto True |
| P4 | `mesa_coctel_id` | M2o formato con `uso = coctel` |
| | `mantel_coctel_id` | M2o producto; dominio `mantel_coctel_dominio_ids` |
| | `con_veladores` | Boolean |
| | `mantel_velador_id` | M2o producto; dominio `mantel_velador_dominio_ids` |
| | `con_ceniceros` | Boolean; por defecto True |
| P5 | `mesa_ids` | O2m `enteza.boda.asistente.mesa` |
| | `silla_id` | M2o `enteza.boda.silla` |
| | `cojin_id` | M2o producto; dominio `cojin_dominio_ids` |
| | `color_filtro` | Char; filtra los manteles por palabra |
| | `servilleta_id` | M2o producto |
| | `platos` | Selection `'1'`, `'2'`, `'3'`; por defecto `'2'` |
| | `con_cuchara`, `con_pescado`, `con_postre`, `con_pan` | Boolean |
| | `vajilla_id`, `cuberteria_id`, `cristaleria_id` | M2o colección, con dominio por `tipo` |
| | `copa_agua`, `copa_tinto`, `copa_blanco`, `copa_cava` | Boolean; agua y tinto, True por defecto |
| P6 | `duracion_barra` | Selection `corta` / `normal` / `larga`; por defecto `normal` |
| P7 | `con_te` | Boolean |
| P8 | `camareros` | Integer; por defecto ⌈plazas ÷ `plazas_por_camarero`⌉, recalculado al salir de P1 |
| P9 | `margen` | Selection `'0'`, `'5'`, `'10'`, `'15'`; por defecto el de los ajustes |
| Navegación | `paso` | Selection; ver `PASOS` |
| | `linea_ids` | O2m `enteza.boda.asistente.linea` |
| | `notas_calculo` | Text, solo lectura |

`_plazas_iniciales`:
- usa `order.place_number` si es mayor que 0;
- si no, suma `product_uom_qty` de las líneas del pedido con el `producto_plaza_id` de los
  ajustes;
- si no hay ninguna, 0.

**Pasos y navegación.** La condición de visibilidad de cada paso recibe el asistente:

```python
PASOS = [
    ('p1', 'Plazas'), ('p2', 'Cobro'), ('p3', 'Momentos'), ('p4', 'Cóctel'),
    ('p5_mesas', 'Mesas'), ('p5_silla', 'Silla'), ('p5_cojin', 'Cojín'),
    ('p5_mantel', 'Mantelería'), ('p5_menu', 'Menú'), ('p5_vajilla', 'Vajilla'),
    ('p5_cuberteria', 'Cubertería'), ('p5_cristaleria', 'Cristalería'),
    ('p6', 'Barra'), ('p7', 'Café'), ('p8', 'Sala'), ('p9', 'Margen'), ('resumen', 'Resumen'),
]
VISIBLE = {
    'p3': lambda a: a.origen == 'nuevo',
    'p4': lambda a: a.origen == 'nuevo' and a.con_coctel,
    'p5_mesas': lambda a: a.origen == 'nuevo' and a.con_banquete,
    'p5_silla': lambda a: a.origen == 'nuevo' and a.con_banquete,
    'p5_cojin': lambda a: a.origen == 'nuevo' and a.con_banquete and bool(a.silla_id.cojin_ids),
    'p5_mantel': lambda a: a.origen == 'nuevo' and a.con_banquete
                           and any(not m.formato_id.sin_mantel for m in a.mesa_ids),
    # p5_menu … p5_cristaleria: origen nuevo y con_banquete
    'p6': lambda a: a.origen == 'nuevo' and a.con_barra,
    'p7': lambda a: a.origen == 'nuevo' and a.con_cafe,
    'p8': lambda a: a.origen == 'nuevo' and a.con_sala,
}
def _pasos_activos(self):
    return [p for p, _ in PASOS if VISIBLE.get(p, lambda a: True)(self)]
```

Con «Partir de una boda anterior» el recorrido queda en p1 → p2 → resumen (sin P9: no hay margen,
decisión 10).

| Método | Qué hace |
|---|---|
| `action_siguiente()` | Llama a `self._validar_paso()`. Luego a `self._al_salir(self.paso)`, que hace los preparativos: filas de mesa por defecto, camareros, servilleta propuesta. Avanza al siguiente de `_pasos_activos()`; si es `resumen`, llama a `action_calcular()`. Devuelve `_accion_reabrir()` |
| `action_atras()` | Vuelve al anterior de `_pasos_activos()`. No borra nada |
| `_accion_reabrir()` | Devuelve `{'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new', 'name': 'Asistente de boda'}` |

`_validar_paso()` lanza `UserError` en castellano en estos casos:
- **p1**: `plazas <= 0`; no hay fechas o están al revés; falta el almacén; origen `anterior` sin
  pedido elegido.
- **p2**: cobro `plaza` con `precio_plaza <= 0`.
- **p3**: ningún momento marcado.
- **p5_mesas**: no hay filas; una fila tiene `plazas <= 0`; la suma de plazas de las filas no es
  igual a `plazas`.
- **p5_silla**: no se ha elegido silla.

Caso aparte, **p5_mantel**: si una fila con mantel no lo tiene elegido, no se bloquea. Se avisa en
`notas_calculo`, porque el comercial puede querer el mantel aparte.

**Dependencias entre respuestas (AC7)**
- `@api.onchange('silla_id')`: si `cojin_id` no está en `silla_id.cojin_ids`, se pone el primero;
  si no hay ninguno, se deja vacío.
- En la fila de mesa, `@api.onchange('formato_id')`: pone los `comensales` del formato, borra
  `mantel_id` si su medida no encaja y propone el primer muletón.
- **Al salir** de p5_silla y de p5_mantel se repite la comprobación en el servidor
  (`_al_salir`). Hace falta porque los onchange no se ejecutan en una escritura por RPC, y porque
  volver atrás y cambiar una respuesta también tiene que dejar todo coherente.

### 3.6 `asistente_mesa.py`: `enteza.boda.asistente.mesa`

| Campo | Notas |
|---|---|
| `asistente_id` | Requerido, `ondelete='cascade'` |
| `formato_id` | Dominio: formatos con uso `banquete`, de la compañía o comunes |
| `comensales` | Integer |
| `plazas` | Integer |
| `presidencial` | Boolean |
| `numero` | Compute almacenado y editable (`readonly=False`): ⌈`plazas` ÷ `comensales`⌉ |
| `mantel_id` | Dominio `mantel_dominio_ids` |
| `muleton_id` | Dominio `muleton_dominio_ids` |
| `mantel_dominio_ids`, `muleton_dominio_ids` | M2m compute, no almacenados |

Al salir de p3 con banquete se crea una fila por defecto: el primer formato de banquete (180Ø),
con `plazas = asistente.plazas` y sin mantel.

### 3.7 `asistente_linea.py`: `enteza.boda.asistente.linea`

Se ordena con `_order = 'momento_orden, sequence, id'`.

| Campo | Notas |
|---|---|
| `asistente_id` | `ondelete='cascade'` |
| `momento` | Selection `MOMENTOS` |
| `momento_orden` | Integer: orden fijo (cóctel 1, banquete 2, barra 3, café 4, sala 5) |
| `sequence` | Integer |
| `product_id` | Editable. Dominio: material de la misma `categ_id` que `product_origen_id` |
| `product_origen_id` | Solo lectura |
| `product_uom_qty` | Float, editable |
| `envase` | Integer compute: `product_id._enteza_envase_uom().relative_factor`, o 1 |
| `envases` | Float compute: `product_uom_qty ÷ envase` |
| `disponible`, `prestable`, `falta` | Float, solo lectura |
| `sin_control` | Boolean: `consultar` no devolvió fila para el artículo (R7) |
| `estado` | Compute `ok` / `falta`, con `float_compare(falta, 0) > 0` |
| `linea_existente_id` | M2o `sale.order.line`: la línea manual del pedido con ese artículo (sin `enteza_boda_asistente_id`) |
| `accion_existente` | Selection `dejar` / `sumar` / `sustituir`; por defecto `dejar`. Solo visible si hay `linea_existente_id` |
| `origen` | Char que explica la cantidad, p. ej. «regla Barra · VASO MACETA 4,65 × plaza» |

## 4. Código de referencia de las partes delicadas

### 4.1 Cálculo puro (`asistente_calculo.py`, a nivel de módulo, sin ORM)

```python
import math
from odoo.tools import float_round

def cantidad_base(base, factor, plazas, platos=1, camareros=0):
    """Cantidad sin margen ni redondeo. AC8."""
    if base == 'plaza':
        return plazas * factor
    if base == 'plato':
        return plazas * platos * factor
    if base == 'cada_n':
        return math.ceil(plazas / factor) if factor else 0
    if base == 'camarero':
        return camareros * factor
    if base == 'fija':
        return factor
    raise ValueError(base)

def con_margen(qty, margen, aplica):
    return qty * (1 + margen / 100.0) if aplica else qty

def redondear_envase(qty, envase):
    """Hacia arriba al múltiplo del envase (o a la unidad). AC9.
    Primero se limpia el ruido de coma flotante: 220.00000001 no debe dar 250."""
    qty = float_round(qty, precision_digits=6)
    paso = envase if envase and envase > 1 else 1
    return int(float_round(qty / paso, precision_digits=0, rounding_method='UP')) * paso
```

Para G2 se comprueba en local, sin Odoo, el caso AC10:
- `redondear_envase(200 * 1.1, 25) == 225`
- `redondear_envase(200 * 4.65, 25) == 950`
- `redondear_envase(2 * 200 * 1.1, 1) == 440`

En ese script, `float_round` se sustituye por una versión mínima con `decimal`.

### 4.2 `_propuesta()`: orden de construcción

Devuelve `list[dict(momento, product_id, qty, origen)]` **sin redondear**. El agrupado y el
redondeo vienen después, en `action_calcular`.

1. **Boda anterior** (`origen = 'anterior'`): `_propuesta_desde_anterior()` y se termina.
   - Toma las líneas de `pedido_anterior_id` con `display_type = False`,
     `product_id.type = 'consu'` y `product_id.rent_ok`.
   - Plazas de entonces: `place_number`, o la cantidad de la línea [3542].
   - Cantidad nueva: `qty × plazas ÷ plazas_antes`.
   - Momento: `'banquete'`, salvo que la línea esté bajo una sección cuyo nombre coincida con un
     momento.
2. **Cóctel**, si `con_coctel`:
   - Mesas: `cada_n(plazas, mesa_coctel_id.comensales)`.
   - Manteles: mesas × el factor de la medida del mantel elegido.
   - Con `con_veladores`, lo mismo con el formato de uso `velador` y `mantel_velador_id`.
   - Servilletas: plazas × `servilleta_coctel_factor`.
   - Después, las reglas de `momento = 'coctel'`.
3. **Banquete**, si `con_banquete`:
   - Por cada fila de `mesa_ids`:
     - mesas = `numero`;
     - manteles = `numero` × el factor de la medida del mantel dentro de `formato_id.medida_ids`;
     - muletones = `numero`;
     - extras = `numero × por_mesa`.
   - Sillas = plazas, sin margen.
   - Cojines = plazas.
   - Servilletas = plazas, con margen.
   - Después, las reglas de `momento = 'banquete'`.
4. **Barra, café y sala**, según lo marcado en P3: solo sus reglas.
5. **Qué reglas entran.** Las activas, de la compañía del pedido o sin compañía, de un momento
   marcado y cuya condición se cumpla (`_cumple(condicion)`):
   - `siempre`: True;
   - `cuchara`, `pescado`, `postre`, `pan`: el campo `con_<x>`;
   - `te`: `con_te`;
   - `copa_*`: el booleano del mismo nombre;
   - `ceniceros`: `con_ceniceros`.
6. **Destino `pieza`.** La pieza se busca en la colección de su tipo (`TIPO_PIEZA[pieza]`):
   `vajilla_id`, `cuberteria_id` o `cristaleria_id`.
   - Si la colección no la tiene, se usa `producto_reserva_id`.
   - Si tampoco hay reserva, la regla se omite y se anota en `notas_calculo`, por ejemplo: «La
     colección Liso no tiene plato llano: añádelo a mano».
7. **Cantidad de una regla**: `cantidad_base(...)`, multiplicada por el factor de duración si la
   regla tiene `factor_duracion` (si no, por 1), y después `con_margen(...)`.

### 4.3 `action_calcular()`

1. Borra lo anterior: `self.linea_ids.unlink()` y `self.notas_calculo = False`.
2. Calcula `propuesta = self._propuesta()`. Agrupa por `(momento, product_id)` sumando, y
   redondea cada suma con `redondear_envase(qty, envase del producto)`. Descarta las cantidades
   iguales a 0.
3. Consulta la disponibilidad en **una sola** llamada, con las cantidades por artículo sumadas
   entre momentos:

   ```python
   self.env['enteza.disponibilidad'].consultar(ids, self.warehouse_id.id, self.fecha_inicio,
                                               self.fecha_fin, cantidades={pid: qty})
   ```

   - La disponibilidad y la falta son por artículo: si un artículo sale en dos momentos, las dos
     filas muestran el mismo dato.
   - Los artículos sin fila de vuelta se marcan con `sin_control = True`.
4. Busca `linea_existente_id`: líneas del pedido con ese `product_id`, sin `display_type` y sin
   `enteza_boda_asistente_id`. Si hay varias, la primera.
5. Crea las líneas con un solo `create(vals_list)`.
6. Mide el tiempo de `consultar` y lo deja en el log con `_logger.info` (R4).

«Recalcular disponibilidad» repite solo el paso 3, sobre las líneas actuales y sin rehacer la
propuesta.

### 4.4 `action_anadir()` (`asistente_anadir.py`)

Se parte en ayudantes de menos de 50 líneas. El orden importa.

```python
def action_anadir(self):
    self.ensure_one()
    order = self.order_id
    order.check_access('write')
    if order.state not in ('draft', 'sent') or not order.is_rental_order or order.rental_order_id:
        raise UserError('Solo se puede usar el asistente en un presupuesto de alquiler.')
    self._escribir_cabecera(order)          # 1. fechas, place_number, event_date (ANTES de las líneas: R2)
    self._borrar_lo_propio(order)           # 2. líneas y secciones de asistentes de ESTE pedido (AC20)
    self._aplicar_existentes()              # 3. sumar / sustituir en líneas manuales (AC20)
    creadas = self._crear_secciones_y_lineas(order)   # 4. un único create (AC16); por plaza, el
                                            #    material ya lleva discount=100 y la marca 'material'
    if self.cobro == 'plaza':
        self._linea_plaza(order)            # 5. una sola [3542], marca 'plaza' (AC17)
        self._comprobar_cobro_plaza(order)  # 6. relee precio y descuentos; UserError si no cuadran
    order.message_post(body=self._resumen_html())       # 7. AC21
    return {'type': 'ir.actions.act_window_close'}
```

**`_escribir_cabecera`**
- Escribe solo lo que cambió: `rental_start_date`, `rental_return_date`, `event_date` y
  `warehouse_id`.
- `place_number = plazas` se escribe siempre.
- Ojo: `rental_custom.event_date_change` es un **onchange**, así que no salta con un `write`. Por
  eso el asistente ya trae `fecha_inicio` y `fecha_fin` recalculadas en P1, con su propio
  onchange: evento − 1 y evento + 1.

**`_borrar_lo_propio`**
- Borra con `unlink()` las líneas de
  `order.order_line.filtered(lambda l: l.enteza_boda_asistente_id.order_id == order)`.
- Las secciones del asistente también llevan `enteza_boda_asistente_id`, así que se borran con
  ellas.

**`_aplicar_existentes`**
- Recorre las líneas del resumen con `linea_existente_id` y aplica su acción en la línea manual:
  - `sumar`: la cantidad pasa a ser la que tenía más la propuesta;
  - `sustituir`: la cantidad pasa a ser la propuesta;
  - `dejar`: no se toca.
- En los tres casos, esa línea del resumen **no** se crea después.
- La línea manual **no** se marca como del asistente (`enteza_boda_asistente_id` vacío).
- Con cobro por plaza, `sumar` y `sustituir` escriben en **un solo `write`** la cantidad,
  `discount: 100.0` y `enteza_boda_cobro: 'material'`. Si se escribe primero la cantidad,
  `_compute_discount` pone el descuento a 0 entre medias.

**`_crear_secciones_y_lineas`**
- La secuencia base es `max(order.order_line.mapped('sequence') or [0]) + 1`.
- Por cada momento con líneas, crea primero una sección y debajo sus líneas.
- Sección: `{'order_id', 'display_type': 'line_section', 'name': etiqueta del momento,
  'sequence', 'enteza_boda_asistente_id': self.id}`.
- Línea:

  ```python
  {'order_id': order.id, 'product_id': p.id, 'product_uom_qty': qty,
   'product_uom_id': p.uom_id.id, 'is_rental': True, 'sequence': s,
   'enteza_boda_asistente_id': self.id}
  ```

- Con cobro por plaza, cada línea de material (no las secciones) añade a esos valores
  `'discount': 100.0` y `'enteza_boda_cobro': 'material'`. Ya no hay un `write` posterior.
- Todo en una sola llamada:
  `self.env['sale.order.line'].with_context(in_rental_app=True).create(vals_list)`.
- `is_rental` va explícito: `in_rental_app` no lo pone solo (comprobado en
  `enteza_portal_pedidos`).

**`_linea_plaza`**
- El producto es `ajustes_id.producto_plaza_id`.
- Si el pedido ya tiene una línea manual de ese producto, se escriben en ella, en **un solo
  `write`**, `product_uom_qty = plazas`, `price_unit = precio_plaza` y
  `enteza_boda_cobro = 'plaza'`.
- Si no, se crea:
  - con `is_rental=True`, como las 368 de producción;
  - **sin** `price_unit`. Si se pasa en el `create`, `_add_precomputed_values` copia el mismo
    valor en `technical_price_unit` y la línea deja de contar como precio manual;
  - con `enteza_boda_asistente_id`;
  - con una `sequence` anterior a la primera sección.

  Justo después, `write({'price_unit': precio_plaza, 'enteza_boda_cobro': 'plaza'})`. Queda con
  `technical_price_unit` distinto de `price_unit`, como las de producción.

**`_comprobar_cobro_plaza`** (arquitectura §5.3, paso 4)
- Se hace `invalidate_recordset` de las líneas del pedido y se releen.
- Si el `price_unit` de la línea `plaza` no es `precio_plaza` (con `float_compare` y la precisión
  `Product Price`), o alguna línea `material` no tiene `discount = 100`, se lanza `UserError`:
  «Odoo ha recalculado el cobro por plaza; avisa a sistemas». La transacción se deshace entera.
- La huella de AC20 se toma después de esta comprobación.

**Protección del cobro por plaza** (`models/sale_order.py`, arquitectura §5.3). Son tres
sobrescrituras, cada una de pocas líneas y sin `sudo()`:
- `sale.order.line._compute_price_unit`: `super()` solo con las líneas cuya
  `enteza_boda_cobro != 'plaza'`.
- `sale.order.line._compute_discount`: `super()` solo con las líneas sin `enteza_boda_cobro`.
- `sale.order._recompute_prices`:
  1. guarda el `discount` de las líneas marcadas de `self.order_line`;
  2. llama a `super()`;
  3. repone el descuento guardado donde haya cambiado.

`super()` sobre un subconjunto se escribe `super(SaleOrderLine, lineas)._compute_x()`, el patrón
de `_compute_pricelist_item_id` de EE 18. No se sobrescribe `_get_update_prices_lines`.

**`_resumen_html`**
- Se construye con `markupsafe.Markup` y los valores escapados (`Markup.format` o `escape`).
- Incluye:
  - las plazas;
  - el cobro y el precio;
  - los momentos;
  - las mesas (formato × número);
  - la silla, el cojín y el mantel;
  - las colecciones y las copas;
  - el margen;
  - el número de líneas creadas;
  - las `notas_calculo`, si las hay.

### 4.5 Orden de las opciones por uso (AC5)

`_uso_12_meses(product_ids)`, en `asistente_dominios.py`:

```python
def _uso_12_meses(self, product_ids):
    """Nº de pedidos de alquiler confirmados de los últimos 365 días por artículo.
    sudo(): un comercial con «solo mis documentos» no ve los pedidos de otros y el orden
    saldría distinto para cada uno. Solo se devuelven recuentos por artículo, filtrados por
    la compañía del asistente: no se expone ningún dato de cliente ni de pedido."""
    desde = fields.Datetime.subtract(fields.Datetime.now(), days=365)
    grupos = self.env['sale.order.line'].sudo()._read_group(
        [('product_id', 'in', product_ids), ('order_id.state', '=', 'sale'),
         ('order_id.is_rental_order', '=', True), ('order_id.company_id', '=', self.company_id.id),
         ('order_id.date_order', '>=', desde)],
        ['product_id'], ['order_id:count_distinct'])
    return {producto.id: n for producto, n in grupos}
```

El resultado se guarda en una caché durante la petición. No se almacena en los artículos: **no se
escribe en `product.*`**.

El desplegable de un Many2one ordena por el `_order` de `product.product`, no por el dominio. Para
ordenar por uso:

- **Opción A (adoptada; arquitectura §5.2).** Se sobrescribe `product.product.name_search` en
  `models/product.py`, con la firma de la 19:
  `@api.model def name_search(self, name='', domain=None, operator='ilike', limit=100)`. No lleva
  `args`.
  - Sin el contexto `enteza_boda_orden_ids`, devuelve
    `super().name_search(name, domain, operator, limit)`.
  - Con el contexto (lista de ids ya ordenada por uso sobre todo el dominio):
    1. `search` sin límite con `Domain(domain or Domain.TRUE) & Domain('id', 'in', orden)`. Si
       hay texto, se añade `& Domain('display_name', operator, name)`.
    2. Se recorre `orden` quedándose con los encontrados, hasta `limit`.
    3. Se devuelve `[(r.id, r.display_name) ...]`.

    **No** se llama a `super()` en esta rama: el de la 19 pone primero los favoritos y corta por
    `limit`.
  - En la vista, el campo lleva `context="{'enteza_boda_orden_ids': mantel_orden_ids}"`, donde
    `mantel_orden_ids` es un compute Json no almacenado.
  - Comprobado el 18-12-2026 en Community 19: `web_name_search` llama a
    `self.name_search(name, domain, operator, limit)` y respeta el orden devuelto.
- La opción B ya no se usa.

## 5. Plan de trabajo por fase

### D1: configuración, seguridad, medidas y semilla

| Paso | Hecho cuando |
|---|---|
| Esqueleto, manifiesto y `__init__` | `validar_modulo.py` pasa |
| `tools/medidas.py` = copia de `medidas_referencia.py` | `test_medidas.py` escrito con la tabla de `test-plan.md` |
| `config.py`, `ajustes.py` y `res_partner.py` | Tienen los campos de §3 |
| `security/`: CSV y reglas (§5.1) | Cada modelo tiene sus líneas |
| `config_views.xml`, `menus.xml` y `res_partner_views.xml` | `validar_vistas.py` pasa |
| `data/semilla.py` = copia de `semilla_propuesta.py`, y `hooks.py` (§5.2) | `test_semilla.py` escrito |
| **Simulador de la semilla**: script local `scratchpad/simular_semilla.py`, de **solo lectura** por RPC. Resuelve cada código e imprime la tabla de formatos, sillas, colecciones y reglas, con el nombre real de cada artículo y su envase | Salida enseñada al usuario: **puerta G1** |

### D2: asistente y navegación

| Paso | Hecho cuando |
|---|---|
| `asistente.py`, `asistente_mesa.py` y los campos de `asistente_linea.py` | Tienen los campos de §3.5–3.7 |
| `asistente_dominios.py`: `silla_dominio_ids`, `cojin_dominio_ids`, `mantel_*_dominio_ids`, `muleton_dominio_ids` y colecciones por tipo | Cumplen AC4–AC6 |
| `_uso_12_meses` y la opción A o B de §4.5 | La decisión está anotada |
| `sale_order.py` y `sale_order_views.xml` (botón) | Cumple AC1 |
| `asistente_views.xml` (§5.3) | `validar_vistas.py` pasa |
| `test_flujo.py` | Escrito |

### D3: cálculo y resumen

| Paso | Hecho cuando |
|---|---|
| Funciones puras (§4.1) y `_propuesta` (§4.2) | Escritas |
| `action_calcular` y «Recalcular disponibilidad» | Escritos |
| Vista del resumen | Escrita |
| `test_calculo.py`, con `test_ejemplo_200_plazas` exacto | Escrito |
| Caso AC10 comprobado en local con las funciones puras | **Puerta G2** |

### D3b: perfiles por cliente y tipo (revisión 4)

| Paso | Hecho cuando |
|---|---|
| `models/perfil.py` (perfil y sus reglas), con constraints y mensajes de chatter | Escrito |
| `enteza_boda_perfil_id` en `res.partner`, con su mensaje al cambiar | Escrito |
| Mixin `asistente_perfil.py`: `_valor`, `_reglas_efectivas`, `_aplicar_perfil` | Escrito, y `asistente_calculo.py` ya no lee `ajustes_id` directamente para los campos de AC26 |
| ACL y regla multicompañía del perfil; menú comprobado por RPC para un comercial | Escritos |
| Vistas del perfil y campo en P1 | Escritas |
| `test_perfil.py`, con AC28 exacto | Escrito |
| AC28 comprobado en local con las funciones puras y un perfil simulado | Hecho |

### D4: añadir al pedido

Se escriben `asistente_anadir.py` (§4.4), `test_anadir.py` y `test_multicompania.py`. Las pruebas
en pantalla P-02 a P-06 de `test-plan.md` necesitan el módulo instalado: se hacen **después de
D6**, pasando por la puerta G4.

### D5: calidad

Comprende:
- los validadores E-01 a E-05 de `test-plan.md`;
- `readme/`;
- la revisión de seguridad (`odoo-sdd:odoo-security-reviewer`, que escribe
  `security-report.md`);
- la lista de ficheros para el commit.

**Puerta G3.** Aquí termina el trabajo del agente de programación.

### D6–D7: despliegue y prueba real, con el usuario

D6 sigue el camino de `CLAUDE.md`:
1. Commit y push, que el usuario confirma por separado.
2. `invoke git-aggregate` en el servidor.
3. «Actualizar lista de aplicaciones».
4. Instalar.
5. Comprobar por RPC que `state = installed` y `latest_version = 19.0.1.0.0`, y contar la
   configuración sembrada en las dos compañías.

**No hay que fiarse del aviso verde.** D7 sigue los pasos P-07 y P-08 de `test-plan.md`.

### 5.1 Seguridad

En `ir.model.access.csv`, `group_sale_salesman` es el comercial y `group_sale_manager` el
responsable:

```
id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink
access_formato_mesa_user,formato mesa comercial,model_enteza_boda_formato_mesa,sales_team.group_sale_salesman,1,0,0,0
access_formato_mesa_manager,formato mesa responsable,model_enteza_boda_formato_mesa,sales_team.group_sale_manager,1,1,1,1
… mismo par para formato_medida, formato_extra, silla, coleccion, coleccion_pieza, regla, ajustes …
access_asistente_user,asistente comercial,model_enteza_boda_asistente,sales_team.group_sale_salesman,1,1,1,1
access_asistente_mesa_user,…,model_enteza_boda_asistente_mesa,sales_team.group_sale_salesman,1,1,1,1
access_asistente_linea_user,…,model_enteza_boda_asistente_linea,sales_team.group_sale_salesman,1,1,1,1
```

El responsable ya incluye al comercial (`implied_ids` nativo), así que las líneas del asistente no
se repiten para él.

En `asistente_security.xml` van las reglas `ir.rule`, **sin** `global` y sin grupos:
- **Modelos de configuración con `company_id`** (formato, silla, colección, regla y ajustes):

  ```python
  ['|', ('company_id', '=', False), ('company_id', 'in', company_ids)]
  ```

- **Asistente**: `[('company_id', 'in', company_ids)]`.

No se crean grupos nuevos.

### 5.2 Hook de siembra

```python
def _sembrar_configuracion(env):
    """Solo al instalar (post_init_hook). Idempotente. No escribe fuera del módulo (AC23)."""
    from .data import semilla
    Producto = env['product.product'].with_context(active_test=False)
    def prod(codigo):
        p = Producto.search([('default_code', '=', codigo), ('active', '=', True)], limit=1)
        if not p:
            _logger.warning('Asistente de boda: no existe el artículo %s; se omite.', codigo)
        return p
    for company in env['res.company'].search([]):
        if env['enteza.boda.ajustes'].search_count([('company_id', '=', company.id)]):
            continue
        env['enteza.boda.ajustes'].create(_vals_ajustes(semilla.AJUSTES, company, prod))
    if env['enteza.boda.formato.mesa'].with_context(active_test=False).search_count([]):
        return   # ya sembrado: no se pisa nada
    _sembrar_formatos(env, semilla.FORMATOS_MESA, prod)
    _sembrar_sillas(env, semilla.SILLAS, prod)
    _sembrar_colecciones(env, semilla.COLECCIONES, prod)
    _sembrar_reglas(env, semilla.REGLAS, prod)
```

- La configuración se siembra **sin compañía**, porque el catálogo es común. Solo los ajustes van
  por compañía.
- Si falta el artículo principal de un registro, se omite el registro entero. Si falta un cojín o
  un muletón, se omite solo ese artículo.
- Las reglas son tuplas de 9 posiciones, en el orden que indica el comentario de
  `semilla_propuesta.py`.

### 5.3 Vista del asistente (`asistente_views.xml`)

Un solo `<form>`, sin JavaScript propio.

- **Cabecera**: `<field name="paso" widget="statusbar" readonly="1"/>`. Si los 17 pasos no caben,
  se usa `statusbar_visible="p1,p2,p3,p5_mesas,p9,resumen"`.
- **Cuerpo**: un `<group>` por paso, con `invisible="paso != 'p1'"` y equivalentes.
  - El primer campo de P1 es `plazas`, con una ayuda bien visible: «¿Cuántas plazas tiene la
    boda?».
  - Los M2o de opción llevan `domain="[('id', 'in', cojin_dominio_ids)]"`, con el campo de dominio
    presente e invisible, y `options="{'no_create': True, 'no_open': True}"`.
- **Filas de mesa**: `mesa_ids` en una lista editable en línea, con las columnas
  `formato_id, comensales, plazas, numero, presidencial`. En el paso `p5_mantel` se muestra la
  misma lista con `mantel_id, muleton_id`, y encima `color_filtro`.
- **Resumen**: `linea_ids` en una lista editable.
  - Decoraciones: `decoration-danger="estado == 'falta'"` y `decoration-muted="sin_control"`.
  - Columnas: momento, artículo, cantidad, envases, disponible, prestable, falta y
    `accion_existente`.
  - `accion_existente` va con `column_invisible` si ninguna línea tiene existente; si eso no se
    puede, con `invisible="not linea_existente_id"` en cada celda.
  - Debajo, `notas_calculo` en solo lectura.
- **`<footer>`**: todos los botones con `type="object"`, salvo «Cerrar».
  - «Atrás»: `invisible="paso == 'p1'"`.
  - «Siguiente»: `invisible="paso in ('p9', 'resumen')"`.
  - «Calcular»: `invisible="paso != 'p9'"`.
  - «Recalcular disponibilidad» y «Añadir al pedido» (este con `btn-primary`):
    `invisible="paso != 'resumen'"`.
  - «Cerrar»: `special="cancel"`.

**Botón del pedido.** Se hereda `sale_renting.rental_order_primary_form_view` con
`<xpath expr="//header" position="inside">`. Dentro van:
- `<button name="action_enteza_asistente_boda" type="object" string="Asistente de boda" invisible="not enteza_boda_visible"/>`;
- `<field name="enteza_boda_visible" invisible="1"/>`.

Nunca un xpath por `@string`.

**Ficha del cliente.** Se hereda `base.view_partner_form` con
`<xpath expr="//group[@name='sale']" position="inside">` y
`<field name="enteza_precio_plaza" groups="sales_team.group_sale_manager"/>`.

**Menús.**
- Bajo `sale_renting.menu_rental_config` (menú 388) va un submenú «Asistente de boda», con
  `group_ids` = responsable (no `groups_id`). Contiene cinco acciones de ventana: formatos de
  mesa, sillas y cojines, colecciones, reglas y ajustes. Cada una con vista `list` editable, y
  `form` donde haya O2m.
- «Perfiles de cliente» va directamente bajo el menú raíz de Alquiler:
  `parent="sale_renting.rental_menu_root"` (menú 378), con `group_ids` = comercial y
  `sequence="9"`. **No** va bajo el 388, que el comercial no ve (RPC, 18-12-2026). Antes de
  escribirlo, se lee por RPC `ir.model.data` (`module='sale_renting'`,
  `name='rental_menu_root'`) y tiene que dar `res_id` = 378. Si no, se para y se pregunta.

### 5.4 Cron (`data/cron.xml`)

Se copia el patrón de `prestamo_data.xml:75`:
- `model_id`: `model_enteza_boda_asistente`.
- `code`: `model._cron_limpiar()`.
- Frecuencia: una vez al día.
- **Sin `numbercall`**: ese campo no existe en la 19.

`_cron_limpiar` borra los asistentes creados hace más de 90 días cuyo pedido ya no está en `draft`
ni en `sent`.

## 6. Campos ajenos usados (verificados por RPC el 13-12-2026)

| Modelo | Campos |
|---|---|
| `sale.order` | `state`, `is_rental_order`, `rental_order_id` (rental_custom), `rental_start_date`, `rental_return_date` (Datetime), `event_date` (Date, rental_custom), `place_number` (Integer, rental_custom), `rental_billable_days` (Float, rental_custom), `warehouse_id`, `pricelist_id`, `partner_id`, `company_id`, `date_order`, `order_line` |
| `sale.order.line` | `order_id`, `product_id`, `product_uom_qty`, `product_uom_id`, `price_unit`, `technical_price_unit`, `discount`, `display_type`, `name`, `sequence`, `is_rental` (almacenado), `start_date` / `return_date` (no almacenados), `reservation_begin` (solo lectura), `product_template_id` |
| `product.product` | `default_code`, `name`, `display_name`, `rent_ok`, `type`, `is_storable`, `categ_id`, `uom_id`, `uom_ids`, `company_id`, `active`, `image_128`; método `_enteza_envase_uom()` (rental_custom) |
| `uom.uom` | `relative_uom_id`, `relative_factor` |
| `res.partner` | `commercial_partner_id`, `company_id` |
| `stock.warehouse` | `company_id`, `code` (SEV, id 1; JER, id 2) |
| `enteza.disponibilidad` | `consultar(producto_ids, almacen_id, desde, hasta, cantidades)` → lista de dicts con `product_id`, `producto`, `disponible`, `prestable`, `necesita` y `falta` |

XML ids verificados:
- `sale_renting.rental_order_primary_form_view` (vista 1700);
- `sale_renting.menu_rental_config` (menú 388, solo grupo 53: el comercial no lo ve);
- `sale_renting.rental_menu_root` (menú 378): leído en EE 18; **falta confirmar el XML id por RPC**
  en D1 (§5.3);
- `base.view_partner_form` (con `group name="sale"`);
- `sales_team.group_sale_salesman` (51) y `sales_team.group_sale_manager` (53).

## 7. Trampas conocidas (cada una ya costó un despliegue)

| Trampa | Qué hacer |
|---|---|
| Un `.py` sin importar en `models/__init__.py` | Odoo no lo carga y no avisa. Lo detecta `validar_modulo.py` |
| `attrs`, `states`, `<tree>` | No existen en la 19: `invisible="…"` y `<list>` |
| `<group expand>` o `<group string>` en una vista de búsqueda | Rompe la instalación. En un formulario sí vale |
| xpath con `@string` | Rompe la actualización, y ningún validador lo detecta |
| `_sql_constraints` | Se ignora sin avisar: usar `models.Constraint` |
| `res.groups.category_id`, `ir.ui.menu.groups_id` | No existen: `privilege_id` y `group_ids` |
| `super(...).with_context()` | `with_context` siempre **antes** de `super()` |
| Comparar floats con `>` directamente | `float_compare` con la precisión de la UdM o del precio |
| Escribir en la cabecera del pedido mientras se crean líneas | Crear una línea de alquiler llama a `_rental_set_dates()`. Las fechas se escriben antes (§4.4) |
| El aviso verde de «Actualizar» | No prueba nada: comprobar `state` y `latest_version` por RPC |
| `latest_version` frente a `installed_version` | Significan lo contrario de lo que dicen sus nombres (ver la memoria `validar-antes-de-desplegar`) |

## 8. Entrega del agente de programación (fin de D5)

El mensaje de entrega lleva:
1. La lista de ficheros creados, todos dentro de `enteza_asistente_boda/`, y los cambios en
   `specs/008-…/` si los hubo.
2. La salida de `validar_modulo.py` y de `validar_vistas.py`.
3. El resultado de E-03 (`grep`) y de E-05 (tamaños).
4. El estado de `security-report.md`.
5. La tabla de registro de `test-plan.md`, con el nivel A como «escrita, no ejecutada».
6. Las decisiones tomadas donde la arquitectura dejaba margen (opción A o B de §4.5,
   `statusbar_visible`, `column_invisible`) y cualquier desviación de la spec, para que la apruebe
   el usuario.
7. La frase literal: «Pruebas validadas por sintaxis, **no ejecutadas**. Nada desplegado ni
   comiteado».
