# Operación

[← Volver al README](../README.md)

## Despliegue (planes gratis)

1. **Supabase (base de datos).** Crea un proyecto y copia la cadena de conexión en *Project Settings → Database → Connection string*, modo **Session pooler** (Render no tiene IPv6 y la conexión directa de Supabase la usa).
2. **GitHub Actions (ETL).** En el repo: *Settings → Secrets and variables → Actions → New repository secret*, nombre `DATABASE_URL`, valor la cadena del paso 1. En la pestaña *Variables* crea `DB_SCHEMA` = `citas_api`. Corre el workflow **ETL semanal** a mano una vez (*Actions → ETL semanal → Run workflow*). Después corre solo cada lunes. El workflow **Keepalive diario** usa el mismo secreto: consulta la base todos los días para que Supabase no la pause y falla (GitHub te manda un correo) si la última carga del ETL tiene más de 8 días o si la API no responde.
3. **Render (API).** *New → Web Service*, conecta este repo, elige **Docker** y el plan **Free**. En *Environment* agrega `DATABASE_URL` y `DB_SCHEMA` = `citas_api`. En *Settings → Health Check Path* pon `/vivo` (con `/health`, si se cae la base, Render reiniciaría la API sin arreglar nada).

**Schema propio.** La base de Supabase se comparte con otros proyectos, así que las tablas de esta API viven en el schema `citas_api`. La API y el ETL lo crean si no existe (`CREATE SCHEMA IF NOT EXISTS`) y cada conexión fija `search_path` a ese schema. Sin `DB_SCHEMA`, las tablas van a `public`. Con SQLite (local y tests) la variable se ignora. Si `/health` responde pero los endpoints salen vacíos, revisa que `DB_SCHEMA` sea igual en Render y en GitHub. Al arrancar, la API y el ETL activan RLS (sin políticas) en sus tablas: así los roles `anon` y `authenticated` de Supabase no pueden leerlas aunque alguien exponga el schema en la API REST. La conexión debe usar el usuario `postgres` (dueño de las tablas), que no está sujeto a RLS.

Los secretos van solo en Render y en GitHub Secrets, nunca en el código. Copia `.env.example` a `.env` si quieres una base remota en local.

## Qué revisar si algo se cae

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| La primera petición tarda 30–60 s | Render duerme el servicio gratis tras ~15 min sin uso | Es normal; la landing lo avisa. Para la demo, abre la URL un minuto antes |
| `/health` responde 503 con `"db": "error"`, o el ETL o el keepalive fallan con `base de datos no disponible` / `la base no respondió` | Supabase **pausó el proyecto** (plan gratis: ~7 días sin actividad) o cambió la contraseña | Ver *Supabase pausado* abajo |
| Correo de GitHub: falló **Keepalive diario** | La base no respondió, el ETL lleva más de 8 días sin cargar o la API no responde | Abre la ejecución: la última línea `problema` dice cuál. Si es la base, ver abajo; si es el ETL, ver la fila siguiente |
| `/estado` muestra una última carga vieja | El workflow del ETL falló o GitHub lo desactivó (60 días sin commits en el repo; el keepalive no cuenta como actividad) | Mira *Actions → ETL semanal*; si está desactivado, actívalo y córrelo a mano |
| Correo de GitHub: falló **ETL semanal** (código de salida 1) | Alguna fuente falló aun después de 3 intentos (datos.gov.co caído o un hospital cambió columnas) | Las demás fuentes **sí se cargaron**. `/estado` dice cuál en `fuentes_con_error` y el log explica por qué (`fuente con error`); si fue la red, vuelve a correrlo; si cambió el formato, ajusta su función en `etl/transformar.py` |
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
