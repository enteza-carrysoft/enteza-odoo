1. **Acceso del cliente**: dar acceso al portal al contacto y marcar «Puede solicitar pedidos por el
   portal» en la pestaña «Portal de pedidos» de su ficha. El almacén y el comercial pueden ponerse en el
   contacto o en su empresa. Si falta alguno, la propia ficha lo avisa.
2. **Dimensiones de búsqueda**: Inventario → Configuración → Dimensiones de búsqueda, con sus
   valores visibles para el cliente, y asignarlas a los artículos alquilables.
3. **Envases**: crear la unidad «Envase de N» (unidad de referencia Units, «Contiene» N) y
   añadirla en «Envases» de la ficha del artículo. Detalle en la documentación de
   `rental_custom`.
4. **Comercial por defecto**: Ajustes → Ventas → Alquiler → «Comercial por defecto del portal»,
   para clientes sin comercial propio. Configurarlo en **cada compañía**: si no queda ningún
   comercial posible (el del pedido, el del contacto, el de su empresa o este), las peticiones de
   cambio y los mensajes del cliente se rechazan y se le pide que contacte con Enteza.
5. **Semáforo de disponibilidad**: arranca desactivado; se activa en Ajustes → Ventas →
   Alquiler cuando el almacén esté cargado de verdad.
6. **Importes**: el cliente no los ve por defecto. Se activan en Ajustes → Ventas → Alquiler →
   «Mostrar importes en el portal». El presupuesto que envía el comercial siempre lleva los suyos.
   Con el ajuste apagado, la conversación de la solicitud solo muestra lo escrito en el portal,
   lo que el comercial escribe en «Enviar mensaje» y los avisos del portal (no los mensajes del
   redactor completo, el envío del presupuesto ni las respuestas por correo).
7. **Firma**: con la firma en línea activada en Ventas, firmar una propuesta confirma el pedido.
