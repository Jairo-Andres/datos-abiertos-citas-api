from datetime import date

from pydantic import BaseModel, ConfigDict


class HospitalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    tipo: str
    departamento: str
    municipio: str
    fuente_url: str
    historico: bool = False  # True si su fuente principal dejó de publicar antes de 2023 (Clicsalud)


class OportunidadOut(BaseModel):
    hospital: str
    tipo: str
    departamento: str
    municipio: str
    especialidad: str
    periodo: date
    granularidad: str
    definicion: str
    dias_espera: float
    citas: int | None
    historico: bool  # True si el registro viene de una fuente que terminó antes de 2023 (Clicsalud)
    aviso: str | None = None  # advertencia si el valor es inusual y no se pudo confirmar (docs/verificacion.md)


class Pagina(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[OportunidadOut]


class ResumenItem(BaseModel):
    grupo: dict[str, str | int]  # campos de agrupar_por con su valor, p. ej. {"municipio": "Neiva", "anio": 2024}; periodo en ISO
    tipo: str  # hospital, red, subred o ips: nunca se promedian juntos
    definicion: str
    granularidad: str
    dias_espera: float
    metodo: str  # "ponderado" (por citas) | "simple"
    registros: int
    registros_con_citas: int
    citas: int | None
    unidades: int
    mediana_unidades: float | None  # mediana entre unidades del promedio de cada una en el grupo
    historico: bool  # True si todos los registros del grupo vienen de fuentes que terminaron antes de 2023


class Resumen(BaseModel):
    agrupar_por: list[str]
    total: int
    limit: int
    offset: int
    items: list[ResumenItem]


class RankingItem(BaseModel):
    posicion: int
    hospital_id: int
    hospital: str
    tipo: str
    departamento: str
    municipio: str
    periodo: date
    dias_espera: float
    citas: int | None
    historico: bool
    aviso: str | None = None


class RankingGrupo(BaseModel):
    especialidad: str
    definicion: str
    granularidad: str
    unidades: int  # unidades con dato en la ventana de años; el ranking muestra hasta `limit`
    ranking: list[RankingItem]


class Ranking(BaseModel):
    desde_anio: int
    hasta_anio: int | None
    grupos: list[RankingGrupo]
