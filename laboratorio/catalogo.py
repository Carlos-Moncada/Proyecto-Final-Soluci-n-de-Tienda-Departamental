import os
from pymongo import MongoClient
from pymongo.errors import WriteError
import redis
from laboratorio.registro import comprobar


def ejecutar(r):
    sku = r.datos["sku"]
    path = "/productos/" + sku
    cache = redis.Redis.from_url(os.environ["REDIS_URL"])
    with MongoClient(os.environ["MONGO_URL"], serverSelectionTimeoutMS=2000) as mongo:
        db = mongo.tienda
        encontrados = r.llamar("GET", "/productos", params={"categoria":"Caballeros","maximo":70000})
        comprobar(any(x["_id"] == sku for x in encontrados), "Falta la camisa en el filtro")
        cache.delete("producto:" + sku)  # Preparar la entrada fría en este laboratorio.
        producto = r.llamar("GET", path)
        comprobar(r.datos["http"][-1]["x_cache"] == "MISS", "Se esperaba MISS")
        r.llamar("GET", path)
        comprobar(r.datos["http"][-1]["x_cache"] == "HIT", "Se esperaba HIT")
        ttl = cache.ttl("producto:" + sku)
        comprobar(0 < ttl <= 60, "TTL del detalle")
        fields = {k:v for k,v in producto.items() if k != "_id"}
        headers = {"X-Admin-Token": os.environ["ADMIN_TOKEN"]}
        try:
            r.llamar("PUT", path, json=dict(fields, precio_centavos=69800), headers=headers)
            nuevo = r.llamar("GET", path)
            comprobar(nuevo["precio_centavos"] == 69800 and r.datos["http"][-1]["x_cache"] == "MISS",
                      "Precio obsoleto después de editar")
        finally:
            r.llamar("PUT", path, json=fields, headers=headers)
        sesion = r.escenario()
        review = r.llamar("POST", path+"/resenas", 201, headers={"Authorization":"Bearer "+sesion["token"]},
                          json={"estrellas":5,"texto":"La talla coincide."})
        consultar = r.llamar("GET", path+"/resenas")
        comprobar(any(x["_id"] == review["_id"] for x in consultar), "Reseña ausente")
        validaciones = {}
        for coleccion in ("productos","resenas"):
            try:
                db[coleccion].insert_one({"campo_invalido": True})
            except WriteError as exc:
                comprobar(exc.code == 121, "Se esperaba rechazo del esquema")
                validaciones[coleccion] = exc.code
            else:
                raise AssertionError("Documento inválido aceptado")
        r.datos["almacenamiento"] = {"mongodb": mongo.server_info()["version"],
            "redis":cache.info("server")["redis_version"], "ttl_detalle_s":ttl,
            "rechazos_jsonSchema":validaciones,
            "indices":{n:list(db[n].index_information()) for n in validaciones}}
    cache.close()
