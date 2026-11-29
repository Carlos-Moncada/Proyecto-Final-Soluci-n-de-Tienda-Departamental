import os
import psycopg
from laboratorio.registro import comprobar


def ejecutar(r):
    sku = r.datos["sku"]
    caso = r.escenario()
    headers = {"Authorization":"Bearer "+caso["token"]}
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        def stock():
            return db.execute("SELECT stock FROM inventario WHERE sku=%s", (sku,)).fetchone()[0]
        inicial = stock()
        r.llamar("GET", "/historial", headers=headers)
        for intento in range(2):
            r.llamar("POST", "/confirmar/"+caso["compra"], headers=headers)
        comprado = stock()
        comprobar(comprado == inicial-2, "El reintento alteró el inventario")
        r.llamar("POST", "/confirmar/"+caso["rechazo"], 409, headers=headers)
        final = stock()
        historial = r.llamar("GET", "/historial", headers=headers)
        comprobar(len(historial) == 1 and historial[0]["id"] == caso["compra"]
                  and int(historial[0]["total_centavos"]) == 139800, "Orden o total incorrecto")
        huerfanas = db.execute("SELECT count(*) FROM ordenes WHERE id=%s", (caso["rechazo"],)).fetchone()[0]
        comprobar(final == comprado and huerfanas == 0, "El rechazo dejó cambios")
        r.datos["almacenamiento"] = {"postgresql":db.execute("SHOW server_version").fetchone()[0],
              "stock_inicial":inicial, "stock_tras_venta_y_reintento":comprado,
              "stock_tras_rechazo":final, "encabezados_de_compra_rechazada":huerfanas}
