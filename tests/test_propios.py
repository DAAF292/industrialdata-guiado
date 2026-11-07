"""Pruebas propias de A1, A2, A4, A5 y A6.

Los resultados esperados están calculados a mano (se explica cómo en cada caso),
no obtenidos ejecutando el código. Cada prueba indica qué error detectaría.
"""
from datetime import timedelta
import math
import pytest
from industrialdata import alumno as a
from industrialdata.common import timestamp

pytestmark = pytest.mark.alumno


def sensor():
    return dict(machine_id='M01', variable='temperature', unit='°C', expected_period_s=60,
                physical_min=-40, physical_max=200)


def catalog():
    return dict(start='2026-01-01T00:00:00Z', end='2026-01-01T01:00:00Z')


def row(**changes):
    base = dict(event_id='e1', sensor_id='M01_temperature', machine_id='M01', variable='temperature',
                unit='°C', timestamp_utc='2026-01-01T00:10:00Z', ingested_at_utc='2026-01-01T00:11:00Z', value=50)
    return base | changes


# ---------- A1 ----------

@pytest.mark.parametrize('value', [-40, 200, 200.0, 0])
def test_A1_physical_limits_are_inclusive(value):
    """Detecta un `<` en lugar de `<=`: los límites físicos exactos son válidos."""
    assert a.normalizar(row(value=value), sensor(), catalog())['value'] == value


@pytest.mark.parametrize('value', [200.0001, -40.01, math.inf, -math.inf, math.nan])
def test_A1_outside_physical_range(value):
    """Detecta que se acepte lo imposible físicamente, incluido infinito y NaN."""
    with pytest.raises(ValueError, match='physical_range'):
        a.normalizar(row(value=value), sensor(), catalog())


def test_A1_operational_exceedance_is_kept():
    """Detecta confundir límite operativo (80) con físico (200): 150 °C es incidencia válida."""
    s = sensor() | dict(operational_max=80)
    assert a.normalizar(row(value=150), s, catalog())['value'] == 150


def test_A1_naive_timestamp_rejected():
    """Detecta asumir UTC cuando la fecha no trae zona: debe rechazarse."""
    with pytest.raises(ValueError, match='timezone'):
        a.normalizar(row(timestamp_utc='2026-01-01T00:10:00'), sensor(), catalog())


def test_A1_unreadable_date_rejected():
    with pytest.raises(ValueError):
        a.normalizar(row(timestamp_utc='fecha inválida'), sensor(), catalog())


@pytest.mark.parametrize('ts,ok', [('2026-01-01T00:00:00Z', True), ('2026-01-01T01:00:00Z', True),
                                   ('2025-12-31T23:59:00Z', False), ('2026-01-01T01:01:00Z', False)])
def test_A1_window_is_inclusive(ts, ok):
    """Detecta un intervalo semiabierto: el punto final del catálogo debe aceptarse."""
    if ok:
        assert a.normalizar(row(timestamp_utc=ts), sensor(), catalog())['timestamp_utc'] == ts
    else:
        with pytest.raises(ValueError, match='outside_window'):
            a.normalizar(row(timestamp_utc=ts), sensor(), catalog())


def test_A1_off_grid():
    """Detecta no comprobar la rejilla: 00:10:30 no es múltiplo de 60 s desde el inicio."""
    with pytest.raises(ValueError, match='off_grid'):
        a.normalizar(row(timestamp_utc='2026-01-01T00:10:30Z'), sensor(), catalog())


def test_A1_late_arrival_is_not_limited_to_observed_period():
    """Detecta limitar `ingested_at_utc` a la ventana observada: un dato tardío es válido."""
    out = a.normalizar(row(ingested_at_utc='2026-03-01T12:00:00+01:00'), sensor(), catalog())
    assert out['ingested_at_utc'] == '2026-03-01T11:00:00Z'


def test_A1_does_not_mutate_input():
    r = row(timestamp_utc='2026-01-01T01:10:00+01:00')
    before = dict(r)
    out = a.normalizar(r, sensor(), catalog())
    assert r == before and out is not r and out['timestamp_utc'] == '2026-01-01T00:10:00Z'


@pytest.mark.parametrize('value', ['50', None, True, False, [1]])
def test_A1_non_numeric_value(value):
    """Detecta que `True` pase como 1: bool es subclase de int en Python."""
    with pytest.raises(ValueError, match='numeric_value_required'):
        a.normalizar(row(value=value), sensor(), catalog())


# ---------- A2 ----------

def test_A2_same_business_content_is_duplicate_even_if_event_id_changes():
    """Detecta usar event_id o recepción como parte de la identidad de negocio."""
    previous = row()
    again = row(event_id='otro', ingested_at_utc='2026-02-01T00:00:00Z')
    assert a.clasificar(again, previous) == 'duplicate'


@pytest.mark.parametrize('field,new', [('value', 51), ('unit', 'K'), ('variable', 'power'), ('machine_id', 'M02')])
def test_A2_any_business_difference_is_conflict(field, new):
    """Detecta sustituir en silencio: cualquier diferencia de negocio es conflicto."""
    with pytest.raises(ValueError, match='conflicting_value'):
        a.clasificar(row(**{field: new}), row())


def test_A2_collision_wins_over_new():
    with pytest.raises(ValueError, match='event_id_collision'):
        a.clasificar(row(), None, True)


# ---------- A4 ----------

def test_A4_unknown_production_never_stops_or_consumes():
    """Detecta tratar producción desconocida como cero: aunque la potencia sea 0 o 5 kW."""
    out = a.estados([False, False], [0.0, 5.0], [True, False], 0.1)
    assert out == {'idle_consumption': [False, False], 'planned_stop': [False, False],
                   'unplanned_stop': [False, False]}


def test_A4_threshold_boundary():
    """Con potencia == umbral hay parada (<=) y NO consumo improductivo (>)."""
    out = a.estados([True], [0.1], [False], 0.1)
    assert out['unplanned_stop'] == [True] and out['idle_consumption'] == [False]


# ---------- A5 ----------

T0 = timestamp('2026-01-01T01:00:00Z')


def test_A5_segment_crossing_hour_boundary_is_clipped():
    """Detecta no recortar al periodo. Muestras 00:59:30 (6 kW), 01:00:30 (10 kW), 01:01:30.
    Periodo [01:00:00, 01:01:00): 30 s a 6 kW + 30 s a 10 kW.
    kWh = 6*30/3600 + 10*30/3600 = 0.05 + 0.08333... = 0.13333...; cubiertos = 60 s."""
    times = [T0 - timedelta(seconds=30), T0 + timedelta(seconds=30), T0 + timedelta(seconds=90)]
    kwh, covered = a.energia(times, [6, 10, 10], T0, T0 + timedelta(minutes=1))
    assert kwh == pytest.approx(0.05 + 10 * 30 / 3600)
    assert covered == pytest.approx(60)


def test_A5_gap_over_one_and_a_half_cadences_is_not_estimated():
    """Muestras a 0, 60 y 200 s: el segmento 60→200 s (140 s > 90 s) no cuenta.
    Solo 0→60 s a 6 kW: 6*60/3600 = 0.1 kWh, 60 s."""
    times = [T0, T0 + timedelta(seconds=60), T0 + timedelta(seconds=200)]
    kwh, covered = a.energia(times, [6, 6, 6], T0, T0 + timedelta(hours=1))
    assert (kwh, covered) == pytest.approx((0.1, 60))


def test_A5_gap_of_exactly_one_and_a_half_cadences_is_kept():
    """Frontera: 90 s == 1,5 cadencias se acepta. 4 kW * 90 s / 3600 = 0.1 kWh."""
    times = [T0, T0 + timedelta(seconds=90)]
    assert a.energia(times, [4, 4], T0, T0 + timedelta(hours=1)) == pytest.approx((0.1, 90))


def test_A5_missing_value_is_not_zero_filled():
    """Un NaN en la muestra izquierda no aporta energía ni cobertura (no se rellena con 0)."""
    times = [T0, T0 + timedelta(minutes=1), T0 + timedelta(minutes=2)]
    kwh, covered = a.energia(times, [math.nan, 6, 6], T0, T0 + timedelta(hours=1))
    assert (kwh, covered) == pytest.approx((0.1, 60))


def test_A5_empty_and_unsorted_do_not_inflate():
    assert a.energia([], [], T0, T0 + timedelta(hours=1)) == (0, 0)
    times = [T0 + timedelta(minutes=1), T0]
    assert a.energia(times, [6, 6], T0, T0 + timedelta(hours=1)) == (0, 0)


# ---------- A6 ----------

@pytest.mark.parametrize('args', [(.5, 10, math.nan, 1, False), (.5, 10, 1, math.nan, False),
                                  (.5, math.nan, 1, 1, False), (.5, 10, .9499, 1, False),
                                  (.5, 10, 1, .99999, False)])
def test_A6_nan_and_just_below_thresholds_are_not_evaluable(args):
    """Detecta comparaciones escritas en negativo: con NaN `x < umbral` es False y pasaría."""
    assert a.intensidad(*args) is None


def test_A6_exact_thresholds_are_evaluable():
    assert a.intensidad(.95, 5, .95, .999999, False) == pytest.approx(.19)
