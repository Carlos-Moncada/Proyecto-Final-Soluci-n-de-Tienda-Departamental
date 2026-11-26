# Documentos y consultas

[Semilla de doce productos](../base/app/productos.json) · [Definición de las dos colecciones en la API](../base/app/catalogo.py)

~~~json
{"_id":"CAM-POLO-M","nombre":"Camisa Polo Caballero M","categoria":"Caballeros","precio_centavos":69900,"atributos":{"talla":"M"}}
~~~

La talla vive dentro del producto. Para un televisor el campo equivalente de la ficha es `atributos.pulgadas`. Consultar una categoría con un intervalo de precio usa el índice compuesto de categoría y precio. La consulta de detalle busca la clave primaria.

~~~json
{"_id":"d44e19c4-51ec-454c-b57f-de2d3dbc1568","sku":"CAM-POLO-M","cliente":"7539b666-7631-451a-86df-5a4b42ca13dc","fecha":{"$date":"2026-11-25T12:00:00Z"},"estrellas":5,"texto":"La talla coincide."}
~~~

Este es un ejemplo didáctico de reseña. La fecha se almacena en tipo BSON date. Cada opinión tiene su propio documento y referencia al SKU. El índice SKU/fecha permite recuperar las más recientes por producto. Para inspeccionar índices y validadores activos, desde `entrega2/`:

~~~sh
docker compose -p poolga-e2-catalogo exec mongo mongosh tienda --quiet --eval "db.resenas.getIndexes()"
docker compose -p poolga-e2-catalogo exec mongo mongosh tienda --quiet --eval "db.getCollectionInfos({name:'productos'})[0].options.validator"
~~~

El escenario del catálogo inserta un documento mal formado en cada colección y exige el error 121 de MongoDB en ambos casos.
