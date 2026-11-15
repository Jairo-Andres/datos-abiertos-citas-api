"""Fuentes históricas: las que dejaron de publicar antes de ANIO_CORTE (hoy, Clicsalud, que termina en 2021-T3).

Se calcula con los datos, no a mano: un dataset es histórico si su periodo más reciente es anterior al
1 de enero de ANIO_CORTE. Así no hace falta columna nueva y, si una fuente deja de publicar, se marca sola.
El resultado se guarda unos minutos en memoria porque solo cambia cuando corre el ETL (una vez por semana).
"""

import time
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Oportunidad

ANIO_CORTE = 2023
TTL_S = 600
_cache: dict[str, object] = {"hasta": 0.0, "datasets": frozenset()}


def datasets_historicos(session: Session) -> frozenset[str]:
    if time.monotonic() < _cache["hasta"]:
        return _cache["datasets"]
    datasets = frozenset(session.scalars(
        select(Oportunidad.dataset_id)
        .where(Oportunidad.dataset_id.is_not(None))
        .group_by(Oportunidad.dataset_id)
        .having(func.max(Oportunidad.periodo) < date(ANIO_CORTE, 1, 1))
    ))
    _cache.update(hasta=time.monotonic() + TTL_S, datasets=datasets)
    return datasets


def limpiar_cache() -> None:
    _cache.update(hasta=0.0, datasets=frozenset())
