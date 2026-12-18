"""Capa bronze: copia fiel del origen, sin transformar.

Reglas (ver docs/02-arquitectura/arquitectura-fabric.md):
- Todas las columnas se guardan como texto. Nada se corrige ni se descarta.
- Se añaden columnas técnicas: _source_system, _source_file, _ingestion_ts, _batch_id.
- Solo se añaden filas (append). Cada carga lleva su lote.
"""
from __future__ import annotations

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from fabric.common.config import TABLAS_BRONZE, Config


def leer_origen(spark: SparkSession, cfg: Config, tabla: str) -> DataFrame:
    ruta = f"{cfg.raw_path}/{tabla}.csv"
    # Sin inferir tipos: bronze guarda el texto tal cual llega.
    df = spark.read.option("header", True).option("inferSchema", False).csv(ruta)
    return (df
            .withColumn("_source_system", F.lit(cfg.sistema_origen))
            .withColumn("_source_file", F.lit(ruta))
            .withColumn("_ingestion_ts", F.current_timestamp())
            .withColumn("_batch_id", F.lit(cfg.lote)))


def ingestar(spark: SparkSession, cfg: Config, tablas: list[str] | None = None) -> dict[str, int]:
    """Carga cada tabla en bronze y devuelve las filas cargadas."""
    spark.sql(f"CREATE DATABASE IF NOT EXISTS {cfg.bronze}")
    cargadas = {}
    for tabla in tablas or TABLAS_BRONZE:
        df = leer_origen(spark, cfg, tabla)
        (df.write.format(cfg.formato).mode("append")
           .saveAsTable(f"{cfg.bronze}.{tabla}"))
        cargadas[tabla] = df.count()
    return cargadas
