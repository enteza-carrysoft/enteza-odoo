Para que un artículo se alquile por envases:

1. Activar **Unidades de medida y embalajes** (grupo `uom.group_uom`) si no lo está.
2. Crear la unidad «Envase de N» en Inventario → Configuración → Unidades de medida:
   `Unidad de referencia` = Units, `Contiene` = N (por ejemplo 25).
3. En la ficha del artículo, añadirla en «Envases».

Qué envases se ignoran: los de factor 1 o menor, los que tienen otra unidad de referencia
distinta de la unidad base del artículo y los encadenados. Si un artículo tiene dos envases
válidos (10 y 25) manda el **menor**.

Asignar un envase a un artículo no modifica sus líneas ya existentes.

## Lugares de evento

**Tipos de evento** (Alquiler → Configuración → Tipos de evento, responsable de ventas). Vienen
Boda, Comunión, Bautizo y Empresa. Para retirar uno, archívalo: si se borra, la siguiente
actualización lo vuelve a crear.

**Traspaso de los lugares actuales** (Alquiler → Configuración → Traspaso de lugares).
Responsable de ventas con acceso a las dos compañías:

1. «Nuevo» y «Simular»: lista las direcciones de entrega distintas del cliente. No escribe nada
   en pedidos, contactos ni catálogo.
2. Marcar las que son lugares y corregir nombre y localidad.
3. «Aplicar»: crea o reutiliza lugares, los asigna a los pedidos sin lugar y genera la relación
   descargable (CSV).
4. «Deshacer»: quita el lugar a los pedidos que conservan el asignado, archiva los lugares
   creados que queden sin pedidos y lista los pedidos cambiados después.

En producción requiere una confirmación aparte, con la simulación delante.

## Despliegue de la 19.0.1.23.0 en dos entregas

Entre que llega el código y se actualiza `rental_custom` fallan la creación y duplicación de
pedidos, el calendario y el panel de eventos y las lecturas por RPC sin lista de campos. Por eso:

1. Subir solo `rental_custom` y actualizarlo nada más reiniciar, fuera de horario.
2. Después, `enteza_calendario_eventos`, `enteza_panel_eventos`, `enteza_factura_agrupada` y
   `enteza_logistica`.
