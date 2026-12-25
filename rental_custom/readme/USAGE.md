**Pedir en múltiplos (aviso visual, no bloqueo).** No sale ninguna ventana. Si en una línea de
alquiler con envase la cantidad no es múltiplo (por ejemplo 30 uds con envase de 25), la celda
«Nº envases» se muestra en naranja; al pasar el ratón por la cabecera se explica. Se puede
guardar igualmente. Los pedidos que llegan por la integración (API) se crean sin error. Lo que sí se rechaza es una unidad
distinta de la base: la línea tiene que ir en Units (los envases se calculan solos en «Nº
envases»).

**Líneas antiguas y duplicados.** Los pedidos con cantidades no múltiplo siguen funcionando
(entregar, devolver, facturar y duplicar) sin ningún mensaje.

**Parte de recogida.** Imprimir «Pickup and Return Receipt» desde el pedido de alquiler: salen
todas las líneas con la columna «Pedido» (por ejemplo «50 uds (2 envases de 25)»).

**Botón «+» del catálogo de productos.** Suma de uno en uno y guarda al momento; con envase
sale el aviso de múltiplo, pero la línea se guarda.

**Lugares** (Alquiler → Lugares). Nombre obligatorio; no puede haber dos lugares activos con el
mismo nombre y localidad. Las franjas van en formato HH:MM y, si el fin es menor que el inicio,
cruzan la medianoche. Latitud y longitud a 0 significan sin ubicación; con ambas, «Ver en el
mapa» abre Google Maps. Los comerciales crean y editan; archivar o borrar es del responsable de
ventas, y un lugar usado en algún pedido no se borra.

**Datos del evento** (formulario de Alquiler, no desde la aplicación Ventas). El lugar se elige o
se crea abriendo su ficha; debajo de la cabecera aparecen su dirección, acceso, franjas y
contactos. Duplicar un pedido copia lugar, tipo y hora del evento, no las horas de entrega y
recogida. El lugar no cambia la dirección de entrega.

**Avisos** (banda amarilla): hora de entrega o recogida fuera de la franja del lugar, y entrega
con más horas de antelación que el máximo. La fecha de entrega es el día de inicio del alquiler
en España. Si falta un dato, el aviso no sale. Nunca impiden guardar ni confirmar.
