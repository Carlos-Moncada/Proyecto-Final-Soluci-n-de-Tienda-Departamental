# Contratos Redis

| Propietario | Clave | Valor | Expiración |
|---|---|---|---|
| Catálogo | `producto:CAM-POLO-M` | Ficha JSON del producto | 60 segundos desde la carga. Tras un PUT se escribe un marcador vacío durante 1 segundo. La siguiente lectura vuelve a MongoDB. |
| Carrito | `sesion:<sha256 del token>` | UUID de cliente | 86400 segundos a partir del alta |
| Carrito | `carrito:<uuid del cliente>` | Objeto con versión, cantidades por SKU y estado de reserva | 1800 segundos desde la última escritura |

Ejemplo del valor antes de confirmar:

~~~json
{"version":"472ff48a-fc8d-45b4-aa42-c14e8eefde26","items":{"CAM-POLO-M":3},"en_compra":false}
~~~

El carrito usa WATCH/MULTI para actualizar cantidades sin perder ediciones simultáneas. Cada edición genera una versión nueva. El catálogo y el carrito usan instancias Redis distintas. Durante la demo, `redis-cli TTL` devuelve segundos restantes, −2 si falta la clave y −1 si carece de vencimiento. El registro de prueba calcula TTL inmediatamente después de las operaciones y omite el token de sesión.
