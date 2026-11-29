import hashlib
import os
import redis
from laboratorio.registro import comprobar


def ejecutar(r):
    sku = r.datos["sku"]
    sesion = r.llamar("POST", "/sesiones", 201)
    cab = {"Authorization":"Bearer "+sesion["token"]}
    cliente = r.llamar("GET", "/sesion", headers=cab)["cliente"]
    r.llamar("GET", "/", 401)
    r.llamar("PUT", "/items/no-existe", 404, headers=cab, json={"cantidad":1})
    for cantidad in (1, 3):
        body = r.llamar("PUT", "/items/"+sku, headers=cab, json={"cantidad":cantidad})
        comprobar(body["items"] == {sku:cantidad}, "Cantidad guardada incorrecta")
    guardado = r.llamar("GET", "/", headers=cab)
    comprobar(guardado["items"] == {sku:3}, "Lectura del carrito")
    with redis.Redis.from_url(os.environ["REDIS_URL"]) as db:
        key = "sesion:" + hashlib.sha256(sesion["token"].encode()).hexdigest()
        ts = db.ttl(key)
        tc = db.ttl("carrito:" + cliente)
        comprobar(0 < ts <= 86400 and 0 < tc <= 1800, "Claves sin el TTL previsto")
        r.datos["almacenamiento"] = {"redis":db.info("server")["redis_version"],
                                      "ttl_sesion_s":ts, "ttl_carrito_s":tc}
    r.llamar("DELETE", "/items/"+sku, headers=cab)
    comprobar(not r.llamar("GET", "/", headers=cab)["items"], "El carrito debe quedar vacío")
