from pathlib import Path
import secrets

with Path(".env").open("x", encoding="ascii") as target:
    for key in ("POSTGRES_PASSWORD", "ADMIN_TOKEN", "INTERNAL_TOKEN"):
        target.write(f"{key}={secrets.token_hex(32)}\n")
