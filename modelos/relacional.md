# Inventario y ticket

El SKU identifica la misma mercancía en los servicios. En PostgreSQL se guardan las existencias y el precio que se cobró en cada partida. En la semilla, CAM-POLO-M inicia con 50 unidades. El precio vigente se solicita al catálogo por HTTP al confirmar.

~~~mermaid
erDiagram
    ORDENES ||--|{ PARTIDAS : contiene
    INVENTARIO ||--o{ PARTIDAS : identifica
    ORDENES {
      uuid id PK
      uuid cliente
      timestamptz fecha
    }
    INVENTARIO {
      text sku PK
      integer stock
    }
    PARTIDAS {
      uuid orden PK,FK
      text sku PK,FK
      integer cantidad
      integer precio_centavos
    }
~~~

El [DDL](../base/app/model.sql) define la PK compuesta de partidas, las dos referencias y las restricciones de stock, cantidad y precio. La orden usa la versión UUID del carrito como clave de idempotencia.

**Comprobación para la exposición.** En el proyecto Compose de órdenes, ejecutar desde `entrega2/`:

~~~sh
docker compose -p poolga-e2-ordenes exec postgres psql -U tienda -c "SELECT sku,stock FROM inventario WHERE sku='CAM-POLO-M';"
docker compose -p poolga-e2-ordenes exec postgres psql -U tienda -c "SELECT orden,sku,cantidad,precio_centavos FROM partidas;"
~~~

La prueba de órdenes en una base nueva debe dejar 48 unidades y una partida de dos camisas a 69900 centavos cada una.
