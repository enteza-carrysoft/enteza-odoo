Logística del alquiler de material: lo que se devuelve y todavía no se ha lavado no se puede
volver a alquilar hasta su **fecha de liberación**, y hojas de almacén para preparar y recibir.

**Qué resuelve**

* Naves de almacén y familias de lavado por categoría de producto (`lavado`, `revision`,
  `ninguno`) con horas mínimas.
* Registro de material en lavado (`Material en lavado`): se crea al validar una devolución de
  alquiler y retiene la cantidad hasta su fecha de liberación (por defecto, el primer miércoles a
  las 00:00 posterior a la devolución, y nunca antes de las horas mínimas).
* Extensión del motor de disponibilidad nativo: lo pendiente de devolver también se proyecta
  hasta su liberación. Sin segundo cálculo: `enteza.disponibilidad` lo recoge solo.
* Terminar, liberar una parte (urgente) y cambiar la fecha prevista, con traza en el pedido.
* Informes: «Hoja por zona», «Consolidación por evento» y «Devolución».

**Qué no hace**

No gestiona el stock físico, no crea ubicaciones, reglas ni tipos de albarán, no hace previsión
de faltantes, rutas ni conductores. Los artículos con número de serie quedan fuera.

**Advertencia.** Configurar una familia de lavado **cambia la disponibilidad que ve el
comercial** en cuanto hay pedidos afectados. Sin categorías configuradas todo es `ninguno` y no
cambia nada.
