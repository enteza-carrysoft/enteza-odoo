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

Congelación de pedidos y ampliaciones (spec 010)
------------------------------------------------

* **Congelación**: un pedido de alquiler confirmado no admite cambios de material (líneas,
  cliente, fechas, almacén, entrega, compañía ni cancelación) desde un día y hora de la semana
  configurables antes del evento (por defecto, el martes a las 09:00) hasta su fecha de
  devolución. Solo el Responsable logístico puede desbloquearlo, con motivo, y todo queda en el
  historial.
* **Ampliaciones**: los cambios tardíos van en un pedido nuevo enlazado al principal, creado con
  «Crear ampliación». Copia la cabecera del principal y nace sin líneas: el recargo lo pone el
  comercial a mano.
* **Albarán único**: con las transferencias de alquiler activas, el material de la ampliación
  sale en el mismo albarán que el del principal, aunque ya esté impreso (queda marcado «Ampliado:
  volver a imprimir»).

No calcula el recargo ni factura principal y ampliación en una sola factura.
