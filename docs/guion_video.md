# Guion del vídeo (3–5 minutos)

Dilo con tus palabras; no lo leas literalmente. Graba la pantalla con **Win + Alt + R** (barra de juego, graba una sola ventana) o con otra herramienta que ya tengas.

**Antes de grabar:** Docker Desktop en marcha, una terminal en la carpeta del proyecto, el panel abierto en <http://localhost:8503> y letra grande. No muestres el fichero `.env`.

```powershell
docker compose up -d --wait db dashboard
```

| Tiempo | En pantalla | Qué contar |
|---|---|---|
| 0:00–0:30 | README, arriba | Planta ficticia y datos sintéticos. Las cuatro preguntas del responsable de planta |
| 0:30–1:10 | Diagrama del README | Fuentes → validación → Silver → reglas → Gold → panel. Qué era proporcionado, qué es A1–A7 y que has usado ayuda de IA |
| 1:10–1:50 | Terminal: ejecutar el pipeline | La reconciliación: entradas = nuevas + duplicadas + rechazadas. Al repetir la carga entran 0 nuevas |
| 1:50–2:40 | Panel, «Estado e incidencias» | Seis episodios. Elige el de temperatura y enseña sus filas de evidencia. Una alerta no es un fallo confirmado |
| 2:40–3:15 | Panel, «Producción y energía» | kW no es lo mismo que kWh. M04 en la hora 04: más energía por unidad |
| 3:15–3:50 | Panel, «Calidad y trazabilidad» | Hueco de M03, los 5 rechazos con su motivo, y que un hueco no significa parada |
| 3:50–4:30 | Informe, apartados 4.4 y 5 | Un hueco simula un 18 % de mejora falsa. Parquet ocupa menos pero usa más memoria. Spark local no es un clúster |
| 4:30–4:50 | Informe, apartado 6 | Dos limitaciones y qué harías antes de conectar una planta real |

Orden para el minuto 1:10:

```powershell
docker compose run --rm pipeline
```

Como la carga de referencia ya está publicada, verás **0 nuevas**. Es justo la demostración de que repetir no duplica.
