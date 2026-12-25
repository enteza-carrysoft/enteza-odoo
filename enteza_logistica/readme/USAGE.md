* **Material en lavado** (Inventario > Logística de alquiler): lista y pivote por artículo, nave
  y familia. Filtros: abiertos (por defecto), liberados, urgentes y «Vencidos sin terminar».
* **Terminar**: libera el registro entero. Si se adelanta a la fecha prevista queda marcado como
  urgente y deja un mensaje en el pedido.
* **Liberar parte** (Responsable): cantidad y motivo; divide el registro. La parte liberada queda
  urgente y libre desde ese momento.
* **Cambiar fecha prevista** (Responsable): solo registros abiertos, nunca antes de la devolución,
  con motivo.
* Un registro abierto cuya fecha ya pasó se considera libre por cálculo y sigue «abierto» hasta
  que alguien pulse Terminar.
* **Informes** (botón Imprimir): «Hoja por zona» en albaranes y oleadas (por nave y artículo, con
  desglose por pedido y envases/sueltas), «Consolidación por evento» en pedidos y oleadas, y
  «Devolución» en pedidos (entregado, recibido, diferencia y faltas).
* Para validar la devolución de material que se lava hay que tener el grupo «Logística: Puesto de
  almacén». Un Puesto con almacenes asignados no puede validar devoluciones de pedidos de otro
  almacén: la validación se detiene entera con «acceso denegado».

Congelación y ampliaciones (19.0.2.0.0)
---------------------------------------

* El formulario del pedido avisa de cuándo se congelará y, una vez congelado, desde cuándo. El
  filtro «Congelados» está en Ventas y en Alquiler.
* **Desbloquear** y **Volver a congelar** (botones del pedido) piden un motivo obligatorio. Los
  usa el Responsable logístico, que necesita también **«Ventas: Todos los documentos»** para
  poder editar los pedidos de cualquier comercial. Mientras el pedido está desbloqueado, cada
  cambio de material queda anotado en el historial.
* **Crear ampliación** (pedidos de alquiler confirmados): abre un presupuesto nuevo con la misma
  cabecera (cliente, direcciones, fechas, almacén, tarifa, días facturables…) y sin líneas. El
  botón «Ampliaciones (n)» del principal las lista. La cabecera de una ampliación no se cambia:
  sigue la del principal. Un principal con ampliaciones confirmadas no se puede cancelar ni
  cambiar de cabecera: hay que cancelar antes las ampliaciones.
* **«Ampliado: volver a imprimir»** aparece en un albarán ya impreso al que se añade o del que se
  quita material de una ampliación. Se quita al imprimirlo de nuevo.
* **Faltas con varios pedidos en el albarán**: validar la devolución sin dejar nada pendiente y
  después «Registrar faltas» en cada pedido. «Facturar las Faltas» no sirve en ese albarán.

**Datos del evento (spec 014).** En una ampliación, lugar, tipo y horas se ven en solo lectura
con los valores del pedido principal y no tienen avisos. Se editan en el principal, aunque esté
congelado. La consolidación muestra «Lugar del evento» con su dirección y, si es distinta del
cliente, también «Entrega».
