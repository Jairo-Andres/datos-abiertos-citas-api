"""Agregados sobre /oportunidad que respetan la comparabilidad: nunca mezclan definiciones de espera
(`solicitud` y `fecha_deseada`), granularidades (mes, trimestre, semestre) ni, en /resumen, tipos de unidad
(hospital, red, subred, ips) en un mismo número."""

from datetime import date
from statistics import median

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, extract, func, select
from sqlalchemy.orm import Session

from app.avisos import aviso
from app.db import get_session
from app.busqueda import contiene, igual
from app.historico import ANIO_CORTE, datasets_historicos
from app.models import Hospital, Oportunidad
from app.schemas import Ranking, RankingGrupo, RankingItem, Resumen, ResumenItem

router = APIRouter(tags=["análisis"])

# Uno o varios tipos separados por coma, p. ej. "hospital,red,subred" (todo menos las IPS de Clicsalud).
PATRON_TIPO = "^(hospital|subred|red|ips)(,(hospital|subred|red|ips))*$"
DESC_TIPO = "Uno o varios, separados por coma: hospital, red, subred, ips"


def lista_tipos(tipo: str | None) -> list[str]:
    return sorted({t for t in (tipo or "").split(",") if t})
PATRON_DEFINICION = "^(solicitud|fecha_deseada)$"
PATRON_GRANULARIDAD = "^(mes|trimestre|semestre)$"

ANIO = extract("year", Oportunidad.periodo)
CAMPOS_GRUPO = {
    "departamento": Hospital.departamento,
    "municipio": Hospital.municipio,
    "especialidad": Oportunidad.especialidad,
    "anio": ANIO,
    "periodo": Oportunidad.periodo,
    "tipo": Hospital.tipo,
}


def _valor_grupo(campo: str, valor):
    if campo == "anio":
        return int(valor)
    if campo == "periodo":
        return valor.isoformat() if isinstance(valor, date) else str(valor)
    return valor


def validar_anios(desde_anio: int | None, hasta_anio: int | None) -> None:
    if desde_anio is not None and hasta_anio is not None and desde_anio > hasta_anio:
        raise HTTPException(422, "desde_anio no puede ser mayor que hasta_anio")


def filtros_comunes(
    especialidad: str | None = None,
    depto: str | None = None,
    municipio: str | None = None,
    tipo: str | None = None,
    definicion: str | None = None,
    granularidad: str | None = None,
    desde_anio: int | None = None,
    hasta_anio: int | None = None,
) -> list:
    filtros = []
    if especialidad:
        filtros.append(contiene(Oportunidad.especialidad, especialidad))
    if depto:
        filtros.append(igual(Hospital.departamento, depto))
    if municipio:
        filtros.append(igual(Hospital.municipio, municipio))
    if tipo:
        filtros.append(Hospital.tipo.in_(lista_tipos(tipo)))
    if definicion:
        filtros.append(Oportunidad.definicion == definicion)
    if granularidad:
        filtros.append(Oportunidad.granularidad == granularidad)
    # Rango por fechas (no por extract) para que use el índice de periodo.
    if desde_anio is not None:
        filtros.append(Oportunidad.periodo >= date(desde_anio, 1, 1))
    if hasta_anio is not None:
        filtros.append(Oportunidad.periodo < date(hasta_anio + 1, 1, 1))
    return filtros


@router.get("/resumen", response_model=Resumen)
def resumen(
    agrupar_por: str = Query(
        "municipio,especialidad,anio",
        description="Campos separados por coma: departamento, municipio, especialidad, anio, periodo, tipo. "
                    "Siempre se agrupa además por tipo, definicion y granularidad.",
    ),
    especialidad: str | None = Query(None, description="Coincidencia parcial, p. ej. 'odonto'"),
    depto: str | None = Query(None, description="Departamento exacto, sin importar mayúsculas ni tildes"),
    municipio: str | None = Query(None, description="Municipio exacto, sin importar mayúsculas ni tildes"),
    tipo: str | None = Query(None, pattern=PATRON_TIPO, description=DESC_TIPO),
    definicion: str | None = Query(None, pattern=PATRON_DEFINICION),
    granularidad: str | None = Query(None, pattern=PATRON_GRANULARIDAD),
    desde_anio: int | None = Query(None, ge=2000, le=2100, description="Desde este año, inclusive"),
    hasta_anio: int | None = Query(None, ge=2000, le=2100, description="Hasta este año, inclusive"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    """Promedio de días de espera por grupo. Ponderado por citas cuando todos los registros del grupo
    traen citas; promedio simple si no (por ejemplo, Bogotá no publica citas). `metodo` dice cuál se usó.
    `mediana_unidades` es la mediana entre unidades: primero el promedio simple de cada unidad en el grupo,
    luego la mediana de esos valores (con agrupar_por=periodo, cada unidad aporta un solo dato)."""
    campos = [c.strip() for c in agrupar_por.split(",") if c.strip()]
    invalidos = [c for c in campos if c not in CAMPOS_GRUPO]
    if not campos or invalidos or len(set(campos)) != len(campos):
        raise HTTPException(422, f"agrupar_por admite, sin repetir: {', '.join(CAMPOS_GRUPO)}")
    validar_anios(desde_anio, hasta_anio)
    historicos = datasets_historicos(session)
    es_historico = case((Oportunidad.dataset_id.in_(sorted(historicos)), 1), else_=0) if historicos else 0

    filtros = filtros_comunes(especialidad, depto, municipio, tipo, definicion, granularidad, desde_anio, hasta_anio)
    claves = [CAMPOS_GRUPO[c].label(c) for c in campos]
    # El tipo va siempre: una red o una subred agrupa varias sedes y Clicsalud es lo que reportó cada IPS.
    tipo_col = Hospital.tipo.label("tipo_unidad")
    grupo = [*claves, tipo_col, Oportunidad.definicion, Oportunidad.granularidad]
    consulta = (
        select(
            *grupo,
            func.count(Oportunidad.id).label("registros"),
            func.count(Oportunidad.citas).label("registros_con_citas"),
            func.sum(Oportunidad.citas).label("citas"),
            func.sum(Oportunidad.dias_espera * Oportunidad.citas).label("dias_por_citas"),
            func.avg(Oportunidad.dias_espera).label("promedio_simple"),
            func.count(Oportunidad.hospital_id.distinct()).label("unidades"),
            func.min(es_historico).label("historico"),
        )
        .join(Hospital)
        .where(*filtros)
        .group_by(*grupo)
    )
    total = session.scalar(select(func.count()).select_from(consulta.subquery()))
    filas = session.execute(consulta.order_by(*grupo).limit(limit).offset(offset)).all()

    # Mediana entre unidades. Se calcula en Python (igual en Postgres y SQLite) solo para los grupos de
    # esta página: se acotan las filas a los valores del primer campo de agrupación que aparecen en ella.
    medianas: dict[tuple, list[float]] = {}
    if filas:
        por_unidad = select(*grupo, func.avg(Oportunidad.dias_espera).label("v")).join(Hospital).where(*filtros)
        valores = {getattr(f, campos[0]) for f in filas}
        if None not in valores:
            por_unidad = por_unidad.where(CAMPOS_GRUPO[campos[0]].in_(sorted(valores)))
        for f in session.execute(por_unidad.group_by(*grupo, Oportunidad.hospital_id)).all():
            clave = tuple(f[: len(grupo)])
            medianas.setdefault(clave, []).append(f.v)

    items = []
    for f in filas:
        ponderado = f.registros_con_citas == f.registros and (f.citas or 0) > 0
        dias = f.dias_por_citas / f.citas if ponderado else f.promedio_simple
        items.append(ResumenItem(
            grupo={c: _valor_grupo(c, getattr(f, c)) for c in campos},
            tipo=f.tipo_unidad,
            definicion=f.definicion,
            granularidad=f.granularidad,
            dias_espera=round(float(dias), 2),
            metodo="ponderado" if ponderado else "simple",
            registros=f.registros,
            registros_con_citas=f.registros_con_citas,
            citas=None if f.citas is None else int(f.citas),
            unidades=f.unidades,
            mediana_unidades=_mediana(medianas.get(tuple(f[: len(grupo)]))),
            historico=bool(f.historico),
        ))
    return Resumen(agrupar_por=campos, total=total, limit=limit, offset=offset, items=items)


def _mediana(valores: list[float] | None) -> float | None:
    return round(float(median(valores)), 2) if valores else None


@router.get("/ranking", response_model=Ranking)
def ranking(
    especialidad: str | None = Query(None, description="Coincidencia parcial, p. ej. 'pedia'"),
    tipo: str | None = Query(None, pattern=PATRON_TIPO, description=DESC_TIPO),
    depto: str | None = Query(None, description="Departamento exacto, sin importar mayúsculas ni tildes"),
    definicion: str | None = Query(None, pattern=PATRON_DEFINICION),
    granularidad: str | None = Query(None, pattern=PATRON_GRANULARIDAD),
    desde_anio: int | None = Query(
        None, ge=2000, le=2100,
        description=f"Primer año a considerar. Por defecto, {ANIO_CORTE}: desde ahí los datos no son históricos.",
    ),
    hasta_anio: int | None = Query(None, ge=2000, le=2100, description="Último año a considerar, inclusive"),
    limit: int = Query(10, ge=1, le=100, description="Unidades por grupo"),
    session: Session = Depends(get_session),
):
    """Unidades con más días de espera, por especialidad, definición y granularidad. De cada unidad se
    toma su periodo más reciente dentro de la ventana de años; el campo `periodo` dice cuál fue."""
    desde = desde_anio if desde_anio is not None else ANIO_CORTE
    hasta = hasta_anio
    if desde_anio is None and hasta is not None and hasta < desde:
        desde = hasta - 2  # p. ej. hasta_anio=2021 sin desde_anio: los 3 años que terminan en 2021
    validar_anios(desde, hasta)
    filtros = filtros_comunes(especialidad, depto, None, tipo, definicion, granularidad, desde, hasta)
    serie = (Oportunidad.especialidad, Oportunidad.definicion, Oportunidad.granularidad)

    # 1) El registro más reciente de cada unidad en cada serie comparable.
    recientes = (
        select(
            Oportunidad.hospital_id, *serie, Oportunidad.periodo, Oportunidad.dias_espera, Oportunidad.citas,
            Oportunidad.dataset_id,
            func.row_number().over(partition_by=(Oportunidad.hospital_id, *serie),
                                   order_by=Oportunidad.periodo.desc()).label("rn"),
        )
        .join(Hospital)
        .where(*filtros)
        .subquery()
    )
    # 2) Posición de cada unidad dentro de su serie, de mayor a menor espera.
    r = recientes.c
    orden = (
        select(
            r.hospital_id, r.especialidad, r.definicion, r.granularidad, r.periodo, r.dias_espera, r.citas,
            r.dataset_id,
            func.row_number().over(partition_by=(r.especialidad, r.definicion, r.granularidad),
                                   order_by=(r.dias_espera.desc(), r.hospital_id)).label("posicion"),
            func.count().over(partition_by=(r.especialidad, r.definicion, r.granularidad)).label("unidades"),
        )
        .where(r.rn == 1)
        .subquery()
    )
    o = orden.c
    filas = session.execute(
        select(o, Hospital.nombre, Hospital.tipo, Hospital.departamento, Hospital.municipio)
        .join(Hospital, Hospital.id == o.hospital_id)
        .where(o.posicion <= limit)
        .order_by(o.especialidad, o.definicion, o.granularidad, o.posicion)
    ).all()

    historicos = datasets_historicos(session)
    grupos: dict[tuple, RankingGrupo] = {}
    for f in filas:
        clave = (f.especialidad, f.definicion, f.granularidad)
        if clave not in grupos:
            grupos[clave] = RankingGrupo(especialidad=f.especialidad, definicion=f.definicion,
                                         granularidad=f.granularidad, unidades=f.unidades, ranking=[])
        grupos[clave].ranking.append(RankingItem(
            posicion=f.posicion, hospital_id=f.hospital_id, hospital=f.nombre, tipo=f.tipo,
            departamento=f.departamento, municipio=f.municipio, periodo=f.periodo,
            dias_espera=f.dias_espera, citas=f.citas, historico=f.dataset_id in historicos,
            aviso=aviso(f.dataset_id, f.especialidad, f.periodo),
        ))
    return Ranking(desde_anio=desde, hasta_anio=hasta, grupos=list(grupos.values()))
