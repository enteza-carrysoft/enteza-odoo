# Spec 014 — Datos del evento en el pedido de alquiler y catálogo de lugares

## Context

Los pedidos de alquiler guardan la fecha del evento (`event_date`) y el número de plazas, pero no el tipo
ni la hora. El lugar del evento se anota hoy en la dirección de entrega (`partner_shipping_id`): el
2026-12-25, 484 de 2.037 alquileres confirmados tenían una distinta del cliente, con unos 180 contactos
(RPC de solo lectura). Las horas de entrega y devolución son automáticas (00:00 y 20:00 UTC en los últimos
600), así que no sirven como hora real.

Se crea un catálogo de lugares propio, **independiente de clientes y contactos** porque los lugares son de
todos, y se añaden al pedido los datos del evento. Lo usan los comerciales y, después (spec 015), los
clientes en el portal.

Decisiones del usuario (2026-12-25): catálogo propio en `rental_custom`; cualquier comercial crea y edita
lugares; acceso descrito por vehículo máximo; una franja de entrega y otra de recogida; el incumplimiento
avisa y no bloquea; antelación máxima en horas antes del evento; hora del evento a las 14:00 por defecto;
hora de entrega y de recogida en campos nuevos y opcionales; tipos Boda, Comunión, Bautizo y Empresa.

## Acceptance Criteria

Las horas son hora de España, de 00:00 a 23:59. En todas, incluidas las franjas, vacío se distingue de
00:00.

### Catálogo de lugares

- [ ] AC1: Un lugar no es un contacto ni pertenece a un cliente, y es común a las dos compañías. Tiene nombre (obligatorio), dirección, código postal, localidad, metre principal, persona de contacto, correo, teléfono fijo, teléfono móvil, latitud, longitud, vehículo máximo (tráiler, camión rígido, furgón grande, solo furgoneta, sin definir), observaciones de acceso, franja de entrega, franja de recogida, excepciones de horario y antelación máxima en horas. No puede haber dos lugares activos con el mismo nombre y localidad, sin distinguir mayúsculas ni espacios sobrantes; la localidad vacía cuenta como valor. También se comprueba al desarchivar.
- [ ] AC2: Con latitud (−90 a 90) y longitud (−180 a 180), un botón abre ese punto en un mapa en otra pestaña. Las dos a 0 significan sin ubicación. Con solo una informada, o fuera de rango, no se guarda.
- [ ] AC3: Una franja tiene inicio y fin o ninguno; inicio igual a fin no se guarda; si el fin es menor que el inicio, cruza la medianoche. Una antelación negativa no se guarda y 0 significa sin límite.
- [ ] AC4: El catálogo tiene menú propio en Alquiler, búsqueda por nombre y localidad y filtro por vehículo máximo, y desde un lugar se abren sus pedidos, limitados a los que el usuario puede ver.
- [ ] AC5: Leen lugares y tipos todos los usuarios internos. Crean y editan lugares los comerciales (`sales_team.group_sale_salesman`). Solo el responsable de ventas (`sales_team.group_sale_manager`) archiva, desarchiva o borra, comprobado también por RPC. No se borra un lugar ni un tipo usado en algún pedido, de cualquier compañía o estado.
- [ ] AC6: Un usuario de portal no lee lugares ni tipos, y al leer su propio pedido por RPC no obtiene contacto, metre, teléfonos ni observaciones de acceso.
- [ ] AC7: Un lugar o tipo archivado no se puede elegir y se sigue viendo en los pedidos que ya lo tenían.

### Datos del evento en el pedido

- [ ] AC8: El pedido de alquiler tiene «Lugar del evento», «Tipo de evento», «Hora del evento», «Hora de entrega» y «Hora de recogida». Ninguno es obligatorio y los pedidos que no son de alquiler no los muestran. Elegir o cambiar el lugar no cambia la dirección de entrega, y cambiar de cliente no cambia el lugar. Duplicar un pedido copia lugar, tipo y hora del evento (un lugar o tipo archivado no), no las horas de entrega y recogida.
- [ ] AC9: «Hora del evento» vale 14:00 en los pedidos de alquiler nuevos y en los existentes, y se puede vaciar. Las horas de entrega y recogida empiezan vacías.
- [ ] AC10: Los tipos de evento vienen con Boda, Comunión, Bautizo y Empresa. El responsable de ventas añade, renombra y archiva tipos; el comercial solo elige.
- [ ] AC11: Al elegir un lugar, el pedido muestra su dirección, vehículo máximo, observaciones de acceso, franjas, excepciones, persona de contacto, metre y teléfonos.

### Dónde se ve el lugar

- [ ] AC12: Si el pedido tiene lugar, el calendario de eventos, el panel de eventos y su parte del día y el parte de recogida y devolución del pedido muestran su nombre y localidad como lugar del evento, en vez de la dirección de entrega. La consolidación de logística muestra el lugar con su dirección y, si la dirección de entrega es distinta del cliente, también esta, rotuladas «Lugar del evento» y «Entrega». La factura agrupada muestra el lugar solo si todos sus pedidos de alquiler tienen el mismo. Sin lugar, todo se comporta como hoy.

### Avisos

- [ ] AC13: Con hora de entrega fuera de la franja de entrega del lugar, el pedido muestra un aviso que dice la franja. Igual con la recogida. Los límites están dentro. Los avisos se actualizan antes de guardar y siguen al reabrir.
- [ ] AC14: La fecha de entrega es el día de `rental_start_date` en España, ignorando su hora. Con antelación mayor que 0, se avisa solo si entre esa fecha con la hora de entrega y la fecha y hora del evento hay más horas que la antelación; el aviso dice las horas reales y el máximo. Igual a la antelación, o entrega posterior al evento, no avisa.
- [ ] AC15: Si falta un dato que un aviso necesita, ese aviso no sale. Ningún aviso impide guardar ni confirmar.
- [ ] AC16: Cambiar estos datos no modifica fechas del alquiler, disponibilidad, precios, líneas, albaranes ni congelación. Se pueden editar en un pedido congelado. En una ampliación, los cinco datos se ven en solo lectura con los valores del pedido principal, y los avisos salen solo en el principal.

### Traspaso de los lugares actuales

- [ ] AC17: El responsable de ventas, con acceso a las dos compañías, puede simular el traspaso: ve cada dirección de entrega distinta del cliente usada en alquileres no cancelados (pasados y congelados incluidos, ampliaciones no), cuántos pedidos la usan, el nombre y localidad propuestos, editables, y si se creará o reutilizará un lugar; y elige cuáles son lugares. La simulación no escribe nada en pedidos, contactos ni catálogo. Nadie más puede simular, aplicar ni deshacer.
- [ ] AC18: Al aplicarlo se copian dirección, código postal, localidad, teléfono y correo. Se reutiliza el lugar ya traspasado desde ese contacto, o el activo con igual nombre y localidad, sin sobrescribir sus datos; sin nombre no se aplica. Se asigna solo a los pedidos de AC17 con esa dirección y sin lugar. No cambia contactos ni direcciones de entrega, repetirlo no duplica nada y queda una relación descargable de lo asignado.
- [ ] AC19: Deshacer un traspaso vacía el lugar solo en los pedidos que conservan el asignado y archiva los lugares creados que queden sin pedidos. Los pedidos cambiados después no se tocan y se listan.

### Calidad

- [ ] AC20: Actualización e instalación limpias y pruebas en la instancia de pruebas con 0 fallos y 0 errores de los módulos tocados y de los que dependen de la cabecera del pedido que estén instalados.

## Constraints

- Sin dependencias nuevas salvo, en los módulos que muestran el lugar, la de `rental_custom`; sin geocodificación automática.
- Los campos nuevos en `sale.order` no deben romper las lecturas entre que llega el código y se actualiza el módulo (`prefetch=False`, como ya hace `rental_custom`).
- La carga del Excel de lugares no forma parte de esta spec: se hará después, primero en la instancia de pruebas.
- Los datos personales de contacto no salen de los usuarios internos.
- La regla de ampliaciones la aporta `enteza_logistica`; sin él instalado, cada pedido usa sus propios datos.
- Al reimprimir una factura agrupada antigua puede salir el lugar en vez de la dirección de entrega.
- Producción no se toca. El traspaso en producción requiere una confirmación aparte, con la simulación delante.

## Target Odoo Version

19.0 Enterprise. Cada módulo tocado sube su versión menor.
