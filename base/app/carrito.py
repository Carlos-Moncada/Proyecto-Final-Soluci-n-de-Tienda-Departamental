import hashlib
import json
import secrets
from uuid import UUID, uuid4
from urllib.parse import quote
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field, SecretStr
from redis.exceptions import WatchError
from app.common import application, bearer, internal, redis_client, remote

api = application("Carrito")
db = redis_client()
CART_TTL = 1800
SESSION_TTL = 86400


@api.get("/health")
def health():
    db.ping()
    return {"estado": "ok"}


def session_key(token):
    return "sesion:" + hashlib.sha256(token.encode()).hexdigest()


class Credenciales(BaseModel):
    usuario: str = Field(min_length=3, max_length=40, pattern=r"^[a-zA-Z0-9_.-]+$")
    clave: SecretStr = Field(min_length=10, max_length=128)


def password_hash(password, salt):
    return hashlib.scrypt(password.get_secret_value().encode(), salt=salt, n=16384, r=8, p=1).hex()


@api.post("/cuentas", status_code=201)
def register(body: Credenciales):
    salt = secrets.token_bytes(16)
    account = {"id": str(uuid4()), "sal": salt.hex(), "hash": password_hash(body.clave, salt)}
    if not db.set("cuenta:" + body.usuario.lower(), json.dumps(account), nx=True):
        raise HTTPException(409, "Ese nombre de usuario ya está ocupado")
    return {"estado": "creada"}


@api.post("/login")
def login(body: Credenciales):
    name = body.usuario.lower()
    attempts = db.eval("""local n = redis.call('INCR', KEYS[1])
        if n == 1 then redis.call('EXPIRE', KEYS[1], 300) end
        return n""", 1, "intentos:" + name)
    if attempts > 15:
        raise HTTPException(429, "Demasiados intentos. Vuelve en cinco minutos")
    account = json.loads(db.get("cuenta:" + name) or "{}")
    digest = password_hash(body.clave, bytes.fromhex(account.get("sal", "00" * 16)))
    if not secrets.compare_digest(digest, account.get("hash", "")):
        raise HTTPException(401, "Usuario o contraseña incorrectos")
    token = secrets.token_urlsafe(32)
    db.setex(session_key(token), SESSION_TTL, "cuenta:" + account["id"])
    db.delete("intentos:" + name)
    return {"token": token, "cliente": account["id"]}


@api.delete("/sesion")
def logout(authorization: str = Depends(bearer)):
    db.delete(session_key(authorization.split(" ", 1)[1]))
    return {"estado": "cerrada"}


@api.post("/sesiones", status_code=201)
def start():
    token, cliente = secrets.token_urlsafe(32), str(uuid4())
    db.setex(session_key(token), SESSION_TTL, cliente)
    return {"token": token, "cliente": cliente, "expira_en": SESSION_TTL}


def principal(authorization: str = Depends(bearer)):
    scheme, _, token = authorization.partition(" ")
    cliente = db.get(session_key(token)) if scheme.lower() == "bearer" and token else None
    if not cliente:
        raise HTTPException(401, "Sesión inválida o expirada")
    return cliente


def identity(cliente=Depends(principal)):
    return cliente.removeprefix("cuenta:")


@api.get("/sesion")
def session(cliente=Depends(principal)):
    return {"cliente": cliente.removeprefix("cuenta:"), "autenticado": cliente.startswith("cuenta:")}


def empty():
    return {"version": str(uuid4()), "items": {}, "en_compra": False}


def load(raw):
    return json.loads(raw) if raw else empty()


def change(cliente, transform):
    key = "carrito:" + str(cliente)
    for _ in range(8):
        try:
            with db.pipeline() as pipe:
                pipe.watch(key)
                cart = load(pipe.get(key))
                if transform(cart):
                    pipe.multi()
                    pipe.setex(key, CART_TTL, json.dumps(cart))
                    pipe.execute()
                return cart
        except WatchError:
            continue
    raise HTTPException(409, "Carrito ocupado, reintente")


@api.get("/")
def cart(cliente=Depends(identity)):
    return load(db.get("carrito:" + cliente))


class Cantidad(BaseModel):
    cantidad: int = Field(ge=1, le=999)


def edit(cliente, sku, cantidad):
    def apply(cart):
        if cart["en_compra"]:
            raise HTTPException(409, "Reintente la compra pendiente")
        if cantidad:
            if len(cart["items"]) >= 20 and sku not in cart["items"]:
                raise HTTPException(409, "Límite de 20 productos por carrito")
            cart["items"][sku] = cantidad
        else:
            cart["items"].pop(sku, None)
        cart["version"] = str(uuid4())
        return True
    return change(cliente, apply)


@api.put("/items/{sku}")
def put(sku: str, body: Cantidad, cliente=Depends(identity)):
    remote("GET", "CATALOGO_URL", "/productos/" + quote(sku, safe=""))
    return edit(cliente, sku, body.cantidad)


@api.delete("/items/{sku}")
def delete(sku: str, cliente=Depends(identity)):
    return edit(cliente, sku, 0)


@api.post("/interno/{cliente}/{version}/{accion}", dependencies=[Depends(internal)], include_in_schema=False)
def checkout_state(cliente: UUID, version: UUID, accion: str):
    def apply(cart):
        if cart["version"] != str(version):
            if accion == "finalizar":
                return False
            raise HTTPException(409, "Versión del carrito obsoleta")
        if accion == "reservar":
            if not cart["items"]:
                raise HTTPException(409, "Carrito vacío")
            cart["en_compra"] = True
        elif accion == "liberar":
            cart["en_compra"] = False
        elif accion == "finalizar":
            cart.update(empty())
        else:
            raise HTTPException(404)
        return True
    return change(cliente, apply)
