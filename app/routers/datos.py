from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.avisos import aviso
from app.busqueda import igual
from app.db import get_session
from app.historico import datasets_historicos
from app.models import Hospital, Oportunidad
from app.routers.analisis import DESC_TIPO, PATRON_TIPO, filtros_comunes, lista_tipos, validar_anios
from app.schemas import HospitalOut, OportunidadOut, Pagina

router = APIRouter(tags=["datos"])


@router.get("/hospitales", response_model=list[HospitalOut])
def hospitales(
    depto: str | None = Query(None, description="Departamento, sin importar mayúsculas ni tildes"),
    municipio: str | None = Query(None, description="Municipio, sin importar mayúsculas ni tildes"),
    tipo: str | None = Query(None, pattern=PATRON_TIPO, description=DESC_TIPO),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    consulta = select(Hospital).order_by(Hospital.nombre).limit(limit).offset(offset)
    if depto:
        consulta = consulta.where(igual(Hospital.departamento, depto))
    if municipio:
        consulta = consulta.where(igual(Hospital.municipio, municipio))
    if tipo:
        consulta = consulta.where(Hospital.tipo.in_(lista_tipos(tipo)))
    historicos = datasets_historicos(session)
    return [
        HospitalOut.model_validate(h).model_copy(update={"historico": h.dataset_id in historicos})
        for h in session.scalars(consulta)
    ]


@router.get("/especialidades", response_model=list[str])
def especialidades(session: Session = Depends(get_session)):
    return session.scalars(select(Oportunidad.especialidad).distinct().order_by(Oportunidad.especialidad)).all()


@router.get("/oportunidad", response_model=Pagina)
def oportunidad(
    especialidad: str | None = Query(None, description="Coincidencia parcial, p. ej. 'gine'"),
    depto: str | None = Query(None, description="Departamento exacto, sin importar mayúsculas ni tildes"),
    municipio: str | None = Query(None, description="Municipio exacto, sin importar mayúsculas ni tildes"),
    tipo: str | None = Query(None, pattern=PATRON_TIPO, description=DESC_TIPO),
    hospital_id: int | None = None,
    definicion: str | None = Query(None, pattern="^(solicitud|fecha_deseada)$"),
    desde_anio: int | None = Query(None, ge=2000, le=2100, description="Desde este año, inclusive"),
    hasta_anio: int | None = Query(None, ge=2000, le=2100, description="Hasta este año, inclusive"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    validar_anios(desde_anio, hasta_anio)
    filtros = filtros_comunes(especialidad, depto, municipio, tipo, definicion, None, desde_anio, hasta_anio)
    if hospital_id is not None:
        filtros.append(Hospital.id == hospital_id)

    base = select(Oportunidad, Hospital).join(Hospital).where(*filtros)
    total = session.scalar(select(func.count()).select_from(base.subquery()))
    filas = session.execute(
        base.order_by(Oportunidad.periodo.desc(), Hospital.nombre, Oportunidad.especialidad).limit(limit).offset(offset)
    ).all()
    historicos = datasets_historicos(session)
    items = [
        OportunidadOut(
            hospital=h.nombre,
            tipo=h.tipo,
            departamento=h.departamento,
            municipio=h.municipio,
            especialidad=o.especialidad,
            periodo=o.periodo,
            granularidad=o.granularidad,
            definicion=o.definicion,
            dias_espera=o.dias_espera,
            citas=o.citas,
            historico=o.dataset_id in historicos,
            aviso=aviso(o.dataset_id, o.especialidad, o.periodo),
        )
        for o, h in filas
    ]
    return Pagina(total=total, limit=limit, offset=offset, items=items)
