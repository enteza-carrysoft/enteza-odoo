# Spec 015 — Portal: datos del evento y asistente de boda en la solicitud nueva

## Context

La solicitud del portal no pide tipo de evento, comensales ni lugar, y el cliente no puede usar el
asistente de boda (spec 008), que hoy solo funciona dentro de Odoo. El catálogo de lugares y los campos
de evento del pedido ya existen (spec 014). Amplía las specs 011 y 013, que siguen vigentes.

Decisiones del usuario (2026-12-25): tipos Boda, Comunión, Bautizo y Empresa; la hora del evento se
muestra al cliente con 14:00 por defecto; el asistente es opcional; si el lugar no está en el catálogo,
el cliente escribe su nombre y localidad y el comercial lo da de alta después.

## Acceptance Criteria

Términos: «solicitud» = presupuesto de alquiler nacido en el portal. «Editable» = en estado «En
preparación», incluida la devuelta por el comercial. «Lugar libre» = nombre y localidad escritos por el
cliente, sin ficha en el catálogo.

### Datos del evento

- [ ] AC1: La solicitud tiene tipo de evento (lista de tipos activos), número de comensales, hora del evento (14:00 por defecto), lugar y, opcionales, hora de entrega y de recogida. Se guardan en el pedido: comensales en «Número Plazas» y los demás en los campos de la spec 014.
- [ ] AC2: No se puede enviar una solicitud sin tipo, sin comensales (entero entre 1 y 100000), sin fecha del evento o sin lugar (del catálogo o libre, este con nombre y localidad). El rechazo se produce también llamando al servidor directamente y dice qué falta. Guardar un borrador incompleto sí se permite.
- [ ] AC3: El cliente busca lugares activos por nombre o localidad y ve nombre, localidad, dirección, enlace al mapa, franjas de entrega y recogida y vehículo máximo. Ninguna respuesta del portal contiene contacto, metre, teléfonos, correo, observaciones de acceso ni lugares archivados.
- [ ] AC4: El cliente puede indicar un lugar libre. No se crea ningún lugar en el catálogo. El comercial ve en el pedido el texto y un aviso de que falta darlo de alta; al asignar un lugar del catálogo el aviso desaparece.
- [ ] AC5: Los avisos de horario y antelación de la spec 014 se muestran al cliente y no impiden enviar.
- [ ] AC6: Las solicitudes anteriores a esta spec se pueden abrir y guardar; los datos nuevos se exigen al enviarlas. «Repetir» copia tipo, comensales y lugar, pero no la fecha.

### Asistente de boda

- [ ] AC7: Con tipo «Boda», fecha y comensales, la solicitud ofrece «Ayúdame a calcular el material». Con otro tipo, o si la compañía no tiene el asistente configurado, no aparece. No usarlo no impide enviar.
- [ ] AC8: El asistente pregunta momentos, mesas, silla, cojín, mantelería, menú, vajilla, cubertería, cristalería, barra, café y sala según lo marcado, usando los comensales y la fecha de la solicitud. Se puede usar desde un móvil, avanzar y retroceder sin perder respuestas.
- [ ] AC9: El asistente del portal no pregunta ni muestra cobro, precio por plaza, importes, margen, bodas anteriores ni existencias, ni devuelve esos datos en ninguna respuesta. No añade ninguna línea de cobro por plaza ni cambia precios o descuentos puestos a mano, tampoco cuando el cliente tiene un precio por plaza acordado o histórico. Si el pedido ya tiene un cobro por plaza puesto por el comercial, el asistente no se ofrece en el portal y el servidor rechaza la llamada.
- [ ] AC10: Antes de añadir, el cliente ve la lista de artículos y cantidades propuestas. Al confirmar quedan en la solicitud, puede cambiarlos y guardar después no los pierde. Los artículos con envase respetan las mismas reglas que a mano. La solicitud trabaja con una cantidad por artículo.
- [ ] AC11: El asistente del portal solo añade artículos que el portal sirve; los que omite se indican al cliente y al comercial.
- [ ] AC12: Si el cliente ya tenía un artículo puesto a mano, se conserva su cantidad y la lista muestra lo que proponía el asistente. Repetir sustituye solo lo que puso el asistente, avisando antes de que se perderán los cambios hechos a esas cantidades.
- [ ] AC13: Si cambian los comensales o el tipo de evento después de usar el asistente, el material no cambia solo: se avisa de para cuántos comensales se calculó y se ofrece repetirlo. El aviso no impide enviar.
- [ ] AC14: El comercial abre el asistente desde el pedido y encuentra las respuestas del cliente. Si lo completa y vuelve a añadir, el asistente interno se comporta como hoy: avisa y sustituye las cantidades que puso el asistente.

### Permisos

- [ ] AC15: Un usuario de portal solo usa estas funciones sobre solicitudes editables de su empresa. Sobre una ajena o en cualquier otro estado, cada llamada falla y no escribe nada. Un anónimo no accede.
- [ ] AC16: El usuario de portal sigue sin poder leer ni escribir por RPC lugares, tipos de evento ni los modelos del asistente.

### Instalación

- [ ] AC17: El portal se instala y funciona sin el asistente de boda (AC1–AC6); el asistente en el portal va en un módulo aparte. Actualización e instalación limpias, y pruebas de los módulos tocados en la copia con 0 fallos y 0 errores.

## Constraints

- Producción no se toca; se prueba en la copia de OVH. Nada de esto reserva ni mueve material.
- El asistente del portal reutiliza el cálculo de la spec 008; el comportamiento del asistente interno no cambia.
- Textos en castellano. Sin traducciones.

## Target Odoo Version

19.0 Enterprise.
