# Verificación

Ejecutada con Docker el 28-11-2026 y el 30-11-2026. El código de la práctica es el del commit `d4202f2`, sin cambios en las versiones posteriores. Las ejecuciones las lanzó el asistente de IA.

## Resultados

| Fecha | Comprobación | Resultado |
|---|---|---|
| 28-11 | `scripts/check_infra.py` y `pytest -m infra` | Correcto; 4 pruebas |
| 28-11 | `pytest` completo | 79 de 79 (incluyen las 4 anteriores) |
| 28-11 | Primera carga con PostgreSQL | 31 697 entradas = 31 691 nuevas + 1 duplicada + 5 rechazadas; 6 episodios |
| 28-11 | Segunda carga | 0 nuevas; 31 692 duplicadas; 31 691 observaciones |
| 28-11 | Lote tardío | 31 698 entradas; 1 nueva; 31 692 observaciones; 6 episodios |
| 28-11 | Recreación de contenedores | Mismos recuentos ([antes](evidencias/persistence_before.json), [después](evidencias/persistence_after.json)) |
| 28-11 | Spark frente a pandas | Equivalentes en tres tamaños ([rendimiento](rendimiento.md)) |
| 30-11 | Reinicio de Docker Desktop (`docker desktop restart`) sin regenerar datos | Mismos recuentos y mismo SHA256 de `current.json` ([antes](evidencias/persistence_motor_before.json), [después](evidencias/persistence_motor_after.json)). No se reinició Windows |
| 30-11 | Clon limpio de GitHub (commit `ba82fe0`), proyecto, volumen y puerto nuevos | Configuración, construcción, servicios, infraestructura, simulador, pipeline (6 episodios), 79 de 79 pruebas y panel HTTP 200. La construcción pudo reutilizar la caché de capas de Docker |
| 30-11 | Panel: tres vistas y filtro de máquinas | Correcto; al quitar M01 los episodios pasan de 6 a 5; sin errores de consola. En esta revisión no se probó el filtro de periodo |
| 30-11 | Clon limpio desde GitHub de `28a5861`, proyecto, volumen y puerto temporales | Simulador, carga (31 697 entradas), repetición (0 nuevas), lote tardío (1 nueva), persistencia al recrear contenedores, 79 de 79 pruebas y panel HTTP 200. La construcción pudo usar la caché |
| 30-11 | Escenarios en ese clon | Los 6 episodios coinciden con `escenarios_esperados.json` en máquina, regla, inicio y fin |
| 30-11 | Fallo controlado manual en ese clon: cabecera alterada en `production.csv` ya consolidado | Código de salida 1, informe `failed` con `run_id` y `current.json` sin cambios |
| 30-11 | Spark frente a pandas en ese clon | Equivalentes: 31 692 filas y 150 grupos |
| 30-11 | Filtro de periodo del panel | Completo: 6 episodios; desde las 03 h: 4; de las 03 h a las 04 h inclusive: 2 |

## Pruebas de aceptación

| Caso | Evidencia | Estado |
|---|---|---|
| P01 arranque | Clon limpio del 30-11 | Correcto (posible caché de construcción) |
| P02 repetición | `test_idempotence_and_late` y segunda carga real | Correcto |
| P03 reconciliación | `test_quality_counts` e informes de carga | Correcto |
| P04 integración | `test_join_totals_and_rejections`; 17 220 unidades correctas y 89 rechazadas antes y después | Correcto |
| P05 escenarios | `test_expected_episodes` y panel | Correcto |
| P06 datos tardíos | `test_idempotence_and_late` y carga real | Correcto |
| P07 energía | Pruebas A5 y `test_constant_power_and_gap` | Correcto |
| P08 denominadores | Pruebas A6 y `test_zero_and_missing_production` | Correcto |
| P09 persistencia | Recreación de contenedores y reinicio de Docker Desktop | Correcto |
| P10 formatos y motores | `test_avro_parquet_roundtrip`, benchmark y Spark | Correcto |
| P11 fallo controlado | `test_failed_run_keeps_pointer` | Correcto |

## Capturas

![Incidencias](../docs/capturas/panel_incidencias.jpg)
![Producción y energía](../docs/capturas/panel_energia.jpg)
![Calidad y trazabilidad](../docs/capturas/panel_calidad.jpg)
