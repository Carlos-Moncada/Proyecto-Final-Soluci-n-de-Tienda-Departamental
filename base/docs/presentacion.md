# Demostración de nueve minutos

| Tiempo | Responsable | Acción y evidencia |
|---|---|---|
| 0:00–1:20 | Infraestructura | Abrir el diagrama y mostrar las tres EC2, sus Security Groups y los tres health checks por HTTPS. Explicar el retiro de la pila. |
| 1:20–3:00 | Documentos | Comparar la camisa y la TV, filtrar por precio y categoría, publicar una reseña. Mostrar el validador de estrellas y el índice SKU/fecha. |
| 3:00–4:30 | Redis | Obtener sesión, modificar un carrito y observar MISS/HIT en el detalle. Explicar los tres TTL y la invalidación al editar el producto. |
| 4:30–6:30 | Relacional | Confirmar una compra, abrir historial y verificar el carrito vacío. Mostrar el descuento condicional dentro de la transacción. |
| 6:30–8:30 | Integración | Mostrar la tabla medida, el 503 al detener Redis y las dos respuestas de la carrera por la última unidad. Explicar el rollback multilínea. |
| 8:30–9:00 | Equipo | Identificar el entorno de las cifras y las limitaciones de la demostración. Reservar el minuto restante para preguntas. |

Con cuatro integrantes, integración asume también parte de la demostración de infraestructura. Con tres, unir infraestructura con integración y documentos con Redis. Antes de presentar, cada integrante debe reproducir una compra y explicar qué ocurre al fallar Redis o agotarse el stock.

## Historial Git del equipo

La implementación inicial proporciona un punto de partida común. Cada integrante debe trabajar con su identidad Git en una rama del módulo y realizar cambios que pueda demostrar, por ejemplo verificar el despliegue, ampliar la semilla, contrastar un índice o aportar nuevas mediciones. Revisar el cambio mediante pull request conserva autoría y discusión. Comprueben la participación con `git shortlog -sne --all`. Los commits de equipo corresponden al trabajo real de sus autores.
