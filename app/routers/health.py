from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import APP_VERSION
from app.db import get_session
from app.models import CargaETL, Hospital, Oportunidad
from app.observability import latencias

router = APIRouter(tags=["estado"])


@router.get("/vivo")
def vivo():
    """Solo dice que el proceso responde. Es el health check de Render: con /health, una caída de la base
    haría que Render reiniciara la API sin arreglar nada."""
    return {"status": "ok", "version": APP_VERSION}


@router.get("/health", responses={503: {"description": "La base de datos no responde"}})
def health(respuesta: Response, session: Session = Depends(get_session)):
    """Estado de la API y de la base: 200 si todo está bien, 503 si la base no responde."""
    try:
        session.execute(text("SELECT 1"))
        db = "ok"
    except Exception:
        db = "error"
        respuesta.status_code = 503
    return {"status": "ok" if db == "ok" else "degradado", "db": db, "version": APP_VERSION}


@router.get("/estado")
def estado(session: Session = Depends(get_session)):
    """Datos para el panel de estado: última carga del ETL, volumen y latencias."""
    ultima = session.scalars(select(CargaETL).order_by(CargaETL.ejecutada_en.desc(), CargaETL.id.desc()).limit(1)).first()
    return {
        "hospitales": session.scalar(select(func.count(Hospital.id))),
        "unidades_por_tipo": dict(session.execute(select(Hospital.tipo, func.count(Hospital.id)).group_by(Hospital.tipo)).all()),
        "registros": session.scalar(select(func.count(Oportunidad.id))),
        "ultima_carga_etl": None if ultima is None else {
            "fecha": ultima.ejecutada_en,
            "filas": ultima.filas,
            "datasets_ok": ultima.datasets_ok,
            "datasets_error": ultima.datasets_error,
            "fuentes_con_error": [{"dataset_id": f.dataset_id, "unidad": f.unidad} for f in ultima.fallos],
        },
        "metricas": latencias.resumen(),
    }
