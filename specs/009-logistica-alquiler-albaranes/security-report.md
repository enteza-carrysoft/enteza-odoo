# Security review — 009-logistica-alquiler-albaranes

Módulo `enteza_logistica` 19.0.1.0.0 (Odoo 19.0 Enterprise). Revisión **estática**: sin instancia, sin RPC
y sin instalar. Fuentes: `spec.md` (AC1–AC6), `architecture.md` § Security, registro del spec (#1–#4, en
especial la decisión #4: Q1 grupo Puesto para validar sin `sudo`, Q3 categorías sin ampliar, Q6 Responsable
solo por compañía) y el código del módulo. Lo que se dice del ORM de la 19 (caché de `ir.rule`, ruta
`/report`) sale del código de Community 17/18 recordado y de lo que cita la arquitectura. No se ha comprobado
en una 19 en ejecución.

Revisión 2 (2026-12-18): revisada la corrección de S1 en `models/res_users.py` y el aviso añadido a
`readme/USAGE.md`. Los escáneres siguen en 0/0.

## Verdict

APPROVED

La revisión 1 lo rechazó por S1 (la caché de la regla por almacén no se vaciaba al cambiar los almacenes de un
usuario). Ya está corregido y la corrección no abre nada nuevo (ver la fila S1). No quedan hallazgos ERROR.
Todos los modelos nuevos tienen ACL y todos los grupos resuelven. El modelo de permisos coincide con
`## Security`.

## Findings

| Severity | Rule | File:line | Resolution |
|---|---|---|---|
| ERROR → RESUELTO | S1: caché de `ir.rule` obsoleta (AC3) | `security/enteza_logistica_security.xml:46`, `models/res_users.py:16-27` | `rule_lavado_almacen_puesto` evalúa `user.enteza_warehouse_ids`, y `ir.rule._compute_domain` guarda en `ormcache` el dominio ya evaluado. `res.users.write` no vaciaba la caché para este campo. **Corregido**: `write` llama a `super()` y, si `'enteza_warehouse_ids' in vals`, a `self.env.registry.clear_cache()`, que avisa también a los demás workers. La corrección no abre nada: no cambia quién puede escribir el campo (siguen haciendo falta las ACL de `res.users`, y el campo no está en `SELF_WRITEABLE_FIELDS`), no añade `sudo` y solo vacía la caché cuando cambia ese campo. `create` no lo necesita, porque la primera evaluación para un uid nuevo ya es fresca. Pendiente de comprobar en la copia: `test_seguridad.py:39-46`. |
| LOW → DOCUMENTADO | Regla de creación sobre el Puesto | `models/stock_move.py:77` + regla `:42-47`; `readme/USAGE.md:15-16` | El `create` sin `sudo` de `_action_done` también pasa por la regla del Puesto. Un Puesto con almacenes asignados que valida una devolución de un pedido de otro almacén recibe `AccessError` y se revierte toda la validación. Falla cerrado. El aviso ya está en `USAGE.md`. Queda como nota para la prueba en copia. |
| LOW | Alta por RPC de registros reales no registrados | `models/enteza_logistica_lavado.py:81-98` | El `create` validado reconstruye todos los valores desde el movimiento y rechaza cualquier movimiento que no cumpla AC7. `UNIQUE(move_id)` impide duplicar, las reglas se aplican al crear y leer un `stock.move` de otra compañía lanza `AccessError`. Un Puesto **no puede inventarse** cantidades, fechas ni líneas. Lo único que puede hacer es dar de alta una devolución real, hecha antes de instalar, que no tenga registro. Aceptable. `copy()` también falla. |
| INFO | Gancho `_search` en `sale.order.line` | `models/sale_order_line.py:125-136`, `models/product_product.py:32-36` | **Dominio**: cualquier cliente RPC puede poner `enteza_lavado_or_domain` en el contexto, pero `extra` pasa por el mismo `super()._search`, que aplica las ACL, las reglas de registro y el control de campos con `groups`. No da más privilegios y no hay inyección (lo analiza el ORM). **Contexto**: se limpia antes de `super()` y en el resultado. Riesgo residual: si el nativo de la 19 hiciera otra búsqueda de `sale.order.line` dentro de `_get_active_rental_lines`, también recibiría el OR (en EE 18 hace una sola). Recomendación, sin bloquear: una prueba que lo detecte. |
| INFO | `enteza_liberacion_hasta` sin `groups` | `models/sale_order_line.py:45-47` | Cualquiera que lea líneas de venta puede leer la fecha «retenida hasta». No aparece en ninguna vista y el motor la necesita (AC5). Aceptado por diseño. |
| INFO | `_enteza_bloquear` con un conjunto vacío | `models/enteza_logistica_lavado.py:111-116` | Llamar a `action_terminar` sin ids da un error de SQL y se deshace. La consulta va parametrizada y no es inyectable. Se puede proteger con `if not self: return True`. |
| INFO | Informe sin movimientos | `report/hoja_zona.py:14-17` | Un albarán sin movimientos no comprueba el almacén, pero solo muestra el nombre del documento, que ya ha pasado `check_access('read')`. Sin fuga. |
| INFO | El Puesto implica `stock.group_stock_user` | `security/enteza_logistica_security.xml:17` | Amplía permisos sobre el inventario. Está documentado, aceptado en la arquitectura y es necesario para validar albaranes y oleadas. |

Escáneres (revisión 2): `odoo_security_scan` → 0 ERROR, 0 WARN (48 ficheros). `odoo_validate` (19.0) →
0 ERROR, 0 WARN.

### Comprobaciones con evidencia

- **Grupos (AC1)**: `group_logistica_puesto` y `group_logistica_responsable` (implica Puesto), con el patrón
  `res.groups.privilege` de la 19. Las referencias externas son del núcleo. No hay grupos inventados.
- **ACL (AC1)**: 6 filas idénticas a `## Security`. Nave: Puesto R y Responsable RWCU. Lavado: Puesto RC y
  Responsable RC, sin W ni U para nadie. Asistentes: solo el Responsable. Los modelos de informe son
  AbstractModel. Sin grupo logístico no hay acceso a nada (AC2).
- **Reglas (AC1, AC3)**: las de multicompañía de nave y lavado son globales. El Puesto queda limitado por
  almacén (con la caché ya corregida) y el Responsable solo por compañía (Q6).
- **sudo() fuera de tests: exactamente tres (AC6)**: `sale_order_line.py:85` (lectura acotada a línea,
  estado, producto, compañía y almacén; devuelve valores), `enteza_logistica_lavado.py:121` (escritura solo
  después del permiso, la compañía, el almacén y el bloqueo de fila) y `enteza_logistica_lavado.py:144`
  (`message_post` con `author_id` = el usuario real y un `Markup` que escapa los valores).
- **Liberar parte y cambiar fecha (AC2)**: son métodos privados, el Puesto no tiene ACL sobre los asistentes y
  el grupo Responsable se vuelve a comprobar en el servidor.
- **Informes y `/report` (AC2, AC3)**: se exige el grupo en el servidor, se lee con el entorno del usuario, se
  hace `check_access('read')` y se llama a `_enteza_comprobar_almacenes`.
- **Sin rutas públicas, sin inyección SQL** (un único `cr.execute`, con `SQL()` parametrizado), **sin precios**
  en las vistas ni en el QWeb (AC4). Solo `t-out`.
- **AC25**: sin `data/`, sin hooks ni migraciones, y ninguna dependencia prohibida.

## Permission model reviewed

- groups: `enteza_logistica.group_logistica_puesto` (implica `stock.group_stock_user`) y
  `enteza_logistica.group_logistica_responsable` (implica Puesto). Todos resuelven.
- ACL rows checked: 6. Cada modelo nuevo tiene ACL: sí (`enteza.logistica.nave`, `enteza.logistica.lavado`,
  `enteza.logistica.liberar.parte`, `enteza.logistica.cambiar.fecha`).
- record rules: 4 (2 globales de multicompañía, 1 del Puesto por almacén y 1 del Responsable para todo).

## Unresolved questions

- Ninguna sobre el modelo de permisos.
- Para la copia de pruebas, sin bloquear: (a) que `test_seguridad.py:39-46` pase con la corrección de S1;
  (b) que `_get_active_rental_lines` haga una sola búsqueda de `sale.order.line` en la 19; (c) que
  `stock.group_stock_user` lea `sale.order` y `sale.order.line`, necesario para los informes del Puesto.
