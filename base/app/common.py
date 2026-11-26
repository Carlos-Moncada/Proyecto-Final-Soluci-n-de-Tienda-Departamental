import os
import secrets
from fastapi import Depends, FastAPI, HTTPException, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.responses import JSONResponse
import httpx
import redis
import pymongo
import psycopg


def application(name):
    api = FastAPI(title=f"La Liver Poolga · {name}", root_path=os.getenv("ROOT_PATH", ""))

    async def unavailable(request, exc):
        return JSONResponse({"detail": "Dependencia temporalmente fuera de servicio"}, status_code=503)

    for error in (redis.RedisError, pymongo.errors.ConnectionFailure, psycopg.OperationalError,
                  psycopg.errors.QueryCanceled, httpx.RequestError):
        api.add_exception_handler(error, unavailable)
    return api


def redis_client():
    return redis.Redis.from_url(os.environ["REDIS_URL"], decode_responses=True,
                                socket_connect_timeout=1, socket_timeout=2)


def check(value, setting):
    if not secrets.compare_digest((value or "").encode(), os.environ[setting].encode()):
        raise HTTPException(403, "Acceso denegado")


def internal(x_internal_token: str = Header(default="")):
    check(x_internal_token, "INTERNAL_TOKEN")


def bearer(credentials: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False))):
    if not credentials:
        raise HTTPException(401, "Se requiere un token de sesión")
    return "Bearer " + credentials.credentials


def remote(method, base, path, **kwargs):
    response = httpx.request(method, os.environ[base] + path, timeout=3, **kwargs)
    if response.status_code >= 500:
        raise HTTPException(503, "Dependencia temporalmente fuera de servicio")
    if response.is_error:
        raise HTTPException(response.status_code, response.json().get("detail", "Solicitud rechazada"))
    return response.json()
