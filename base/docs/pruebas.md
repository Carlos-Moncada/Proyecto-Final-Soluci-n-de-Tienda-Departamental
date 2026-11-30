# Evidencia de ejecución local · 22 de noviembre de 2026

Windows x64, Python 3.12, tres procesos Uvicorn, MongoDB 9.0.4, PostgreSQL 16.4 y dos procesos Redis 8.10.3. Se usaron conexiones de loopback y motores reales. Los números corresponden a esta máquina. Docker Compose especifica MongoDB 8, Redis 7 y PostgreSQL 16 para el despliegue.

## Rendimiento del detalle

Una conexión HTTP persistente, un cliente, un SKU y 100 peticiones por modalidad. Tras calentar la entrada, el script alternó el orden de HIT y BYPASS y comprobó las cabeceras y el contenido en cada petición. BYPASS usa la misma ruta y consulta Mongo por la clave primaria. El p95 es la observación 95 de las 100 ordenadas.

| Implementación final | Peticiones | Media ms | Mediana ms | p95 ms |
|---|---:|---:|---:|---:|
| Redis caliente | 100 | 3.60 | 3.40 | 3.84 |
| MongoDB directo | 100 | 3.89 | 3.80 | 4.38 |

En una segunda ejecución completa, tras habilitar el botón de autenticación Bearer en Swagger, la media fue 4.42 ms con caché y 4.83 ms sin ella. Las medianas fueron 3.95 y 4.54 ms, y los p95 fueron 6.11 y 6.83 ms respectivamente.

La diferencia de medias fue 0.29 ms (7.5 %). En el primer ensayo, el HIT ejecutaba WATCH incluso al encontrar el valor y promedió 4.02 ms, frente a 3.58 ms directos. La versión final usa un solo GET para el acierto. Con doce documentos y ambos motores en la misma máquina, la diferencia es pequeña. Un solo ensayo secuencial no permite predecir el rendimiento en EC2 o bajo carga concurrente.

## Fallo y recuperación

Se detuvo el proceso de Redis del catálogo tras calentar la entrada. El GET de detalle devolvió HTTP 503 en **1018.4 ms**. Los health checks de órdenes y carrito siguieron devolviendo 200. Al reiniciar Redis, el health del catálogo y el GET de detalle devolvieron 200. La copia permanente permaneció en MongoDB. La variante Docker del script detiene y arranca el contenedor `cache` para reproducir este escenario.

## Concurrencia y rollback

La cama Queen empezó con tres unidades. Un invitado compró dos y repitió la confirmación con la misma versión. Su historial mantuvo una sola orden. Otros dos invitados prepararon una cama cada uno y enviaron sus confirmaciones desde dos hilos sincronizados por una barrera.

| Observación | Resultado |
|---|---|
| Respuestas simultáneas | HTTP 200 y HTTP 409 |
| Ganador | Una orden, carrito vacío |
| Segundo comprador | Historial vacío, la cama permaneció en el carrito |
| Lectura directa de PostgreSQL al terminar | Stock de la cama = 0 |
| Reintento del comprador rechazado | HTTP 409 |

Se añadió al carrito rechazado una línea de siete bicicletas. El SKU de bicicleta se descuenta antes que el de cama. La compra conjunta falló por la cama. Tras retirarla se pudieron comprar las siete bicicletas. Esto comprueba que PostgreSQL revirtió el primer descuento y el encabezado de la orden fallida.

También se verificaron los contratos OpenAPI de las tres API, el filtro combinado de precio y categoría, el alta y la consulta de reseñas, la edición y eliminación del carrito y la invalidación de caché tras el PUT administrativo.

## Repetir con Docker

Usa una tienda de prueba recién inicializada. La prueba consume existencias. Desde la raíz, inicia Compose como indica el README, instala `httpx==0.28.1` en un entorno Python y ejecuta `python tools/pruebas.py`. Para incluir la edición administrativa, exporta previamente el valor de `ADMIN_TOKEN` de tu `.env` al entorno del proceso. Imprime la tabla y falla si un resultado difiere. Para repetir sin tocar volúmenes de otra demo, crea otro proyecto con `COMPOSE_PROJECT_NAME` y detén el anterior para liberar sus puertos. Ejecutar estas pruebas contra EC2 requiere acceso a los nodos para la inyección del fallo.
