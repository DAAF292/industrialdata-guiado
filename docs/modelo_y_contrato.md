# Modelo y contrato de datos

Planta **ficticia** con datos **sintéticos** (escenario de referencia: semilla 42, 6 máquinas, 24 horas, periodo `[2026-01-12T00:00Z, 2026-01-13T00:00Z)`).

## Preguntas del responsable de planta

| Pregunta | Utilidad | Datos necesarios |
|---|---|---|
| ¿Qué máquinas presentan anomalías y cuándo? | Priorizar revisiones | Telemetría y límites operativos del catálogo |
| ¿Cuándo hay paradas y consumo sin producción? | Separar lo previsto de lo imprevisto | Potencia, producción y mantenimiento |
| ¿Qué equipos consumen más energía por unidad correcta? | Comparar eficiencia | Potencia y producción, con cobertura suficiente |
| ¿Qué conclusiones limitan los datos? | No decidir sobre huecos | Cobertura, rechazos, duplicados y conflictos |

## Modelo

```mermaid
erDiagram
  MACHINES ||--|{ SENSORS : tiene
  SENSORS ||--o{ TELEMETRY : emite
  MACHINES ||--o{ PRODUCTION : declara
  MACHINES ||--o{ MAINTENANCE : recibe
  MACHINES ||--o{ EPISODES : acumula
  MACHINES ||--o{ METRICS : "por hora"
  SENSORS ||--|| QUALITY : resume
  MACHINES { text machine_id PK
    text machine_type
    text location }
  SENSORS { text sensor_id PK
    text machine_id FK
    text variable
    text unit }
  TELEMETRY { text sensor_id PK
    text timestamp_utc PK
    text event_id
    float value }
  PRODUCTION { text production_id PK
    text machine_id FK
    text start_utc
    text end_utc }
  MAINTENANCE { text maintenance_id PK
    text machine_id FK
    bool planned }
```

En PostgreSQL están `machines`, `sensors`, `catalog_settings` (clave y valor JSON: `version`, `start`, `end`, `windows`, `idle_kw`) y `runs` (registro de cargas). Las demás entidades son ficheros Parquet de cada instantánea. Las claves de esos ficheros las garantiza el pipeline, no una restricción de base de datos.

### Cardinalidades y relación máquina–sensor

- Los motores (M01, M02) tienen 3 sensores: temperatura, vibración y potencia. Las bombas (M03, M04) y los compresores (M05, M06) añaden presión. Total: **22 sensores**.
- **sensor → máquina es una función:** cada `sensor_id` pertenece exactamente a una máquina.
- **máquina → sensor no es una función:** cada máquina tiene 3 o 4 sensores.
- **(máquina, variable) → sensor es una función parcial:** `UNIQUE(machine_id, variable)` impide dos sensores de la misma variable. Es parcial porque un motor no tiene presión.
- Producción: varios intervalos por máquina, sin solapes. Mantenimiento: varios registros por máquina.

## Fuentes y originales

### Por qué JSON Lines, CSV y SQL son fuentes distintas

No cambian solo de extensión: representan datos de forma diferente, fallan de forma diferente y el pipeline las trata de forma diferente.

| Fuente | Cómo representa los datos | Qué garantiza por sí misma | Cómo la trata el sistema |
|---|---|---|---|
| Telemetría en JSON Lines | Un objeto por línea, con nombres de campo y tipos JSON (texto, número, booleano) | Nada entre líneas: ni esquema común ni claves | Valida línea a línea; una línea inválida va a cuarentena y las demás siguen |
| Producción y mantenimiento en CSV | Tabla de texto con una cabecera | Ni tipos ni claves: todo llega como texto | Exige la cabecera exacta y convierte fechas, enteros y booleanos; un error aborta la carga |
| Catálogo en PostgreSQL (SQL) | Tablas relacionadas que se consultan, no un fichero que se lee | Tipos y restricciones del esquema, como claves y `UNIQUE(machine_id, variable)` | Se consulta en cada carga y se guarda una copia en la instantánea (`catalog.json`) |

La telemetría son muchos registros independientes que pueden llegar con errores o tarde. Producción y mantenimiento son tablas pequeñas y planas que se usan completas: aceptar solo una parte podría dar totales de unidades o clasificaciones de paradas equivocados. El catálogo es la referencia contra la que se validan las otras fuentes, así que necesita relaciones y restricciones.

### Por qué se conserva el original

- **Trazabilidad:** cada fila aceptada y cada rechazo apunta a fichero, línea y SHA256. Sin el original no se podría comprobar de dónde salió un valor que justifica una incidencia.
- **Silver no permite reconstruirlo:** normaliza las fechas, guarda las observaciones consolidadas y deja fuera los duplicados y los rechazos.
- **Revisar decisiones:** ante un conflicto prevalece el primer valor aceptado, pero eso no demuestra que sea el correcto. El original y la cuarentena permiten investigarlo.
- **Reprocesar:** si cambian las reglas o el catálogo, se puede volver a calcular desde los mismos datos en un `DATA_ROOT` nuevo.
- **Detectar cambios:** cada carga compara el SHA256 de las fuentes ya consolidadas y se detiene si alguna cambió o falta. Esto detecta la alteración, pero no sustituye a una copia de seguridad.

## Contratos

### Tiempo

- UTC con zona explícita (`Z`). Una fecha sin zona se rechaza (`timezone_required`).
- Intervalos semiabiertos `[inicio, fin)`. La telemetría admite además el punto final del catálogo, solo como vecino para integrar energía; no cuenta como muestra esperada.
- Cadencia esperada: 60 s. Una observación fuera de la rejilla se rechaza (`off_grid`).
- `ingested_at_utc` no se limita al periodo: un dato puede llegar tarde.
- Mantenimiento sin `end_utc` (abierto): se cierra a efectos del análisis en el final del catálogo.
- El panel muestra las fechas en **UTC** y lo indica.

### Identidad, duplicados y conflictos

| Situación | Decisión |
|---|---|
| Identidad de observación | `sensor_id + timestamp_utc` |
| Misma clave y mismos máquina, variable, unidad y valor | `duplicate`, aunque cambien `event_id` o la recepción |
| Misma clave y distinto contenido | Rechazo `conflicting_value`; **prevalece la primera aceptada** |
| Mismo `event_id` en claves distintas | Rechazo `event_id_collision` |

Reconciliación de cada carga: `input = accepted_new + duplicates + rejected` (categorías excluyentes).

### Datos inválidos, anómalos y desconocidos

- **Inválido** (cuarentena, con motivo, fichero, línea y SHA256): JSON ilegible, sensor desconocido, máquina, variable o unidad que no coinciden, fecha ilegible o sin zona, fuera de periodo, valor no numérico, fuera del rango **físico** o fuera de rejilla.
- **Anómalo pero válido:** superar el rango **operativo**. Se conserva y puede generar un episodio.
- **Desconocido:** una medición ausente no es cero y una producción desconocida no es producción cero.
- Un CSV de producción o mantenimiento inválido (esquema, máquina inexistente, ID repetido, intervalo incorrecto o solape de producción) **aborta toda la carga**: no se publica nada parcial.

### Integración y huérfanos

La producción se busca por máquina entre intervalos no solapados, sin producto cartesiano. Una muestra solo tiene producción conocida si un intervalo la cubre entera. La telemetría con máquina o sensor inexistente queda en cuarentena. Las métricas se agregan por máquina y hora, y las unidades totales se conservan (`test_join_totals_and_rejections`).

### Publicación, fallos y llegadas tardías

- Cada carga escribe en `snapshots/<run_id>/`. Solo al terminar se sustituye `current.json` de forma atómica; el panel lee ese puntero.
- Si falla, se guarda un informe con `run_id` y estado `failed`, el puntero no cambia y el proceso termina con error.
- Los originales no se modifican: si cambia o desaparece una fuente ya consolidada, la carga se detiene.
- Un lote tardío es un fichero nuevo. Se parte de las observaciones consolidadas y se recalculan episodios y métricas de todo el periodo.
- `episode_id` se deriva de máquina, sensor, regla e inicio: no cambia entre cargas si el inicio no cambia. Un episodio se cierra cuando deja de cumplirse la condición o hay un hueco superior a 1,5 cadencias. Si un dato tardío adelanta el inicio, cambia el identificador.

### Procedencia

| Dato exigido | Dónde queda |
|---|---|
| `source_file`, SHA256 y línea | Cada fila de Silver y cada rechazo |
| Filas por fichero | `files.json` de la instantánea |
| `run_id` y fecha de ingesta | `report.json` y tabla `runs`; `first_run_id` en telemetría |
| Versión de esquema o catálogo | `catalog.json` de la instantánea (`1.0`) y `manifest.json` |

### Capas

| Capa | Contenido |
|---|---|
| Raw (`data/raw`, `data/late`) | Originales y manifiesto |
| Silver | `telemetry`, `production`, `maintenance` en Parquet |
| Gold | `episodes`, `metrics`, `quality` en Parquet e incidencias en Avro |
| Quarantine | `rejections.json` |

## Diccionario

| Fuente / tabla | Campo | Tipo | Unidad / zona | Obligatorio | Restricciones |
|---|---|---|---|---|---|
| Telemetría (JSON Lines) | `event_id` | texto | — | Sí | No vacío; no reutilizable en otra clave |
| | `sensor_id` | texto | — | Sí | Existe en el catálogo |
| | `machine_id`, `variable`, `unit` | texto | °C, mm/s, kW, bar | Sí | Coinciden con el sensor |
| | `timestamp_utc` | fecha ISO 8601 | UTC | Sí | En periodo y rejilla |
| | `value` | número | según `unit` | Sí | Finito, no booleano, en rango físico |
| | `ingested_at_utc` | fecha ISO 8601 | UTC | Sí | Con zona |
| Producción (CSV) | `production_id` | texto | — | Sí | Único |
| | `machine_id` | texto | — | Sí | Existe |
| | `start_utc`, `end_utc` | fecha | UTC | `end_utc` admite vacío (se toma el fin del catálogo) | Dentro del periodo; sin solapes |
| | `product_id` | texto | — | Sí | — |
| | `units_ok`, `units_rejected` | entero | unidades | Sí | ≥ 0 |
| Mantenimiento (CSV) | `maintenance_id` | texto | — | Sí | Único |
| | `machine_id`, `start_utc` | texto, fecha | UTC | Sí | Máquina existente |
| | `end_utc` | fecha | UTC | No (abierto) | Posterior al inicio |
| | `planned` | `true`/`false` | — | Sí | Solo esos dos valores |
| | `intervention_type` | texto | — | Sí | Sin datos personales |
| `machines` | `machine_id` (PK), `machine_type`, `location` | texto | — | Sí | — |
| `sensors` | `sensor_id` (PK), `machine_id` (FK), `variable`, `unit` | texto | — | Sí | `UNIQUE(machine_id, variable)` |
| | `expected_period_s` | entero | segundos | Sí | > 0 |
| | `operational_min/max`, `physical_min/max` | real | según `unit` | Sí | Parámetros didácticos |
| `catalog_settings` | `key` (PK), `value` | texto, JSONB | — | Sí | `version`, `start`, `end`, `windows`, `idle_kw` (0,1 kW) |
| `runs` | `run_id` (PK), `started_at`, `finished_at`, `status`, `summary`, `error` | — | UTC | `run_id`, `started_at`, `status` | — |

## Indicadores

| Indicador | Unidad | Granularidad | Fórmula | No evaluable | Prueba asociada |
|---|---|---|---|---|---|
| Cobertura de sensor | fracción | sensor y periodo completo | marcas válidas distintas / marcas esperadas en `[inicio, fin)` | — | `test_quality_counts` |
| Duplicados y rechazos | n.º y % de recepciones | carga | cada categoría / `input`; los conflictos son un subconjunto de los rechazos | `input = 0` | `test_quality_counts` |
| Energía | kWh | máquina y hora | Σ potencia izquierda (kW) × segundos válidos recortados / 3600; solo pares separados ≤ 1,5 cadencias | Sin pares válidos: 0 kWh con cobertura 0, que no significa consumo cero | `test_A5_*`, `test_constant_power_and_gap` |
| Intensidad energética | kWh/unidad correcta | máquina y hora | energía / unidades correctas | cobertura energética < 95 %, producción incompleta, intervalo cruzado o 0 unidades | `test_A6_*`, `test_zero_and_missing_production` |
| Rechazo de producción | fracción | máquina y hora | rechazadas / (correctas + rechazadas) | denominador 0 | `test_join_totals_and_rejections` comprueba los totales |
| Paradas | s | episodio | muestras con producción cero conocida y potencia ≤ 0,1 kW, al menos 10 seguidas; planificada o imprevista | producción desconocida | `test_expected_episodes`, `test_A4_*` |
| Incidencias | n.º, duración, regla, severidad | máquina y regla | temperatura ≥ 5 muestras sobre el límite; vibración ≥ 3; hueco, consumo o parada ≥ 10 | — | `test_expected_episodes` |

### Filtros y duración de paradas

- **Panel:** filtra por máquina y por periodo en horas UTC. Las métricas se seleccionan por la hora de inicio; los episodios, si intersectan el periodo, y muestran su duración completa. La cobertura por sensor es la del histórico completo, y los rechazos y la reconciliación, los de la última carga.
- **Indicadores:** la cobertura usa solo observaciones aceptadas; la energía, solo potencia aceptada; la intensidad y el rechazo de producción, las unidades de producción de la misma máquina y hora.
- **Duración de paradas:** suma de `duration_s` por clase (`planned_stop`, `unplanned_stop`). Una muestra no puede pertenecer a ambas clases, así que no hay doble cómputo dentro de una máquina. En la referencia: 600 s planificadas y 600 s imprevistas. El estado desconocido es de 0 s porque potencia y producción están completas; el sistema no lo publica como indicador.

## Límites conocidos del modelo

- El análisis usa el periodo completo del catálogo como operación planificada: **no aplica las ventanas `windows`**. No distingue una parada fuera de horario.
- Los **periodos desconocidos** no se guardan como paradas; solo se ven en la cobertura y en los episodios `missing_*`.
- La severidad es siempre `didactica`.
- Al reaplicar el catálogo en PostgreSQL solo se actualizan el periodo esperado y los límites operativos de un sensor existente, no sus límites físicos ni su unidad. Un cambio de catálogo exige un `DATA_ROOT` nuevo.
