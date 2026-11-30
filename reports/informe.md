# Informe técnico de IndustrialData

**Alumno:** Diego Andrés Afanador · **Módulo:** Sistemas de Big Data, UT1 / RA1 · **Centro:** IES Ataulfo Argenta · **Curso:** 2026–2027
**Repositorio:** https://github.com/DAAF292/industrialdata-guiado · **Versión entregada:** etiqueta `v1.0`

> **Autoría y ayudas.** La infraestructura, el simulador, el catálogo, la lectura y publicación, el panel y los scripts de medición son material proporcionado. Las funciones A1–A7, las pruebas propias, las verificaciones, el análisis y la redacción de este informe se han hecho con ayuda de IA (Claude). El detalle está en el apartado 7.

## 1. Problema y alcance

Una empresa **ficticia** de componentes industriales tiene motores, bombas y compresores. Sus mediciones, partes de producción y registros de mantenimiento están separados. Las mediciones pueden repetirse, llegar tarde, contradecirse o faltar. El sistema los integra y responde a cuatro preguntas del responsable de planta:

1. ¿Qué máquinas presentan anomalías y cuándo?
2. ¿Cuándo hay paradas o consumo sin producción, y cuáles estaban previstas?
3. ¿Qué equipos consumen más energía por unidad correcta?
4. ¿Qué conclusiones quedan limitadas por la calidad de los datos?

**Alcance:** procesamiento por microlotes de datos **sintéticos**, con reglas explicables y estadística descriptiva. No hay modelo predictivo ni conexión a maquinaria. Una alerta por umbral no es un fallo mecánico confirmado, y la coincidencia de una incidencia con una intervención no demuestra causalidad.

El escenario de referencia usa semilla 42, 6 máquinas (dos de cada tipo), 22 sensores, una observación por minuto y 24 horas: del 12 al 13 de enero de 2026, en UTC.

## 2. Arquitectura y modelo

### 2.1 Arquitectura

| Etapa | Componente | Entrada → salida |
|---|---|---|
| 1. Generación | `simulator` (proporcionado) | parámetros → `data/raw`, manifiesto y escenarios esperados |
| 2. Catálogo | `db`, PostgreSQL 16.8 (proporcionado) | máquinas, sensores, límites y registro de cargas |
| 3. Validación y duplicados | `pipeline`: **A1 y A2** | originales → Silver y cuarentena |
| 4. Reglas e indicadores | `pipeline`: **A3 a A6** | Silver → Gold (episodios, calidad y métricas) |
| 5. Publicación | `run.py` (proporcionado) | instantánea completa → `current.json` |
| 6. Consulta | `dashboard`, Streamlit (proporcionado) | instantánea publicada → tres vistas |
| 7. Comparación | `spark`, perfil opcional: **A7** | Silver → agregación pandas y PySpark |

Docker Compose define una red interna. `db` tiene *healthcheck* y volumen `pgdata`; `pipeline` y `simulator` esperan a que esté sano. PostgreSQL no publica puerto y el panel solo escucha en `127.0.0.1:8503`. La configuración se toma de `.env`, que no se versiona. Las versiones de imágenes y bibliotecas están fijadas.

**Por qué estas herramientas.** Compose permite reproducir el sistema sin instalar Python ni PostgreSQL en el equipo. PostgreSQL aporta claves y relaciones al catálogo; Parquet, almacenamiento columnar compacto para el análisis. Para este volumen no hace falta un clúster ni un sistema de mensajería: Kafka o MQTT añadirían operación sin responder a ninguna pregunta del encargo.

### 2.2 Fuentes y modelo

| Fuente | Formato | Clave | Cardinalidad con máquina |
|---|---|---|---|
| Telemetría | JSON Lines | `sensor_id + timestamp_utc` | N observaciones por sensor; N sensores por máquina |
| Producción | CSV | `production_id` | N intervalos por máquina, sin solapes |
| Mantenimiento | CSV | `maintenance_id` | N intervenciones por máquina |
| Catálogo | PostgreSQL | `machine_id`, `sensor_id` | 1 máquina : 3 o 4 sensores |

La relación **sensor → máquina es una función**; **máquina → sensor no lo es**, porque cada máquina tiene varios sensores. El par (máquina, variable) determina como máximo un sensor (`UNIQUE(machine_id, variable)`). Es una función parcial: los motores no tienen presión. El diagrama entidad–relación y el diccionario completo están en `docs/modelo_y_contrato.md`.

### 2.3 Conjuntos de máquinas

Sea C el conjunto del catálogo, T el de la telemetría original, P el de producción y M el de mantenimiento:

| Operación | Resultado | Tratamiento |
|---|---|---|
| C ∩ T ∩ P ∩ M | {M05, M06} | Solo esas dos tienen mantenimiento |
| T − C | {M999} | Huérfana: cuarentena con `invalid_machine_id` |
| P − C y M − C | ∅ | Una máquina desconocida abortaría la carga |
| C − M | {M01, M02, M03, M04} | Es válido no tener intervenciones; no se eliminan |

Usar la intersección como filtro habría **hecho desaparecer cuatro máquinas**. Por eso se parte del catálogo y la ausencia de mantenimiento no descarta mediciones.

### 2.4 Contrato temporal e integración

Las fechas se guardan en UTC y los intervalos son semiabiertos, `[inicio, fin)`. Una muestra solo tiene producción conocida si un único intervalo la cubre por completo. Como los intervalos de producción no se solapan, se busca con búsqueda binaria y no hay un cruce muchos a muchos. Las métricas se agregan por máquina y hora. Antes y después de integrar hay **17 220 unidades correctas y 89 rechazadas**, y 0 claves de observación repetidas.

## 3. Proceso y decisiones de calidad

### 3.1 Ingesta y trazabilidad

Cada línea de los ficheros de telemetría cuenta como una entrada, también la ilegible. Cada fila aceptada conserva fichero, línea, SHA256 y la ejecución en la que entró. Cada rechazo conserva además su motivo y el texto original. Los originales no se modifican: si una fuente ya consolidada cambia o desaparece, la carga se detiene.

### 3.2 Decisiones de limpieza

| Decisión | Motivo | Consecuencia |
|---|---|---|
| Rechazar lo físicamente imposible y conservar lo que supera el rango operativo | 90 °C es una incidencia, no un error de dato | Las anomalías siguen disponibles como evidencia |
| Identidad `sensor_id + timestamp_utc` | El `event_id` o la recepción pueden cambiar al reenviar | La misma observación no se cuenta dos veces |
| Ante un conflicto prevalece la primera aceptada | No sustituir valores en silencio | El segundo queda en cuarentena; no se decide cuál es correcto |
| No rellenar huecos con cero | Ausencia no significa cero | La cobertura baja y puede no evaluarse un indicador |
| Un CSV empresarial inválido aborta la carga | Evitar publicar resultados mezclados | Se conserva la última publicación válida |

La carga de referencia reconcilia así: **31 697 entradas = 31 691 nuevas + 1 duplicada + 5 rechazadas**. Los rechazos son un valor en conflicto, una fecha ilegible, una unidad desconocida, una máquina inexistente y una línea JSON rota. Representan el 0,016 % de las entradas; la duplicada, el 0,003 %.

Al repetir la carga no entra ninguna observación nueva (31 692 duplicadas, porque el conflicto se sigue rechazando). Con el lote tardío entra exactamente una (31 692 observaciones) y la cobertura de `M01_temperature` pasa a ser completa. Se mantienen 6 episodios.

### 3.3 Reglas como condiciones lógicas

Sea K = «producción conocida y cero unidades», p = potencia en kW, u = 0,1 kW y G = «mantenimiento planificado cubre la muestra».

| Regla | Condición por muestra | Muestras consecutivas |
|---|---|---:|
| Temperatura alta | temperatura > 80 | 5 |
| Vibración alta | vibración > 5 | 3 |
| Consumo sin producción | K ∧ (p > u) | 10 |
| Parada planificada | K ∧ (p ≤ u) ∧ G | 10 |
| Parada imprevista | K ∧ (p ≤ u) ∧ ¬G | 10 |
| Falta de cobertura | no hay observación en la marca esperada | 10 |

Un hueco superior a 1,5 cadencias interrumpe la secuencia. El fin de un episodio es el instante de la última muestra más una cadencia.

| Regla | Se cumple | No se cumple | No evaluable por falta de información |
|---|---|---|---|
| Temperatura alta | 90 °C | 80 °C (la igualdad no supera) | Sin muestra: no se genera alerta; se refleja como falta de cobertura |
| Consumo sin producción | K y 2 kW | K y 0,05 kW | Producción desconocida: no se afirma consumo sin producción |
| Parada imprevista | K, 0 kW, sin plan | K, 0 kW, con plan | Producción desconocida o sin potencia: no se afirma parada |
| Intensidad energética | cobertura ≥ 95 % y unidades > 0 | — | cobertura < 95 %, producción incompleta, intervalo cruzado o 0 unidades: `None` |

**Limitación:** salvo en la intensidad, el resultado de las reglas es verdadero o falso. El estado «no evaluable» no se guarda en los episodios: hay que deducirlo de la cobertura.

**Duración de las paradas en la referencia:** 600 s planificadas (M05) y 600 s imprevistas (M06), sin solapes. Hay 0 s de estado de parada desconocido, porque potencia y producción tienen cobertura completa en las 144 horas-máquina; las 10 marcas ausentes son de temperatura (M03). Esta última cifra se comprueba sobre Gold: el sistema no genera un indicador de periodos desconocidos.

### 3.4 Energía, publicación y datos tardíos

La energía se integra reteniendo la potencia de la muestra izquierda: E = Σ pᵢ · Δtᵢ / 3600, con Δt en segundos. Solo cuentan pares separados como máximo 90 s, recortados a la hora analizada, y no se extrapola tras la última muestra. Potencia (kW) y energía (kWh) son magnitudes distintas.

Cada carga escribe una instantánea nueva y solo al terminar sustituye de forma atómica el puntero `current.json`. Un fallo genera un informe con `run_id`, termina con error y mantiene la publicación anterior. Un lote tardío recalcula todos los episodios y métricas. El identificador de un episodio depende de máquina, sensor, regla e inicio, así que permanece estable mientras no cambie el inicio.

## 4. Hallazgos

Todos proceden del escenario **sintético** de referencia, con el lote tardío incorporado.

### 4.1 Las reglas localizan seis incidencias con evidencia

**Pregunta:** ¿qué máquinas presentan incidencias y cuándo?

![Episodios detectados y mantenimiento registrado](figuras/f1_episodios.png)

| Máquina | Regla | Intervalo UTC | Evidencia |
|---|---|---|---|
| M01 | temperatura alta | 01:00–01:05 | 5 muestras de 90 °C (máximo operativo 80) |
| M02 | vibración alta | 02:00–02:03 | 3 muestras de 8 mm/s (máximo 5) |
| M03 | falta temperatura | 03:00–03:10 | 10 marcas sin observación |
| M04 | consumo sin producción | 04:00–04:10 | 10 muestras entre 1,95 y 2,04 kW |
| M05 | parada planificada | 05:00–05:10 | 10 muestras a 0 kW con mantenimiento planificado |
| M06 | parada imprevista | 06:00–06:10 | 10 muestras a 0 kW sin mantenimiento planificado |

**Interpretación:** inicios y fines coinciden con los escenarios esperados, y el detector no lee ese fichero. **Limitación:** son valores inyectados. Demuestran que las reglas responden, no que existan averías ni cuál sería la tasa de falsas alarmas con datos reales.

### 4.2 La granularidad cambia lo que se ve en M04

**Pregunta:** ¿se aprecia el consumo sin producción en el indicador de eficiencia?

![Energía por unidad correcta de M04, por hora](figuras/f2_intensidad_m04.png)

**Evidencia:** en la hora 04, M04 consume 20,0 Wh por unidad correcta (2,00 kWh para 100 unidades), un **20 % más** que la mediana de sus otras horas. En el total de 24 h solo está un **0,7 %** por encima de la mediana de las demás máquinas.

**Interpretación:** la media diaria casi oculta la incidencia. La comparación horaria, junto con el episodio, muestra cuándo ocurrió. **Limitación:** un solo día sintético; con variabilidad real haría falta una referencia basada en más histórico.

### 4.3 Consumir menos no significa ser más eficiente

**Pregunta:** ¿qué equipos consumen más energía por unidad correcta?

![Energía total y energía por unidad correcta](figuras/f3_energia_intensidad.png)

| Máquina | kWh en 24 h | Unidades correctas | Wh por unidad |
|---|---:|---:|---:|
| M01 | 48,00 | 2 880 | 16,67 |
| M02 | 47,99 | 2 880 | 16,66 |
| M03 | 48,02 | 2 880 | 16,67 |
| M04 | 48,01 | 2 860 | 16,79 |
| M05 | 47,64 | 2 860 | 16,66 |
| M06 | 47,66 | 2 860 | 16,67 |

Los totales por unidad se calculan como energía total entre unidades totales; en esta carga todas las horas son evaluables.

**Interpretación:** M05 y M06 consumen unos 0,35 kWh menos que M01, pero su intensidad es prácticamente la misma: durante la parada dejaron de consumir **y** de producir. Ordenar solo por kWh llevaría a una conclusión errónea. La parada de M05 coincide con mantenimiento planificado. En M06, la intervención no planificada **empieza cuando la parada termina** (06:10). Hay proximidad temporal, pero **no prueba de causa**. **Limitación:** las máquinas son de tipos distintos y el simulador les asigna potencias similares; en una planta habría que comparar equipos y productos equivalentes.

### 4.4 La calidad de los datos cambia la conclusión

**Pregunta:** ¿qué ocurriría si faltaran datos de potencia?

![Efecto de un hueco de 10 minutos en M01](figuras/f4_calidad.png)

**Experimento controlado:** en memoria, sin modificar ficheros, se retiran 10 muestras de potencia de M01 entre las 08:20 y las 08:30.

| Caso | kWh | Cobertura | Wh/unidad, cálculo ingenuo | Resultado del sistema |
|---|---:|---:|---:|---|
| Datos completos | 1,999 | 100 % | 16,66 | 16,66, evaluable |
| Con hueco | 1,632 | 81,7 % | 13,60 | **No evaluable** |

**Interpretación:** dividir la energía observada entre las 120 unidades haría parecer M01 un **18,3 % más eficiente**, solo por faltar datos. El umbral de cobertura evita esa conclusión falsa. En la carga original ocurre algo parecido con M03: su temperatura tiene 10 huecos (99,3 % de cobertura diaria). No se puede afirmar que en ese intervalo la temperatura fuera normal, ni que la máquina estuviera parada. **Limitación:** el hueco de potencia es provocado. Además, una cobertura entre el 95 % y el 100 % se considera evaluable aunque la energía quede algo infraestimada.

## 5. Verificación, rendimiento y coste

### 5.1 Pruebas

Con Docker pasan **79 de 79 pruebas**, también desde un clon limpio (la construcción pudo reutilizar la caché). Las pruebas propias de `tests/test_propios.py` cubren, entre otros casos, límites físicos inclusivos (detecta usar `<` en lugar de `<=`), fechas sin zona, valores booleanos, conflictos por cualquier campo de negocio, huecos de exactamente 1,5 cadencias y segmentos que cruzan una hora.

| Aceptación | Resultado |
|---|---|
| P01 a P08 (arranque, repetición, reconciliación, integración, escenarios, tardíos, energía y denominadores) | Correctas |
| P09 persistencia | Correcta al recrear contenedores y al reiniciar Docker Desktop (mismos recuentos y mismo puntero publicado) |
| P10 formatos y motores; P11 fallo controlado | Correctas |

El detalle y las capturas del panel están en `reports/pruebas.md`.

### 5.2 Método y entorno

Intel i7-12700H (20 procesadores lógicos), 15,7 GB de RAM, Windows 11 y Docker 29.8.0. Python 3.12.9, pandas 2.2.3 y pyarrow 19.0.1. Spark: PySpark 4.0.3 con Java 17, en modo **`local[2]`** y contenedor limitado a 2 CPU y 3 GB. Las comparaciones repiten cada caso 3 veces y presentan la mediana. **No se vació la caché del sistema.** Los datos originales de las mediciones están en `reports/evidencias/`.

### 5.3 Lista frente a conjunto

| Elementos | Lista | Conjunto |
|---:|---:|---:|
| 1 100 | 3,75 ms | 0,036 ms |
| 5 500 | 94,6 ms | 0,196 ms |
| 11 000 | 371,9 ms | 0,358 ms |

Cada tiempo incluye construir la estructura. Buscar en una lista es lineal, así que con casi todos los valores distintos el coste total es **cuadrático**: de 5 500 a 11 000 se multiplica por 3,9. Con un conjunto, búsqueda e inserción son O(1) **en promedio** y el total esperado es **O(n)**: se multiplica por 1,8. No está garantizado en el peor caso. El espacio auxiliar es proporcional a los valores distintos en ambos casos; la memoria no se midió.

### 5.4 CSV frente a Parquet

Lectura completa y misma agregación, un proceso nuevo por repetición. La memoria es el pico de RSS muestreado cada 20 ms; la tabla da la mediana de los tres picos. Los máximos están en el notebook.

| Filas | MB CSV / Parquet | Segundos CSV / Parquet | Memoria en MB CSV / Parquet |
|---:|---:|---:|---:|
| 31 692 | 7,2 / 1,2 | 0,13 / 0,10 | 130 / 163 |
| 101 211 | 23,1 / 3,8 | 0,36 / 0,15 | 158 / 237 |
| 1 012 011 | 232,4 / 40,0 | 3,97 / 0,88 | 676 / 870 |

Parquet ocupa unas 6 veces menos y su ventaja de tiempo crece, pero **usa más memoria pico**. No es mejor en todo.

### 5.5 Perfiles de volumen

| Observaciones | Generación | Pipeline | Memoria pico del pipeline | Comprobaciones |
|---:|---:|---:|---:|---|
| 101 211 | 5,0 s | 7,2 s | 427 MB | Superadas |
| 1 012 011 | 57,2 s | 65,6 s | 2 266 MB | Superadas |

Se amplía la duración, sin duplicar filas. Se comprueban recuento exacto, claves únicas, los 6 episodios con sus horas, el SHA256 de los originales y la lectura de Avro. Es **una ejecución por perfil**, con catálogo JSON aislado y no con PostgreSQL. El proceso trabaja entero en memoria, que es el límite previsible al crecer. Un millón de filas **no acredita escalabilidad distribuida**.

### 5.6 pandas frente a PySpark

Potencia media y número de observaciones por máquina y hora. Claves, conteos y medias coinciden con tolerancia relativa y absoluta de 10⁻⁹.

| Filas leídas | Grupos | pandas, mediana | Spark, mediana | Spark, 1.ª repetición | Arranque de Spark |
|---:|---:|---:|---:|---:|---:|
| 31 692 | 150 | 0,13 s | 0,80 s | 4,44 s | 4,01 s |
| 101 211 | 462 | 0,27 s | 0,70 s | 5,16 s | 4,88 s |
| 1 012 011 | 4 602 | 2,63 s | 1,00 s | 5,01 s | 3,94 s |

Con un millón de filas, la mediana de Spark fue menor. Sin embargo, para **una sola ejecución** necesitó unos 8,9 s (arranque más primera repetición), frente a 2,6 s de la primera de pandas. Además, pandas carga todas las columnas y Spark puede leer solo las necesarias, así que parte de la diferencia puede venir de la lectura. No se midió la memoria de Spark. **Decisión:** pandas para este sistema; habría que reevaluarlo con más volumen, leyendo las mismas columnas.

### 5.7 Formatos de datos

**JSON Lines** para el intercambio: un registro por línea y una línea rota no invalida las demás. **Parquet** para el análisis: columnar y compacto. **Avro** para exportar incidencias con esquema explícito, incluido el campo opcional `note`. Su relectura conserva los identificadores de episodio y el campo opcional nulo.

### 5.8 Almacenamiento y coste

Bytes por observación medidos en el perfil de un millón, con un supuesto de 22 sensores, una observación por minuto y 30 días (950 400 al mes):

| Dato | Bytes por observación | MB al mes |
|---|---:|---:|
| Raw de telemetría (JSON Lines) | 231,7 | 220 |
| Silver en CSV | 229,6 | 218 |
| Silver en Parquet | 39,5 | 38 |
| Una instantánea completa | 45,0 | 43 |

A esto se suman unos 17 MB mensuales de CSV de producción. **Cada ejecución publica el histórico completo y no borra los anteriores.** Con una carga diaria durante 30 días y crecimiento lineal, las instantáneas acumuladas serían unos **663 MB**, frente a 43 MB de la última. Aparte de los datos, la imagen principal ocupa 795 MB, la de Spark 2,03 GB (comparten 186 MB) y el volumen `pgdata` de la demo 48,2 MB. No se incluyen la imagen de PostgreSQL, la caché de construcción ni las copias de seguridad.

**Electricidad (hipótesis, no medición):** suponiendo 65 W al procesar, 20 W en reposo y 0,15 €/kWh, 30 ejecuciones de 65,6 s supondrían 0,036 kWh (menos de 0,01 €). El equipo encendido en reposo todo el mes supondría 14,4 kWh (2,16 €). Con estas hipótesis, la disponibilidad pesa mucho más que el cálculo. No se incluyen equipo, mantenimiento ni trabajo humano.

## 6. Limitaciones y siguiente iteración

### 6.1 Límites actuales

- Datos sintéticos y regulares: un día de referencia, sin deriva, ruido realista ni cambios de producto.
- El análisis considera todo el periodo como operación planificada y **no aplica las ventanas del catálogo**.
- Los periodos desconocidos no se materializan como paradas; solo se ven en cobertura y huecos.
- La severidad es siempre didáctica y el panel muestra UTC.
- El pipeline relee los originales y procesa todo en memoria; las instantáneas se acumulan.
- Reaplicar el catálogo no actualiza límites físicos ni unidades de sensores existentes. Un cambio de catálogo requiere un `DATA_ROOT` nuevo.
- La tabla de evidencia del panel proporcionado incluye además la muestra del instante final (`<= end_utc`): un episodio de 5 muestras enseña 6 filas. El episodio está bien calculado como `[inicio, fin)`.
- No se ha probado un reinicio de Windows.

### 6.2 Antes de conectar una planta real

| Decisión necesaria | Motivo |
|---|---|
| Validar umbrales con mantenimiento y seguridad | Los actuales son parámetros del simulador, no límites de seguridad |
| Verificar sincronización de relojes y calibración | La clave y los cruces dependen del tiempo |
| Definir quién resuelve los conflictos | Conservar el primer valor no garantiza que sea el correcto |
| Aplicar turnos y ventanas planificadas | Para no calificar como imprevista una parada fuera de horario |
| Establecer retención, particionado y copias | Controlar el crecimiento y recuperar fallos |
| Autenticación, gestión de secretos y red | La contraseña de ejemplo solo sirve en local |
| Medir falsas alarmas con histórico etiquetado | Las pruebas actuales no estiman la precisión real |

**Siguiente iteración propuesta:** aplicar las ventanas planificadas, guardar el estado «no evaluable», particionar por fecha y limitar la retención de instantáneas; después, repetir las mediciones leyendo las mismas columnas en ambos motores.

## 7. Fuentes, ayudas y aportaciones

### 7.1 Referencias

- Plantilla y materiales del curso: https://github.com/iesataulfoargentasor/industrialdata-ut1-guiado
- Docker Compose, orden de arranque: https://docs.docker.com/compose/how-tos/startup-order/
- Especificación de servicios de Compose: https://docs.docker.com/reference/compose-file/services/
- Apache Spark 4.0.3: https://spark.apache.org/docs/4.0.3/

### 7.2 Ayudas de IA y su verificación

| Ayuda | Uso | Verificación realizada |
|---|---|---|
| Claude, 07-11-2026 | A1–A7 y `tests/test_propios.py` (commit `d4202f2`) | Pruebas con Docker, equivalencia con Spark |
| Claude Code, 28 y 30-11-2026 | Ejecución de verificaciones y experimentos; notebook, documentos, informe y vídeo | Cifras tomadas de salidas y JSON de las ejecuciones |

Las verificaciones de esta tabla las **ejecutó el asistente de IA**. La comprensión del código se comprobará en la defensa.

**Comprobaciones propias del alumno:** he comprobado que las métricas extraídas concuerdan con las premisas planteadas en el proyecto. He auditado el desarrollo, decidiendo qué hacer y cómo, y se lo he solicitado a la IA.

### 7.3 Aportaciones y planificación

**Tablero, issues y revisiones:** no llevé tablero ni issues durante el proyecto, y no hay revisiones documentadas.

| Fecha | Aportación registrada en Git |
|---|---|
| 07-11 | [A1–A7 y pruebas propias, en un solo commit](https://github.com/DAAF292/industrialdata-guiado/commit/d4202f2) |
| 28-11 | [Documentación de la verificación y los experimentos](https://github.com/DAAF292/industrialdata-guiado/commit/ba82fe0) |
| 30-11 | [Informe, modelo, hallazgos y README](https://github.com/DAAF292/industrialdata-guiado/commit/de1b879) |
| 30-11 | [Vídeo](https://github.com/DAAF292/industrialdata-guiado/commit/1752f1a), [datos de entrega](https://github.com/DAAF292/industrialdata-guiado/commit/28a5861) y [cierre tras la revisión](https://github.com/DAAF292/industrialdata-guiado/commit/86f8415) |

La ayuda de IA en estas aportaciones se declara en el apartado 7.2. Este historial no sustituye a un tablero de seguimiento ni demuestra un desarrollo por etapas. El registro completo está en `docs/aportaciones.md`.

## Anexos

### A. Reproducción

```text
Copy-Item .env.example .env
docker compose config --quiet
docker compose build pipeline
docker compose up -d --wait db dashboard
docker compose run --rm simulator
docker compose run --rm pipeline
docker compose run --rm pipeline python -m pytest -q
```

Panel: http://localhost:8503

### B. Diagramas de arquitectura y modelo

![Arquitectura y flujo de datos](figuras/arquitectura.svg)

![Modelo de datos y cardinalidades](figuras/modelo.svg)

### C. Capturas del panel

![Estado e incidencias](../docs/capturas/panel_incidencias.jpg)

![Calidad y trazabilidad](../docs/capturas/panel_calidad.jpg)

### D. Evidencias

Notebook ejecutado: `notebooks/01_evidencias_guiadas.ipynb`. Mediciones: `reports/evidencias/`. Pruebas: `reports/pruebas.md`. Rendimiento: `reports/rendimiento.md`. [Vídeo de demostración](https://github.com/DAAF292/industrialdata-guiado/blob/1752f1a782d295128d890000bae9360516a2b91b/docs/demo_industrialdata.webm) (4:31, sin voz; grabación automatizada de un navegador, hecha con ayuda de IA).
