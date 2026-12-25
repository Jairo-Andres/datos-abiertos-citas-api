# API de oportunidad de citas

[![CI](https://github.com/Jairo-Andres/datos-abiertos-citas-api/actions/workflows/ci.yml/badge.svg)](https://github.com/Jairo-Andres/datos-abiertos-citas-api/actions/workflows/ci.yml)
[![ETL semanal](https://github.com/Jairo-Andres/datos-abiertos-citas-api/actions/workflows/etl.yml/badge.svg)](https://github.com/Jairo-Andres/datos-abiertos-citas-api/actions/workflows/etl.yml)
[![Licencia MIT](https://img.shields.io/badge/licencia-MIT-1A7F37)](LICENSE)

**¿Cuántos días espera un paciente por una cita médica en Colombia?** Cada hospital público publica su propio indicador, con columnas, periodos y formatos distintos. Este proyecto los descarga, los limpia, los unifica y los sirve en una API REST pública.

[Abrir la API](https://datos-abiertos-citas-api.onrender.com) · [Documentación interactiva](https://datos-abiertos-citas-api.onrender.com/docs) · [Dashboard que la usa](https://sala-de-espera-bice.vercel.app) · [English](README.en.md)

![Página de inicio de la API: panel de estado con unidades, registros y última carga, y consultas para ejecutar en vivo](docs/img/inicio.webp)

> Corre en un plan gratuito que se duerme: la primera petición puede tardar hasta un minuto.

## Qué ofrece

- **53.808 registros de 5.386 unidades** (hospitales, redes, subredes e IPS), al 21 de diciembre de 2026. El dato al día está en [`/estado`](https://datos-abiertos-citas-api.onrender.com/estado).
- **Datos recientes** de hospitales de Popayán, Aguadas, Neiva y Colón, la red de Pereira y las 4 subredes de Bogotá.
- **Histórico 2016–2021** de Clicsalud, con lo que reportaron unas 5.400 IPS de todo el país.
- **Comparaciones honestas:** cada registro dice cómo se midió, y la API nunca promedia definiciones o periodos distintos.

## Cómo funciona

```mermaid
flowchart LR
    F1[datos.gov.co] --> E
    F2[Portal de datos de Bogotá] --> E
    E["ETL con pandas<br/>GitHub Actions, cada lunes"] -->|valida y excluye errores| P[(PostgreSQL<br/>Supabase)]
    P --> A["API FastAPI<br/>Render"]
    A --> S[La sala de espera]
    A --> U[Cualquier cliente]
    K["Keepalive diario"] -.->|revisa base, carga y API| P
```

## Tecnologías

| Parte | Con qué |
|---|---|
| API | Python 3.12 · FastAPI · Uvicorn · SQLAlchemy 2 · OpenAPI |
| ETL | pandas · requests |
| Base de datos | PostgreSQL en Supabase · SQLite en local y en las pruebas |
| Calidad | pytest: 53 pruebas de la API y del ETL |
| Infraestructura | Docker · GitHub Actions · Render |

## Probar la API

```bash
curl "https://datos-abiertos-citas-api.onrender.com/oportunidad?especialidad=pedia&limit=2"
curl "https://datos-abiertos-citas-api.onrender.com/ranking?especialidad=medicina%20general&limit=5"
curl "https://datos-abiertos-citas-api.onrender.com/resumen?agrupar_por=especialidad,anio&municipio=bogot%C3%A1"
```

| Ruta | Qué devuelve |
|---|---|
| `/hospitales` | Unidades incluidas, con su departamento, municipio y tipo |
| `/especialidades` | Especialidades disponibles |
| `/oportunidad` | Días promedio de espera por unidad, especialidad y periodo |
| `/resumen` | Promedios agrupados por municipio, especialidad, año o lo que se pida |
| `/ranking` | Unidades con más días de espera por especialidad |
| `/estado` · `/health` | Última carga, latencia y estado de la base |

Los filtros y el detalle de cada ruta están en la [guía de la API](docs/api.md).

## Antes de comparar hospitales

No todos miden la espera igual: unos cuentan desde que se pide la cita y otros desde la fecha que el paciente quería; unos publican por mes y otros por semestre. Por eso cada registro trae los campos `definicion` y `granularidad`.

La [guía de comparación](docs/comparabilidad.md) explica qué números se pueden poner lado a lado. Los errores que se encontraron en las fuentes, y por qué se excluyeron, están en la [verificación de datos](docs/verificacion.md).

## Correrlo en local

Requisitos: Python 3.12. Docker es opcional.

```bash
python -m venv .venv
source .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

python -m etl.run                 # descarga los datos y llena data/local.db (SQLite)
uvicorn app.main:app --reload     # http://localhost:8000
pytest
```

Con Docker se levantan PostgreSQL y la API: `docker compose up --build`. Para llenar esa base:

```bash
DATABASE_URL=postgresql+psycopg://citas:citas_local@localhost:5432/citas python -m etl.run
```

## Estructura

```
app/        API FastAPI: rutas, modelos, métricas de latencia y página de inicio
etl/        fuentes, descarga, transformación por hospital y carga
tests/      pruebas de la API y del ETL
docs/       guías, fuentes y verificación
.github/    CI, ETL semanal y keepalive diario
```

## Documentación

| Documento | Contenido |
|---|---|
| [Guía de la API](docs/api.md) | Rutas, filtros, agrupaciones y datos históricos |
| [Qué se puede comparar](docs/comparabilidad.md) | Cómo mide cada unidad y qué comparaciones son válidas |
| [Fuentes y licencias](docs/fuentes.md) | Cada dataset, su periodo, su licencia y los supuestos |
| [Verificación de datos](docs/verificacion.md) | Errores encontrados, datos excluidos y valores atípicos |
| [Operación](docs/operacion.md) | Despliegue gratuito, fallos frecuentes y cómo reactivar la base |
| [Fuentes candidatas](docs/candidatos.md) | Datasets revisados para ampliar la API |

## Licencia

Código bajo licencia [MIT](LICENSE). Los datos son de cada hospital y del Ministerio de Salud vía datos.gov.co (CC BY-SA 4.0) y de la Secretaría Distrital de Salud vía el portal de Bogotá (CC BY 4.0).

---

Hecho por [Jairo Sierra](https://www.linkedin.com/in/jairo-andres31-analyst) · parte de su [portafolio](https://portafolio-jairo-sierra.vercel.app)
