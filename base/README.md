# La Liver Poolga

Tienda departamental de demostración con tres API independientes. Los doce SKU, precios de venta y existencias iniciales provienen del bloque `inventario.productos` del SQL del curso. El proyecto inicia una tienda nueva con esos datos. Las ventas previas, RRHH, proveedores, impuestos y puntos del sistema original quedan fuera del flujo de compra de esta versión.

## Ejecutar desde cero

En una computadora con Docker Compose v2 y Python 3.12, abre una terminal en esta carpeta. En Windows puedes usar `py -3.12` donde aparece `python`.

~~~sh
python tools/configure.py
docker compose --profile "*" up -d --build
docker compose --profile "*" ps
~~~

El primer comando crea `.env` con valores aleatorios y rechaza sobrescribir un archivo existente. Los motores inicializan sus modelos al arrancar. Para ver un problema de inicio usa `docker compose --profile "*" logs --tail=50`. Abre [catálogo](http://127.0.0.1:8080/catalogo/docs), [carrito](http://127.0.0.1:8080/carrito/docs) y [órdenes](http://127.0.0.1:8080/ordenes/docs) en Swagger UI. Cada prefijo admite `/health`.

## Una compra en Swagger

1. En catálogo, ejecuta `GET /productos` con categoría **Caballeros** y máximo **70000**. Los precios se expresan en centavos de MXN. La camisa debe aparecer a $699. Abre `GET /productos/CAM-POLO-M` dos veces y observa `X-Cache` en las cabeceras.
2. En carrito, ejecuta `POST /sesiones`. Copia el token. En cada una de las tres páginas Swagger pulsa **Authorize**, pega únicamente el token y confirma. Swagger enviará la cabecera Bearer. Cada sesión crea un cliente invitado distinto.
3. En catálogo, publica una reseña con `POST /productos/CAM-POLO-M/resenas` y consúltala con el GET de la misma ruta.
4. En carrito, usa `PUT /items/CAM-POLO-M` con `{"cantidad":2}`. Un segundo PUT sustituye la cantidad. DELETE elimina la línea. Para comprar, conserva la **version** devuelta por el último PUT.
5. En órdenes, ejecuta `POST /confirmar/{version}` con esa versión y el mismo token. Consulta `GET /historial` y después `GET /` del carrito. Dos camisas suman 139800 centavos y el carrito queda vacío.
6. Si la confirmación devuelve 503, conserva el token y reintenta la misma versión una vez recuperada la dependencia. La versión aparece como identificador de la orden.

Para detener el entorno local y conservar los volúmenes ejecuta `docker compose --profile "*" down`.

## Entregables

- [Arquitectura, decisiones, modelos y límites](docs/diseno.md)
- [Mediciones, fallos y concurrencia](docs/pruebas.md)
- [Despliegue y retiro de recursos en AWS](docs/aws.md)
- [Guion de demostración y trabajo del equipo](docs/presentacion.md)
