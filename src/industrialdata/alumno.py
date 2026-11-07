"""TU TRABAJO. Los contratos completos y ejemplos están en docs/GUIA.md.
No importes soluciones externas ni leas escenarios_esperados.json desde el detector.
Las funciones deben trabajar con los argumentos recibidos, sin valores fijos de la demo.
"""
import math
from .common import timestamp, iso

# Cadencia máxima tolerada entre dos muestras consecutivas para considerar que
# son una secuencia continua (enunciado, sección 7).
MAX_GAP_FACTOR = 1.5


def _is_number(value):
    """Número real de JSON: int o float, y nunca bool (en Python True es un int)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def normalizar(row, sensor, catalog):
    """A1. Devuelve una COPIA validada y con fechas UTC, o lanza ValueError.
    Comprueba máquina/variable/unidad contra sensor; fechas con zona; ventana
    inclusiva del catálogo; valor numérico finito (no bool), rango FÍSICO y rejilla.
    Una superación del rango operativo se conserva. No modifiques row.

    El orden de las comprobaciones sigue la tabla de docs/GUIA.md. Cada motivo
    es una cadena fija porque la cuarentena y las pruebas de reconciliación (P03)
    se apoyan en ella.
    """
    out = dict(row)  # copia superficial: las claves tocadas son cadenas, no se muta row

    # 1) Identidad: la fila debe describir el mismo sensor que el catálogo.
    for field, reason in (('machine_id', 'invalid_machine_id'),
                          ('variable', 'invalid_variable'),
                          ('unit', 'invalid_unit')):
        if row.get(field) != sensor[field]:
            raise ValueError(reason)

    # 2) Fechas: timestamp() ya lanza ValueError si es ilegible o no tiene zona.
    # Se normaliza también la recepción, pero NO se limita al periodo: un dato
    # puede llegar después de que termine la ventana observada.
    observed = timestamp(row.get('timestamp_utc'))
    if row.get('ingested_at_utc') is None:
        raise ValueError('ingested_at_required')
    received = timestamp(row['ingested_at_utc'])

    # 3) Ventana del catálogo, inclusiva en ambos extremos (el punto final sirve
    # de vecino para integrar energía).
    start = timestamp(catalog['start'])
    end = timestamp(catalog['end'])
    if not start <= observed <= end:
        raise ValueError('outside_window')

    # 4) Valor: numérico y no booleano.
    value = row.get('value')
    if not _is_number(value):
        raise ValueError('numeric_value_required')

    # 5) Rango FÍSICO (inclusivo). El rango operativo no se comprueba aquí:
    # 90 °C con máximo operativo 80 es una incidencia válida, no un error.
    if not math.isfinite(value) or not sensor['physical_min'] <= value <= sensor['physical_max']:
        raise ValueError('physical_range')

    # 6) Rejilla: los segundos desde el inicio del catálogo deben ser múltiplo
    # del periodo esperado del sensor.
    if (observed - start).total_seconds() % sensor['expected_period_s'] != 0:
        raise ValueError('off_grid')

    out['timestamp_utc'] = iso(observed)
    out['ingested_at_utc'] = iso(received)
    return out


def clasificar(row, previous, event_collision=False):
    """A2. Devuelve 'new' o 'duplicate'; conflicto -> ValueError.
    event_collision -> event_id_collision. Si previous existe, comparar
    machine_id, variable, unit y value; diferencia -> conflicting_value.
    Mismo contenido de negocio = duplicado aunque cambien event_id o recepción.

    Política: la primera observación aceptada prevalece; un valor distinto para
    la misma clave (sensor_id, timestamp_utc) no sustituye al anterior, se rechaza
    y queda en cuarentena como conflicto.
    """
    if event_collision:
        raise ValueError('event_id_collision')
    if previous is None:
        return 'new'
    for field in ('machine_id', 'variable', 'unit', 'value'):
        if row[field] != previous[field]:
            raise ValueError('conflicting_value')
    return 'duplicate'


def superaciones(values, limit):
    """A3. Lista de bool: valor estrictamente mayor que limit.
    La agrupación temporal, 5/3 muestras y corte de huecos ya están proporcionados.

    Una igualdad con el límite no es superación. Se devuelve bool de Python
    (no numpy.bool_) para que el resultado se compare y serialice sin sorpresas.
    """
    return [bool(v > limit) for v in values]


def estados(known_zero, values, planned, idle_kw):
    """A4. Dict con listas bool: idle_consumption, planned_stop, unplanned_stop.
    known_zero implica producción conocida y cero unidades (correctas+rechazadas).
    Consumo improductivo: cero producción y potencia > umbral.
    Parada: cero producción y potencia <= umbral; dividir según planned.
    No afirmar parada/consumo improductivo cuando producción es desconocida.

    Si known_zero es False (producción desconocida O distinta de cero), las tres
    banderas son False: la ausencia de dato nunca se interpreta como cero.
    """
    if not len(known_zero) == len(values) == len(planned):
        raise ValueError('lengths_differ')
    idle, planned_stop, unplanned_stop = [], [], []
    for zero, power, plan in zip(known_zero, values, planned):
        consuming = bool(zero) and power > idle_kw
        stopped = bool(zero) and power <= idle_kw
        idle.append(consuming)
        planned_stop.append(stopped and bool(plan))
        unplanned_stop.append(stopped and not plan)
    return {'idle_consumption': idle, 'planned_stop': planned_stop, 'unplanned_stop': unplanned_stop}


def energia(times, values, start, end, cadence=60):
    """A5. Devuelve (kWh, segundos cubiertos) para [start,end).
    Fechas ordenadas con zona. Retención del valor izquierdo entre muestras.
    Solo huecos positivos <= 1.5*cadence; recortar al periodo; no extrapolar.

    Cada par de muestras consecutivas (t0, v0), (t1, v1) aporta un segmento
    [t0, t1) con potencia constante v0. kWh = kW * horas, nunca una suma de kW.
    """
    if len(times) != len(values):
        raise ValueError('lengths_differ')
    kwh = 0.0
    covered = 0.0
    for i in range(len(times) - 1):
        t0, t1, power = times[i], times[i + 1], values[i]
        gap = (t1 - t0).total_seconds()
        if gap <= 0 or gap > MAX_GAP_FACTOR * cadence:
            continue  # hueco demasiado grande (o desorden): no se estima
        if power is None or not math.isfinite(power):
            continue  # medición ausente: no se rellena con cero
        a, b = max(t0, start), min(t1, end)
        if b <= a:
            continue  # el segmento queda fuera de [start, end)
        seconds = (b - a).total_seconds()
        kwh += power * seconds / 3600.0
        covered += seconds
    return kwh, covered


def intensidad(kwh, units_ok, energy_coverage, production_coverage, crossing):
    """A6. kWh/pieza correcta o None si no es evaluable.
    Requiere cobertura energética >= .95, producción >= .999999,
    ausencia de intervalos cruzados y units_ok > 0. No inventar ceros.

    Las comparaciones se escriben en positivo (not (x >= umbral)) para que un
    NaN también se trate como no evaluable.
    """
    if crossing:
        return None
    if kwh is None or units_ok is None or not units_ok > 0:
        return None
    if not energy_coverage >= 0.95 or not production_coverage >= 0.999999:
        return None
    return kwh / units_ok
