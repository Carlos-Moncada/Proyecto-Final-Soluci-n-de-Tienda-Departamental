"""Contratos HTTP de los vecinos ausentes. Solo para la entrega por módulos."""
import os
import secrets
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException

api = FastAPI(title="Vecinos simulados para la Entrega 2")
SKU = "CAM-POLO-M"
PRECIO = 69900
clientes = {}
carritos = {}


@api.post("/escenarios")
def escenario():
    cliente, token = str(uuid4()), secrets.token_urlsafe(24)
    clientes["Bearer " + token] = cliente
    versiones = {}
    for caso, cantidad in (("compra", 2), ("rechazo", 999)):
        version = str(uuid4())
        versiones[caso] = version
        carritos[version] = {"cliente": cliente, "items": {SKU: cantidad}, "en_compra": False}
    return {"token": token, "cliente": cliente, **versiones}


@api.get("/sesion")
def sesion(authorization: str = Header(default="")):
    if authorization not in clientes:
        raise HTTPException(401, "Sesión de prueba desconocida")
    return {"cliente": clientes[authorization]}


@api.get("/productos/{sku}")
def producto(sku: str):
    if sku != SKU:
        raise HTTPException(404, "SKU ausente en el contrato de prueba")
    return {"_id": SKU, "nombre": "Camisa Polo Caballero M", "categoria": "Caballeros",
            "precio_centavos": PRECIO, "atributos": {"talla": "M"}}


@api.post("/cotizacion")
def cotizar(skus: list[str]):
    return {sku: producto(sku)["precio_centavos"] for sku in skus}


@api.post("/interno/{cliente}/{version}/{accion}")
def reserva(cliente: str, version: str, accion: str, x_internal_token: str = Header()):
    if not secrets.compare_digest(x_internal_token, os.environ["INTERNAL_TOKEN"]):
        raise HTTPException(403)
    cart = carritos.get(version)
    if not cart or cart["cliente"] != cliente:
        raise HTTPException(409, "Versión desconocida")
    if accion == "finalizar":
        cart["items"] = {}
    elif accion == "reservar" and not cart["items"]:
        raise HTTPException(409, "Carrito vacío")
    elif accion not in {"reservar", "liberar"}:
        raise HTTPException(404)
    cart["en_compra"] = accion == "reservar"
    return cart
