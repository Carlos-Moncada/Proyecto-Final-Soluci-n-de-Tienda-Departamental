"""Ejecutar exclusivamente en una tienda de prueba con datos iniciales."""
from concurrent.futures import ThreadPoolExecutor
from statistics import mean, median
from threading import Barrier
from time import perf_counter, sleep
import os
import subprocess
import secrets
import httpx

CAT, CART, ORD = [os.getenv(key, f"http://127.0.0.1:{port}") for key, port in
                  (("TEST_CATALOGO", 8101), ("TEST_CARRITO", 8102), ("TEST_ORDENES", 8103))]
SKU = "CAMA-QUEEN-BLN"
client = httpx.Client(timeout=12, trust_env=False)


def request(method, url, code=200, **kwargs):
    r = client.request(method, url, **kwargs)
    assert r.status_code == code, (method, url, r.status_code, r.text)
    return r.json()


def guest():
    credentials = {"usuario": "prueba_" + secrets.token_hex(8), "clave": secrets.token_urlsafe(24)}
    request("POST", CART+"/cuentas", 201, json=credentials)
    token = request("POST", CART+"/login", json=credentials)["token"]
    return {"Authorization": "Bearer " + token}


def prepare(headers, qty):
    return request("PUT", CART+"/items/"+SKU, headers=headers, json={"cantidad": qty})["version"]


def run(stop_cache, start_cache):
    for url_base in (CAT, CART, ORD):
        schema = request("GET", url_base + "/openapi.json")
        assert "/health" in schema["paths"]
    url = CAT + "/productos/" + SKU
    item = request("GET", url)
    assert item in request("GET", CAT+"/productos", params={"categoria":"Recámara", "minimo":1299900, "maximo":1299900})
    user = guest()
    review = request("POST", url+"/resenas", 201, headers=user, json={"texto":"Prueba de integración","estrellas":5})
    assert review["_id"] in [r["_id"] for r in request("GET", url+"/resenas")]
    if "ADMIN_TOKEN" in os.environ:
        fields = {k:v for k,v in item.items() if k != "_id"}
        headers = {"x-admin-token":os.environ["ADMIN_TOKEN"]}
        for nombre in (item["nombre"]+" demo", item["nombre"]):
            request("PUT", url, headers=headers, json=dict(fields, nombre=nombre))
            result = client.get(url)
            assert result.headers["X-Cache"] == "MISS" and result.json()["nombre"] == nombre
    timings = {"HIT": [], "BYPASS": []}
    for i in range(100):
        for mode in (("HIT","BYPASS") if i%2 else ("BYPASS","HIT")):
            t = perf_counter()
            r = client.get(url, params={"usar_cache": str(mode=="HIT").lower()})
            ms = (perf_counter()-t)*1000
            assert r.status_code == 200 and r.headers["X-Cache"] == mode and r.json() == item
            timings[mode].append(ms)
    print("| Ruta | n | Media ms | Mediana ms | p95 ms |")
    print("|---|---:|---:|---:|---:|")
    for mode, values in timings.items():
        print(f"| {mode} | 100 | {mean(values):.2f} | {median(values):.2f} | {sorted(values)[94]:.2f} |")
    stop_cache()
    try:
        t = perf_counter()
        request("GET", url, 503)
        print(f"Fallo Redis: HTTP 503 en {(perf_counter()-t)*1000:.1f} ms.")
        request("GET", CART+"/health")
        request("GET", ORD+"/health")
    finally:
        start_cache()
    for _ in range(40):
        if client.get(CAT+"/health").status_code == 200:
            break
        sleep(.5)
    request("GET", url)
    print("Recuperación: health y detalle HTTP 200.")
    prepare(user, 1)
    assert not request("DELETE", CART+"/items/"+SKU, headers=user)["items"]
    # Tres unidades iniciales. Consumir dos por la API y verificar idempotencia.
    v = prepare(user, 2)
    for _ in range(2):
        request("POST", ORD+"/confirmar/"+v, headers=user)
    assert len(request("GET", ORD+"/historial", headers=user)) == 1
    users = [guest(), guest()]
    versions = [prepare(u, 1) for u in users]
    barrier = Barrier(2)

    def buy(i):
        barrier.wait(timeout=5)
        return client.post(ORD+"/confirmar/"+versions[i], headers=users[i]).status_code

    with ThreadPoolExecutor(2) as pool:
        statuses = list(pool.map(buy, range(2)))
    assert sorted(statuses) == [200,409], statuses
    for i, status in enumerate(statuses):
        hist = request("GET", ORD+"/historial", headers=users[i])
        cart = request("GET", CART+"/", headers=users[i])
        assert len(hist) == int(status==200)
        assert cart["items"] == ({} if status==200 else {SKU:1})
        if status == 409:
            request("POST", ORD+"/confirmar/"+versions[i], 409, headers=users[i])
            # BICI se descuenta primero por orden de SKU. El rechazo de CAMA
            # debe revertir también esa primera línea y el encabezado.
            cart = request("PUT", CART+"/items/BICI-MNTÑA-26", headers=users[i], json={"cantidad":7})
            request("POST", ORD+"/confirmar/"+cart["version"], 409, headers=users[i])
            assert not request("GET", ORD+"/historial", headers=users[i])
            cart = request("DELETE", CART+"/items/"+SKU, headers=users[i])
            request("POST", ORD+"/confirmar/"+cart["version"], headers=users[i])
            print("Rollback multilínea verificado: las siete bicicletas siguieron disponibles.")
    print(f"Última unidad: HTTP {statuses[0]} y {statuses[1]}. Una orden, un carrito vacío y uno conservado.")


if __name__ == "__main__":
    def compose(action):
        subprocess.run(["docker","compose","--profile","catalogo",action,"cache"], check=True)
    run(lambda: compose("stop"), lambda: compose("start"))
