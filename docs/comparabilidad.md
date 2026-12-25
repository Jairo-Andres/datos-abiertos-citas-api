# Qué se puede comparar

[← Volver al README](../README.md)

Los hospitales no miden la espera de la misma forma, así que no todos los números se pueden poner lado a lado. Resumen (detalle en [docs/fuentes.md](fuentes.md) y [docs/verificacion.md](verificacion.md)):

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

Además, el ETL **excluye** datos con errores verificados contra la fuente (meses de Neiva con etiquetas invertidas, totales anuales cargados como trimestre en Colón, entre otros) y periodos con menos de 10 citas. La lista completa y la verificación del valor de Psiquiatría en Colón están en [docs/verificacion.md](verificacion.md).
