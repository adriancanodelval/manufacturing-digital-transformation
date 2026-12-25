"""Capa gold: modelo en estrella listo para negocio.

La lógica vive en los ficheros de la carpeta `sql/`. Cada fichero es una
consulta SELECT con dos marcadores:
    {silver}  esquema de la capa silver
    {gold}    esquema de la capa gold

Este módulo hace dos cosas:
- ejecutar(): crea las tablas gold en Spark (para probar en local).
- renderizar_tsql(): genera los scripts T-SQL para el Warehouse de Fabric.
"""
from __future__ import annotations

from pathlib import Path

from fabric.common.config import Config

CARPETA_SQL = Path(__file__).parent / "sql"

# El orden importa: los hechos y agregados leen las dimensiones.
ORDEN = ["dim_planta", "dim_fecha", "dim_cliente", "dim_articulo",
         "dim_cuenta", "dim_centro_coste", "dim_defecto", "dim_proveedor", "dim_material",
         "seguridad_cliente", "seguridad_planta",
         "fact_ventas", "fact_pedidos", "fact_prevision_demanda", "fact_contabilidad", "fact_presupuesto",
         "fact_produccion", "fact_no_conformidades", "fact_reclamaciones", "fact_compras",
         "agg_margen_cliente_anio", "agg_real_vs_presupuesto", "agg_pyg_mes",
         "fact_calidad_dato"]


def _consulta(nombre: str, cfg: Config) -> str:
    texto = (CARPETA_SQL / f"{nombre}.sql").read_text(encoding="utf-8")
    return texto.format(silver=cfg.silver, gold=cfg.gold).strip()


def ejecutar(spark, cfg: Config) -> dict[str, int]:
    """Crea las tablas gold en Spark. Devuelve las filas de cada una."""
    spark.sql(f"CREATE DATABASE IF NOT EXISTS {cfg.gold}")
    filas = {}
    for nombre in ORDEN:
        destino = f"{cfg.gold}.{nombre}"
        spark.sql(f"DROP TABLE IF EXISTS {destino}")
        spark.sql(f"CREATE TABLE {destino} USING {cfg.formato} AS\n{_consulta(nombre, cfg)}")
        filas[nombre] = spark.table(destino).count()
    return filas


def renderizar_tsql(cfg: Config) -> str:
    """Script T-SQL para el Warehouse: borra y recrea cada tabla con CTAS."""
    partes = ["-- Generado por fabric/gold/gold_build.py. No editar a mano.",
              "-- Ejecutar en el Warehouse wh_gold."]
    for nombre in ORDEN:
        destino = f"{cfg.gold}.{nombre}"
        partes.append(f"\nDROP TABLE IF EXISTS {destino};\n"
                      f"CREATE TABLE {destino} AS\n{_consulta(nombre, cfg)};")
    return "\n".join(partes) + "\n"


if __name__ == "__main__":
    print(renderizar_tsql(Config.fabric()))
