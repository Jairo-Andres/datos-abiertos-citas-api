"""Mantiene despierta la base y avisa si algo está caído. Lo corre a diario .github/workflows/keepalive.yml.

1. Consulta la base de DATABASE_URL (SELECT 1 y la última carga del ETL). Supabase pausa los proyectos
   gratis tras unos 7 días sin actividad; una consulta diaria cuenta como actividad.
2. Si la última carga del ETL tiene más de MAX_DIAS_ETL días, falla: el ETL semanal no corrió o falló.
3. Si se pasa --api, pide /health a la API (Render puede tardar ~1 min en despertar).

Sale con 0 si todo está bien y con 1 si algo falló, para que GitHub Actions envíe el correo de fallo.
"""

import argparse
import json
import logging
import sys
import time
from datetime import datetime, timezone

import requests
from sqlalchemy import text

from app.db import engine
from app.observability import JsonFormatter

MAX_DIAS_ETL = 8
log = logging.getLogger("keepalive")


def revisar_base(max_dias: int = MAX_DIAS_ETL, ahora: datetime | None = None) -> list[str]:
    problemas = []
    with engine.connect() as con:
        con.execute(text("SELECT 1"))
        ultima = con.execute(text("SELECT max(ejecutada_en) FROM cargas_etl")).scalar()
    if ultima is None:
        return ["no hay cargas del ETL registradas"]
    if isinstance(ultima, str):  # SQLite devuelve texto
        ultima = datetime.fromisoformat(ultima)
    if ultima.tzinfo is None:
        ultima = ultima.replace(tzinfo=timezone.utc)
    dias = ((ahora or datetime.now(timezone.utc)) - ultima).total_seconds() / 86400
    log.info("base ok", extra={"extra_campos": {"ultima_carga_etl": ultima.isoformat(), "dias": round(dias, 1)}})
    if dias > max_dias:
        problemas.append(f"la última carga del ETL tiene {dias:.1f} días (máximo {max_dias})")
    return problemas


def revisar_api(url: str, intentos: int = 4, espera_s: float = 30) -> list[str]:
    """Pide /health. Distingue la API caída de la plataforma (Render/Cloudflare) respondiendo por ella:
    un 5xx/429 en HTML sin cabecera x-render-origin-server nunca llegó al contenedor."""
    ultimo = "sin respuesta"
    for intento in range(1, intentos + 1):
        try:
            r = requests.get(url.rstrip("/") + "/health", timeout=90)
            de_la_app = "x-render-origin-server" in r.headers or "json" in r.headers.get("content-type", "")
            ultimo = f"HTTP {r.status_code}" + ("" if de_la_app else " desde Render/Cloudflare, no desde la API")
            try:
                cuerpo = r.json()
            except (json.JSONDecodeError, ValueError):
                cuerpo = None
            log.info("api", extra={"extra_campos": {"intento": intento, "http": r.status_code,
                                                    "de_la_app": de_la_app, "health": cuerpo}})
            if r.ok and isinstance(cuerpo, dict) and cuerpo.get("db") == "ok":
                return []
        except requests.RequestException as e:
            ultimo = repr(e)
            log.warning("api sin respuesta", extra={"extra_campos": {"intento": intento, "error": ultimo}})
        if intento < intentos:
            time.sleep(espera_s * intento)
    pista = " (revisa https://status.render.com: puede ser una caída del plan gratis)" if "Render" in ultimo else ""
    return [f"{url}/health no respondió bien tras {intentos} intentos; último: {ultimo}{pista}"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", help="URL base de la API para pedir /health, p. ej. https://...onrender.com")
    parser.add_argument("--max-dias-etl", type=int, default=MAX_DIAS_ETL)
    args = parser.parse_args(argv)
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    log.handlers = [handler]
    log.setLevel(logging.INFO)
    log.propagate = False

    try:
        problemas = revisar_base(args.max_dias_etl)
    except Exception as e:
        problemas = [f"la base no respondió: {e!r} (¿Supabase pausado?)"]
    if args.api:
        problemas += revisar_api(args.api)
    for p in problemas:
        log.error("problema", extra={"extra_campos": {"detalle": p}})
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main())
