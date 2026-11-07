"""A7: completar la misma agregación en ambos motores. Leer docs/EXPERIMENTOS.md."""
import pandas as pd

HOUR_FORMAT = '%Y-%m-%d %H:00:00'
COLUMNS = ['machine_id', 'hour', 'mean_power', 'n']


def pandas_agregar(df):
    """Solo power; agrupar por machine_id y hora UTC.
    Devolver DataFrame: machine_id, hour (YYYY-MM-DD HH:00:00), mean_power, n.
    n cuenta observaciones. Ordenar machine_id/hour y reiniciar índice.

    mean_power es la media de MUESTRAS (no una energía ni una media ponderada
    por tiempo).
    """
    power = df[df['variable'] == 'power']
    hour = pd.to_datetime(power['timestamp_utc'], utc=True, format='ISO8601').dt.floor('h').dt.strftime(HOUR_FORMAT)
    grouped = (power.assign(hour=hour)
               .groupby(['machine_id', 'hour'], as_index=False)
               .agg(mean_power=('value', 'mean'), n=('value', 'size')))
    return grouped[COLUMNS].sort_values(['machine_id', 'hour']).reset_index(drop=True)


def spark_agregar(df):
    """Mismo contrato que pandas_agregar. Recibe Spark DataFrame, devuelve pandas.
    Usar operaciones Spark antes de recoger la agregación con toPandas().

    Toda la agregación se hace en Spark; solo el resultado (una fila por máquina
    y hora) se recoge en el driver.
    """
    from pyspark.sql import functions as F
    instant = F.to_timestamp('timestamp_utc')
    # to_utc_timestamp desplaza el instante para que su hora "de pared" en la zona
    # de sesión coincida con la hora UTC; así el truncado y el formato no dependen
    # de spark.sql.session.timeZone.
    wall_utc = F.to_utc_timestamp(instant, F.current_timezone())
    result = (df.filter(F.col('variable') == 'power')
              .withColumn('hour', F.date_format(F.date_trunc('hour', wall_utc), 'yyyy-MM-dd HH:mm:ss'))
              .groupBy('machine_id', 'hour')
              .agg(F.avg('value').alias('mean_power'), F.count(F.lit(1)).alias('n'))
              .orderBy('machine_id', 'hour'))
    return result.toPandas()[COLUMNS].reset_index(drop=True)
