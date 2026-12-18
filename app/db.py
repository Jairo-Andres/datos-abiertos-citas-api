import re

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import DATABASE_URL, DB_SCHEMA


def _normalize(url: str) -> str:
    # Supabase y Render entregan "postgres://" o "postgresql://"; SQLAlchemy necesita el driver explícito.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def validar_schema(nombre: str) -> str:
    # El nombre va dentro de SQL sin parámetros: solo minúsculas, números y guion bajo.
    if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", nombre):
        raise ValueError(f"DB_SCHEMA inválido: {nombre!r} (usa minúsculas, números y guion bajo)")
    return nombre


def usar_schema(eng, schema: str) -> None:
    """En Postgres, cada conexión nueva trabaja dentro de `schema` (search_path)."""
    if eng.dialect.name != "postgresql" or schema == "public":
        return
    validar_schema(schema)

    @event.listens_for(eng, "connect")
    def _search_path(dbapi_conn, _record):
        with dbapi_conn.cursor() as cur:
            cur.execute(f"SET search_path TO {schema}")
        dbapi_conn.commit()


def preparar_schema(eng, schema: str = DB_SCHEMA) -> None:
    """Crea el schema si no existe. Se llama antes de create_all (API y ETL)."""
    if eng.dialect.name != "postgresql" or schema == "public":
        return
    with eng.begin() as con:
        con.execute(text(f"CREATE SCHEMA IF NOT EXISTS {validar_schema(schema)}"))


def activar_rls(eng, tablas) -> None:
    """Activa RLS (sin políticas) en las tablas que aún no lo tienen. La base de Supabase es compartida
    y expone la API REST a los roles anon/authenticated: con RLS y sin políticas no ven ninguna fila.
    La API y el ETL entran como dueño de las tablas (postgres), que no está sujeto a RLS."""
    if eng.dialect.name != "postgresql":
        return
    with eng.begin() as con:
        for t in tablas:
            activo = con.execute(text("SELECT relrowsecurity FROM pg_class WHERE oid = to_regclass(:t)"),
                                 {"t": t.name}).scalar()
            if activo is False:
                con.execute(text(f'ALTER TABLE "{t.name}" ENABLE ROW LEVEL SECURITY'))


engine = create_engine(_normalize(DATABASE_URL), pool_pre_ping=True)
usar_schema(engine, DB_SCHEMA)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
