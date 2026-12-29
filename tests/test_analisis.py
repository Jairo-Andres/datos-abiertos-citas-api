"""/resumen y /ranking sobre los datos del fixture `client` (conftest.py) más algunos registros extra."""

from datetime import date

import app.db as db
from app.models import Hospital, Oportunidad


def _agregar(registros):
    """registros: (nombre, tipo, depto, municipio, especialidad, periodo, granularidad, definicion, dias, citas)."""
    with db.SessionLocal() as s:
        unidades = {h.nombre: h for h in s.query(Hospital)}
        for nombre, tipo, depto, mun, esp, periodo, gran, defi, dias, citas in registros:
            if nombre not in unidades:
                unidades[nombre] = Hospital(nombre=nombre, tipo=tipo, departamento=depto, municipio=mun,
                                            dataset_id="x9", fuente_url="u9")
                s.add(unidades[nombre])
                s.flush()
            s.add(Oportunidad(hospital_id=unidades[nombre].id, especialidad=esp, periodo=periodo, granularidad=gran,
                              definicion=defi, dias_espera=dias, citas=citas, dataset_id="x9"))
        s.commit()


def test_resumen_pondera_por_citas_y_no_mezcla_definiciones(client):
    _agregar([("Hospital A", "hospital", "Cauca", "Popayán", "Ginecología", date(2024, 2, 1), "mes", "solicitud", 6.5, 20)])
    cuerpo = client.get("/resumen", params={"agrupar_por": "especialidad,anio", "especialidad": "gine"}).json()
    assert cuerpo["agrupar_por"] == ["especialidad", "anio"] and cuerpo["total"] == 2
    por_def = {i["definicion"]: i for i in cuerpo["items"]}
    sol = por_def["solicitud"]
    assert sol["grupo"] == {"especialidad": "Ginecología", "anio": 2024}
    assert sol["metodo"] == "ponderado" and sol["dias_espera"] == 10.5  # (12.5*40 + 6.5*20) / 60
    assert (sol["registros"], sol["citas"], sol["unidades"]) == (2, 60, 1)
    assert por_def["fecha_deseada"]["granularidad"] == "trimestre" and por_def["fecha_deseada"]["dias_espera"] == 20


def test_resumen_usa_promedio_simple_si_falta_citas(client):
    _agregar([("Hospital A", "hospital", "Cauca", "Popayán", "Pediatría", date(2024, 3, 1), "mes", "solicitud", 4, 50)])
    item = client.get("/resumen", params={"agrupar_por": "municipio", "especialidad": "pedia"}).json()["items"][0]
    assert item["grupo"] == {"municipio": "Popayán"}
    assert item["metodo"] == "simple" and item["dias_espera"] == 6  # (8 + 4) / 2: un registro no trae citas
    assert (item["registros"], item["registros_con_citas"], item["citas"]) == (2, 1, 50)


def test_resumen_agrupa_por_defecto_y_filtra(client):
    cuerpo = client.get("/resumen").json()
    assert cuerpo["agrupar_por"] == ["municipio", "especialidad", "anio"] and cuerpo["total"] == 3
    neiva = client.get("/resumen", params={"municipio": "NEIVA"}).json()["items"]
    assert [i["grupo"]["municipio"] for i in neiva] == ["Neiva"]
    assert client.get("/resumen", params={"granularidad": "trimestre"}).json()["total"] == 1
    assert client.get("/resumen", params={"limit": 1, "offset": 2}).json()["items"][0]["grupo"]["municipio"] == "Popayán"


def test_resumen_valida_agrupar_por(client):
    assert client.get("/resumen", params={"agrupar_por": "hospital"}).status_code == 422
    assert client.get("/resumen", params={"agrupar_por": "anio,anio"}).status_code == 422
    assert client.get("/resumen", params={"agrupar_por": ""}).status_code == 422
    assert client.get("/resumen", params={"granularidad": "anual"}).status_code == 422


def _datos_ranking():
    _agregar([
        # Serie Medicina general · solicitud · trimestre
        ("Subred X", "subred", "Bogotá D.C.", "Bogotá", "Medicina general", date(2023, 1, 1), "trimestre", "solicitud", 30, None),
        ("Subred X", "subred", "Bogotá D.C.", "Bogotá", "Medicina general", date(2025, 1, 1), "trimestre", "solicitud", 5, None),
        ("Subred Y", "subred", "Bogotá D.C.", "Bogotá", "Medicina general", date(2024, 10, 1), "trimestre", "solicitud", 9, None),
        ("Hospital C", "hospital", "Putumayo", "Colón", "Medicina general", date(2026, 4, 1), "trimestre", "solicitud", 7, 100),
        ("IPS vieja", "ips", "Antioquia", "Medellín", "Medicina general", date(2021, 7, 1), "trimestre", "solicitud", 50, 20),
        # Misma especialidad con otra granularidad: va en otro grupo
        ("Hospital C", "hospital", "Putumayo", "Colón", "Medicina general", date(2026, 3, 1), "mes", "solicitud", 3, 40),
    ])


def test_ranking_toma_el_periodo_mas_reciente_de_cada_unidad_y_separa_granularidad(client):
    _datos_ranking()
    cuerpo = client.get("/ranking", params={"especialidad": "medicina", "desde_anio": 2022}).json()
    assert cuerpo["desde_anio"] == 2022
    grupos = {(g["granularidad"], g["definicion"]): g for g in cuerpo["grupos"]}
    trim = grupos[("trimestre", "solicitud")]
    assert trim["unidades"] == 3
    # Subred X cuenta con 2025 (5 días), no con 2023 (30 días); la IPS de 2021 queda fuera de la ventana.
    assert [(i["posicion"], i["hospital"], i["dias_espera"]) for i in trim["ranking"]] == [
        (1, "Subred Y", 9), (2, "Hospital C", 7), (3, "Subred X", 5)]
    assert trim["ranking"][2]["periodo"] == "2025-01-01"
    assert [i["hospital"] for i in grupos[("mes", "solicitud")]["ranking"]] == ["Hospital C"]


def test_ranking_limit_tipo_y_ventana(client):
    _datos_ranking()
    g = client.get("/ranking", params={"especialidad": "medicina", "granularidad": "trimestre",
                                       "desde_anio": 2016, "limit": 1}).json()["grupos"]
    assert len(g) == 1 and g[0]["unidades"] == 4
    assert [i["hospital"] for i in g[0]["ranking"]] == ["IPS vieja"]
    subredes = client.get("/ranking", params={"tipo": "subred", "desde_anio": 2016}).json()["grupos"][0]["ranking"]
    assert {i["tipo"] for i in subredes} == {"subred"}
    assert client.get("/ranking", params={"limit": 101}).status_code == 422


def test_ranking_por_defecto_usa_los_ultimos_anios(client):
    _datos_ranking()
    cuerpo = client.get("/ranking", params={"especialidad": "medicina", "granularidad": "trimestre"}).json()
    assert cuerpo["desde_anio"] == 2023  # fijo: no cambia solo al empezar el año
    nombres = [i["hospital"] for i in cuerpo["grupos"][0]["ranking"]]
    assert "IPS vieja" not in nombres


def test_resumen_por_periodo_con_mediana_entre_unidades(client):
    _agregar([
        ("IPS 1", "ips", "Antioquia", "Medellín", "Odontología", date(2021, 1, 1), "trimestre", "solicitud", 2, 100),
        ("IPS 2", "ips", "Antioquia", "Medellín", "Odontología", date(2021, 1, 1), "trimestre", "solicitud", 4, 100),
        ("IPS 3", "ips", "Antioquia", "Envigado", "Odontología", date(2021, 1, 1), "trimestre", "solicitud", 30, 10),
        ("IPS 1", "ips", "Antioquia", "Medellín", "Odontología", date(2021, 4, 1), "trimestre", "solicitud", 6, 100),
    ])
    cuerpo = client.get("/resumen", params={"agrupar_por": "periodo", "tipo": "ips", "depto": "antioquia"}).json()
    items = {i["grupo"]["periodo"]: i for i in cuerpo["items"]}
    t1 = items["2021-01-01"]
    assert t1["unidades"] == 3 and t1["mediana_unidades"] == 4
    assert t1["dias_espera"] == 4.29  # (2*100 + 4*100 + 30*10) / 210
    assert items["2021-04-01"]["mediana_unidades"] == 6
    medellin = client.get("/resumen", params={"agrupar_por": "periodo", "municipio": "medellín"}).json()["items"]
    assert medellin[0]["mediana_unidades"] == 3  # mediana de 2 y 4


def test_mediana_promedia_cada_unidad_antes(client):
    # Hospital A tiene dos meses de 2024 (12,5 y 8): su valor es 10,25; Hospital B aporta 20 (otra definición).
    item = client.get("/resumen", params={"agrupar_por": "departamento,anio", "depto": "cauca"}).json()["items"][0]
    assert item["unidades"] == 1 and item["mediana_unidades"] == 10.25


def test_mediana_con_paginacion(client):
    _agregar([("IPS 1", "ips", "Antioquia", "Medellín", "Odontología", date(2021, 1, 1), "trimestre", "solicitud", 2, 100)])
    todos = client.get("/resumen", params={"agrupar_por": "municipio"}).json()["items"]
    paginados = [client.get("/resumen", params={"agrupar_por": "municipio", "limit": 1, "offset": i}).json()["items"][0]
                 for i in range(len(todos))]
    assert [p["mediana_unidades"] for p in paginados] == [t["mediana_unidades"] for t in todos]
    assert all(t["mediana_unidades"] is not None for t in todos)


def test_resumen_no_mezcla_tipos_de_unidad(client):
    _agregar([("Red P", "red", "Risaralda", "Pereira", "Medicina general", date(2017, 1, 1), "semestre", "solicitud", 2, 100),
              ("IPS P", "ips", "Risaralda", "Pereira", "Medicina general", date(2017, 1, 1), "semestre", "solicitud", 8, 300)])
    cuerpo = client.get("/resumen", params={"municipio": "pereira"}).json()
    assert cuerpo["total"] == 2
    assert {i["tipo"]: (i["dias_espera"], i["mediana_unidades"]) for i in cuerpo["items"]} == {"red": (2, 2), "ips": (8, 8)}
    # Con agrupar_por=tipo tampoco se duplican grupos.
    por_tipo = client.get("/resumen", params={"municipio": "pereira", "agrupar_por": "tipo"}).json()
    assert sorted((i["grupo"]["tipo"], i["tipo"]) for i in por_tipo["items"]) == [("ips", "ips"), ("red", "red")]


def test_aviso_en_valores_por_verificar(client):
    with db.SessionLocal() as s:
        h = Hospital(nombre="Colón", departamento="Putumayo", municipio="Colón", dataset_id="dt6u-2gkm", fuente_url="u")
        s.add(h)
        s.flush()
        s.add_all([Oportunidad(hospital_id=h.id, especialidad="Psiquiatría", periodo=p, granularidad="trimestre",
                               definicion="solicitud", dias_espera=d, citas=960, dataset_id="dt6u-2gkm")
                   for p, d in ((date(2026, 4, 1), 21), (date(2026, 7, 1), 2))])
        s.commit()
    items = client.get("/oportunidad", params={"municipio": "colón"}).json()["items"]
    assert [bool(i["aviso"]) for i in items] == [True, False]
    grupo = client.get("/ranking", params={"especialidad": "psiqui", "desde_anio": 2026}).json()["grupos"][0]
    assert "Por verificar" in grupo["ranking"][0]["aviso"]
