# Verificación

Ejecutada el 28-11-2026 con Docker sobre el commit `d4202f2`. Las ejecuciones las lanzó el asistente de IA; el alumno debe repetirlas antes de entregar.

## Resultados

| Comprobación | Resultado |
|---|---|
| `scripts/check_infra.py` y `pytest -m infra` | Correcto; 4 pruebas de infraestructura pasan |
| `pytest` (todas las pruebas) | 79 de 79 pasan (incluyen las 4 anteriores) |
| Primera carga (PostgreSQL) | 31 697 entradas = 31 691 nuevas + 1 duplicada + 5 rechazadas; 6 episodios |
| Segunda carga | 0 nuevas, 31 692 duplicadas, 5 rechazadas; 31 691 observaciones |
| Lote tardío | 31 698 entradas; 1 nueva; 31 692 observaciones; 6 episodios |
| Recreación de contenedores | Mismos recuentos antes y después ([antes](evidencias/persistence_before.json), [después](evidencias/persistence_after.json)) |
| Spark frente a pandas | Equivalentes en los tres tamaños ([rendimiento](rendimiento.md)) |
| Panel | Responde en `127.0.0.1:8503`; la primera vista muestra 6 episodios y no se registraron errores de consola |

## Pruebas de aceptación

| Caso | Evidencia | Estado |
|---|---|---|
| P01 arranque | Construcción, infraestructura, simulador y pipeline | Correcto, con matiz: falta repetirlo desde un clon limpio final |
| P02 repetición | `test_idempotence_and_late` y segunda carga real | Correcto |
| P03 reconciliación | `test_quality_counts` e informes de carga | Correcto |
| P04 integración | `test_join_totals_and_rejections` | Correcto; falta explicar el modelo |
| P05 escenarios | `test_expected_episodes` | Correcto |
| P06 datos tardíos | `test_idempotence_and_late` y carga real del lote tardío | Correcto |
| P07 energía | Pruebas A5 y `test_constant_power_and_gap` | Correcto |
| P08 denominadores | Pruebas A6 y `test_zero_and_missing_production` | Correcto |
| P09 persistencia | Capturas antes y después | **Parcial:** se recrearon los contenedores; no se reinició el motor de Docker |
| P10 formatos y motores | `test_avro_parquet_roundtrip`, benchmark y comparación con Spark | Correcto |
| P11 fallo controlado | `test_failed_run_keeps_pointer` | Correcto |

## Pendiente

- Repetir P01 desde un clon limpio al terminar la entrega.
- Reiniciar Docker Desktop entre las capturas `before` y `after` (P09).
- Revisar en el panel las vistas «Producción y energía» y «Calidad y trazabilidad», y los filtros.
