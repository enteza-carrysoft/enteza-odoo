Pone el asistente de boda (`enteza_asistente_boda`) en la solicitud del portal de pedidos
(`enteza_portal_pedidos`): el cliente contesta las preguntas y la solicitud se rellena con el
material calculado.

Es un módulo puente. El portal funciona sin él y el asistente interno no cambia.

- Usa el mismo registro del asistente que el comercial: al abrirlo desde el pedido encuentra las
  respuestas del cliente.
- El cliente no ve ni cambia cobro, precio por plaza, importes, margen, bodas anteriores ni
  existencias.
- Solo añade artículos que el portal sirve. No toca lo que el cliente puso a mano.
