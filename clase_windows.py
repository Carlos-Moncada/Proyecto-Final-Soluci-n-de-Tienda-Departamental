"""Ensayo interactivo de una API en Windows x64 con motores locales."""
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import URLError
from urllib.request import urlopen
import zipfile

LAB = Path(__file__).resolve().parent
BASE = LAB / "base"
BIN = LAB.parent / ".local" / "clase"
PORTS = {"catalogo": 18101, "carrito": 18102, "ordenes": 18103}
APOYO = "http://127.0.0.1:18190"
POSTGRES = BIN / "postgres" / "bin"
DEPS = {
    "postgres": ("https://repo.maven.apache.org/maven2/io/zonky/test/postgres/"
                 "embedded-postgres-binaries-windows-amd64/16.4.0/"
                 "embedded-postgres-binaries-windows-amd64-16.4.0.jar",
                 "5748a1b03f3771cd7a6d8aa624975e2777f62525694bf63af9640deaa48cc87a"),
    "redis": ("https://github.com/redis-windows/redis-windows/releases/download/8.10.3/"
              "Redis-8.10.3-Windows-x64-msys2.zip",
              "af16df340525b431e9ec8dabfd625d5e7a233f82805b5418819904ea909c447f"),
}


def preparar():
    BIN.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "--target", BIN/"libs",
                    "-r", BASE/"requirements.txt"], check=True)
    for nombre, (url, sha) in DEPS.items():
        archivo = BIN / (nombre + ".zip")
        if not archivo.exists() or hashlib.sha256(archivo.read_bytes()).hexdigest() != sha:
            subprocess.run(["curl.exe", "-fLSs", url, "-o", archivo], check=True)
        if hashlib.sha256(archivo.read_bytes()).hexdigest() != sha:
            raise RuntimeError("Descarga incompleta: " + nombre)
        with zipfile.ZipFile(archivo) as z:
            z.extractall(BIN/nombre)
    subprocess.run(["tar.exe","-xf", BIN/"postgres/postgres-windows-x86_64.txz",
                    "-C", BIN/"postgres"], check=True)
    print("Dependencias listas. El catálogo también requiere MongoDB Server instalado.")


def ocupado(port):
    with socket.socket() as s:
        s.settimeout(.25)
        return s.connect_ex(("127.0.0.1", port)) == 0


def lanzar(stack, folder, name, args):
    path = folder / (name + ".log")
    stream = stack.enter_context(path.open("wb"))
    process = subprocess.Popen([str(x) for x in args], cwd=BASE, stdout=stream, stderr=stream,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    def terminar():
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=15)
    stack.callback(terminar)
    return process, path


def esperar(proceso, listo):
    p, log = proceso
    deadline = time.monotonic() + 60
    while p.poll() is None and time.monotonic() < deadline:
        if listo():
            return
        time.sleep(.25)
    raise RuntimeError("Fallo de inicio: " + log.read_text("utf8", errors="replace")[-1800:])


def http_listo(url):
    try:
        with urlopen(url, timeout=2) as resp:
            return resp.status == 200
    except (URLError, TimeoutError):
        return False


def motores(svc, stack, tmp):
    if svc in ("catalogo", "carrito"):
        redis = next((BIN/"redis").rglob("redis-server.exe"), None)
        if not redis:
            raise RuntimeError("Falta Redis. Ejecuta clase.cmd preparar.")
        db = lanzar(stack,tmp,"redis",[redis,"--bind","127.0.0.1","--port","18191",
                                      "--save","","--appendonly","no"])
        esperar(db, lambda: ocupado(18191))
        os.environ["REDIS_URL"] = "redis://127.0.0.1:18191"
    if svc == "catalogo":
        carpeta = Path(os.environ["ProgramFiles"])/"MongoDB/Server"
        mongo = next(iter(sorted(carpeta.glob("*/bin/mongod.exe"), reverse=True)), None)
        if not mongo:
            raise RuntimeError("Se requiere MongoDB Server en Program Files/MongoDB/Server.")
        data = tmp/"mongo"
        data.mkdir()
        db = lanzar(stack,tmp,"mongo",[mongo,"--bind_ip","127.0.0.1","--port","27139",
                                       "--dbpath",data,"--wiredTigerCacheSizeGB","0.25"])
        esperar(db, lambda: ocupado(27139))
        os.environ["MONGO_URL"] = "mongodb://127.0.0.1:27139"
    if svc == "ordenes":
        import psycopg
        data = tmp/"pg"
        clave = secrets.token_hex(24)
        pwfile = tmp/"clave"
        pwfile.write_text(clave+"\n", encoding="ascii")
        try:
            subprocess.run([POSTGRES/"initdb.exe","-D",data,"-U","tienda","-A","scram-sha-256",
                            "--pwfile",pwfile,"--encoding=UTF8","--locale=C","--no-sync"],
                           stdout=subprocess.DEVNULL,check=True)
        finally:
            pwfile.unlink(missing_ok=True)
        url = f"postgresql://tienda:{clave}@127.0.0.1:55439/postgres"
        os.environ["DATABASE_URL"] = url
        db = lanzar(stack,tmp,"postgres",[POSTGRES/"postgres.exe","-D",data,"-h","127.0.0.1","-p","55439"])
        def ping():
            try:
                with psycopg.connect(url, connect_timeout=2) as conn:
                    return conn.execute("SELECT 1").fetchone() == (1,)
            except psycopg.OperationalError:
                return False
        esperar(db, ping)
        stack.callback(lambda: subprocess.run([POSTGRES/"pg_ctl.exe","-D",data,"stop","-m","fast"],
                                              stdout=subprocess.DEVNULL,check=False))


def ensayar(svc, cerrar):
    libs = BIN/"libs"
    if not libs.is_dir():
        raise RuntimeError("Faltan dependencias. Ejecuta clase.cmd preparar.")
    sys.path.insert(0,str(libs))
    from laboratorio.probar import ejecutar
    puertos = list(PORTS.values()) + [18190]
    puertos += [55439] if svc == "ordenes" else [18191]
    if svc == "catalogo":
        puertos.append(27139)
    for port in puertos:
        if ocupado(port):
            raise RuntimeError(f"Puerto {port} ocupado. Cierra la demo anterior y vuelve a intentar.")
    url = f"http://127.0.0.1:{PORTS[svc]}"
    os.environ.update(PYTHONPATH=os.pathsep.join(map(str,[libs,BASE,LAB])), API_URL=url,
                      APOYO_URL=APOYO, CATALOGO_URL=APOYO, CARRITO_URL=APOYO, ROOT_PATH="",
                      ADMIN_TOKEN=secrets.token_hex(32), INTERNAL_TOKEN=secrets.token_hex(32))
    with TemporaryDirectory(prefix="poolga-clase-") as folder, ExitStack() as stack:
        tmp = Path(folder)
        motores(svc,stack,tmp)
        for modulo, port, ruta in [("laboratorio.apoyo",18190,"/openapi.json"),
                                   ("app."+svc,PORTS[svc],"/health")]:
            p = lanzar(stack,tmp,modulo,[sys.executable,"-m","uvicorn",modulo+":api","--host","127.0.0.1",
                                         "--port",port])
            esperar(p, lambda: http_listo(f"http://127.0.0.1:{port}"+ruta))
        datos = ejecutar(svc)
        activos = {n:ocupado(p) for n,p in PORTS.items()}
        if activos != {n:n==svc for n in PORTS}:
            raise RuntimeError(f"Aislamiento inesperado: {activos}")
        datos["aislamiento"] = {"docker":False,"puertos_api_escuchando":activos,"apoyo_http":APOYO}
        datos["sha256_modulo"] = hashlib.sha256((BASE/"app"/(svc+".py")).read_bytes()).hexdigest()
        salida = LAB/"capturas"
        salida.mkdir(exist_ok=True)
        marca = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        archivo = salida / f"{svc}-{marca}.json"
        archivo.write_text(json.dumps(datos,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        print(f"APROBADO | {svc} | {len(datos['http'])} peticiones | {url}/docs")
        for paso in datos["http"]:
            print(paso["metodo"], paso["ruta"], paso["estado"], paso.get("x_cache",""))
        print(json.dumps(datos["almacenamiento"],ensure_ascii=False,indent=2))
        print("Evidencia:", archivo)
        if not cerrar:
            input("API activa para pruebas manuales. Pulsa Enter aqui para apagarla: ")
    print("Laboratorio detenido. La captura se conserva.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("accion",choices=["preparar",*PORTS])
    parser.add_argument("--cerrar",action="store_true",help="Apagar al terminar las comprobaciones")
    args = parser.parse_args()
    if args.accion == "preparar":
        preparar()
    else:
        ensayar(args.accion,args.cerrar)
