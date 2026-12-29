# Appointment wait-time API · Colombian open data

[![CI](https://github.com/Jairo-Andres/datos-abiertos-citas-api/actions/workflows/ci.yml/badge.svg)](https://github.com/Jairo-Andres/datos-abiertos-citas-api/actions/workflows/ci.yml)

[Versión en español](README.md)

How many days does a patient wait for a medical appointment in Colombia? Some public hospitals publish their own indicator on datos.gov.co, each with different columns, periods and formats, and the Ministry of Health published in Clicsalud what thousands of public and private providers (IPS) reported between 2016 and 2021. This project **downloads, cleans and unifies** them with a pandas ETL and serves them through a public REST API.

```
datos.gov.co and Bogotá's portal (one dataset per hospital, network or sub-network, plus Clicsalud) → pandas ETL (GitHub Actions, weekly) → PostgreSQL (Supabase) → FastAPI (Render)
```

- **Demo:** [https://datos-abiertos-citas-api.onrender.com](https://datos-abiertos-citas-api.onrender.com) · docs at [/docs](https://datos-abiertos-citas-api.onrender.com/docs) (free tier: the first request may take up to a minute)
- **Sources, licenses and assumptions** (Spanish): [docs/fuentes.md](docs/fuentes.md)

## Endpoints

| Route | Returns |
|---|---|
| `GET /` | Landing page with live examples and a status panel |
| `GET /docs` | Interactive OpenAPI docs |
| `GET /health` | API and database health: 200 when fine, 503 when the database is down |
| `GET /vivo` | Liveness only, no database query |
| `GET /estado` | Hospitals, records, last ETL run (naming any failed source) and p50/p95 latency |
| `GET /hospitales?depto=&municipio=&tipo=&limit=&offset=` | Units included: hospitals, networks, sub-networks and IPS (100 per page, max 1000). `tipo` accepts several comma-separated values, e.g. `tipo=hospital,red,subred`, on every endpoint |
| `GET /especialidades` | Available specialties |
| `GET /oportunidad?especialidad=&depto=&municipio=&tipo=&hospital_id=&definicion=&desde_anio=&hasta_anio=&limit=&offset=` | Average waiting days by unit, specialty and period |
| `GET /resumen?agrupar_por=&especialidad=&depto=&municipio=&tipo=&definicion=&granularidad=&desde_anio=&hasta_anio=&limit=&offset=` | Average wait grouped by municipality, specialty and year (or whatever `agrupar_por` says) |
| `GET /ranking?especialidad=&tipo=&depto=&definicion=&granularidad=&desde_anio=&hasta_anio=&limit=` | Units with the longest waits per specialty, using their most recent period |

**`/resumen`** groups by the fields in `agrupar_por` (comma-separated: `departamento`, `municipio`, `especialidad`, `anio`, `periodo`, `tipo`; default `municipio,especialidad,anio`) and **always** also by `tipo`, `definicion` and `granularidad`, so numbers that can't be compared are never mixed. Each group returns `dias_espera`, `metodo` (`ponderado` = weighted by appointments when every record has them; `simple` otherwise, e.g. Bogotá), `registros`, `registros_con_citas`, `citas`, `unidades` and `mediana_unidades`: the median across units (first each unit's simple average within the group, then the median of those values). With `agrupar_por=periodo` each unit contributes one value, so it is the median across providers for each Clicsalud quarter or half-year: `/resumen?agrupar_por=periodo&tipo=ips&depto=Antioquia&especialidad=odonto`.

**`/ranking`** builds one group per specialty, definition and granularity. For each unit it takes its **most recent** record since `desde_anio` (default: 2023; data from that year on is not considered historical) and sorts units from longest to shortest wait; `limit` is the number of units per group (default 10). Each unit states the `periodo` its value comes from, since not all of them publish at the same pace.

**Cache and limits.** Data changes weekly, so responses can be cached for one hour (`Cache-Control`). Each IP gets 120 requests per minute; beyond that the API returns 429 with `Retry-After`. `/health` and `/vivo` are not limited.

**Search.** `especialidad`, `depto` and `municipio` ignore case and accents: `pediatria` matches `Pediatría`.

**Warnings.** `/oportunidad` and `/ranking` include an `aviso` field: a text (in Spanish) when the value is unusual and could not be confirmed with the source, or `null`.

**Historical data.** `/hospitales`, `/oportunidad`, `/resumen` and `/ranking` include a `historico` field: `true` when the value comes from a source that stopped publishing before 2023 (today only Clicsalud, which ends in 2021-Q3). In `/resumen` it is `true` only if the whole group is historical. It is computed from the data, so any other source that stops publishing gets flagged automatically. To keep only recent data use `desde_anio=2023`; `desde_anio` and `hasta_anio` (inclusive) work on `/oportunidad`, `/resumen` and `/ranking`. Without them, `/oportunidad` and `/resumen` return everything, as before.

Each record includes `granularidad` (`mes` = month, `trimestre` = quarter, `semestre` = half-year) and `definicion` (`solicitud`: from the day the appointment was requested; `fecha_deseada`: from the date the patient asked for), because hospitals don't publish the same way.

## What can be compared

Hospitals do not measure waiting time the same way, so not every number can be put side by side. Summary (details in Spanish in [docs/fuentes.md](docs/fuentes.md) and [docs/verificacion.md](docs/verificacion.md)):

| Unit | Period | Published definition | Appointments (denominator) |
|---|---|---|---|
| Popayán | month | Not stated; `solicitud` assumed (to be confirmed) | Yes |
| Aguadas | month (aggregated from microdata) | `solicitud`, calendar days (verified row by row) | Yes |
| Neiva | month | `solicitud` and `fecha_deseada`, both explicit | Yes |
| Neiva by specialty | half-year | `solicitud`, calendar days, first visits only (explicit) | Yes |
| Colón | quarter | Not stated; `solicitud` assumed (to be confirmed) | Yes |
| Salud Pereira (network of 24 sites) | half-year | Not stated; `solicitud` assumed (to be confirmed) | Yes |
| Bogotá (4 sub-networks) | quarter | `solicitud`, calendar days (per metadata) | No |
| Clicsalud: about 5,400 IPS nationwide (`tipo = "ips"`), **historical 2016 to 2021-Q3** | half-year until 2019, quarter in 2020–2021 | Not stated; `solicitud` assumed (to be confirmed). General medicine and dentistry only | Yes |

**Comparable**

- The trend of the same unit and specialty over time, with the same `definicion` and `granularidad`.
- Neiva vs. Aguadas with `definicion=solicitud`: both state it explicitly (Neiva only publishes the hospital-wide average).
- Orders of magnitude across units (e.g. 5 vs. 40 days), keeping in mind that Popayán and Colón use an assumed definition.

**Not comparable (or only with a caveat)**

- `solicitud` vs. `fecha_deseada`: they start counting at different points; the latter is usually lower.
- A month vs. a quarter or a half-year: longer periods smooth out peaks. To compare, aggregate months into quarters or half-years weighted by `citas`.
- A Bogotá **sub-network** or a **network** (Salud Pereira) vs. a **hospital**: they group several sites (field `tipo`).
- In Neiva, the hospital-wide monthly average vs. a single specialty's half-year average: they measure different populations.
- Small differences (one or two days) between units: no source says whether first visits and follow-ups are both included, or whether days are business or calendar days (except Aguadas and Bogotá).
- Weighted averages that include Bogotá: it does not publish appointment counts.
- A Clicsalud **IPS** vs. a hospital, network or sub-network: Clicsalud is an aggregated Ministry of Health source with what **each provider reported**, not a publication by the hospital itself. It mixes public and private providers with no field to tell them apart, and it **ends in 2021-Q3**: it says nothing about current waits.
- The same institution in Clicsalud and in its own source (e.g. a Bogotá sub-network): they are separate units in the API; Clicsalud adds " (Municipality)" to the name when it matches another unit.

The ETL also **excludes** data with errors verified against the source (Neiva months with swapped labels, annual totals loaded as a quarter in Colón, among others) and periods with fewer than 10 appointments. The full list and the check of the Colón psychiatry value are in [docs/verificacion.md](docs/verificacion.md).

## Run locally

Requirements: Python 3.12. Docker is optional.

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows (Linux/Mac: source .venv/bin/activate)
pip install -r requirements-dev.txt

python -m etl.run                 # downloads the datasets into data/local.db (SQLite)
uvicorn app.main:app --reload     # http://localhost:8000
pytest
```

Without `DATABASE_URL` everything uses SQLite at `data/local.db`. With Docker: `docker compose up --build` starts Postgres + API.

## Deployment (free tiers)

1. **Supabase (database).** Create a project and copy the connection string from *Project Settings → Database → Connection string*, **Session pooler** mode (Render has no IPv6, which Supabase's direct connection uses).
2. **GitHub Actions (ETL).** In the repo: *Settings → Secrets and variables → Actions → New repository secret*, name `DATABASE_URL`. Under the *Variables* tab create `DB_SCHEMA` = `citas_api`. Run the **ETL semanal** workflow once by hand; it then runs every Monday. The **Keepalive diario** workflow uses the same secret: it queries the database every day so Supabase does not pause it, and fails (GitHub emails you) if the last ETL run is older than 8 days or the API does not respond.
3. **Render (API).** *New → Web Service*, connect this repo, choose **Docker** and the **Free** plan. Add `DATABASE_URL` and `DB_SCHEMA` = `citas_api` under *Environment* and set *Health Check Path* to `/vivo` (with `/health`, a database outage would make Render restart the API for nothing).

**Own schema.** The Supabase database is shared with other projects, so this API's tables live in the `citas_api` schema. The API and the ETL create it if missing (`CREATE SCHEMA IF NOT EXISTS`) and every connection sets `search_path` to it. Without `DB_SCHEMA` the tables go to `public`; SQLite (local and tests) ignores it. If `/health` works but endpoints come back empty, check that `DB_SCHEMA` matches in Render and GitHub. On startup the API and the ETL enable RLS (with no policies) on their tables, so Supabase's `anon` and `authenticated` roles cannot read them even if someone exposes the schema in the REST API. The connection must use the `postgres` user (the tables' owner), which RLS does not apply to.

Secrets live only in Render and GitHub Secrets, never in the code.

## What to check if something goes down

| Symptom | Likely cause | What to do |
|---|---|---|
| First request takes 30–60 s | Render's free service sleeps after ~15 min idle | Expected; the landing page says so. Open the URL a minute before a demo |
| `/health` returns 503 with `"db": "error"`, or the ETL or keepalive fail with `base de datos no disponible` / `la base no respondió` | Supabase **paused the project** (free tier: ~7 days idle) or the password changed | See *Supabase paused* below |
| GitHub email: **Keepalive diario** failed | The database did not respond, the last ETL run is older than 8 days, or the API is down | Open the run: the last `problema` line says which. Database → see below; ETL → see next row |
| `/estado` shows an old last ETL run | The ETL workflow failed or GitHub disabled it (60 days without commits; the keepalive does not count as activity) | Check *Actions → ETL semanal*; re-enable and run it by hand |
| GitHub email: **ETL semanal** failed (exit code 1) | A source still failed after 3 attempts (datos.gov.co down or a hospital changed its columns) | The other sources **were loaded**. The log names the failing one (`fuente con error`); rerun it if it was the network, or fix its function in `etl/transformar.py` |
| A strange specialty shows up | A hospital spelled it differently | Add the mapping in `etl/especialidades.py` |
| Render build fails | A dependency changed | Check the CI `docker` job, which builds the same image |

API and ETL logs are JSON lines: in Render under *Logs*, and in GitHub inside each workflow run.

### Supabase paused: how to restore it

Supabase pauses free projects after about 7 days without activity. That happened on November 9, 2026: the last load was from November 2 and the weekly ETL (which ran at 21:19 UTC that week, about 40 minutes after the 7 days were up) failed after 14 seconds, most likely because the database was already paused. The **Keepalive diario** workflow exists to prevent it.

1. Go to [supabase.com/dashboard](https://supabase.com/dashboard), open the project and click **Restore project** (takes a few minutes). Data is kept; a project paused for more than 90 days can no longer be restored from the dashboard.
2. Check that the *Connect → Session pooler* string still matches `DATABASE_URL` in Render and GitHub Secrets.
3. Run *Actions → ETL semanal → Run workflow* by hand, then *Actions → Keepalive diario → Run workflow*. Both should be green and `/estado` should show today's load.
4. If the keepalive is green but Supabase pauses again, make sure the workflow is not disabled (*Actions → Keepalive diario*).

ETL exit codes: `0` all good, `1` at least one source failed (the others are loaded), `2` the database did not respond.

## License

Code under the MIT license. Data belongs to each hospital and the Ministry of Health via datos.gov.co (CC BY-SA 4.0) and to Bogotá's Health Department via Bogotá's portal (CC BY 4.0).

---

Built by [Jairo Sierra](https://www.linkedin.com/in/jairo-andres31-analyst) · part of his [portfolio](https://portafolio-jairo-sierra.vercel.app/?lang=en)
