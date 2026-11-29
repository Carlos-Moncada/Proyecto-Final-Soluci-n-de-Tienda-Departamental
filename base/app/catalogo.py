import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from fastapi import Depends, Header, HTTPException, Query, Response
from pydantic import BaseModel, Field
from pymongo import MongoClient
from redis.exceptions import WatchError
from app.common import application, bearer, check, redis_client, remote

api = application("Catálogo")
cache = redis_client()
db = MongoClient(os.environ["MONGO_URL"], timeoutMS=2000).tienda
string = {"bsonType": "string", "minLength": 1}
price = {"bsonType": "int", "minimum": 0}
schemas = {
    "productos": {"_id": string, "nombre": string, "categoria": string,
                  "precio_centavos": price, "atributos": {"bsonType": "object"}},
    "resenas": {"_id": string, "sku": string, "cliente": string, "fecha": {"bsonType": "date"},
                "estrellas": {"bsonType": "int", "minimum": 1, "maximum": 5}, "texto": string}
}


@api.on_event("startup")
def initialize():
    for name, fields in schemas.items():
        validator = {"$jsonSchema": {"bsonType": "object", "required": list(fields),
                     "additionalProperties": False, "properties": fields}}
        if name in db.list_collection_names():
            db.command("collMod", name, validator=validator)
        else:
            db.create_collection(name, validator=validator)
    db.productos.create_index([("categoria", 1), ("precio_centavos", 1)])
    db.productos.create_index("precio_centavos")
    db.resenas.create_index([("sku", 1), ("fecha", -1)])
    for item in json.loads(Path("app/productos.json").read_text("utf-8")):
        db.productos.update_one({"_id": item["_id"]}, {"$setOnInsert": item}, upsert=True)


@api.get("/health")
def health():
    db.command("ping")
    cache.ping()
    return {"estado": "ok"}


@api.get("/productos")
def products(categoria: str | None = None, minimo: int = Query(0, ge=0),
             maximo: int = Query(2147483647, ge=0), pagina: int = Query(1, ge=1, le=10000)):
    query = {"precio_centavos": {"$gte": minimo, "$lte": maximo}}
    if categoria:
        query["categoria"] = categoria
    return list(db.productos.find(query).sort([("precio_centavos", 1), ("_id", 1)]).skip((pagina-1)*50).limit(50))


def lookup(sku):
    item = db.productos.find_one({"_id": sku})
    if not item:
        raise HTTPException(404, "Producto inexistente")
    return item


@api.post("/cotizacion")
def quote(skus: list[str]):
    if not 1 <= len(skus) <= 20:
        raise HTTPException(422, "Se requieren de 1 a 20 SKU")
    prices = {p["_id"]: p["precio_centavos"] for p in db.productos.find({"_id": {"$in": skus}})}
    if set(prices) != set(skus):
        raise HTTPException(404, "Producto inexistente")
    return prices


@api.get("/productos/{sku}")
def detail(sku: str, response: Response, usar_cache: bool = True):
    if not usar_cache:
        response.headers["X-Cache"] = "BYPASS"
        return lookup(sku)
    key = "producto:" + sku
    value = cache.get(key)
    if value:
        response.headers["X-Cache"] = "HIT"
        return json.loads(value)
    with cache.pipeline() as pipe:
        pipe.watch(key)
        value = pipe.get(key)
        if value:
            response.headers["X-Cache"] = "HIT"
            return json.loads(value)
        item = lookup(sku)
        pipe.multi()
        pipe.setex(key, 60, json.dumps(item))
        try:
            pipe.execute()
        except WatchError:
            pass
        response.headers["X-Cache"] = "MISS"
        return item


class Producto(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    categoria: str = Field(min_length=1, max_length=100)
    precio_centavos: int = Field(ge=0, le=2147483647)
    atributos: dict[str, str | int | bool]


@api.put("/productos/{sku}")
def update(sku: str, producto: Producto, x_admin_token: str = Header()):
    check(x_admin_token, "ADMIN_TOKEN")
    if not db.productos.update_one({"_id": sku}, {"$set": producto.model_dump()}).matched_count:
        raise HTTPException(404, "Producto inexistente")
    # A marker also invalidates concurrent fills that observed a missing key.
    cache.setex("producto:" + sku, 1, "")
    return {"actualizado": sku}


class Resena(BaseModel):
    estrellas: int = Field(ge=1, le=5)
    texto: str = Field(min_length=1, max_length=1500)


@api.post("/productos/{sku}/resenas", status_code=201)
def review(sku: str, resena: Resena, authorization: str = Depends(bearer)):
    cliente = remote("GET", "CARRITO_URL", "/sesion", headers={"Authorization": authorization})["cliente"]
    lookup(sku)
    item = dict(_id=str(uuid4()), sku=sku, cliente=cliente, fecha=datetime.now(timezone.utc), **resena.model_dump())
    db.resenas.insert_one(item)
    return item


@api.get("/productos/{sku}/resenas")
def reviews(sku: str, pagina: int = Query(1, ge=1, le=10000)):
    lookup(sku)
    return list(db.resenas.find({"sku": sku}).sort("fecha", -1).skip((pagina-1)*50).limit(50))
