# Arquitectura y propiedad de los datos

~~~mermaid
flowchart TB
  cliente[Cliente de la demo] -->|HTTPS 443 desde DemoCIDR| gw
  admin[Administrador desde su IP /32] -->|SSH 22| a
  admin -->|SSH 22| b
  admin -->|SSH 22| c
  subgraph vpc[VPC 10.64.0.0/16 · subred pública 10.64.1.0/24]
    subgraph a[EC2 catálogo · SG catálogo]
      gw[Nginx] --> cat[API catálogo]
      cat --> mongo[(MongoDB)]
      cat --> cache[(Redis de caché)]
    end
    subgraph b[EC2 carrito · SG carrito]
      cart[API carrito] --> redis[(Redis de sesiones y carritos)]
    end
    subgraph c[EC2 órdenes · SG órdenes]
      orders[API órdenes e inventario] --> pg[(PostgreSQL)]
    end
    gw -->|8102| cart
    gw -->|8103| orders
    orders -->|8102 sesión y reserva| cart
    orders -->|8101 cotización| cat
    cart -->|8101 valida SKU| cat
    cat -->|8102 autentica reseña| cart
  end
~~~

Las API internas viajan por IP privada. Cada base solo participa en la red Docker interna de su propietario. Los Security Groups permiten 8101 desde carrito y órdenes, 8102 desde catálogo y órdenes y 8103 desde catálogo. Los únicos puertos con origen externo son 443 en catálogo y 22 desde la IP administrativa. En el mismo host, Nginx llega al catálogo por su enlace local. La plantilla no necesita balanceador, NAT Gateway ni RDS. Cada nodo tiene un volumen raíz cifrado. La demo tiene un único nodo por servicio y carece de conmutación automática.

## Modelos y decisiones

| Propietario | Dato y clave | Decisión |
|---|---|---|
| Catálogo, MongoDB | `productos._id` = SKU textual del SQL | Embebe atributos consultados junto con el producto. Una camisa admite talla y un televisor pulgadas. Precio de venta en centavos enteros para cálculos exactos. |
| Catálogo, MongoDB | `resenas._id` = UUID textual, `sku` referencia al producto | Las reseñas crecen independientemente y se paginan por fecha. El catálogo verifica el SKU antes de insertar. |
| Catálogo, Redis | `producto:<sku>` = JSON, 60 s | Cache-aside del detalle. El primer GET carga Mongo y llena Redis. El PUT administrativo escribe Mongo e invalida la entrada con un marcador vacío de 1 s. WATCH protege el llenado concurrente. Listas, búsquedas, reseñas y cotizaciones leen Mongo directamente. |
| Carrito, Redis | `sesion:<sha256(token)>` = UUID del cliente, 86400 s | Token opaco de 256 bits. Esta demo usa invitados. El historial permanece en PostgreSQL al caducar la sesión, pero el invitado pierde acceso al expirar su token. |
| Carrito, Redis | `carrito:<cliente>` = JSON, 1800 s tras modificar o reservar | Guarda cantidad por SKU, versión UUID y bandera de compra. WATCH/MULTI evita perder cambios simultáneos. AOF conserva las escrituras del carrito al reiniciar Redis. |
| Órdenes, PostgreSQL | `inventario(sku PK, stock)` | El descuento condicional y el CHECK de inventario se aplican dentro de la misma transacción que el ticket. |
| Órdenes, PostgreSQL | `ordenes(id PK, cliente, fecha)`, `partidas(orden FK, sku FK, cantidad, precio_centavos)` | Relación 1:N. Clave primaria compuesta en las partidas. Conservan el precio cobrado aunque cambie el catálogo. El total se calcula sumando cantidad × precio. |

Ejemplos documentales y de Redis (fecha representada en JSON extendido de MongoDB):

~~~json
{"_id":"CAM-POLO-M","nombre":"Camisa Polo Caballero M","categoria":"Caballeros","precio_centavos":69900,"atributos":{"talla":"M"}}
~~~
~~~json
{"_id":"0526ff2e-a93e-4fc9-9aec-c54760715bb4","sku":"CAM-POLO-M","cliente":"cc6186ee-ad7b-4319-9025-46c30fb29f49","fecha":{"$date":"2026-11-22T18:00:00Z"},"estrellas":5,"texto":"La talla coincide."}
~~~
~~~json
{"version":"68f11e18-e495-4e88-b596-b72b700351c7","items":{"CAM-POLO-M":2},"en_compra":false}
~~~

Consulta el [DDL relacional](../app/model.sql), los [12 documentos iniciales](../app/productos.json) y los [validadores e índices ejecutables](../app/catalogo.py). Ambos validadores exigen los campos declarados, tipos BSON y ausencia de campos adicionales a nivel raíz. Las reseñas admiten de 1 a 5 estrellas. Mongo indexa categoría/precio, precio y SKU/fecha de reseña. PostgreSQL indexa cliente/fecha para el historial.

## Confirmación y recuperación

1. Órdenes resuelve el cliente por la API del carrito. Un bloqueo transaccional por versión serializa reintentos. El carrito verifica la versión y reserva las cantidades mediante su propia API. Durante la reserva se rechazan ediciones.
2. Órdenes cotiza todas las líneas en una llamada al catálogo. Inserta encabezado y partidas y descuenta las unidades en orden estable de SKU. `UPDATE ... WHERE stock >= cantidad` hace competir a los compradores por la misma fila. Una actualización de cero filas provoca HTTP 409 y rollback completo.
3. Tras el commit, órdenes solicita vaciar esa versión. Ante una caída entre el commit y la limpieza, el cliente reintenta con la misma versión. La PK identifica la compra anterior y la limpieza condicional protege un carrito posterior. Un 503 puede significar que la orden ya se confirmó. Consultar el historial permite comprobarlo.
4. Un rechazo de negocio libera la reserva. Ante una interrupción imprevista, el reintento resuelve la compra pendiente mientras el carrito siga vigente. Las llamadas HTTP y a las bases tienen tiempos de espera. La transacción ACID abarca únicamente las tablas de PostgreSQL.
