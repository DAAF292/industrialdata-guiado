# IndustrialData · Plataforma de telemetría industrial

**Práctica individual · Sistemas de Big Data (UT1, RA1) · IES Ataulfo Argenta · Curso 2026–2027**

Plataforma reproducible que integra telemetría, producción y mantenimiento de una planta **ficticia** con datos **sintéticos**. Detecta incidencias con reglas explicables, calcula energía e indicadores y muestra qué conclusiones limitan los datos.

[Informe técnico](reports/informe.pdf) · [Modelo y diccionario](docs/modelo_y_contrato.md) · [Pruebas P01–P11](reports/pruebas.md) · [Rendimiento y coste](reports/rendimiento.md) · [Notebook](notebooks/01_evidencias_guiadas.ipynb) · [Vídeo](docs/demo_industrialdata.webm) (4:31, sin voz; [cómo se grabó](docs/guion_video.md))

## Entrega y evidencias

Versión de entrega: etiqueta `v1.0`.

| Qué se pide | Dónde está |
|---|---|
| Informe técnico (10 páginas sin anexos) | [informe.pdf](reports/informe.pdf) · [fuente](reports/informe.md) |
| Vídeo de 3–5 minutos | [4:31, sin voz](docs/demo_industrialdata.webm) · [cómo se grabó](docs/guion_video.md) |
| A1–A6 y A7 | [alumno.py](src/industrialdata/alumno.py) · [experimentos.py](src/industrialdata/experimentos.py) |
| Pruebas propias y aceptación P01–P11 | [test_propios.py](tests/test_propios.py) · [pruebas.md](reports/pruebas.md) |
| Modelo, diccionario e indicadores | [modelo_y_contrato.md](docs/modelo_y_contrato.md) |
| Formatos, motores, volúmenes y coste | [rendimiento.md](reports/rendimiento.md) · [evidencias JSON](reports/evidencias/) · [notebook](notebooks/01_evidencias_guiadas.ipynb) |
| Muestra y escenarios de referencia | [sample_data/](sample_data/README.md) |
| Aportaciones individuales | [aportaciones.md](docs/aportaciones.md) |
| Ayudas utilizadas, incluida IA | [decisiones.md](docs/decisiones.md) y apartado 7 del informe |

## El problema

Las mediciones, los partes de producción y el mantenimiento están separados. Hay duplicados, llegadas tardías, conflictos, entradas inválidas y sensores que dejan de informar. El responsable de planta necesita saber qué máquinas presentan anomalías, cuándo hay paradas, qué equipos consumen más energía por unidad correcta y qué conclusiones no se pueden sacar.

## Autoría

| Proporcionado por el curso | Trabajo de la práctica |
|---|---|
| Docker, PostgreSQL y persistencia | A1 validación y A2 duplicados y conflictos |
| Simulador y catálogo | A3 umbrales y A4 consumo y paradas |
| Lectura, trazabilidad y publicación atómica | A5 energía y A6 intensidad evaluable |
| Integración temporal, agrupador y panel | A7 agregación pandas/Spark |
| Scripts de medición y pruebas públicas | Pruebas propias, experimentos y análisis |

**Ayuda de IA declarada:** A1–A7, las pruebas propias, las verificaciones y la documentación se han hecho con Claude. Detalle en [decisiones.md](docs/decisiones.md) y en el informe.

## Arquitectura

```mermaid
flowchart LR
  G["Simulador"] --> R["Raw: originales"]
  R --> V["A1 validar + A2 duplicados"]
  DB[("PostgreSQL: catálogo y cargas")] --> V
  V --> Q["Cuarentena con motivo"]
  V --> S["Silver (Parquet)"]
  S --> B["A3–A6: reglas, energía, intensidad"]
  B --> P["Gold + publicación atómica"]
  P --> UI["Panel Streamlit"]
  S --> E["A7: pandas / PySpark"]
```

## Requisitos

Git, Docker Desktop con motor Linux y conexión para la primera construcción. No hace falta instalar Python ni PostgreSQL.

## Puesta en marcha

```powershell
git clone https://github.com/DAAF292/industrialdata-guiado.git
```

Desde la carpeta del repositorio (en Linux o macOS, `cp` en lugar de `Copy-Item`):

```powershell
Copy-Item .env.example .env
```

```console
docker compose config --quiet
docker compose build pipeline
docker compose up -d --wait db dashboard
docker compose run --rm pipeline python scripts/check_infra.py
docker compose run --rm simulator
docker compose run --rm pipeline
docker compose run --rm pipeline python -m pytest -q
docker compose down
```

**Resultado esperado:** 31 697 entradas = 31 691 nuevas + 1 duplicada + 5 rechazadas, 6 episodios y 79 pruebas correctas. El panel está en <http://localhost:8503> (cambia `DASHBOARD_PORT` en `.env` si el puerto está ocupado). La contraseña de ejemplo es solo para uso local.

El simulador usa semilla 42, 6 máquinas y 24 horas. Admite `--seed`, `--machines` y `--minutes`; para parámetros distintos usa otro `DATA_ROOT`, porque nunca sobrescribe originales.

### Repetición, lote tardío y persistencia

Una segunda ejecución de `pipeline` no añade observaciones. El lote tardío añade exactamente una:

```console
docker compose run --rm pipeline python -c "import shutil; shutil.copyfile('/data/late/telemetry_002.jsonl','/data/raw/telemetry_002.jsonl')"
docker compose run --rm pipeline
docker compose run --rm pipeline python scripts/persistence.py before
docker compose down
docker compose up -d --wait db dashboard
docker compose run --rm pipeline python scripts/persistence.py after
```

Para probar el reinicio del motor, reinicia Docker Desktop entre `before` y `after`. **No uses `down -v`** si quieres conservar la base de datos. El SQL se inicializa al crear un volumen vacío; editarlo no migra una base existente.

### Experimentos

```console
docker compose run --rm pipeline python scripts/maths.py
docker compose run --rm pipeline python scripts/benchmark.py
docker compose --profile spark build spark
docker compose --profile spark run --rm spark
docker compose run --rm pipeline python scripts/validate_volume.py --minutes 4600 --name volume100k
docker compose run --rm pipeline python scripts/validate_volume.py --minutes 46000 --name volume1m
```

Spark se ejecuta en **modo local** (`local[2]`). El notebook **lee** los resultados de estos scripts; ejecuta antes las mediciones en la demo y en los perfiles. Necesita además Jupyter y matplotlib, que no están en la imagen (se usaron nbconvert 7.16.6, ipykernel 6.29.5 y matplotlib 3.10.1 en un contenedor temporal).

## Panel

![Estado e incidencias](docs/capturas/panel_incidencias.jpg)
![Producción y energía](docs/capturas/panel_energia.jpg)
![Calidad y trazabilidad](docs/capturas/panel_calidad.jpg)

## Resultados principales

- Se detectan los seis escenarios con la máquina, la regla y las horas esperadas.
- El consumo sin producción de M04 sube un 20 % la energía por unidad en su hora, pero solo un 0,7 % en el total diario.
- Un hueco de 10 minutos de potencia haría parecer una máquina un 18 % más eficiente; el sistema lo marca como no evaluable.
- Parquet ocupa unas 6 veces menos que CSV, pero usa más memoria pico en estas mediciones.

## Pruebas

79 pruebas: las proporcionadas y las propias de [tests/test_propios.py](tests/test_propios.py). El estado de P01–P11 y su evidencia están en [reports/pruebas.md](reports/pruebas.md).

## Limitaciones

- Datos sintéticos y regulares; una alerta por umbral no es un fallo confirmado.
- El análisis no aplica las ventanas planificadas del catálogo ni guarda los periodos desconocidos como paradas.
- El proceso trabaja en memoria y cada carga publica una copia completa sin política de retención.
- Spark en modo local no demuestra escalabilidad distribuida, y la comparación con pandas no lee las mismas columnas.
- El panel muestra las fechas en UTC.
- La tabla de evidencia del panel proporcionado enseña una fila de más: la muestra del instante final del episodio.

## Estructura

```text
src/industrialdata/   alumno.py (A1–A6), experimentos.py (A7) y módulos proporcionados
dashboard/            Panel proporcionado
tests/                Pruebas públicas y propias
scripts/              Mediciones y verificaciones
notebooks/            Notebook ejecutado
docs/                 Modelo, decisiones, guía y capturas
reports/              Informe, pruebas, rendimiento, figuras y evidencias
sample_data/          Muestra pequeña y escenarios de referencia
schemas/, sql/        Esquema Avro y esquema SQL
data/                 Datos generados (no se versionan)
```

## Referencias

[Plantilla y enunciado del curso](https://github.com/iesataulfoargentasor/industrialdata-ut1-guiado) · [Guía de actividades](docs/GUIA.md) · [Orden de arranque en Compose](https://docs.docker.com/compose/how-tos/startup-order/) · [Apache Spark 4.0.3](https://spark.apache.org/docs/4.0.3/)
