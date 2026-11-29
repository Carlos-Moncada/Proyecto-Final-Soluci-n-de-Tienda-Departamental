"""Arrancar, probar y detener un servicio de la copia de Entrega 2."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

RAIZ = Path(__file__).resolve().parent
PUERTOS = {"catalogo":18101, "carrito":18102, "ordenes":18103}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("accion", choices=["iniciar", "evidencia", "detener"])
    parser.add_argument("servicio", choices=PUERTOS)
    args = parser.parse_args()
    servicio = args.servicio
    if not (RAIZ/".env").exists():
        subprocess.run([sys.executable, "base/tools/configure.py"], cwd=RAIZ, check=True)
    compose = ["docker", "compose", "--project-name", "poolga-e2-"+servicio,
               "--env-file", ".env", "--file", "compose.yaml"]
    def docker(*params, capture=False):
        return subprocess.run([*compose, *params], cwd=RAIZ, check=True,
                              capture_output=capture, encoding="utf-8")

    if args.accion == "iniciar":
        docker("up","--build","--detach","--wait","--wait-timeout","180",servicio)
        docker("ps")
        print(f"Swagger: http://127.0.0.1:{PUERTOS[servicio]}/docs")
    elif args.accion == "evidencia":
        activos = docker("ps", "--services", "--status", "running", capture=True).stdout.splitlines()
        if set(activos).intersection(PUERTOS) != {servicio}:
            raise RuntimeError(f"API activas inesperadas en este proyecto Compose: {activos}")
        result = docker("exec","-T",servicio,"python","-m","laboratorio.probar",servicio,capture=True)
        informe = json.loads(result.stdout)
        informe["aislamiento"] = {"proyecto":"poolga-e2-"+servicio, "contenedores_activos":activos, "docker":True}
        carpeta = RAIZ/"capturas"
        carpeta.mkdir(exist_ok=True)
        marca = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        salida = carpeta/(servicio+"-"+marca+".json")
        salida.write_text(json.dumps(informe, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
        print(f"Evidencia aprobada: {salida}")
    else:
        docker("down", "--volumes")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        if error.stderr:
            print(error.stderr, file=sys.stderr)
        sys.exit(error.returncode)
