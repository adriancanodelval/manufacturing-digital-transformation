"""Ejecuta bronze, silver y gold en local y comprueba que los resultados cuadran.

Uso, desde la raíz del repositorio:
    python3 data/synthetic/generate.py --out /tmp/iac_err
    python3 data/synthetic/generate.py --out /tmp/iac_clean --sin-errores
    python3 -m fabric.local.run_local --data /tmp/iac_err --limpio /tmp/iac_clean

Qué prueba:
1. Lote 1: se cargan los datos CON errores y se comparan con los mismos datos
   SIN errores. Si silver funciona, el resultado debe ser igual.
2. Lote 2: se carga otra vez, con cambios en 5 clientes y 8 artículos, y se
   comprueba el historial SCD2: versiones, fechas de vigencia, claves únicas y
   estables, y que cada venta enlaza con la versión vigente en su fecha.
"""
from __future__ import annotations

import argparse
import csv
import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd
from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F

from fabric.bronze import bronze_ingesta
from fabric.common.config import Config
from fabric.gold import gold_build
from fabric.silver import silver_transform

LOTE1 = "20260101000000"
LOTE2 = "20260601000000"   # los cambios del lote 2 valen desde el 2026-06-01
CLIENTES_CAMBIADOS = [f"CLI-{n:04d}" for n in range(3, 8)]       # 5 clientes
ARTICULOS_CAMBIADOS = [f"ART-{n:05d}" for n in range(10, 18)]    # 8 artículos


def crear_spark(trabajo: Path) -> SparkSession:
    return (SparkSession.builder.master("local[2]").appName("iac-local")
            .config("spark.sql.warehouse.dir", str(trabajo / "warehouse"))
            .config("spark.sql.shuffle.partitions", "4")
            # En Fabric (Spark 3.5) el modo ANSI viene desactivado.
            .config("spark.sql.ansi.enabled", "false")
            .config("spark.ui.enabled", "false")
            .config("spark.driver.memory", "2g")
            .getOrCreate())


def cadena_completa(spark, datos: str, lote: str):
    cfg = Config.local(datos, lote)
    cargadas = bronze_ingesta.ingestar(spark, cfg)
    silver = silver_transform.ejecutar(spark, cfg)
    gold = gold_build.ejecutar(spark, cfg)
    return cfg, cargadas, silver, gold


def total(spark, tabla: str, columna: str) -> float:
    return spark.table(tabla).agg(F.sum(columna)).first()[0] or 0.0


def errores_registrados(datos: str) -> dict[tuple[str, str], int]:
    ruta = Path(datos) / "errores_inyectados.csv"
    conteo: dict[tuple[str, str], int] = {}
    if not ruta.exists():
        return conteo
    with ruta.open(encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            clave = (fila["tabla"], fila["tipo_error"])
            conteo[clave] = conteo.get(clave, 0) + 1
    return conteo


def crear_lote_con_cambios(origen: str, destino: Path) -> None:
    """Copia los datos y cambia atributos de 5 clientes y 8 artículos."""
    shutil.rmtree(destino, ignore_errors=True)
    shutil.copytree(origen, destino)

    cli = pd.read_csv(destino / "dim_cliente.csv", dtype=str, keep_default_na=False)
    m = cli.cliente_id.isin(CLIENTES_CAMBIADOS)
    cli.loc[m, "segmento"] = cli.loc[m, "segmento"].map({"OEM": "Tier-1", "Tier-1": "OEM"})
    cli.loc[m, "condiciones_pago_dias"] = "90"
    cli.to_csv(destino / "dim_cliente.csv", index=False)

    art = pd.read_csv(destino / "dim_articulo.csv", dtype=str, keep_default_na=False)
    m = art.articulo_id.isin(ARTICULOS_CAMBIADOS)
    art.loc[m, "precio_lista"] = (art.loc[m, "precio_lista"].astype(float) * 1.05).round(2).astype(str)
    art.loc[m, "coste_estandar"] = (art.loc[m, "coste_estandar"].astype(float) * 1.03).round(2).astype(str)
    art.to_csv(destino / "dim_articulo.csv", index=False)


def huecos_o_solapes(df, clave: str) -> int:
    """Versiones cuya vigencia no enlaza con la siguiente sin huecos ni solapes."""
    orden = Window.partitionBy(clave).orderBy("effective_from")
    sig = df.withColumn("_sig_desde", F.lead("effective_from").over(orden))
    return (sig.filter(F.col("_sig_desde").isNotNull()
                       & (F.date_add("effective_to", 1) != F.col("_sig_desde"))).count())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", required=True, help="CSV con errores")
    ap.add_argument("--limpio", required=True, help="CSV sin errores (referencia)")
    ap.add_argument("--trabajo", default=None, help="carpeta temporal de trabajo")
    args = ap.parse_args()

    trabajo = Path(args.trabajo or tempfile.mkdtemp(prefix="iac_spark_"))
    dir_err, dir_ref = trabajo / "err", trabajo / "ref"
    for d in (dir_err, dir_ref):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)

    resultados: list[tuple[str, bool, str]] = []

    def comprueba(nombre: str, ok: bool, detalle: str = "") -> None:
        resultados.append((nombre, bool(ok), detalle))

    # ------------------------------------------------------------------ #
    # Referencia (sin errores)
    # ------------------------------------------------------------------ #
    spark = crear_spark(dir_ref)
    spark.sparkContext.setLogLevel("ERROR")
    cfg_ref, _, _, _ = cadena_completa(spark, args.limpio, LOTE1)
    ref = {
        "clientes": spark.table(f"{cfg_ref.silver}.clientes").count(),
        "articulos": spark.table(f"{cfg_ref.silver}.articulos").count(),
        "ventas": spark.table(f"{cfg_ref.silver}.ventas").count(),
        "importe": total(spark, f"{cfg_ref.silver}.ventas", "importe_neto"),
    }
    spark.stop()

    # ------------------------------------------------------------------ #
    # Lote 1: datos con errores
    # ------------------------------------------------------------------ #
    spark = crear_spark(dir_err)
    spark.sparkContext.setLogLevel("ERROR")
    cfg, cargadas, silver, gold = cadena_completa(spark, args.data, LOTE1)
    s, g = cfg.silver, cfg.gold

    print("\nLOTE 1")
    print("Filas cargadas en bronze :", cargadas)
    print("Filas en silver          :", silver)
    print("Filas en gold            :", gold)

    with (Path(args.data) / "ventas.csv").open(encoding="utf-8") as f:
        filas_csv = sum(1 for _ in f) - 1
    comprueba("lote 1 · bronze: ventas = filas del CSV", cargadas["ventas"] == filas_csv,
              f"{cargadas['ventas']} vs {filas_csv}")

    comprueba("lote 1 · silver: mismos clientes que la referencia",
              silver["clientes"] == ref["clientes"], f"{silver['clientes']} vs {ref['clientes']}")
    comprueba("lote 1 · silver: mismos artículos que la referencia",
              silver["articulos"] == ref["articulos"], f"{silver['articulos']} vs {ref['articulos']}")
    comprueba("lote 1 · silver: mismas líneas de venta que la referencia",
              silver["ventas"] == ref["ventas"], f"{silver['ventas']} vs {ref['ventas']}")
    imp = total(spark, f"{s}.ventas", "importe_neto")
    comprueba("lote 1 · silver: mismo importe de ventas que la referencia",
              abs(imp - ref["importe"]) < 0.01, f"{imp:,.2f} vs {ref['importe']:,.2f}")
    comprueba("lote 1 · silver: cuarentena vacía con estos errores",
              silver["cuarentena_ventas"] == 0, str(silver["cuarentena_ventas"]))
    comprueba("lote 1 · silver: sin país nulo",
              spark.table(f"{s}.clientes").filter(F.col("pais").isNull()).count() == 0)
    comprueba("lote 1 · silver: sin unidad de medida nula",
              spark.table(f"{s}.articulos").filter(F.col("unidad_medida").isNull()).count() == 0)
    comprueba("lote 1 · silver: sin nombres duplicados",
              spark.table(f"{s}.clientes").select(F.lower("nombre")).distinct().count()
              == silver["clientes"])

    esperado = errores_registrados(args.data)
    dq = {(r.tabla, r.regla): r.filas_afectadas
          for r in spark.table(f"{s}.dq_resultados").collect()}
    for tabla, regla in [("dim_cliente", "pais_nulo"), ("dim_cliente", "duplicado_logico"),
                         ("dim_articulo", "unidad_nula"), ("dim_articulo", "coste_cero"),
                         ("ventas", "fila_duplicada"), ("ventas", "codigo_minusculas")]:
        inyectados = esperado.get((tabla, regla), 0)
        detectados = dq.get((tabla, regla), 0)
        comprueba(f"lote 1 · calidad: {tabla}.{regla} detectado", inyectados == detectados,
                  f"inyectados {inyectados}, detectados {detectados}")

    comprueba("lote 1 · gold: fact_ventas = silver.ventas", gold["fact_ventas"] == silver["ventas"],
              f"{gold['fact_ventas']} vs {silver['ventas']}")
    imp_g = total(spark, f"{g}.fact_ventas", "importe_neto")
    comprueba("lote 1 · gold: mismo importe que silver", abs(imp_g - imp) < 0.01,
              f"{imp_g:,.2f} vs {imp:,.2f}")

    # Fotografía de las claves del lote 1 para comprobar su estabilidad.
    sk_cli_1 = {r[0] for r in spark.table(f"{g}.dim_cliente").select("cliente_sk").collect()}
    sk_art_1 = {r[0] for r in spark.table(f"{g}.dim_articulo").select("articulo_sk").collect()}

    # ------------------------------------------------------------------ #
    # Lote 2: cambios en clientes y artículos
    # ------------------------------------------------------------------ #
    dir_lote2 = trabajo / "lote2"
    crear_lote_con_cambios(args.data, dir_lote2)
    cfg2, _, silver2, gold2 = cadena_completa(spark, str(dir_lote2), LOTE2)

    print("\nLOTE 2 (con cambios en 5 clientes y 8 artículos)")
    print("Filas en silver          :", silver2)
    print("Filas en gold            :", gold2)

    cli = spark.table(f"{g}.dim_cliente")
    art = spark.table(f"{g}.dim_articulo")
    n_cli, n_art = len(CLIENTES_CAMBIADOS), len(ARTICULOS_CAMBIADOS)
    desde_cambio = F.lit("2026-06-01").cast("date")

    comprueba("SCD2 · clientes: una versión nueva por cliente cambiado",
              cli.count() == ref["clientes"] + n_cli, f"{cli.count()} vs {ref['clientes'] + n_cli}")
    comprueba("SCD2 · artículos: una versión nueva por artículo cambiado",
              art.count() == ref["articulos"] + n_art, f"{art.count()} vs {ref['articulos'] + n_art}")
    comprueba("SCD2 · solo los clientes cambiados tienen 2 versiones",
              {r[0] for r in cli.groupBy("cliente_id").count().filter("count > 1")
               .select("cliente_id").collect()} == set(CLIENTES_CAMBIADOS))
    comprueba("SCD2 · clave sustituta única en clientes",
              cli.select("cliente_sk").distinct().count() == cli.count())
    comprueba("SCD2 · clave sustituta única en artículos",
              art.select("articulo_sk").distinct().count() == art.count())
    comprueba("SCD2 · las claves del lote 1 no cambian en el lote 2",
              sk_cli_1 <= {r[0] for r in cli.select("cliente_sk").collect()}
              and sk_art_1 <= {r[0] for r in art.select("articulo_sk").collect()})
    comprueba("SCD2 · una única versión vigente por cliente",
              cli.filter("is_current = 1").count() == ref["clientes"]
              and cli.filter("is_current = 1").select("cliente_id").distinct().count() == ref["clientes"])
    comprueba("SCD2 · una única versión vigente por artículo",
              art.filter("is_current = 1").count() == ref["articulos"]
              and art.filter("is_current = 1").select("articulo_id").distinct().count() == ref["articulos"])
    comprueba("SCD2 · la vigente termina el 9999-12-31",
              cli.filter("is_current = 1 AND effective_to != DATE'9999-12-31'").count() == 0)
    comprueba("SCD2 · la primera versión empieza el 1900-01-01",
              cli.filter("effective_from = DATE'1900-01-01'").count() == ref["clientes"])
    comprueba("SCD2 · clientes sin huecos ni solapes", huecos_o_solapes(cli, "cliente_id") == 0)
    comprueba("SCD2 · artículos sin huecos ni solapes", huecos_o_solapes(art, "articulo_id") == 0)
    nuevas = cli.filter(F.col("cliente_id").isin(CLIENTES_CAMBIADOS) & (F.col("is_current") == 1))
    comprueba("SCD2 · la versión nueva empieza el 2026-06-01",
              nuevas.filter(F.col("effective_from") == desde_cambio).count() == n_cli)
    antiguas = cli.filter(F.col("cliente_id").isin(CLIENTES_CAMBIADOS) & (F.col("is_current") == 0))
    comprueba("SCD2 · la versión antigua termina el 2026-05-31",
              antiguas.filter(F.col("effective_to") == F.lit("2026-05-31").cast("date")).count() == n_cli)

    # Hechos: cada venta cae dentro de la vigencia de la versión que enlaza.
    fact = spark.table(f"{g}.fact_ventas")
    fuera_cli = (fact.join(cli.select("cliente_sk", "effective_from", "effective_to"), "cliente_sk")
                 .filter((F.col("fecha_factura") < F.col("effective_from"))
                         | (F.col("fecha_factura") > F.col("effective_to"))).count())
    fuera_art = (fact.join(art.select("articulo_sk", "effective_from", "effective_to"), "articulo_sk")
                 .filter((F.col("fecha_factura") < F.col("effective_from"))
                         | (F.col("fecha_factura") > F.col("effective_to"))).count())
    comprueba("SCD2 · hechos: la fecha cae en la vigencia del cliente", fuera_cli == 0, str(fuera_cli))
    comprueba("SCD2 · hechos: la fecha cae en la vigencia del artículo", fuera_art == 0, str(fuera_art))
    comprueba("SCD2 · hechos: el join temporal no duplica ni pierde ventas",
              fact.count() == silver2["ventas"]
              and abs(total(spark, f"{g}.fact_ventas", "importe_neto") - imp) < 0.01,
              f"{fact.count()} vs {silver2['ventas']}")
    usadas = (fact.join(cli.filter(F.col("cliente_id").isin(CLIENTES_CAMBIADOS))
                        .select("cliente_sk", "cliente_id", "is_current"), "cliente_sk")
              .groupBy("cliente_id").agg(F.countDistinct("cliente_sk").alias("versiones")))
    comprueba("SCD2 · las ventas se reparten entre versión antigua y nueva",
              usadas.filter("versiones = 2").count() == n_cli,
              f"{usadas.filter('versiones = 2').count()} de {n_cli}")

    # Idempotencia: repetir silver y gold no cambia el resultado.
    antes = (cli.count(), art.count(), {r[0] for r in cli.select("cliente_sk").collect()})
    silver_transform.ejecutar(spark, cfg2)
    gold_build.ejecutar(spark, cfg2)
    cli_b, art_b = spark.table(f"{g}.dim_cliente"), spark.table(f"{g}.dim_articulo")
    comprueba("SCD2 · repetir la carga da el mismo resultado",
              antes == (cli_b.count(), art_b.count(), {r[0] for r in cli_b.select("cliente_sk").collect()}))

    # Tras reconstruir gold hay que releer las tablas.
    cli = spark.table(f"{g}.dim_cliente")
    agg = spark.table(f"{g}.agg_margen_cliente_anio")
    comprueba("gold: el agregado suma lo mismo que el hecho",
              abs(total(spark, f"{g}.agg_margen_cliente_anio", "ventas_netas") - imp_g) < 0.01)
    comprueba("gold: el agregado no repite cliente y año",
              agg.select("anio", "cliente_id").distinct().count() == agg.count())

    # ------------------------------------------------------------------ #
    # Muestra de negocio
    # ------------------------------------------------------------------ #
    print("\nHistorial de un cliente cambiado (CLI-0003):")
    (cli.filter("cliente_id = 'CLI-0003'")
        .select("cliente_sk", "segmento", "condiciones_pago_dias",
                "effective_from", "effective_to", "is_current")
        .orderBy("effective_from").show(truncate=False))
    print("Ventas netas por año (M€):")
    (agg.groupBy("anio")
        .agg(F.round(F.sum("ventas_netas") / 1e6, 2).alias("ventas_M"),
             F.round(F.sum("margen_bruto") * 100 / F.sum("ventas_netas"), 1).alias("margen_pct"))
        .orderBy("anio").show())

    print("Resultado de las comprobaciones:")
    fallos = 0
    for nombre, ok, detalle in resultados:
        marca = "OK   " if ok else "FALLO"
        fallos += 0 if ok else 1
        print(f"  [{marca}] {nombre}" + (f"  ({detalle})" if detalle else ""))
    print(f"\n{len(resultados) - fallos} de {len(resultados)} comprobaciones correctas.")
    spark.stop()
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
