import os
from pathlib import Path
from uuid import UUID
from fastapi import Depends, HTTPException
import psycopg
from psycopg.rows import dict_row
from app.common import application, bearer, remote

api = application("Órdenes e inventario")


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3, row_factory=dict_row,
                           options="-c statement_timeout=5000 -c lock_timeout=4000")


@api.on_event("startup")
def initialize():
    with connect() as conn:
        conn.execute(Path("app/model.sql").read_text("utf-8"))


@api.get("/health")
def health():
    with connect() as conn:
        conn.execute("SELECT 1")
    return {"estado": "ok"}


def identity(auth):
    session = remote("GET", "CARRITO_URL", "/sesion", headers={"Authorization": auth})
    if session.get("autenticado") is not True:
        raise HTTPException(401, "Inicia sesión para acceder a tus compras")
    return session["cliente"]


@api.get("/inventario")
def inventory():
    with connect() as conn:
        return {r["sku"]: r["stock"] for r in conn.execute("SELECT sku, stock FROM inventario")}


def change_cart(cliente, version, action):
    return remote("POST", "CARRITO_URL", f"/interno/{cliente}/{version}/{action}",
                  headers={"X-Internal-Token": os.environ["INTERNAL_TOKEN"]})


@api.post("/confirmar/{version}")
def checkout(version: UUID, authorization: str = Depends(bearer)):
    cliente = identity(authorization)
    with connect() as conn:
        # Serialize retries of one cart, including its release on a business rejection.
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (str(version),))
        existing = conn.execute("SELECT cliente FROM ordenes WHERE id=%s", (version,)).fetchone()
        if existing and str(existing["cliente"]) != cliente:
            raise HTTPException(409, "Versión inválida")
        if not existing:
            cart = change_cart(cliente, version, "reservar")
            try:
                precios = remote("POST", "CATALOGO_URL", "/cotizacion", json=list(cart["items"]))
                conn.execute("INSERT INTO ordenes(id,cliente) VALUES (%s,%s)", (version, cliente))
                for sku, cantidad in sorted(cart["items"].items()):
                    updated = conn.execute("UPDATE inventario SET stock=stock-%s WHERE sku=%s AND stock >= %s",
                                           (cantidad, sku, cantidad))
                    if not updated.rowcount:
                        raise HTTPException(409, f"Existencias insuficientes para {sku}")
                    conn.execute("INSERT INTO partidas VALUES (%s,%s,%s,%s)", (version, sku, cantidad, precios[sku]))
            except HTTPException:
                change_cart(cliente, version, "liberar")
                raise
    # Commit already succeeded. A retry with the same version finishes cleanup safely.
    change_cart(cliente, version, "finalizar")
    return {"orden": version, "estado": "confirmada"}


@api.get("/historial")
def history(authorization: str = Depends(bearer)):
    cliente = identity(authorization)
    with connect() as conn:
        return conn.execute("""SELECT o.id, o.fecha,
                SUM(p.cantidad::bigint * p.precio_centavos) AS total_centavos,
                json_agg(json_build_object('sku',p.sku,'cantidad',p.cantidad,
                         'precio_centavos',p.precio_centavos) ORDER BY p.sku) AS items
                FROM ordenes o JOIN partidas p ON p.orden=o.id WHERE o.cliente=%s
                GROUP BY o.id ORDER BY o.fecha DESC""", (cliente,)).fetchall()
