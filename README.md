# API de oportunidad de citas · datos abiertos Colombia

![CI](https://github.com/Jairo-Andres/datos-abiertos-citas-api/actions/workflows/ci.yml/badge.svg)

**Español** · [English](#english)

¿Cuántos días espera un paciente por una cita médica en Colombia? Algunos hospitales públicos publican su propio indicador en datos.gov.co, cada uno con columnas, periodos y formatos distintos, y el Ministerio de Salud publicó en Clicsalud lo que reportaron miles de IPS públicas y privadas entre 2016 y 2021. Este proyecto los **descarga, limpia y unifica** con un ETL en pandas y los sirve en una API REST pública.

```
datos.gov.co y portal de Bogotá (un dataset por hospital, red o subred, más Clicsalud) → ETL con pandas (GitHub Actions, semanal) → PostgreSQL (Supabase) → API FastAPI (Render)
```

- **Demo:** [https://datos-abiertos-citas-api.onrender.com](https://datos-abiertos-citas-api.onrender.com) · documentación en [/docs](https://datos-abiertos-citas-api.onrender.com/docs) (plan gratis: la primera petición puede tardar hasta un minuto)
- **Fuentes, licencias y supuestos:** [docs/fuentes.md](docs/fuentes.md)

## Endpoints

| Ruta | Qué devuelve |
|---|---|
| `GET /` | Página con ejemplos en vivo y panel de estado |
| `GET /docs` | Documentación interactiva (OpenAPI) |
| `GET /health` | Estado de la API y de la base de datos |
| `GET /estado` | Hospitales, registros, última carga del ETL y latencia p50/p95 |
| `GET /hospitales?depto=&municipio=&tipo=&limit=&offset=` | Unidades incluidas: hospitales, redes, subredes e IPS (100 por página, máximo 1000). `tipo` admite varios valores separados por coma, p. ej. `tipo=hospital,red,subred`, en todos los endpoints |
| `GET /especialidades` | Especialidades disponibles |
| `GET /oportunidad?especialidad=&depto=&municipio=&tipo=&hospital_id=&definicion=&desde_anio=&hasta_anio=&limit=&offset=` | Días promedio de espera por unidad, especialidad y periodo |
| `GET /resumen?agrupar_por=&especialidad=&depto=&municipio=&tipo=&definicion=&granularidad=&desde_anio=&hasta_anio=&limit=&offset=` | Promedio de espera agrupado por municipio, especialidad y año (o lo que diga `agrupar_por`) |
| `GET /ranking?especialidad=&tipo=&depto=&definicion=&granularidad=&desde_anio=&hasta_anio=&limit=` | Unidades con más días de espera por especialidad, con su periodo más reciente |

Ejemplos:

```bash
curl "https://datos-abiertos-citas-api.onrender.com/oportunidad?especialidad=pedia&limit=2"
curl "https://datos-abiertos-citas-api.onrender.com/resumen?agrupar_por=especialidad,anio&municipio=bogot%C3%A1"
curl "https://datos-abiertos-citas-api.onrender.com/ranking?especialidad=medicina%20general&limit=5"
```

**`/resumen`** agrupa por los campos de `agrupar_por` (separados por coma: `departamento`, `municipio`, `especialidad`, `anio`, `periodo`, `tipo`; por defecto `municipio,especialidad,anio`) y **siempre** además por `definicion` y `granularidad`, para no mezclar números que no se pueden comparar. Cada grupo trae `dias_espera`, `metodo` (`ponderado` por citas si todos los registros traen citas; `simple` si alguno no, como Bogotá), `registros`, `registros_con_citas`, `citas`, `unidades` y `mediana_unidades`: la mediana entre unidades (primero el promedio simple de cada unidad en el grupo y luego la mediana de esos valores). Con `agrupar_por=periodo` cada unidad aporta un solo dato, así que es la mediana entre IPS de cada trimestre o semestre de Clicsalud: `/resumen?agrupar_por=periodo&tipo=ips&depto=Antioquia&especialidad=odonto`.

**`/ranking`** arma un grupo por especialidad, definición y granularidad. De cada unidad toma su registro **más reciente** desde `desde_anio` (por defecto, el año actual menos 2) y las ordena de mayor a menor espera; `limit` es el número de unidades por grupo (10 por defecto). Cada unidad dice de qué `periodo` es su dato, porque no todas publican al mismo ritmo.

**Datos históricos.** `/hospitales`, `/oportunidad`, `/resumen` y `/ranking` traen el campo `historico`: `true` cuando el dato viene de una fuente que dejó de publicar antes de 2023 (hoy solo Clicsalud, que termina en 2021-T3). En `/resumen` es `true` solo si todo el grupo es histórico. Se calcula con los datos: si otra fuente deja de publicar, se marca sola. Para quedarse solo con lo reciente, use `desde_anio=2023`; `desde_anio` y `hasta_anio` (inclusivos) funcionan en `/oportunidad`, `/resumen` y `/ranking`. Sin esos filtros, `/oportunidad` y `/resumen` devuelven todo, como antes.

Cada registro trae `granularidad` (`mes`, `trimestre` o `semestre`) y `definicion` (`solicitud`: desde que se pide la cita; `fecha_deseada`: desde la fecha para la cual se pidió), porque los hospitales no publican igual. Ver [docs/fuentes.md](docs/fuentes.md).

## Qué se puede comparar

Los hospitales no miden la espera de la misma forma, así que no todos los números se pueden poner lado a lado. Resumen (detalle en [docs/fuentes.md](docs/fuentes.md) y [docs/verificacion.md](docs/verificacion.md)):

| Unidad | Periodo | Definición publicada | Citas (denominador) |
|---|---|---|---|
| Popayán | mes | No la dice; se asume `solicitud` (por confirmar) | Sí |
| Aguadas | mes (agregado desde microdato) | `solicitud`, días calendario (verificado fila a fila) | Sí |
| Neiva | mes | `solicitud` y `fecha_deseada`, ambas explícitas | Sí |
| Neiva por especialidad | semestre | `solicitud`, días calendario, solo primera vez (explícita) | Sí |
| Colón | trimestre | No la dice; se asume `solicitud` (por confirmar) | Sí |
| Salud Pereira (red de 24 sedes) | semestre | No la dice; se asume `solicitud` (por confirmar) | Sí |
| Bogotá (4 subredes) | trimestre | `solicitud`, días calendario (según metadato) | No |
| Clicsalud: unas 5.400 IPS de todo el país (`tipo = "ips"`), **histórico 2016 a 2021-T3** | semestre hasta 2019, trimestre en 2020–2021 | No la dice; se asume `solicitud` (por confirmar). Solo medicina general y odontología | Sí |

**Sí se puede comparar**

- La evolución de una misma unidad y especialidad en el tiempo, con la misma `definicion` y `granularidad`.
- Neiva contra Aguadas con `definicion=solicitud`: ambos lo declaran explícitamente (Neiva solo publica el promedio de todo el hospital).
- Órdenes de magnitud entre unidades (por ejemplo, 5 contra 40 días), dejando claro que Popayán y Colón usan una definición asumida.

**No se puede comparar (o solo con advertencia)**

- `solicitud` contra `fecha_deseada`: miden desde puntos distintos; la segunda suele ser menor.
- Un mes contra un trimestre o un semestre: el promedio de un periodo largo suaviza picos. Para comparar, agregue los meses al trimestre o al semestre ponderando por `citas`.
- Una **subred** de Bogotá o una **red** (Salud Pereira) contra un **hospital**: agrupan varias sedes (campo `tipo`).
- En Neiva, el promedio de todo el hospital (mensual) contra el de una especialidad (semestral): miden universos distintos.
- Diferencias pequeñas (uno o dos días) entre unidades: ninguna fuente aclara si incluye primera vez y control, ni si cuenta días hábiles o calendario (salvo Aguadas y Bogotá).
- Promedios ponderados que incluyan Bogotá: no publica número de citas.
- Una **IPS** de Clicsalud contra un hospital, red o subred: Clicsalud es una fuente agregada del Ministerio de Salud con lo que **reportó cada IPS**, no una publicación del propio hospital. Mezcla IPS públicas y privadas y la fuente no trae un campo que diga cuál es cuál. Además **termina en 2021-T3**: no sirve para hablar de la espera actual.
- La misma institución en Clicsalud y en su propia fuente (por ejemplo una subred de Bogotá): son unidades distintas en la API; Clicsalud les agrega " (Municipio)" al nombre cuando coincide con otra unidad.

Además, el ETL **excluye** datos con errores verificados contra la fuente (meses de Neiva con etiquetas invertidas, totales anuales cargados como trimestre en Colón, entre otros) y periodos con menos de 10 citas. La lista completa y la verificación del valor de Psiquiatría en Colón están en [docs/verificacion.md](docs/verificacion.md).

## Correrlo en local

Requisitos: Python 3.12. Docker es opcional.

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows (Linux/Mac: source .venv/bin/activate)
pip install -r requirements-dev.txt

python -m etl.run                 # descarga los datasets y llena data/local.db (SQLite)
uvicorn app.main:app --reload     # http://localhost:8000
pytest                            # pruebas
```

Sin `DATABASE_URL` todo usa SQLite en `data/local.db`. Con Docker se levanta Postgres + API: `docker compose up --build` y luego `DATABASE_URL=postgresql+psycopg://citas:citas_local@localhost:5432/citas python -m etl.run`.

## Despliegue (planes gratis)

1. **Supabase (base de datos).** Crea un proyecto y copia la cadena de conexión en *Project Settings → Database → Connection string*, modo **Session pooler** (Render no tiene IPv6 y la conexión directa de Supabase la usa).
2. **GitHub Actions (ETL).** En el repo: *Settings → Secrets and variables → Actions → New repository secret*, nombre `DATABASE_URL`, valor la cadena del paso 1. En la pestaña *Variables* crea `DB_SCHEMA` = `citas_api`. Corre el workflow **ETL semanal** a mano una vez (*Actions → ETL semanal → Run workflow*). Después corre solo cada lunes. El workflow **Keepalive diario** usa el mismo secreto: consulta la base todos los días para que Supabase no la pause y falla (GitHub te manda un correo) si la última carga del ETL tiene más de 8 días o si la API no responde.
3. **Render (API).** *New → Web Service*, conecta este repo, elige **Docker** y el plan **Free**. En *Environment* agrega `DATABASE_URL` y `DB_SCHEMA` = `citas_api`. En *Settings → Health Check Path* pon `/health`.

**Schema propio.** La base de Supabase se comparte con otros proyectos, así que las tablas de esta API viven en el schema `citas_api`. La API y el ETL lo crean si no existe (`CREATE SCHEMA IF NOT EXISTS`) y cada conexión fija `search_path` a ese schema. Sin `DB_SCHEMA`, las tablas van a `public`. Con SQLite (local y tests) la variable se ignora. Si `/health` responde pero los endpoints salen vacíos, revisa que `DB_SCHEMA` sea igual en Render y en GitHub. Al arrancar, la API y el ETL activan RLS (sin políticas) en sus tablas: así los roles `anon` y `authenticated` de Supabase no pueden leerlas aunque alguien exponga el schema en la API REST. La conexión debe usar el usuario `postgres` (dueño de las tablas), que no está sujeto a RLS.

Los secretos van solo en Render y en GitHub Secrets, nunca en el código. Copia `.env.example` a `.env` si quieres una base remota en local.

## Qué revisar si algo se cae

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| La primera petición tarda 30–60 s | Render duerme el servicio gratis tras ~15 min sin uso | Es normal; la landing lo avisa. Para la demo, abre la URL un minuto antes |
| `/health` responde `"db": "error"`, o el ETL o el keepalive fallan con `base de datos no disponible` / `la base no respondió` | Supabase **pausó el proyecto** (plan gratis: ~7 días sin actividad) o cambió la contraseña | Ver *Supabase pausado* abajo |
| Correo de GitHub: falló **Keepalive diario** | La base no respondió, el ETL lleva más de 8 días sin cargar o la API no responde | Abre la ejecución: la última línea `problema` dice cuál. Si es la base, ver abajo; si es el ETL, ver la fila siguiente |
| `/estado` muestra una última carga vieja | El workflow del ETL falló o GitHub lo desactivó (60 días sin commits en el repo; el keepalive no cuenta como actividad) | Mira *Actions → ETL semanal*; si está desactivado, actívalo y córrelo a mano |
| Correo de GitHub: falló **ETL semanal** (código de salida 1) | Alguna fuente falló aun después de 3 intentos (datos.gov.co caído o un hospital cambió columnas) | Las demás fuentes **sí se cargaron**. El log dice cuál falló (`fuente con error`); si fue la red, vuelve a correrlo; si cambió el formato, ajusta su función en `etl/transformar.py` |
| Aparece una especialidad rara (en minúsculas o duplicada) | Un hospital escribió el nombre distinto | Agrega la equivalencia en `etl/especialidades.py` |
| Render falla al construir | Cambió una dependencia | Revisa el job `docker` del CI, que construye la misma imagen |

Los logs de la API y del ETL son JSON (una línea por evento): en Render están en *Logs* y en GitHub en la ejecución del workflow.

### Supabase pausado: cómo reactivarlo

Supabase pausa los proyectos gratis tras unos 7 días sin actividad. Así pasó el 9 de noviembre de 2026: la última carga era del 2 de noviembre y el ETL semanal (que esa semana corrió a las 21:19 UTC, unos 40 minutos después de cumplirse los 7 días) falló a los 14 segundos, todo indica que porque la base ya estaba pausada. El workflow **Keepalive diario** existe para evitarlo.

1. Entra a [supabase.com/dashboard](https://supabase.com/dashboard), abre el proyecto y pulsa **Restore project** (tarda unos minutos). Los datos no se pierden; un proyecto pausado más de 90 días ya no se puede restaurar desde el panel.
2. Revisa que la cadena de *Connect → Session pooler* siga igual a `DATABASE_URL` en Render y en GitHub Secrets (puede cambiar si se restaura en otro servidor).
3. Corre a mano *Actions → ETL semanal → Run workflow* y luego *Actions → Keepalive diario → Run workflow*. Los dos deben quedar en verde y `/estado` debe mostrar la carga de hoy.
4. Si el keepalive sigue en verde pero Supabase vuelve a pausar, revisa que el workflow no esté desactivado (*Actions → Keepalive diario*).

Códigos de salida del ETL: `0` todo bien, `1` al menos una fuente falló (las demás se cargan), `2` la base no respondió.

## Estructura

```
app/        API FastAPI (rutas, modelos, logs y métricas de latencia, landing)
etl/        fuentes, descarga, transformación por hospital y carga
tests/      pytest de la API y del ETL
docs/       fuentes, licencias y supuestos
.github/    CI (tests + build Docker), ETL semanal y keepalive diario
```

## Licencia

Código bajo licencia MIT. Los datos son de cada hospital y del Ministerio de Salud vía datos.gov.co (CC BY-SA 4.0) y de la Secretaría Distrital de Salud vía el portal de Bogotá (CC BY 4.0). Ver [docs/fuentes.md](docs/fuentes.md).

---

## English

How many days does a patient wait for a medical appointment in Colombia? Some public hospitals publish their own indicator on datos.gov.co, each with different columns, periods and formats, and the Ministry of Health published in Clicsalud what thousands of public and private providers (IPS) reported between 2016 and 2021. This project **downloads, cleans and unifies** them with a pandas ETL and serves them through a public REST API.

```
datos.gov.co and Bogotá's portal (one dataset per hospital, network or sub-network, plus Clicsalud) → pandas ETL (GitHub Actions, weekly) → PostgreSQL (Supabase) → FastAPI (Render)
```

- **Demo:** [https://datos-abiertos-citas-api.onrender.com](https://datos-abiertos-citas-api.onrender.com) · docs at [/docs](https://datos-abiertos-citas-api.onrender.com/docs) (free tier: the first request may take up to a minute)
- **Sources, licenses and assumptions** (Spanish): [docs/fuentes.md](docs/fuentes.md)

### Endpoints

| Route | Returns |
|---|---|
| `GET /` | Landing page with live examples and a status panel |
| `GET /docs` | Interactive OpenAPI docs |
| `GET /health` | API and database health |
| `GET /estado` | Hospitals, records, last ETL run and p50/p95 latency |
| `GET /hospitales?depto=&municipio=&tipo=&limit=&offset=` | Units included: hospitals, networks, sub-networks and IPS (100 per page, max 1000). `tipo` accepts several comma-separated values, e.g. `tipo=hospital,red,subred`, on every endpoint |
| `GET /especialidades` | Available specialties |
| `GET /oportunidad?especialidad=&depto=&municipio=&tipo=&hospital_id=&definicion=&desde_anio=&hasta_anio=&limit=&offset=` | Average waiting days by unit, specialty and period |
| `GET /resumen?agrupar_por=&especialidad=&depto=&municipio=&tipo=&definicion=&granularidad=&desde_anio=&hasta_anio=&limit=&offset=` | Average wait grouped by municipality, specialty and year (or whatever `agrupar_por` says) |
| `GET /ranking?especialidad=&tipo=&depto=&definicion=&granularidad=&desde_anio=&hasta_anio=&limit=` | Units with the longest waits per specialty, using their most recent period |

**`/resumen`** groups by the fields in `agrupar_por` (comma-separated: `departamento`, `municipio`, `especialidad`, `anio`, `periodo`, `tipo`; default `municipio,especialidad,anio`) and **always** also by `definicion` and `granularidad`, so numbers that can't be compared are never mixed. Each group returns `dias_espera`, `metodo` (`ponderado` = weighted by appointments when every record has them; `simple` otherwise, e.g. Bogotá), `registros`, `registros_con_citas`, `citas`, `unidades` and `mediana_unidades`: the median across units (first each unit's simple average within the group, then the median of those values). With `agrupar_por=periodo` each unit contributes one value, so it is the median across providers for each Clicsalud quarter or half-year: `/resumen?agrupar_por=periodo&tipo=ips&depto=Antioquia&especialidad=odonto`.

**`/ranking`** builds one group per specialty, definition and granularity. For each unit it takes its **most recent** record since `desde_anio` (default: current year minus 2) and sorts units from longest to shortest wait; `limit` is the number of units per group (default 10). Each unit states the `periodo` its value comes from, since not all of them publish at the same pace.

**Historical data.** `/hospitales`, `/oportunidad`, `/resumen` and `/ranking` include a `historico` field: `true` when the value comes from a source that stopped publishing before 2023 (today only Clicsalud, which ends in 2021-Q3). In `/resumen` it is `true` only if the whole group is historical. It is computed from the data, so any other source that stops publishing gets flagged automatically. To keep only recent data use `desde_anio=2023`; `desde_anio` and `hasta_anio` (inclusive) work on `/oportunidad`, `/resumen` and `/ranking`. Without them, `/oportunidad` and `/resumen` return everything, as before.

Each record includes `granularidad` (`mes` = month, `trimestre` = quarter, `semestre` = half-year) and `definicion` (`solicitud`: from the day the appointment was requested; `fecha_deseada`: from the date the patient asked for), because hospitals don't publish the same way.

### What can be compared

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

### Run locally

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

### Deployment (free tiers)

1. **Supabase (database).** Create a project and copy the connection string from *Project Settings → Database → Connection string*, **Session pooler** mode (Render has no IPv6, which Supabase's direct connection uses).
2. **GitHub Actions (ETL).** In the repo: *Settings → Secrets and variables → Actions → New repository secret*, name `DATABASE_URL`. Under the *Variables* tab create `DB_SCHEMA` = `citas_api`. Run the **ETL semanal** workflow once by hand; it then runs every Monday. The **Keepalive diario** workflow uses the same secret: it queries the database every day so Supabase does not pause it, and fails (GitHub emails you) if the last ETL run is older than 8 days or the API does not respond.
3. **Render (API).** *New → Web Service*, connect this repo, choose **Docker** and the **Free** plan. Add `DATABASE_URL` and `DB_SCHEMA` = `citas_api` under *Environment* and set *Health Check Path* to `/health`.

**Own schema.** The Supabase database is shared with other projects, so this API's tables live in the `citas_api` schema. The API and the ETL create it if missing (`CREATE SCHEMA IF NOT EXISTS`) and every connection sets `search_path` to it. Without `DB_SCHEMA` the tables go to `public`; SQLite (local and tests) ignores it. If `/health` works but endpoints come back empty, check that `DB_SCHEMA` matches in Render and GitHub. On startup the API and the ETL enable RLS (with no policies) on their tables, so Supabase's `anon` and `authenticated` roles cannot read them even if someone exposes the schema in the REST API. The connection must use the `postgres` user (the tables' owner), which RLS does not apply to.

Secrets live only in Render and GitHub Secrets, never in the code.

### What to check if something goes down

| Symptom | Likely cause | What to do |
|---|---|---|
| First request takes 30–60 s | Render's free service sleeps after ~15 min idle | Expected; the landing page says so. Open the URL a minute before a demo |
| `/health` returns `"db": "error"`, or the ETL or keepalive fail with `base de datos no disponible` / `la base no respondió` | Supabase **paused the project** (free tier: ~7 days idle) or the password changed | See *Supabase paused* below |
| GitHub email: **Keepalive diario** failed | The database did not respond, the last ETL run is older than 8 days, or the API is down | Open the run: the last `problema` line says which. Database → see below; ETL → see next row |
| `/estado` shows an old last ETL run | The ETL workflow failed or GitHub disabled it (60 days without commits; the keepalive does not count as activity) | Check *Actions → ETL semanal*; re-enable and run it by hand |
| GitHub email: **ETL semanal** failed (exit code 1) | A source still failed after 3 attempts (datos.gov.co down or a hospital changed its columns) | The other sources **were loaded**. The log names the failing one (`fuente con error`); rerun it if it was the network, or fix its function in `etl/transformar.py` |
| A strange specialty shows up | A hospital spelled it differently | Add the mapping in `etl/especialidades.py` |
| Render build fails | A dependency changed | Check the CI `docker` job, which builds the same image |

API and ETL logs are JSON lines: in Render under *Logs*, and in GitHub inside each workflow run.

#### Supabase paused: how to restore it

Supabase pauses free projects after about 7 days without activity. That happened on November 9, 2026: the last load was from November 2 and the weekly ETL (which ran at 21:19 UTC that week, about 40 minutes after the 7 days were up) failed after 14 seconds, most likely because the database was already paused. The **Keepalive diario** workflow exists to prevent it.

1. Go to [supabase.com/dashboard](https://supabase.com/dashboard), open the project and click **Restore project** (takes a few minutes). Data is kept; a project paused for more than 90 days can no longer be restored from the dashboard.
2. Check that the *Connect → Session pooler* string still matches `DATABASE_URL` in Render and GitHub Secrets.
3. Run *Actions → ETL semanal → Run workflow* by hand, then *Actions → Keepalive diario → Run workflow*. Both should be green and `/estado` should show today's load.
4. If the keepalive is green but Supabase pauses again, make sure the workflow is not disabled (*Actions → Keepalive diario*).

ETL exit codes: `0` all good, `1` at least one source failed (the others are loaded), `2` the database did not respond.

### License

Code under the MIT license. Data belongs to each hospital and the Ministry of Health via datos.gov.co (CC BY-SA 4.0) and to Bogotá's Health Department via Bogotá's portal (CC BY 4.0).
