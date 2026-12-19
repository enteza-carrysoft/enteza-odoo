**Requisitos.** `rental_custom` >= 19.0.1.21.0 instalado antes (envases y faltas) y
`stock_picking_batch` instalado (oleadas). No instalar junto a `rental_multi_warehouse` ni
`sale_stock_renting_extension`.

1. **Naves**: Inventario > Logística de alquiler > Configuración > Naves. Crear las naves de cada
   almacén y marcar **una «por defecto»** por almacén. La nave de un artículo es la de su
   categoría si pertenece al almacén del documento; si no, la nave por defecto de ese almacén; si
   no, «Sin nave».
2. **Categorías**: Configuración > «Categorías: nave y lavado». Se heredan de la categoría padre
   más cercana que las tenga; las horas mínimas van con la familia. El filtro «Sin configurar»
   lista las que faltan. Las edita quien ya puede editar categorías.
3. **Liberación**: en la ficha de la compañía (pestaña Información general), día de la semana y
   hora local de liberación (por defecto miércoles 00:00). La zona horaria es la del contacto
   de la compañía (Europe/Madrid si está vacía). Cambiarlo no recalcula los registros ya creados
   (para moverlos, «Cambiar fecha prevista»); sí la proyección de las líneas.
4. **Grupos**: «Logística: Puesto de almacén» (consulta, termina, imprime; quien valide
   devoluciones de familias con lavado lo necesita) y «Logística: Responsable» (además libera
   partes, cambia fechas y configura). En la ficha del usuario, «Logística» permite limitar un
   Puesto a ciertos almacenes.
5. Los registros de lavado solo nacen con **«Transferencias de alquiler»** activo (otro spec).
   Con él desactivado solo actúa la proyección de lo pendiente de devolver.

Congelación de pedidos (19.0.2.0.0)
-----------------------------------

* En la ficha de cada compañía, grupo «Logística: congelación de pedidos»: activar «Congelar
  pedidos de alquiler» y elegir el día de la semana y la hora local. **Al instalar está
  desactivada en todas las compañías.**
* Los Responsables logísticos que vayan a desbloquear pedidos necesitan además «Ventas: Todos los
  documentos» (ver Uso).
* El albarán único solo actúa con «Transferencias de alquiler» activo; hoy está desactivado en
  `enteza`, así que la congelación y las ampliaciones funcionan sin albaranes.
