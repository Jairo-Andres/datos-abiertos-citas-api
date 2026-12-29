"""Campo historico y filtros desde_anio / hasta_anio."""

from datetime import date

import app.db as db
from app.models import Hospital, Oportunidad


def _agregar_clicsalud():
    """Una IPS de una fuente que termina en 2021 (histórica) en el mismo municipio que Hospital B."""
    with db.SessionLocal() as s:
        h = Hospital(nombre="IPS Clicsalud", tipo="ips", departamento="Huila", municipio="Neiva",
                     dataset_id="thui-g47e", fuente_url="u")
        s.add(h)
        s.flush()
        s.add_all([
            Oportunidad(hospital_id=h.id, especialidad="Ginecología", periodo=date(2020, 1, 1), granularidad="trimestre",
                        definicion="fecha_deseada", dias_espera=40, citas=10, dataset_id="thui-g47e"),
            Oportunidad(hospital_id=h.id, especialidad="Ginecología", periodo=date(2021, 7, 1), granularidad="trimestre",
                        definicion="fecha_deseada", dias_espera=30, citas=10, dataset_id="thui-g47e"),
        ])
        s.commit()


def test_oportunidad_marca_historico_sin_cambiar_resultados_por_defecto(client):
    _agregar_clicsalud()
    cuerpo = client.get("/oportunidad").json()
    assert cuerpo["total"] == 5  # 3 del fixture + 2 históricos: sin filtros no se oculta nada
    marcas = {(i["hospital"], i["periodo"]): i["historico"] for i in cuerpo["items"]}
    assert marcas[("IPS Clicsalud", "2021-07-01")] is True
    assert marcas[("Hospital A", "2024-01-01")] is False  # registros de fuentes vigentes no se marcan


def test_hospitales_marca_historico(client):
    _agregar_clicsalud()
    marcas = {h["nombre"]: h["historico"] for h in client.get("/hospitales").json()}
    assert marcas == {"Hospital A": False, "Hospital B": False, "IPS Clicsalud": True}


def test_oportunidad_filtra_por_anios(client):
    _agregar_clicsalud()
    assert client.get("/oportunidad", params={"desde_anio": 2023}).json()["total"] == 3
    hasta = client.get("/oportunidad", params={"hasta_anio": 2021}).json()
    assert hasta["total"] == 2 and all(i["historico"] for i in hasta["items"])
    assert client.get("/oportunidad", params={"desde_anio": 2021, "hasta_anio": 2021}).json()["total"] == 1
    assert client.get("/oportunidad", params={"desde_anio": 2024, "hasta_anio": 2020}).status_code == 422


def test_resumen_historico_y_anios(client):
    _agregar_clicsalud()
    items = client.get("/resumen", params={"agrupar_por": "municipio,anio", "municipio": "neiva"}).json()["items"]
    marcas = {i["grupo"]["anio"]: i["historico"] for i in items}
    assert marcas == {2020: True, 2021: True, 2024: False}
    reciente = client.get("/resumen", params={"agrupar_por": "municipio", "municipio": "neiva", "desde_anio": 2023}).json()
    assert reciente["total"] == 1 and reciente["items"][0]["dias_espera"] == 20
    # Sin filtro de años, la IPS (2020 y 2021) y el hospital (2024) van en grupos aparte: solo la IPS es histórica
    todo = client.get("/resumen", params={"agrupar_por": "municipio", "municipio": "neiva"}).json()["items"]
    assert {i["tipo"]: (i["historico"], i["registros"]) for i in todo} == {"ips": (True, 2), "hospital": (False, 1)}
    # Un grupo del mismo tipo con una fuente histórica y otra vigente no es histórico
    with db.SessionLocal() as s:
        h = s.query(Hospital).filter_by(nombre="IPS Clicsalud").one()
        s.add(Oportunidad(hospital_id=h.id, especialidad="Ginecología", periodo=date(2024, 1, 1), granularidad="trimestre",
                          definicion="fecha_deseada", dias_espera=20, citas=10, dataset_id="vigente"))
        s.commit()
    mixto = client.get("/resumen", params={"agrupar_por": "municipio", "municipio": "neiva", "tipo": "ips"}).json()["items"][0]
    assert mixto["historico"] is False and mixto["registros"] == 3
    assert client.get("/resumen", params={"desde_anio": 2025, "hasta_anio": 2024}).status_code == 422


def test_ranking_historico_y_hasta_anio(client):
    _agregar_clicsalud()
    g = client.get("/ranking", params={"especialidad": "gine", "definicion": "fecha_deseada",
                                       "desde_anio": 2016}).json()["grupos"][0]
    assert [(i["hospital"], i["dias_espera"], i["historico"]) for i in g["ranking"]] == [
        ("IPS Clicsalud", 30, True), ("Hospital B", 20, False)]
    viejo = client.get("/ranking", params={"especialidad": "gine", "hasta_anio": 2020}).json()
    assert (viejo["desde_anio"], viejo["hasta_anio"]) == (2018, 2020)
    assert [i["dias_espera"] for i in viejo["grupos"][0]["ranking"]] == [40]
