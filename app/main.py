from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.config import APP_VERSION
from app.db import Base, activar_rls, engine, preparar_schema
from app.observability import LatenciaMiddleware, configurar_logs
from app.proteccion import ProteccionMiddleware
from app.routers import analisis, datos, health

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    preparar_schema(engine)
    Base.metadata.create_all(engine)
    activar_rls(engine, Base.metadata.sorted_tables)
    yield


app = FastAPI(
    title="API de oportunidad de citas · datos abiertos Colombia",
    description="Días de espera para citas médicas en hospitales públicos de Colombia, unificados desde datos.gov.co.",
    version=APP_VERSION,
    lifespan=lifespan,
)
# El último en agregarse es el de más afuera: así un 429 también queda en las métricas y lleva CORS.
app.add_middleware(ProteccionMiddleware)
app.add_middleware(LatenciaMiddleware, logger=configurar_logs())
# Solo lectura y datos públicos: se permite cualquier origen para que el dashboard la consuma.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])
app.include_router(health.router)
app.include_router(datos.router)
app.include_router(analisis.router)


@app.get("/", include_in_schema=False)
def landing():
    return FileResponse(STATIC / "index.html")


@app.get("/compartir.jpg", include_in_schema=False)
def imagen_compartir():
    """Vista previa del enlace en LinkedIn, WhatsApp y otras redes (og:image)."""
    return FileResponse(STATIC / "compartir.jpg")
