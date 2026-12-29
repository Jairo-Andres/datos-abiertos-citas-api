import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/local.db")
# Schema de Postgres para las tablas (p. ej. citas_api si la base se comparte con otros proyectos).
# Se ignora en SQLite.
DB_SCHEMA = os.getenv("DB_SCHEMA", "public").strip() or "public"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
# Peticiones por minuto y por IP a los endpoints de datos. El dashboard usa unas 10 por visita.
LIMITE_POR_MINUTO = int(os.getenv("LIMITE_POR_MINUTO") or 120)
APP_VERSION = "0.2.0"
