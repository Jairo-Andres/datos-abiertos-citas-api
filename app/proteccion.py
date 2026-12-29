"""Protege el plan gratis: caché en el navegador para los datos y un límite de peticiones por IP.

El límite vive en memoria (la API corre en un solo proceso) y usa ventanas de un minuto: al empezar
una nueva se olvidan las IP de la anterior, así que no crece ni guarda quién consultó.
"""

import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.config import LIMITE_POR_MINUTO

RUTAS_DATOS = frozenset({"/hospitales", "/especialidades", "/oportunidad", "/resumen", "/ranking"})
RUTAS_LIMITADAS = RUTAS_DATOS | {"/estado"}
# Los datos cambian una vez por semana: una hora de caché no muestra nada viejo que importe.
CACHE_DATOS = "public, max-age=3600"


def ip_cliente(request) -> str:
    """Render está detrás de Cloudflare: request.client es el proxy, no quien consulta."""
    reenviada = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return request.headers.get("cf-connecting-ip") or reenviada or (request.client.host if request.client else "?")


class Limitador:
    def __init__(self, maximo: int, reloj=time.monotonic):
        self.maximo = maximo
        self.reloj = reloj
        self.reiniciar()

    def reiniciar(self) -> None:
        self.ventana = None
        self.conteo: dict[str, int] = {}

    def espera(self, ip: str) -> int:
        """Cuenta la petición. Devuelve 0 si pasa o los segundos que faltan para volver a intentar."""
        ahora = self.reloj()
        ventana = int(ahora // 60)
        if ventana != self.ventana:
            self.ventana, self.conteo = ventana, {}
        self.conteo[ip] = self.conteo.get(ip, 0) + 1
        return 0 if self.conteo[ip] <= self.maximo else int(60 - ahora % 60) + 1


limitador = Limitador(LIMITE_POR_MINUTO)


class ProteccionMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        ruta = request.url.path
        if ruta in RUTAS_LIMITADAS:
            espera = limitador.espera(ip_cliente(request))
            if espera:
                return JSONResponse(
                    {"detail": f"Demasiadas peticiones: máximo {limitador.maximo} por minuto. Intenta en {espera} s."},
                    status_code=429,
                    headers={"Retry-After": str(espera), "Cache-Control": "no-store"},
                )
        respuesta = await call_next(request)
        if ruta in RUTAS_DATOS and respuesta.status_code == 200:
            respuesta.headers["Cache-Control"] = CACHE_DATOS
        elif ruta in {"/estado", "/health", "/vivo"}:
            respuesta.headers["Cache-Control"] = "no-store"
        return respuesta
