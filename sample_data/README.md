# Muestra de datos sintéticos

Extracto del escenario de referencia (`seed=42`, 6 máquinas, 24 horas), generado por `industrialdata.generate`. Sirve para inspeccionar formatos; **no basta para reproducir los resultados**: para eso ejecuta el simulador.

| Fichero | Contenido |
|---|---|
| `telemetry_muestra.jsonl` | Primeras 220 líneas de telemetría (10 marcas temporales de 22 sensores) |
| `telemetry_casos_invalidos.jsonl` | Últimas 6 líneas: duplicado (S01), conflicto (S08) y 4 entradas inválidas (S07) |
| `telemetry_tardia.jsonl` | Lote tardío completo |
| `production_muestra.csv` | Primeras 60 filas de producción |
| `maintenance.csv` | Mantenimiento completo |
| `escenarios_esperados.json` | Escenarios de referencia; el detector no los lee |
| `manifest.json` | Parámetros y SHA256 de los originales **completos**, no de estos extractos |
