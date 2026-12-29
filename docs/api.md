# Guía de la API

[← Volver al README](../README.md)

## Rutas

| Ruta | Qué devuelve |
|---|---|
| `GET /` | Página con ejemplos en vivo y panel de estado |
| `GET /docs` | Documentación interactiva (OpenAPI) |
| `GET /health` | Estado de la API y de la base de datos: 200 si todo está bien, 503 si la base no responde |
| `GET /vivo` | Solo confirma que la API está encendida, sin consultar la base |
| `GET /estado` | Hospitales, registros, última carga del ETL (con las fuentes que fallaron) y latencia p50/p95 |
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

**`/resumen`** agrupa por los campos de `agrupar_por` (separados por coma: `departamento`, `municipio`, `especialidad`, `anio`, `periodo`, `tipo`; por defecto `municipio,especialidad,anio`) y **siempre** además por `tipo`, `definicion` y `granularidad`, para no mezclar números que no se pueden comparar. Cada grupo trae `dias_espera`, `metodo` (`ponderado` por citas si todos los registros traen citas; `simple` si alguno no, como Bogotá), `registros`, `registros_con_citas`, `citas`, `unidades` y `mediana_unidades`: la mediana entre unidades (primero el promedio simple de cada unidad en el grupo y luego la mediana de esos valores). Con `agrupar_por=periodo` cada unidad aporta un solo dato, así que es la mediana entre IPS de cada trimestre o semestre de Clicsalud: `/resumen?agrupar_por=periodo&tipo=ips&depto=Antioquia&especialidad=odonto`.

**`/ranking`** arma un grupo por especialidad, definición y granularidad. De cada unidad toma su registro **más reciente** desde `desde_anio` (por defecto, 2023: desde ese año los datos no se consideran históricos) y las ordena de mayor a menor espera; `limit` es el número de unidades por grupo (10 por defecto). Cada unidad dice de qué `periodo` es su dato, porque no todas publican al mismo ritmo.

**Caché y límite.** Los datos cambian una vez por semana, así que las respuestas se pueden guardar una hora (`Cache-Control`). Cada IP puede hacer 120 peticiones por minuto; si se pasa, la API responde 429 y `Retry-After` dice cuántos segundos esperar. `/health` y `/vivo` no tienen límite.

**Búsqueda.** `especialidad`, `depto` y `municipio` no distinguen mayúsculas ni tildes: `pediatria` encuentra `Pediatría`.

**Avisos.** `/oportunidad` y `/ranking` traen el campo `aviso`: un texto cuando el valor es inusual y no se pudo confirmar con la fuente, o `null`. El detalle está en [verificacion.md](verificacion.md).

**Datos históricos.** `/hospitales`, `/oportunidad`, `/resumen` y `/ranking` traen el campo `historico`: `true` cuando el dato viene de una fuente que dejó de publicar antes de 2023 (hoy solo Clicsalud, que termina en 2021-T3). En `/resumen` es `true` solo si todo el grupo es histórico. Se calcula con los datos: si otra fuente deja de publicar, se marca sola. Para quedarse solo con lo reciente, use `desde_anio=2023`; `desde_anio` y `hasta_anio` (inclusivos) funcionan en `/oportunidad`, `/resumen` y `/ranking`. Sin esos filtros, `/oportunidad` y `/resumen` devuelven todo, como antes.

Cada registro trae `granularidad` (`mes`, `trimestre` o `semestre`) y `definicion` (`solicitud`: desde que se pide la cita; `fecha_deseada`: desde la fecha para la cual se pidió), porque los hospitales no publican igual. Ver [docs/fuentes.md](fuentes.md).
