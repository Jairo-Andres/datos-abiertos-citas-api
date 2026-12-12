import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/local.db")
# Schema de Postgres para las tablas (p. ej. citas_api si la base se comparte con otros proyectos).
# Se ignora en SQLite.
DB_SCHEMA = os.getenv("DB_SCHEMA", "public").strip() or "public"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
APP_VERSION = "0.1.0"
