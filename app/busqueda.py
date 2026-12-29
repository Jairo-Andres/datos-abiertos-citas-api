"""Comparación de texto sin distinguir mayúsculas ni tildes, igual en Postgres (producción) y en SQLite (pruebas).

No se usa la extensión unaccent para no depender de lo que tenga instalado la base. En Postgres se hace con
translate(), una sola pasada por valor; SQLite no la tiene y se arma con replace() encadenados.
"""

import unicodedata

from sqlalchemy import String
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.functions import FunctionElement

CON_TILDE = "ÁÉÍÓÚÜÑáéíóúüñ"
SIN_TILDE = "aeiouunaeiouun"


class sin_tildes(FunctionElement):  # noqa: N801 - se usa como función SQL
    type = String()
    inherit_cache = True


@compiles(sin_tildes)
def _con_replace(elemento, compilador, **kw):
    sql = compilador.process(elemento.clauses, **kw)
    for con, sin in zip(CON_TILDE, SIN_TILDE, strict=True):
        sql = f"replace({sql}, '{con}', '{sin}')"
    return f"lower({sql})"


@compiles(sin_tildes, "postgresql")
def _con_translate(elemento, compilador, **kw):
    return f"lower(translate({compilador.process(elemento.clauses, **kw)}, '{CON_TILDE}', '{SIN_TILDE}'))"


def plano(texto: str) -> str:
    # NFC: una "é" escrita como "e" + tilde combinada debe tratarse igual.
    texto = unicodedata.normalize("NFC", texto).strip()
    return texto.translate(str.maketrans(CON_TILDE, SIN_TILDE)).lower()


def contiene(columna, texto: str):
    # autoescape: "%" y "_" se buscan como texto, no como comodines.
    return sin_tildes(columna).contains(plano(texto), autoescape=True)


def igual(columna, texto: str):
    return sin_tildes(columna) == plano(texto)
