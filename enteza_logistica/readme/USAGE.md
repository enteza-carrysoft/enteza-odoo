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
