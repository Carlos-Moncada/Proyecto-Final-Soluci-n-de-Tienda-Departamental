import argparse
from datetime import datetime, timezone
from importlib import import_module
import json
from laboratorio.registro import Registro


def ejecutar(servicio):
    registro = Registro(servicio)
    try:
        registro.llamar("GET", "/health")
        import_module("laboratorio." + servicio).ejecutar(registro)
        registro.datos["fin_utc"] = datetime.now(timezone.utc).isoformat()
        registro.datos["resultado"] = "aprobado"
        return registro.datos
    finally:
        registro.api.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("servicio", choices=["catalogo", "carrito", "ordenes"])
    args = parser.parse_args()
    print(json.dumps(ejecutar(args.servicio), indent=2, ensure_ascii=True))
