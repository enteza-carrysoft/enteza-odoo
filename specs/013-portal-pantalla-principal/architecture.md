# Architecture

Base: código de `enteza_portal_pedidos` 19.0.3.0.0 del árbol de trabajo (sin commit), leído el 2026-12-25.
Solo se toca ese módulo. El campo de lugar del evento es de la spec 014 y no entra aquí.

## Models

### `sale.order`: campos nuevos (`copy=False`, `readonly=True`)

| Campo | Tipo | Uso |
|---|---|---|
| `enteza_portal_cambio_el` | Datetime, `index='btree_not_null'` | Con valor = «Cambio solicitado». Fecha de la última petición |
| `enteza_portal_cambio_partner_id` | Many2one `res.partner` | Contacto que hizo la última petición |

Los dos llevan `prefetch=False`: entre cargar el código y crear la columna, una lectura en bloque de pedidos
daría `UndefinedColumn` (fallo ya sufrido en `rental_custom` y `res.company`).

### Ficheros (todos `_inherit = 'sale.order'`)

**`models/sale_order_portada.py` (nuevo): qué se ve en cada pestaña**

- `_enteza_portal_dominio(pestana, partner)`: único sitio con la condición de cada pestaña.
  - `pedidos`: `is_rental_order = True`, `state = 'sale'`, misma empresa.
  - `solicitudes`: `enteza_portal_state != 'none'`, `state != 'sale'`, misma empresa.
  - Misma empresa: `partner_id.commercial_partner_id = partner.commercial_partner_id`, no `child_of`.
  - Los pedidos de faltas quedan fuera porque `rental_custom` les fuerza `is_rental_order = False`.
- `_enteza_portal_leer_filtros(pestana, params)`: normaliza la URL. Descarta lo desconocido, lo que no es de
  esa pestaña, las fechas mal escritas o fuera de 2000-2100 y los caracteres nulos del texto.
- `_enteza_portal_dominio_filtros(pestana, filtros)`: traduce los filtros a dominio.
- `_enteza_portal_orden(periodo)`: «Próximos», `event_date asc nulls last, id desc`; «Pasados» y «Todos»,
  `event_date desc nulls last, id desc`.

Reglas de los filtros:

| Filtro | Regla |
|---|---|
| Periodo efectivo | El elegido en la URL. Si no hay: «Todos» con alguna fecha válida o con «Pendiente de mí»; si no, «Próximos» |
| Próximos | `event_date >= hoy`; en «Solicitudes», también los sin fecha |
| Pasados | `event_date < hoy` |
| Desde / hasta | Incluidos. Excluyen los sin fecha |
| Estado (Solicitudes) | «Cancelada» = `state = 'cancel'`. El resto, por `enteza_portal_state` y `state != 'cancel'`; `counter` se divide por `enteza_portal_aceptada_el` |
| Estado (Pedidos) | «Confirmado» = sin `enteza_portal_cambio_el` |
| Cambio solicitado | `enteza_portal_cambio_el != False`, en las dos pestañas y combinable con el estado |
| Pendiente de mí | Solo «Solicitudes»: `composing`, o `counter` sin aceptar |
| Texto | `ilike` sobre `enteza_portal_ref`, `name` y `order_line any` (una misma línea: `product_id.type = 'consu'`, `product_id.rent_ok`, y nombre o `default_code`). Se escapa con `odoo.tools.sql.escape_psql` |

**`models/sale_order_cambios.py` (nuevo): pedir y atender un cambio.** Los métodos llevan `_` delante para que
nadie los llame por RPC saltándose el controlador o el asistente.

- `_enteza_portal_puede_pedir_cambio()`: evento hoy o posterior, y (solicitud `submitted`/`reviewing` sin
  confirmar ni cancelar, o pedido de alquiler confirmado).
- `_enteza_portal_aviso_plazo()`: último martes estrictamente anterior al evento (evento en martes: siete
  días antes). Hay aviso si hoy es ese día o posterior.
- `_enteza_portal_destinatario()`: `user_id`; el del contacto; el de su empresa; `enteza_portal_user_id` de la
  compañía del pedido. Salta a los archivados, a los de portal y a los que no tienen esa compañía en
  `company_ids`. No escribe `user_id`.
- `_enteza_portal_pedir_cambio(texto, autor)`: comprueba en servidor que se puede, el texto y el destinatario;
  publica, escribe la marca y el contacto, y crea o actualiza la actividad.
- `_enteza_portal_atender_cambio(respuesta)`: sin petición abierta, error. Publica la respuesta, envía el
  correo y **después** limpia, porque la plantilla lee el contacto guardado.
- `_enteza_portal_limpiar_cambio()`: vacía los dos campos y cierra solo la actividad de cambio.
- `action_enteza_portal_abrir_atender()`: abre el asistente.
- `_enteza_portal_texto_cambio(texto)`: pasa los saltos de línea a `\n` antes de contar (el navegador los
  manda como dos caracteres) y rechaza más de 5.000 sin recortar.

**Cambios en ficheros existentes**

| Fichero | Cambio |
|---|---|
| `sale_order.py` | Campos. `_action_cancel` limpia la marca de cualquier pedido, no solo de los del portal. `action_draft`: una solicitud `closed` que vuelve a borrador pasa a `reviewing`, para que etiqueta, filtros y botones del comercial cuadren. `_enteza_portal_url()` lleva a `/my/pedido/<id>` si es un pedido |
| `sale_order_dialogo.py` | `_enteza_portal_actividad` admite el tipo, usa `_enteza_portal_destinatario()` y **escapa la nota** (hoy el texto del cliente entra como HTML). `_enteza_portal_mensajes(solo_cambios=False)`. Enviar propuesta y devolver limpian la marca; tomar y confirmar, no. `action_enteza_portal_mensaje` rechaza pedidos confirmados y solicitudes sin destinatario |
| `sale_order_diff.py` | `_enteza_portal_cantidades` admite un subconjunto de líneas, para que el pedido liste solo material. Se quitan de `_enteza_portal_timeline` el pedido confirmado y las facturas, que ya no se alcanzan |

### «Hoy»

Siempre la fecha de `Europe/Madrid`, calculada una vez por petición con `_enteza_portal_hoy()` sobre un
recordset vacío (el código actual ya cae ahí en esa zona). Lista, detalle, aviso y comprobación en servidor
usan el mismo valor aunque la ficha de una compañía tenga otra zona.

### Mensajes, actividad y correos

- **Subtipo propio** `mt_cambio` («Cambio de pedido»): `res_model = sale.order`, `internal = False`,
  `default = False`, `hidden = True`. Marca peticiones y respuestas, y la conversación del pedido filtra por él.
  Al no estar suscrito nadie, no sale el correo nativo, que lleva enlace al pedido e importe total.
- **Actividad propia** `mail_activity_cambio`, separada de `mail_activity_solicitud`.
- **Texto literal**: `message_post` escapa los `str`. Nota de actividad y saltos de línea se construyen
  escapando antes. No se usa `Markup` sobre texto del cliente.
- **Correo al comercial**, `mail_template_portal_cambio_comercial`: respeta «Avisar al comercial también por
  correo». Apagado, llega el aviso nativo de actividad asignada.
- **Correo al cliente**, `mail_template_portal_cambio_atendido`: se envía siempre a quien hizo la petición, sin
  importes y con enlace a `_enteza_portal_url_absoluta()`. Ese ajuste solo habla del comercial.
- Las dos plantillas llevan `use_default_to = False`; sin él la 19 escribe al cliente del pedido.

### `enteza.portal.atender` (TransientModel, `wizard/enteza_portal_atender.py`)

`order_id`, `cambio_el` (la petición que se estaba viendo) y `respuesta` (Text), obligatorios. Si `cambio_el`
ya no coincide con la del pedido, ha llegado otra petición: da error para que se lea antes de contestar. Avisa
si el contacto no tiene correo; la respuesta queda igualmente en el portal.

### Rutas (`type='http'`, `auth='user'`, `website=True`)

| Ruta | Método | Qué hace |
|---|---|---|
| `/my/solicitudes`, `/my/solicitudes/page/<int>` | GET | `tab`, `desde`, `hasta`, `periodo`, `estado`, `cambio`, `pendiente`, `q` |
| `/my/pedido/<int>` | GET | Detalle de solo lectura |
| `/my/pedido/<int>/cambio`, `/my/solicitud/<int>/cambio` | POST + CSRF | Pedir un cambio |
| `/my/solicitudes/<int>/repetir` | POST + CSRF | Igual que hoy, con la condición común |

- `controllers/pedidos.py` (nuevo): portada, detalle, cambio y repetir, que salen de `portal.py`.
- `enteza_get_pedido(order_id)` en `common.py`: busca con el dominio de «Pedidos» más el id. Detalle, petición y
  «Repetir» pasan por él, así que no pueden divergir de la lista ni del contador.
- Resumen de una solicitud ya confirmada: redirige al pedido. Si se confirma mientras el cliente escribe, su
  petición se admite como del pedido.
- Con error, la página se vuelve a pintar con el aviso y el texto escrito.
- Paginador: 20, con los filtros en `url_args`. La tarjeta de `/my` cuenta las solicitudes no canceladas de la empresa.

## Views

**Portal (QWeb, sin JavaScript nuevo)**

- `views/portal_portada.xml` (nuevo). Conserva el id `portal_my_solicitudes`, que sale de `portal_templates.xml`:
  - Pestañas con contador sin filtrar. Al cambiar se conservan fechas, periodo, texto y «Cambio solicitado».
  - Periodo como enlaces, con el efectivo resaltado. No va en un desplegable del formulario: mandaría siempre
    «Próximos» e impediría el «Todos» automático de AC6 y AC9. Solo viaja oculto si el cliente lo eligió.
  - Buscador visible; fechas, estado, «Cambio solicitado» y «Pendiente de mí» en un `<details>` plegado.
  - Filtros activos en texto bajo el buscador y «Quitar filtros».
  - Tabla desde `md` y tarjetas por debajo. Se muestra el contacto que inició cada registro.
  - Mensajes distintos para «sin resultados con estos filtros» y «todavía no tienes».
- `views/portal_pedido.xml` (nuevo): `portal_pedido` (detalle) y `portal_form_cambio`, compartido con el resumen.
- `views/portal_templates.xml`: sale la lista; el resumen añade `portal_form_cambio` y la marca.

**Backend**

| Modelo | Vistas |
|---|---|
| `sale.order` | Formulario heredado `sale_order_view_form_portal_cambio` (de `sale.view_order_form`, anclado al `statusbar`): aviso con contacto y fecha, y botón «Cambio atendido» con `groups="sales_team.group_sale_salesman"`. Lista propia `sale_order_view_list_portal_cambios`. Filtro «Cambio solicitado» en `sale_order_view_search_portal`. Sin kanban, pivot, graph, calendar ni activity: es una bandeja corta |
| `enteza.portal.atender` | Solo formulario, en diálogo |

Acción `action_enteza_portal_cambios` (dominio `enteza_portal_cambio_el != False`) y menú
`menu_enteza_portal_cambios`, «Cambios solicitados», bajo `sale_renting.rental_order_menu`. Hace falta porque
«Solicitudes de clientes» no incluye pedidos confirmados. Todo en `views/sale_order_cambios_views.xml`, salvo el filtro.

## Security

- **Grupos, reglas y ACL de portal:** ninguno nuevo. El portal sigue sin escribir pedidos ni leer catálogo.
- **ACL nueva**, `access_enteza_portal_atender_salesman`:

| Modelo | Grupo | Leer | Escribir | Crear | Borrar |
|---|---|---|---|---|---|
| `enteza.portal.atender` | `sales_team.group_sale_salesman` | 1 | 1 | 1 | 0 |

- **Reglas de registro:** no hacen falta. El asistente es transitorio y el pedido ya tiene las nativas.
- **«Cambio atendido»:** exige el grupo de ventas y `check_access('write')` sobre el pedido con el usuario real,
  antes de cualquier `sudo()`.

| Uso de `sudo()` | Motivo | Control previo |
|---|---|---|
| Contadores, lista y detalle | El portal no lee artículos ni compañías | El dominio incluye siempre la empresa del usuario |
| Pedir un cambio | El portal no escribe pedidos ni crea actividades | `enteza_get_pedido` o `enteza_get_solicitud` |
| Buscar destinatario | El portal no lee otros usuarios | Solo se usa el resultado; no se muestra |
| Cerrar la actividad y enviar la plantilla | Quien atiende puede no ser el asignado | `check_access('write')` |

- Los pedidos ajenos, inexistentes o que no cumplen la condición lanzan el mismo `MissingError` (404). Sin el
  portal activado, redirección a `/my`.
- El cliente solo ve mensajes no internos, con subtipo no interno; en un pedido, solo los de `mt_cambio`.
- Una petición solo escribe los dos campos nuevos. Ninguno está entre los que bloquea la congelación de
  `enteza_logistica`, así que un pedido congelado también la admite.
- **Decisión del usuario:** cualquier contacto con portal ve las solicitudes y pedidos de toda su empresa.

## Manifest

- Versión `19.0.4.0.0`. `depends` sin cambios: `portal`, `mail`, `sales_team`, `sale_management`, `sale_renting`,
  `sale_stock_renting`, `stock`, `rental_custom`. Sin `website`.
- Orden de `data`:
  1. `security/ir.model.access.csv`
  2. `data/ir_sequence_data.xml`
  3. `data/mail_activity_data.xml` (añade `mail_activity_cambio`)
  4. `data/mail_message_subtype_data.xml` (nuevo)
  5. `data/mail_template_data.xml`
  6. `data/mail_template_cambios_data.xml` (nuevo, `noupdate`)
  7. `wizard/enteza_portal_devolver_views.xml`
  8. `wizard/enteza_portal_atender_views.xml` (nuevo)
  9. `views/sale_order_views.xml`
  10. `views/sale_order_cambios_views.xml` (nuevo)
  11. `views/product_facet_views.xml`, `product_template_views.xml`, `res_partner_views.xml`, `res_config_settings_views.xml`
  12. `views/portal_templates.xml`
  13. `views/portal_portada.xml` y `views/portal_pedido.xml` (nuevos)
- Assets sin cambios; si hace falta algún estilo, va en `portal_pedidos.scss`.
- Sin script de migración: columnas nuevas vacías y, según la spec 011, módulo sin instalar en producción. En la
  copia de pruebas se comprueba que no haya solicitudes `closed` en borrador anteriores a esta versión.
- Pruebas nuevas: `test_portada.py`, `test_cambios.py` y `test_portada_http.py`. Se adaptan las de la spec 011
  afectadas por la lista, la redirección del resumen y el destinatario.

### APIs de Odoo 19

| API | Comprobado en | Resultado |
|---|---|---|
| `any` en dominios | `odoo/orm/domains.py`, rama 19.0 | Operador estándar; con `sudo()` no aplica reglas |
| `nulls last` en `order` | `odoo/orm/models.py` | Admitido por `regex_order` y trasladado al SQL |
| `ilike` | `odoo/orm/fields.py` | Añade `%` y **no** escapa los del usuario; `escape_psql` existe |
| Subtipos `default`, `hidden`, `internal` | `mail_message_subtype.py` | Existen |
| `message_post` | `mail_thread.py` | Escapa `str`; solo suscribe a autores internos y con `mt_comment` |
| Paginador | `portal/controllers/portal.py` | `url_args` admitido y página acotada |
| `MissingError` | `odoo/exceptions.py` | `http_status = 404` |

**Sin verificar:**
- Nada se ha ejecutado contra una instancia: las herramientas de Odoo de esta sesión no tienen credenciales.
- `is_rental_order` es de Enterprise. Se usa como ya lo hacen `rental_custom` y `enteza_logistica`; su código no se ha leído.
- `ilike` con `%` y `_` escapados sobre el nombre traducido del artículo: lo cubre la prueba de AC10.
- Que `partner_to` admita llamar a `_enteza_portal_destinatario()`: lo cubre la prueba de AC15. Si no, el
  destinatario se pasa en `email_values`.

## Reports

no reports needed

## Tours

no tours needed. No hay JavaScript nuevo: las rutas se prueban con `HttpCase` y la pantalla de 390 px, a mano.

## Demo data

no demo data

## Documentation

En castellano, en `readme/`, y `README.md` regenerado a partir de ellos:
- `DESCRIPTION.md`: pestañas y petición de cambios.
- `USAGE.md`: filtros y petición (cliente); «Cambios solicitados» y «Cambio atendido» (comercial).
- `CONFIGURE.md`: comercial por defecto de cada compañía; sin comercial posible, las peticiones se rechazan.
- `HISTORY.md`: entrada 19.0.4.0.0. `CONTRIBUTORS.md`, sin cambios.
