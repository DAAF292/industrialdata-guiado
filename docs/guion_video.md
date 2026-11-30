# Vídeo de demostración

[demo_industrialdata.webm](demo_industrialdata.webm) · 4:31 · sin voz, con rótulos · formato WebM (Edge, Chrome o VLC).

## Cómo se grabó

El 30-11-2026, con ayuda de IA (Claude Code). Es una **grabación automatizada de un navegador** (Playwright con Edge), no una captura del escritorio:

- Los rótulos son [video_rotulos.html](video_rotulos.html).
- El panel es el real, servido por Docker en el equipo local.
- La orden `docker compose run --rm pipeline` se ejecutó durante la grabación. Su salida se muestra en una página con aspecto de terminal, sin los avisos de contenedores.
- El gráfico final es la figura del apartado 4.4 del informe.

El script de automatización no forma parte del repositorio.

## Escenas

| Orden | Escena |
|---|---|
| 1 | Rótulos: preguntas, arquitectura y autoría |
| 2 | Repetición de la carga: 0 observaciones nuevas, 31 693 duplicadas, 5 rechazadas |
| 3 | Incidencias: un episodio y sus filas de evidencia |
| 4 | Producción y energía: M04 a las 04:00 UTC |
| 5 | Calidad: hueco de M03 y rechazos con motivo |
| 6 | Gráfico del efecto de un hueco de datos |
| 7 | Rótulo de límites y siguientes pasos |
