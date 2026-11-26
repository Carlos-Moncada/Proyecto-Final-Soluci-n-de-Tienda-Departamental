"""Captura HTTP y comprobaciones de almacenamiento del servicio bajo prueba."""
from datetime import datetime, timezone
from importlib.metadata import version
import os
import platform
import httpx


class Registro:
    def __init__(self, servicio):
        self.api = httpx.Client(base_url=os.getenv("API_URL", "http://127.0.0.1:8000"),
                                timeout=6, trust_env=False)
        self.datos = {"servicio": servicio, "inicio_utc": datetime.now(timezone.utc).isoformat(),
                      "plataforma": platform.system(), "python": platform.python_version(),
                      "fastapi": version("fastapi"), "sku": "CAM-POLO-M",
                      "api_activa": "app." + servicio, "vecinos": "doble HTTP laboratorio.apoyo",
                      "http": [], "almacenamiento": {}}

    def escenario(self):
        url = os.environ["APOYO_URL"] + "/escenarios"
        r = httpx.post(url, timeout=4, trust_env=False)
        r.raise_for_status()
        return r.json()

    def llamar(self, metodo, ruta, codigo=200, **opciones):
        r = self.api.request(metodo, ruta, **opciones)
        body = r.json()
        resumen = body
        if isinstance(body, dict) and "token" in body:
            resumen = dict(body, token="[omitido]")
        dato = {"metodo": metodo, "ruta": str(r.url.raw_path, "ascii"), "estado": r.status_code,
                "respuesta": resumen}
        if "json" in opciones:
            dato["enviado"] = opciones["json"]
        if "X-Cache" in r.headers:
            dato["x_cache"] = r.headers["X-Cache"]
        self.datos["http"].append(dato)
        if r.status_code != codigo:
            raise RuntimeError(f"{metodo} {ruta}: esperado {codigo}, recibido {r.status_code}: {resumen}")
        return body


def comprobar(condicion, mensaje):
    if not condicion:
        raise AssertionError(mensaje)
