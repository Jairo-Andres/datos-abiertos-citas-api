"""/health con la base caída, fuentes con error en /estado, caché y límite de peticiones."""

import pytest

import app.db as db
import app.main as main
from app.db import get_session
from app.models import CargaETL, FalloETL
from app.proteccion import CACHE_DATOS, Limitador, limitador


class _SesionCaida:
    def execute(self, *_a, **_k):
        raise ConnectionError("base pausada")


def test_health_responde_503_si_la_base_no_responde(client):
    main.app.dependency_overrides[get_session] = lambda: _SesionCaida()
    try:
        r = client.get("/health")
        assert r.status_code == 503 and r.json()["db"] == "error" and r.json()["status"] == "degradado"
        assert client.get("/vivo").status_code == 200
    finally:
        main.app.dependency_overrides.clear()


def test_estado_nombra_las_fuentes_que_fallaron_en_la_ultima_carga(client):
    with db.SessionLocal() as s:
        s.add(CargaETL(filas=1, datasets_ok=0, datasets_error=1, fallos=[FalloETL(dataset_id="viej-0001", unidad="Hospital viejo")]))
        s.commit()
        s.add(CargaETL(filas=1, datasets_ok=1, datasets_error=1, fallos=[FalloETL(dataset_id="malo-0002", unidad="Hospital malo")]))
        s.commit()
    carga = client.get("/estado").json()["ultima_carga_etl"]
    assert carga["fuentes_con_error"] == [{"dataset_id": "malo-0002", "unidad": "Hospital malo"}]


@pytest.mark.parametrize("ruta", ["/hospitales", "/especialidades", "/oportunidad", "/resumen", "/ranking"])
def test_los_datos_se_guardan_en_cache(client, ruta):
    assert client.get(ruta).headers["cache-control"] == CACHE_DATOS


def test_no_se_guardan_ni_el_estado_ni_los_errores(client):
    for ruta in ("/estado", "/health", "/vivo"):
        assert client.get(ruta).headers["cache-control"] == "no-store"
    assert "cache-control" not in client.get("/oportunidad?limit=0").headers


def test_limite_por_ip_con_429_legible_desde_el_navegador(client, monkeypatch):
    monkeypatch.setattr(limitador, "maximo", 2)
    a = {"cf-connecting-ip": "10.0.0.1", "origin": "https://ejemplo.com"}
    assert [client.get("/especialidades", headers=a).status_code for _ in range(3)] == [200, 200, 429]
    r = client.get("/especialidades", headers=a)
    assert 1 <= int(r.headers["retry-after"]) <= 61
    assert r.headers["access-control-allow-origin"] == "*"
    assert client.get("/especialidades", headers={"cf-connecting-ip": "10.0.0.2"}).status_code == 200
    assert client.get("/health", headers=a).status_code == 200  # los monitores no se limitan


def test_el_limite_se_reinicia_cada_minuto_y_no_acumula_ips():
    ahora = [30.0]
    lim = Limitador(1, reloj=lambda: ahora[0])
    assert lim.espera("a") == 0 and lim.espera("a") == 31 and lim.espera("b") == 0
    ahora[0] = 61.0
    assert lim.espera("a") == 0 and list(lim.conteo) == ["a"]
