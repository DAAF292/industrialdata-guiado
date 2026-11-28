# Rendimiento, formatos, motores y coste

Mediciones del 28-11-2026 sobre el código de la rama `feature/a1-a7-implementacion` (commit `d4202f2`). Los datos son **sintéticos**. Los JSON originales están en [`evidencias/`](evidencias/). Las cifras en MB son decimales (1 MB = 10⁶ bytes).

> Borrador redactado con ayuda de IA. Las interpretaciones están pendientes de revisión del alumno.

## 1. Entorno

| Elemento | Valor |
|---|---|
| Equipo | Intel i7-12700H, 20 procesadores lógicos, 15,7 GB de RAM, Windows 11 |
| Docker | Engine 29.8.0 (linux/amd64), Compose 5.5.1; 20 CPU y unos 8,2 GB para el motor |
| Base de datos | PostgreSQL 16.8 |
| Python | 3.12.9 |
| Bibliotecas | pandas 2.2.3, numpy 2.1.3, pyarrow 19.0.1, fastavro 1.10.0, psycopg 3.2.6, streamlit 1.43.2, psutil 7.0.0, pytest 8.3.5 |
| Spark | PySpark 4.0.3, OpenJDK 17.0.21.1, `local[2]`, contenedor limitado a 2 CPU y 3 GB |

Los límites de CPU y memoria del contenedor de Spark no se aplican a los experimentos de pandas.

## 2. Lista frente a conjunto

`scripts/maths.py`: detectar identificadores duplicados en `n` valores. Cada entrada tiene `u` valores distintos y un 10 % adicional de repetidos (`n = 1,1·u`). Mediana de 3 repeticiones; el tiempo incluye construir la estructura.

| n | Lista | Conjunto | Lista / conjunto |
|---:|---:|---:|---:|
| 1 100 | 3,75 ms | 0,036 ms | ≈ 105 |
| 5 500 | 94,6 ms | 0,196 ms | ≈ 483 |
| 11 000 | 371,9 ms | 0,358 ms | ≈ 1 038 |

- **Lista:** cada comprobación `v in seen` recorre la lista. El coste total es O(n·u); como aquí `u` crece con `n`, es cuadrático. De 5 500 a 11 000 el tiempo se multiplica por 3,9.
- **Conjunto:** cada búsqueda e inserción cuesta O(1) **en promedio**, así que el total esperado es O(n). Es un comportamiento esperado, no garantizado: con muchas colisiones el peor caso es O(n) por operación. De 5 500 a 11 000 el tiempo se multiplica por 1,8.
- **Espacio auxiliar:** O(u) en ambos casos. La constante del conjunto suele ser mayor, pero **no se ha medido la memoria** en este experimento.
- **Límites:** solo tres tamaños, enteros consecutivos y una sola máquina.

## 3. CSV frente a Parquet

`scripts/benchmark.py`: leer el fichero completo y calcular media y conteo por máquina y variable. Un subproceso nuevo por repetición, 3 repeticiones. El resultado coincide entre formatos (tolerancia 1e-9). El tiempo excluye las importaciones. La memoria es el RSS máximo muestreado cada 20 ms, e incluye Python y las bibliotecas. No se vació la caché del sistema.

| Filas | Tamaño CSV / Parquet | Tiempo mediano CSV / Parquet | RSS mediana de los picos CSV / Parquet |
|---:|---:|---:|---:|
| 31 692 | 7,2 / 1,2 MB | 0,129 / 0,102 s | 130 / 163 MB |
| 101 211 | 23,1 / 3,8 MB | 0,356 / 0,155 s | 158 / 237 MB |
| 1 012 011 | 232,4 / 40,0 MB | 3,969 / 0,878 s | 676 / 870 MB |

El máximo de las tres repeticiones de cada caso está en los JSON.

- Parquet ocupa unas 6 veces menos en los tres tamaños.
- La ventaja de tiempo de Parquet crece con el volumen (de 1,3 a 4,5 veces).
- Parquet tuvo un **pico de memoria mayor** en los tres tamaños. Elegirlo ahorra disco y tiempo, pero no memoria en esta medición.
- Se leen todas las columnas, así que no se mide la ventaja de leer solo las necesarias.

## 4. pandas frente a PySpark

`scripts/compare_spark.py`: potencia media y número de observaciones por máquina y hora UTC (A7). Claves, conteos y medias coinciden con `rtol = atol = 1e-9` en los tres tamaños. Cada tiempo incluye leer el Parquet y agregar.

| Filas leídas | Grupos | pandas, mediana | Spark, mediana | Spark, 1.ª repetición | Arranque de Spark |
|---:|---:|---:|---:|---:|---:|
| 31 692 | 150 | 0,132 s | 0,803 s | 4,439 s | 4,011 s |
| 101 211 | 462 | 0,273 s | 0,699 s | 5,162 s | 4,877 s |
| 1 012 011 | 4 602 | 2,627 s | 1,001 s | 5,007 s | 3,941 s |

Las filas leídas son el total; la agregación solo usa las de potencia.

**Lectura prudente**

- Con 31 692 y 101 211 filas, la mediana de pandas fue menor. Con 1 012 011 lo fue la de Spark.
- Para **una sola ejecución** del perfil de un millón, Spark necesitó unos 8,9 s (arranque más primera repetición) y la primera de pandas 2,6 s.
- **Comparación no del todo equivalente en lectura:** pandas carga todas las columnas (`pd.read_parquet` sin `columns=`), mientras que Spark puede leer solo las que usa. Parte de la diferencia puede deberse a esto. No se ha medido por separado.
- No se midió la memoria de Spark. La caché del sistema no se vació.
- Es un único equipo en modo local: **no demuestra ninguna ventaja distribuida**.

## 5. Perfiles de volumen

`scripts/validate_volume.py`: genera y procesa cada perfil ampliando la duración, sin duplicar filas. Usa un catálogo JSON aislado, no PostgreSQL. Es **una sola ejecución** por perfil. RSS del proceso y sus descendientes muestreada cada 50 ms; no incluye el motor de Docker ni la caché de disco.

| Perfil | Observaciones | Duración simulada | Generación | Pipeline | RSS máx. pipeline | Instantánea |
|---|---:|---:|---:|---:|---:|---:|
| volume100k | 101 211 | 4 600 min (≈ 3,2 días) | 5,0 s | 7,2 s | 427 MB | 4,2 MB |
| volume1m | 1 012 011 | 46 000 min (≈ 31,9 días) | 57,2 s | 65,6 s | 2 266 MB | 45,5 MB |

En ambos: recuento exacto, sin claves `sensor_id + timestamp_utc` repetidas, 6 episodios con inicio y fin esperados, SHA256 de los originales intacto y Avro releído.

Al multiplicar por 10 las observaciones, el tiempo del pipeline se multiplicó por 9,1 y la memoria por 5,3. Con dos puntos y una ejecución cada uno **no se puede ajustar una ley de crecimiento**. El proceso trabaja entero en memoria, que es el límite previsible al escalar. Un millón de filas no acredita escalabilidad distribuida.

## 6. Almacenamiento y coste (RA1g)

### Datos, a partir de mediciones

Bytes por observación en el perfil `volume1m`:

| Dato | Cálculo | Bytes/obs. |
|---|---|---:|
| Raw de telemetría (JSON Lines) | 234 491 072 B / 1 012 017 líneas | ≈ 231,7 |
| Silver de telemetría en CSV | 232 367 003 B / 1 012 011 filas | ≈ 229,6 |
| Silver de telemetría en Parquet | 39 996 122 B / 1 012 011 filas | ≈ 39,5 |
| Instantánea completa publicada | 45 543 009 B / 1 012 011 observaciones | ≈ 45,0 |

**Supuesto de cadencia:** 22 sensores (6 máquinas), una observación por minuto y 30 días: 950 400 observaciones al mes (31 680 al día).

| Concepto | Estimación mensual |
|---|---:|
| Raw de telemetría | ≈ 220 MB |
| CSV de producción (259 200 filas, a partir de 17 873 419 B por 276 000) | ≈ 16,8 MB |
| Silver de telemetría en Parquet | ≈ 37,6 MB |
| Una instantánea con el mes completo | ≈ 42,8 MB |

**Las instantáneas se acumulan:** cada ejecución publica una copia completa del histórico y no borra las anteriores. Con una ejecución diaria durante 30 días, suponiendo crecimiento lineal, las instantáneas sumarían unos **663 MB** (31 680 × 45,0 B × 465, donde 465 = 1 + 2 + … + 30), frente a los 42,8 MB de la última. Antes de un uso real habría que definir una política de retención o particionar. No incluye metadatos del sistema de ficheros, registros ni copias de seguridad.

### Docker, aparte de los datos

| Elemento (`docker system df -v`) | Tamaño |
|---|---:|
| Imagen `industrialdata-guiado:0.1` | 795 MB |
| Imagen de Spark (perfil opcional) | 2,03 GB |
| Volumen `pgdata` (catálogo y registro de cargas de la demo) | 48,2 MB |

Las dos imágenes comparten 186,1 MB, así que sus tamaños no se suman directamente. No se incluyen la imagen de PostgreSQL, la caché de construcción ni los registros. La RAM usada no es almacenamiento ni consumo eléctrico.

### Electricidad: hipótesis, no mediciones

**No se ha medido potencia ni energía del equipo.** Supuestos que debes ajustar: 65 W durante el procesamiento, 20 W en reposo y 0,15 €/kWh.

| Escenario mensual | Cálculo | Energía | Coste |
|---|---|---:|---:|
| 30 ejecuciones de 65,6 s (perfil de un millón) | 30 × 65,6 s × 65 W | ≈ 0,036 kWh | ≈ 0,005 € |
| Equipo encendido en reposo 24 h × 30 días | 720 h × 20 W | 14,4 kWh | ≈ 2,16 € |

Con estos supuestos pesaría mucho más tener el equipo encendido que ejecutar el procesamiento. No se incluyen compra del equipo, mantenimiento, copias ni trabajo humano. El tiempo diario real dependería del histórico acumulado, porque el pipeline relee los originales en cada carga.

## 7. Decisiones que se derivan

| Uso | Formato o motor | Motivo y límite |
|---|---|---|
| Intercambio de telemetría | JSON Lines | Un registro por línea; una línea ilegible se rechaza sin perder las demás. Ocupa más |
| Análisis | Parquet | Menos disco y menos tiempo en estas mediciones; más memoria pico |
| Incidencias con esquema | Avro | Esquema explícito con un campo opcional (`note`) |
| Motor a esta escala | pandas | Ejecución puntual más rápida y entorno más ligero. Revisar si crecen el volumen o las ejecuciones repetidas en una misma sesión |

## 8. Pendiente

- Repetir el pipeline de los perfiles para tener medianas.
- Comparar los motores leyendo las mismas columnas y medir la memoria de Spark.
- Medir la memoria en el experimento lista/conjunto, si se quiere sustentar la parte espacial.
