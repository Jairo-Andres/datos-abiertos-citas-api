"""Reintentos de descarga, código de salida del ETL y keepalive."""

import json
from datetime import date, datetime, timedelta, timezone

import json
import pandas as pd
import pytest
import requests

import app.db as db
from app.models import CargaETL, Oportunidad
from etl import extraer, keepalive
from etl import run as etl_run
from etl.fuentes import Fuente


class _Resp:
    def __init__(self, status, datos=None):
        self.status_code = status
        self._datos = datos if datos is not None else []

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._datos


class _Sesion:
    """Sesión falsa que responde en orden con lo que se le da (respuestas o excepciones)."""

    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.headers = {}
        self.llamadas = 0

    def get(self, url, **kwargs):
        self.llamadas += 1
        r = self.respuestas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


@pytest.fixture()
def sin_esperas(monkeypatch):
    esperas = []
    monkeypatch.setattr(extraer.time, "sleep", esperas.append)
    return esperas


def test_reintenta_red_y_5xx_con_espera_creciente(sin_esperas, tmp_path):
    sesion = _Sesion([requests.ConnectionError("caída"), _Resp(503), _Resp(200, [{"a": 1}])])
    filas = extraer.descargar("abcd-1234", tmp_path, sesion=sesion)
    assert filas == [{"a": 1}] and sesion.llamadas == 3
    assert sin_esperas == [5.0, 10.0]


def test_se_rinde_tras_tres_intentos(sin_esperas, tmp_path):
    sesion = _Sesion([requests.Timeout(), _Resp(500), _Resp(502)])
    with pytest.raises(extraer.ErrorTransitorio):
        extraer.descargar("abcd-1234", tmp_path, sesion=sesion)
    assert sesion.llamadas == 3


def test_no_reintenta_4xx(sin_esperas, tmp_path):
    sesion = _Sesion([_Resp(404)])
    with pytest.raises(requests.HTTPError):
        extraer.descargar("abcd-1234", tmp_path, sesion=sesion)
    assert sesion.llamadas == 1 and sin_esperas == []


def _df_valido():
    return pd.DataFrame([{"especialidad": "Pediatría", "periodo": date(2024, 1, 1), "granularidad": "mes",
                          "definicion": "solicitud", "dias_espera": 5.0, "citas": 20}])


def test_etl_carga_las_fuentes_buenas_y_sale_con_1_si_alguna_falla(monkeypatch):
    buena = Fuente("buen-0001", "Hospital bueno", "Cauca", "Popayán", "x")
    mala = Fuente("malo-0002", "Hospital malo", "Huila", "Neiva", "x")
    monkeypatch.setattr(etl_run, "FUENTES", [mala, buena])

    def leer(dataset_id, _origen):
        if dataset_id == mala.dataset_id:
            raise requests.ConnectionError("datos.gov.co no responde")
        return []

    monkeypatch.setattr(etl_run, "leer_local", leer)
    monkeypatch.setattr(etl_run, "transformar", lambda fuente, crudos: _df_valido())
    db.Base.metadata.drop_all(db.engine)

    assert etl_run.main(["--local"]) == 1
    with db.SessionLocal() as s:
        assert s.query(Oportunidad).count() == 1
        carga = s.query(CargaETL).one()
        assert (carga.datasets_ok, carga.datasets_error) == (1, 1)
        assert [(f.dataset_id, f.unidad) for f in carga.fallos] == [("malo-0002", "Hospital malo")]

    monkeypatch.setattr(etl_run, "FUENTES", [buena])
    assert etl_run.main(["--local"]) == 0


def test_etl_sale_con_2_si_la_base_no_responde(monkeypatch):
    def caida(_engine):
        raise ConnectionError("proyecto pausado")

    monkeypatch.setattr(etl_run.Base.metadata, "create_all", caida)
    assert etl_run.main(["--local"]) == 2


def test_keepalive_detecta_etl_atrasado():
    db.Base.metadata.drop_all(db.engine)
    db.Base.metadata.create_all(db.engine)
    assert keepalive.revisar_base() == ["no hay cargas del ETL registradas"]
    with db.SessionLocal() as s:
        s.add(CargaETL(filas=1, datasets_ok=1, datasets_error=0))
        s.commit()
    assert keepalive.revisar_base() == []
    dentro_de_10_dias = datetime.now(timezone.utc) + timedelta(days=10)
    problemas = keepalive.revisar_base(ahora=dentro_de_10_dias)
    assert len(problemas) == 1 and "ETL" in problemas[0]


def test_keepalive_falla_si_la_base_no_responde(monkeypatch):
    def caida(*_a, **_k):
        raise ConnectionError("pausado")

    monkeypatch.setattr(keepalive, "revisar_base", caida)
    assert keepalive.main([]) == 1


class TestSchema:
    def test_nombres_validos_e_invalidos(self):
        from app.db import validar_schema

        assert validar_schema("citas_api") == "citas_api"
        for malo in ("Citas", "citas-api", "x; drop table y", "1abc", ""):
            with pytest.raises(ValueError):
                validar_schema(malo)

    def test_sqlite_ignora_el_schema(self):
        from sqlalchemy import create_engine, inspect

        from app.db import Base, preparar_schema, usar_schema

        eng = create_engine("sqlite://")
        usar_schema(eng, "citas_api")
        preparar_schema(eng, "citas_api")
        Base.metadata.create_all(eng)
        assert "oportunidad" in inspect(eng).get_table_names()


class _RespHealth:
    def __init__(self, status, cuerpo, headers):
        self.status_code, self._cuerpo, self.headers = status, cuerpo, headers
        self.ok = status < 400

    def json(self):
        if self._cuerpo is None:
            raise json.JSONDecodeError("Expecting value", "", 0)
        return self._cuerpo


def test_keepalive_api_caida_por_render(monkeypatch):
    """Render/Cloudflare responde 503/429 en HTML: no revienta y el mensaje dice de dónde vino."""
    monkeypatch.setattr(keepalive.requests, "get", lambda *a, **k: _RespHealth(503, None, {"content-type": "text/html"}))
    monkeypatch.setattr(keepalive.time, "sleep", lambda s: None)
    problemas = keepalive.revisar_api("https://x.onrender.com", intentos=2)
    assert len(problemas) == 1 and "HTTP 503 desde Render" in problemas[0] and "status.render.com" in problemas[0]


def test_keepalive_api_ok(monkeypatch):
    resp = _RespHealth(200, {"status": "ok", "db": "ok"}, {"content-type": "application/json"})
    monkeypatch.setattr(keepalive.requests, "get", lambda *a, **k: resp)
    assert keepalive.revisar_api("https://x.onrender.com") == []
