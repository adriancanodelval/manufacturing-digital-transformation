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
   Sobre el lote 2 se comprueban también pedidos, contabilidad, presupuesto,
   escandallos, producción, coste por pieza, tablas de seguridad, no
   conformidades, reclamaciones, PPM, coste de no calidad y compras.
3. Lote 3: filas malas a propósito en contabilidad, presupuesto, calidad y compras.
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
LOTE3 = "20260602000000"   # sin cambios en maestros; filas malas en contabilidad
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
        "pedidos": spark.table(f"{cfg_ref.silver}.pedidos").count(),
        "asientos": spark.table(f"{cfg_ref.silver}.asientos").count(),
        "presupuesto": spark.table(f"{cfg_ref.silver}.presupuesto").count(),
        "haber": total(spark, f"{cfg_ref.silver}.asientos", "importe_haber"),
        "debe": total(spark, f"{cfg_ref.silver}.asientos", "importe_debe"),
        "importe_presupuesto": total(spark, f"{cfg_ref.silver}.presupuesto",
                                     "importe_presupuesto"),
        "escandallos": spark.table(f"{cfg_ref.silver}.escandallos").count(),
        "produccion": spark.table(f"{cfg_ref.silver}.produccion").count(),
        "unidades": total(spark, f"{cfg_ref.silver}.produccion", "unidades_producidas"),
        "asignacion_clientes": spark.table(f"{cfg_ref.silver}.asignacion_clientes").count(),
        "asignacion_plantas": spark.table(f"{cfg_ref.silver}.asignacion_plantas").count(),
        "no_conformidades": spark.table(f"{cfg_ref.silver}.no_conformidades").count(),
        "reclamaciones": spark.table(f"{cfg_ref.silver}.reclamaciones").count(),
        "compras": spark.table(f"{cfg_ref.silver}.compras").count(),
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


    # ------------------------------------------------------------------ #
    # Fase 2: pedidos, contabilidad y presupuesto (sobre el lote 2 ya cargado)
    # ------------------------------------------------------------------ #
    print("\nFASE 2 (pedidos, contabilidad, presupuesto)")
    print("Filas en silver:", {k: v for k, v in silver2.items()
                               if k in ("pedidos", "asientos", "presupuesto") or k.startswith("cuarentena")})
    ped_csv = pd.read_csv(Path(args.data) / "pedidos.csv", dtype=str, keep_default_na=False)
    inyect = pd.read_csv(Path(args.data) / "errores_inyectados.csv", dtype=str)
    claves_malas = set(inyect[(inyect.tabla == "pedidos")
                              & inyect.tipo_error.isin(["cantidad_invalida", "cliente_huerfano"])].clave)
    dq2 = {(r.tabla, r.regla): r.filas_afectadas
           for r in spark.table(f"{s}.dq_resultados").filter(f"lote = '{LOTE1}'").collect()}

    comprueba("pedidos · bronze: filas = filas del CSV",
              spark.table(f"{cfg.bronze}.pedidos").filter(f"_batch_id = '{LOTE1}'").count() == len(ped_csv),
              str(len(ped_csv)))
    comprueba("pedidos · calidad: fechas dd/mm/aaaa detectadas",
              dq2[("pedidos", "formato_fecha")] == ped_csv.fecha_pedido.str.contains("/").sum(),
              f"{dq2[('pedidos', 'formato_fecha')]} vs {ped_csv.fecha_pedido.str.contains('/').sum()}")
    comprueba("pedidos · calidad: duplicados detectados",
              dq2[("pedidos", "fila_duplicada")] == esperado[("pedidos", "fila_duplicada")],
              f"{dq2[('pedidos', 'fila_duplicada')]} vs {esperado[('pedidos', 'fila_duplicada')]}")
    cuar_ped = spark.table(f"{s}.cuarentena_pedidos")
    comprueba("pedidos · cuarentena = cantidades inválidas + clientes huérfanos",
              cuar_ped.count() == len(claves_malas), f"{cuar_ped.count()} vs {len(claves_malas)}")
    comprueba("pedidos · silver + cuarentena = referencia sin errores",
              silver2["pedidos"] + silver2["cuarentena_pedidos"] == ref["pedidos"],
              f"{silver2['pedidos']} + {silver2['cuarentena_pedidos']} vs {ref['pedidos']}")
    ped = spark.table(f"{s}.pedidos")
    comprueba("pedidos · silver: sin cantidades <= 0, sin fechas nulas, sin repetidas",
              ped.filter("cantidad <= 0 OR fecha_pedido IS NULL").count() == 0
              and ped.select("pedido_id", "linea").distinct().count() == ped.count())
    comprueba("pedidos · gold: el join temporal no pierde ni duplica líneas",
              gold2["fact_pedidos"] == silver2["pedidos"],
              f"{gold2['fact_pedidos']} vs {silver2['pedidos']}")

    comprueba("contabilidad · silver: mismos asientos y mismo importe que la referencia",
              silver2["asientos"] == ref["asientos"]
              and abs(total(spark, f"{s}.asientos", "importe_haber") - ref["haber"]) < 0.01
              and abs(total(spark, f"{s}.asientos", "importe_debe") - ref["debe"]) < 0.01)
    comprueba("presupuesto · silver: mismas filas y mismo importe que la referencia",
              silver2["presupuesto"] == ref["presupuesto"]
              and abs(total(spark, f"{s}.presupuesto", "importe_presupuesto")
                      - ref["importe_presupuesto"]) < 0.01)
    comprueba("contabilidad y presupuesto · cuarentena vacía con estos datos",
              silver2["cuarentena_asientos"] == 0 and silver2["cuarentena_presupuesto"] == 0)

    # Cuadre entre sistemas: los ingresos contables deben igualar las ventas.
    cuadre = spark.sql(f"""
        SELECT COUNT(*) AS meses,
               SUM(CASE WHEN ABS(c.ing - v.vta) > 0.01 THEN 1 ELSE 0 END) AS descuadres
        FROM (SELECT date_format(fecha, 'yyyy-MM') AS p, SUM(importe_haber - importe_debe) AS ing
              FROM {s}.asientos WHERE cuenta = '700' GROUP BY 1) c
        JOIN (SELECT date_format(fecha_factura, 'yyyy-MM') AS p, SUM(importe_neto) AS vta
              FROM {s}.ventas GROUP BY 1) v ON v.p = c.p""").first()
    comprueba("cuadre · ingresos contables = ventas, mes a mes",
              cuadre.meses == 36 and cuadre.descuadres == 0,
              f"{cuadre.meses} meses, {cuadre.descuadres} descuadres")

    fc, fp = spark.table(f"{g}.fact_contabilidad"), spark.table(f"{g}.fact_presupuesto")
    comprueba("gold · fact_contabilidad y fact_presupuesto = silver",
              fc.count() == silver2["asientos"] and fp.count() == silver2["presupuesto"])
    comprueba("gold · periodo = primer día del mes en contabilidad y presupuesto",
              fc.filter("periodo != make_date(anio, mes, 1)").count() == 0
              and fp.filter("periodo != make_date(anio, mes, 1)").count() == 0
              and fc.filter("periodo IS NULL").count() == 0)
    dq_todo = spark.table(f"{s}.dq_resultados")
    comprueba("gold · calidad: una fila por lote, tabla y regla",
              gold2["fact_calidad_dato"] == dq_todo.select("lote", "tabla", "regla").distinct().count()
              and spark.table(f"{g}.fact_calidad_dato").select("lote", "tabla", "regla").distinct().count()
              == gold2["fact_calidad_dato"],
              f"{gold2['fact_calidad_dato']} filas")
    rv = spark.table(f"{g}.agg_real_vs_presupuesto")
    comprueba("gold · real vs presupuesto: una fila por mes, cuenta y centro",
              rv.select("anio", "mes", "cuenta", "centro_coste_id").distinct().count() == rv.count())
    comprueba("gold · real vs presupuesto: el presupuesto suma igual que el hecho",
              abs(rv.agg(F.sum("importe_presupuesto")).first()[0] - ref["importe_presupuesto"]) < 0.01)
    comprueba("gold · real vs presupuesto: el ingreso real suma lo mismo que las ventas",
              abs(rv.filter("cuenta = '700'").agg(F.sum("importe_real")).first()[0] - imp) < 0.01)
    comprueba("gold · real vs presupuesto: desviación = signo × (real − presupuesto)",
              rv.filter(F.abs(F.col("desviacion_favorable")
                              - F.col("signo") * (F.col("importe_real") - F.col("importe_presupuesto")))
                        > 0.01).count() == 0)

    pyg = spark.table(f"{g}.agg_pyg_mes")
    comprueba("gold · PyG: una fila por mes (36)", pyg.count() == 36, str(pyg.count()))
    comprueba("gold · PyG: EBITDA = ingresos − aprovisionamientos − personal − otros gastos",
              pyg.filter(F.abs(F.col("ebitda") - (F.col("ingresos") - F.col("aprovisionamientos")
                                                  - F.col("personal") - F.col("otros_gastos"))) > 0.01).count() == 0)
    comprueba("gold · PyG: resultado antes de impuestos = EBITDA − amortización − financieros",
              pyg.filter(F.abs(F.col("resultado_antes_impuestos")
                               - (F.col("ebitda") - F.col("amortizacion") - F.col("financieros"))) > 0.01).count() == 0)
    anual = (pyg.groupBy("anio").agg(F.sum("ebitda").alias("e"), F.sum("ingresos").alias("i"),
                                     F.sum("ebitda_presupuesto").alias("ep"),
                                     F.sum("ingresos_presupuesto").alias("ip")).orderBy("anio"))
    filas_anual = anual.collect()
    comprueba("gold · PyG: EBITDA anual entre el 8 % y el 12 % de las ventas",
              all(0.08 <= r.e / r.i <= 0.12 for r in filas_anual),
              ", ".join(f"{r.anio}: {r.e / r.i:.1%}" for r in filas_anual))

    # Entrada de pedidos frente a ventas (book-to-bill) por año.
    b2b = spark.sql(f"""
        SELECT YEAR(p.fecha_pedido) AS anio, SUM(p.importe_neto_estimado) AS pedidos
        FROM {g}.fact_pedidos p GROUP BY 1 ORDER BY 1""").collect()
    ventas_anio = {r.anio: r.v for r in
                   spark.table(f"{g}.agg_margen_cliente_anio").groupBy("anio")
                   .agg(F.sum("ventas_netas").alias("v")).collect()}
    ratios = {r.anio: r.pedidos / ventas_anio[r.anio] for r in b2b if r.anio in ventas_anio}
    comprueba("gold · pedidos: entrada de pedidos entre el 90 % y el 115 % de las ventas",
              len(ratios) == 3 and all(0.90 <= v <= 1.15 for v in ratios.values()),
              ", ".join(f"{a}: {v:.2f}" for a, v in sorted(ratios.items())))

    # ------------------------------------------------------------------ #
    # Costes y seguridad: escandallos, producción y tablas de acceso
    # ------------------------------------------------------------------ #
    def inyectados(tabla: str, tipo: str) -> int:
        return esperado.get((tabla, tipo), 0)

    for tabla in ["escandallos", "produccion", "asignacion_clientes", "asignacion_plantas"]:
        comprueba(f"costes · silver: {tabla} igual que la referencia",
                  silver2[tabla] == ref[tabla], f"{silver2[tabla]} vs {ref[tabla]}")
    comprueba("costes · cuarentena de escandallos = componentes negativos",
              silver2["cuarentena_escandallos"] == inyectados("escandallos", "componente_negativo"),
              str(silver2["cuarentena_escandallos"]))
    comprueba("costes · cuarentena de producción = rechazo imposible + artículo huérfano",
              silver2["cuarentena_produccion"] == inyectados("produccion", "rechazo_mayor_que_produccion")
              + inyectados("produccion", "articulo_huerfano"), str(silver2["cuarentena_produccion"]))
    comprueba("seguridad · cuarentena de asignaciones = clientes huérfanos",
              silver2["cuarentena_asignacion_clientes"] == inyectados("asignacion_clientes", "cliente_huerfano"),
              str(silver2["cuarentena_asignacion_clientes"]))
    for tabla, regla in [("escandallos", "fila_duplicada"), ("produccion", "fila_duplicada"),
                         ("asignacion_clientes", "fila_duplicada"),
                         ("asignacion_clientes", "formato_usuario")]:
        comprueba(f"calidad: {tabla}.{regla} detectado",
                  dq2.get((tabla, regla), 0) == inyectados(tabla, regla),
                  f"inyectados {inyectados(tabla, regla)}, detectados {dq2.get((tabla, regla), 0)}")
    comprueba("seguridad · usuarios en minúsculas y sin espacios",
              spark.table(f"{s}.asignacion_clientes")
              .filter(F.col("usuario") != F.lower(F.trim("usuario"))).count() == 0)
    comprueba("seguridad · gold: tablas de seguridad = silver",
              gold2["seguridad_cliente"] == silver2["asignacion_clientes"]
              and gold2["seguridad_planta"] == silver2["asignacion_plantas"])

    fprod = spark.table(f"{g}.fact_produccion")
    comprueba("costes · gold: fact_produccion = silver.produccion",
              gold2["fact_produccion"] == silver2["produccion"]
              and abs(total(spark, f"{g}.fact_produccion", "unidades_producidas") - ref["unidades"]) < 0.5,
              f"{gold2['fact_produccion']} vs {silver2['produccion']}")
    cuadre_coste = spark.sql(f"""
        SELECT COUNT(*) AS meses,
               SUM(CASE WHEN ABS(p.real - c.real) > 0.5 THEN 1 ELSE 0 END) AS descuadres
        FROM (SELECT periodo, SUM(coste_real) AS real FROM {g}.fact_produccion GROUP BY periodo) p
        JOIN (SELECT periodo, -SUM(importe_resultado) AS real FROM {g}.fact_contabilidad
              WHERE planta_id IS NOT NULL AND cuenta IN ('600', '640', '642', '628', '681')
              GROUP BY periodo) c ON c.periodo = p.periodo""").first()
    comprueba("costes · cuadre: coste real de producción = contabilidad, mes a mes",
              cuadre_coste.meses == 36 and cuadre_coste.descuadres == 0,
              f"{cuadre_coste.meses} meses, {cuadre_coste.descuadres} descuadres")
    ratio = fprod.agg((F.sum("coste_real") / F.sum("coste_estandar")).alias("r")).first().r
    comprueba("costes · coste real entre el 100 % y el 106 % del estándar", 1.0 <= ratio <= 1.06,
              f"{ratio:.3f}")
    fv = spark.table(f"{g}.fact_ventas")
    comprueba("costes · fact_ventas: coste variable informado y menor que el coste estándar",
              fv.filter("coste_variable IS NULL").count() == 0
              and fv.filter("ABS(coste_variable) > ABS(coste_estandar)").count() == 0)

    # ------------------------------------------------------------------ #
    # Fase 3: no conformidades, reclamaciones, PPM y coste de no calidad
    # ------------------------------------------------------------------ #
    for tabla in ["no_conformidades", "reclamaciones"]:
        comprueba(f"calidad QMS · silver: {tabla} igual que la referencia",
                  silver2[tabla] == ref[tabla], f"{silver2[tabla]} vs {ref[tabla]}")
        malas = {t: n for (tb, t), n in esperado.items() if tb == tabla
                 and t not in ("fila_duplicada", "formato_defecto", "formato_fecha")}
        motivos = {r[0]: r[1] for r in spark.table(f"{s}.cuarentena_{tabla}")
                   .groupBy("_motivo").count().collect()}
        comprueba(f"calidad QMS · cuarentena de {tabla}: cada fila mala en su motivo",
                  len(malas) > 0 and motivos == malas, str(motivos))
    for tabla, regla in [("no_conformidades", "fila_duplicada"),
                         ("no_conformidades", "formato_defecto"),
                         ("reclamaciones", "fila_duplicada"), ("reclamaciones", "formato_fecha")]:
        comprueba(f"calidad: {tabla}.{regla} detectado",
                  dq2.get((tabla, regla), 0) == inyectados(tabla, regla) > 0,
                  f"inyectados {inyectados(tabla, regla)}, detectados {dq2.get((tabla, regla), 0)}")

    fnc, frec = spark.table(f"{g}.fact_no_conformidades"), spark.table(f"{g}.fact_reclamaciones")
    comprueba("calidad QMS · gold: los hechos no pierden ni duplican filas",
              gold2["fact_no_conformidades"] == silver2["no_conformidades"]
              and gold2["fact_reclamaciones"] == silver2["reclamaciones"],
              f"{gold2['fact_no_conformidades']} y {gold2['fact_reclamaciones']}")
    comprueba("calidad QMS · gold: todos los costes informados y no negativos",
              fnc.filter("coste_chatarra IS NULL OR coste_chatarra < 0 OR coste_retrabajo < 0").count() == 0
              and frec.filter("coste_reclamacion IS NULL OR coste_reclamacion < 0").count() == 0)
    comprueba("calidad QMS · una reclamación rechazada no suma piezas ni coste",
              frec.filter("estado = 'RECHAZADA'").count() > 0
              and frec.filter("estado = 'RECHAZADA' AND (unidades_defectuosas != 0 "
                              "OR coste_reclamacion != 0)").count() == 0)
    # Cuadre entre QMS y producción: la chatarra son las piezas rechazadas.
    cuadre_ch = spark.sql(f"""
        SELECT COUNT(*) AS filas,
               SUM(CASE WHEN COALESCE(p.u, 0) != COALESCE(q.u, 0) THEN 1 ELSE 0 END) AS descuadres
        FROM (SELECT anio * 100 + mes AS p, articulo_sk, SUM(unidades_rechazadas) AS u
              FROM {g}.fact_produccion WHERE unidades_rechazadas > 0 GROUP BY 1, 2) p
        FULL JOIN (SELECT YEAR(fecha_deteccion) * 100 + MONTH(fecha_deteccion) AS p, articulo_sk,
                          SUM(unidades_chatarra) AS u
              FROM {g}.fact_no_conformidades WHERE disposicion = 'CHATARRA' GROUP BY 1, 2) q
          ON q.p = p.p AND q.articulo_sk = p.articulo_sk""").first()
    comprueba("calidad QMS · cuadre: chatarra = piezas rechazadas, por mes y artículo",
              cuadre_ch.filas > 0 and cuadre_ch.descuadres == 0,
              f"{cuadre_ch.filas} parejas, {cuadre_ch.descuadres} descuadres")

    # PPM y coste de no calidad frente a un cálculo aparte sobre los CSV limpios.
    csv_ref = {t: pd.read_csv(Path(args.limpio) / f"{t}.csv") for t in
               ("ventas", "escandallos", "no_conformidades", "reclamaciones")}
    esc_ref = csv_ref["escandallos"].set_index(["anio", "articulo_id"]).sum(axis=1).rename("coste")
    nc_ref = csv_ref["no_conformidades"].assign(
        anio=lambda d: d.fecha_deteccion.str[:4].astype(int)).join(esc_ref, on=["anio", "articulo_id"])
    rec_ref = csv_ref["reclamaciones"].assign(
        anio=lambda d: d.fecha_reclamacion.str[:4].astype(int)).join(esc_ref, on=["anio", "articulo_id"])
    vta_ref = csv_ref["ventas"].assign(anio=lambda d: d.fecha_factura.str[:4].astype(int))
    nc_ref["c"] = (nc_ref.coste * nc_ref.unidades_afectadas * (nc_ref.disposicion == "CHATARRA")
                   + nc_ref.coste_retrabajo)
    rec_ref["c"] = rec_ref.coste * rec_ref.unidades_defectuosas + rec_ref.coste_logistica + rec_ref.cargo_cliente
    cnc_ref = nc_ref.groupby("anio").c.sum() + rec_ref.groupby("anio").c.sum()
    ppm_ref = (rec_ref.groupby("anio").unidades_defectuosas.sum() * 1e6
               / vta_ref[vta_ref.tipo_doc == "FACTURA"].groupby("anio").cantidad.sum())
    kpi = {r.anio: r for r in spark.sql(f"""
        SELECT v.anio, r.piezas * 1000000.0 / v.entregadas AS ppm, n.coste + r.coste AS cnc,
               (n.coste + r.coste) / v.ventas AS pct
        FROM (SELECT YEAR(fecha_factura) AS anio, SUM(importe_neto) AS ventas,
                     SUM(CASE WHEN tipo_doc = 'FACTURA' THEN cantidad ELSE 0 END) AS entregadas
              FROM {g}.fact_ventas GROUP BY 1) v
        JOIN (SELECT YEAR(fecha_deteccion) AS anio, SUM(coste_chatarra + coste_retrabajo) AS coste
              FROM {g}.fact_no_conformidades GROUP BY 1) n ON n.anio = v.anio
        JOIN (SELECT YEAR(fecha_reclamacion) AS anio, SUM(unidades_defectuosas) AS piezas,
                     SUM(coste_reclamacion) AS coste
              FROM {g}.fact_reclamaciones GROUP BY 1) r ON r.anio = v.anio""").collect()}
    comprueba("calidad QMS · PPM de cliente = cálculo aparte, por año",
              len(kpi) == 3 and all(abs(float(kpi[a].ppm) - ppm_ref[a]) < 0.01 for a in kpi),
              ", ".join(f"{a}: {float(kpi[a].ppm):.0f}" for a in sorted(kpi)))
    comprueba("calidad QMS · coste de no calidad = cálculo aparte, por año",
              len(kpi) == 3 and all(abs(kpi[a].cnc - cnc_ref[a]) < 0.01 for a in kpi),
              ", ".join(f"{a}: {kpi[a].cnc:,.0f} €" for a in sorted(kpi)))
    comprueba("calidad QMS · coste de no calidad entre el 1 % y el 3 % de las ventas",
              all(0.01 <= r.pct <= 0.03 for r in kpi.values()),
              ", ".join(f"{a}: {kpi[a].pct:.2%}" for a in sorted(kpi)))

    # ------------------------------------------------------------------ #
    # Compras: precio y consumo de la materia prima
    # ------------------------------------------------------------------ #
    comprueba("compras · silver: igual que la referencia", silver2["compras"] == ref["compras"],
              f"{silver2['compras']} vs {ref['compras']}")
    malas = {t: inyectados("compras", t) for t in
             ("cantidad_invalida", "importe_incoherente", "proveedor_huerfano")}
    motivos = {r[0]: r[1] for r in spark.table(f"{s}.cuarentena_compras").groupBy("_motivo").count().collect()}
    comprueba("compras · cuarentena: cada fila mala en su motivo", min(malas.values()) > 0 and motivos == malas,
              str(motivos))
    for regla in ("fila_duplicada", "formato_fecha", "formato_material"):
        comprueba(f"calidad: compras.{regla} detectado",
                  dq2.get(("compras", regla), 0) == inyectados("compras", regla) > 0,
                  f"inyectados {inyectados('compras', regla)}, detectados {dq2.get(('compras', regla), 0)}")
    comprueba("compras · gold: el hecho no pierde ni duplica entregas",
              gold2["fact_compras"] == silver2["compras"], str(gold2["fact_compras"]))
    cuadre_com = spark.sql(f"""
        SELECT COUNT(*) AS filas, SUM(CASE WHEN ABS(k.imp - c.imp) > 0.01 THEN 1 ELSE 0 END) AS descuadres
        FROM (SELECT date_format(fecha_recepcion, 'yyyy-MM') AS m, planta_id, SUM(importe) AS imp
              FROM {g}.fact_compras GROUP BY 1, 2) k
        FULL JOIN (SELECT date_format(fecha, 'yyyy-MM') AS m, planta_id, SUM(importe_debe - importe_haber) AS imp
              FROM {g}.fact_contabilidad WHERE cuenta = '600' GROUP BY 1, 2) c
          ON c.m = k.m AND c.planta_id = k.planta_id""").first()
    comprueba("compras · cuadre: compras = cuenta 600, por mes y planta",
              cuadre_com.filas == 72 and cuadre_com.descuadres == 0,
              f"{cuadre_com.filas} parejas, {cuadre_com.descuadres} descuadres")
    # Cálculo aparte sobre los CSV limpios: precio y consumo suman el sobrecoste.
    com_ref = pd.read_csv(Path(args.limpio) / "compras.csv").assign(
        anio=lambda d: d.fecha_recepcion.str[:4].astype(int)).merge(
        pd.read_csv(Path(args.limpio) / "precios_estandar.csv"), on=["anio", "material_id"])
    precio_ref = ((com_ref.precio_kg - com_ref.precio_estandar) * com_ref.cantidad_kg).groupby(com_ref.anio).sum()
    reparto = {r.anio: r for r in spark.sql(f"""
        SELECT c.anio, c.precio, c.estandar - p.estandar AS consumo, p.sobrecoste, p.estandar AS base
        FROM (SELECT YEAR(fecha_recepcion) AS anio, SUM(importe - importe_estandar) AS precio,
                     SUM(importe_estandar) AS estandar FROM {g}.fact_compras GROUP BY 1) c
        JOIN (SELECT anio, SUM(estandar_materia_prima) AS estandar,
                     SUM(real_materia_prima - estandar_materia_prima) AS sobrecoste
              FROM {g}.fact_produccion GROUP BY 1) p ON p.anio = c.anio""").collect()}
    comprueba("compras · desviación por precio = cálculo aparte, por año",
              len(reparto) == 3 and all(abs(reparto[a].precio - precio_ref[a]) < 5 for a in reparto),
              ", ".join(f"{a}: {reparto[a].precio:,.0f} €" for a in sorted(reparto)))
    comprueba("compras · precio + consumo = sobrecoste de materia prima, por año",
              all(abs(r.precio + r.consumo - r.sobrecoste) < 0.5 for r in reparto.values()),
              ", ".join(f"{a}: {reparto[a].sobrecoste:,.0f} €" for a in sorted(reparto)))
    comprueba("compras · el consumo de más está entre el 1 % y el 2 % (el rechazo de las plantas)",
              all(0.01 <= r.consumo / r.base <= 0.02 for r in reparto.values()),
              ", ".join(f"{a}: {reparto[a].consumo / reparto[a].base:.2%}" for a in sorted(reparto)))

    # ------------------------------------------------------------------ #
    # Previsión de demanda
    # ------------------------------------------------------------------ #
    fpr = spark.table(f"{g}.fact_prevision_demanda")
    prev = fpr.join(spark.table(f"{g}.dim_articulo").select("articulo_sk", "familia"), "articulo_sk").toPandas()
    columnas_num = [c for c in prev.columns if c.startswith(("unidades_", "importe_"))]
    prev[columnas_num] = prev[columnas_num].astype(float)
    prev["m"] = pd.PeriodIndex(pd.to_datetime(prev.periodo), freq="M")
    pasado, futuro = prev[prev.es_futura == 0], prev[prev.es_futura == 1]
    comprueba("previsión · 12 meses pasados y 6 futuros, sin saltos",
              pasado.m.nunique() == 12 and futuro.m.nunique() == 6
              and prev.m.max() - prev.m.min() == pd.offsets.MonthEnd(17) and pasado.m.max() < futuro.m.min(),
              f"{prev.m.min()} a {prev.m.max()}")
    comprueba("previsión · una fila por mes, cliente y artículo, sin negativos",
              not prev.duplicated(["m", "cliente_sk", "articulo_sk"]).any()
              and (prev[columnas_num].fillna(0) >= 0).all().all(), f"{len(prev)} filas")
    # Cálculo aparte en pandas. Cada mes se prevé solo con lo pedido hasta su corte.
    ped = pd.read_csv(Path(args.limpio) / "pedidos.csv")
    ped["pedido"] = pd.PeriodIndex(ped.fecha_pedido, freq="M")
    ped["m"] = pd.PeriodIndex(ped.fecha_entrega_solicitada, freq="M")
    dto = spark.table(f"{g}.fact_pedidos").select("pedido_id", "linea", "importe_neto_estimado").toPandas()
    ped = ped.merge(dto, on=["pedido_id", "linea"])  # solo líneas que llegan a gold
    ultimo, primero = pasado.m.max(), ped.pedido.min() + 2
    por_mes = ped.groupby("m")[["cantidad", "importe_neto_estimado"]].sum()

    def prevision_ref(mes) -> float:
        corte = ultimo if mes > ultimo else mes - 3
        euros = por_mes.importe_neto_estimado[primero:corte]
        rel = [x / euros.iloc[max(0, i - 6):i + 6].mean() for i, x in enumerate(euros)]
        ind = pd.Series(rel).groupby([m.month for m in euros.index]).mean()
        previos = ped[(ped.m > corte - 12) & (ped.m <= corte)]
        antelacion = (mes - corte).n
        ya_pedido = (previos.pedido <= previos.m - antelacion)
        resto = 1 - previos.cantidad[ya_pedido].sum() / previos.cantidad.sum()
        cartera = ped[(ped.m == mes) & (ped.pedido <= corte)].cantidad.sum()
        return cartera + previos.cantidad.sum() / 12 * ind[mes.month] / ind.mean() * resto

    suma = prev.groupby("m")[columnas_num].sum()
    dif = {m: abs(suma.unidades_prevision[m] - prevision_ref(m)) for m in suma.index}
    comprueba("previsión · piezas previstas = cálculo aparte, mes a mes",
              max(dif.values()) < 10, f"mayor diferencia {max(dif.values()):.2f} piezas (redondeo)")
    comprueba("previsión · demanda real = pedidos por mes de entrega",
              all(abs(suma.unidades_real[m] - por_mes.cantidad[m]) < 0.01 for m in pasado.m.unique()))
    pendiente = ped[(ped.m > ultimo) & (ped.m <= ultimo + 6)].cantidad.sum()
    comprueba("previsión · cartera = pedidos con entrega posterior al último mes cerrado",
              abs(futuro.unidades_cartera.sum() - pendiente) < 0.01 and pasado.unidades_cartera.sum() == 0,
              f"{pendiente:,.0f} piezas")
    fam = pasado.groupby(["m", "familia"])[columnas_num].sum()
    err, err_rep = (float((fam[c] - fam.unidades_real).abs().sum() / fam.unidades_real.sum())
                    for c in ("unidades_prevision", "unidades_anio_anterior"))
    comprueba("previsión · se equivoca menos que repetir el año anterior, por familia y mes",
              err < err_rep, f"{err:.1%} frente a {err_rep:.1%}")

    # Idempotencia: repetir silver y gold no cambia el resultado.
    antes = (cli.count(), art.count(), {r[0] for r in cli.select("cliente_sk").collect()})
    filas_antes = {**silver2, **gold2}
    silver_rep = silver_transform.ejecutar(spark, cfg2)
    gold_rep = gold_build.ejecutar(spark, cfg2)
    cli_b, art_b = spark.table(f"{g}.dim_cliente"), spark.table(f"{g}.dim_articulo")
    comprueba("SCD2 · repetir la carga da el mismo resultado",
              antes == (cli_b.count(), art_b.count(), {r[0] for r in cli_b.select("cliente_sk").collect()}))

    comprueba("fase 2 · repetir la carga da las mismas filas en todas las tablas",
              {**silver_rep, **gold_rep} == filas_antes,
              str({k: (filas_antes[k], v) for k, v in {**silver_rep, **gold_rep}.items()
                   if filas_antes[k] != v}))

    # Tras reconstruir gold hay que releer las tablas.
    cli = spark.table(f"{g}.dim_cliente")
    agg = spark.table(f"{g}.agg_margen_cliente_anio")
    comprueba("gold: el agregado suma lo mismo que el hecho",
              abs(total(spark, f"{g}.agg_margen_cliente_anio", "ventas_netas") - imp_g) < 0.01)
    comprueba("gold: el agregado no repite cliente y año",
              agg.select("anio", "cliente_id").distinct().count() == agg.count())


    # ------------------------------------------------------------------ #
    # Lote 3: filas malas a propósito en contabilidad, presupuesto, calidad y compras
    # ------------------------------------------------------------------ #
    dir_lote3 = trabajo / "lote3"
    shutil.rmtree(dir_lote3, ignore_errors=True)
    shutil.copytree(dir_lote2, dir_lote3)
    asi = pd.read_csv(dir_lote3 / "asientos_contables.csv", dtype=str, keep_default_na=False)
    malas_asi = pd.DataFrame([
        ["2026-13-45", "700", "CC01", "P01", "0", "100", "fecha mala"],
        ["2026-03-31", "628", "CC01", "P01", "", "", "importe vacío"],
        ["2026-03-31", "628", "CC01", "P01", "-50", "0", "importe negativo"],
        ["2026-03-31", "999", "CC01", "P01", "10", "0", "cuenta que no existe"],
        ["2026-03-31", "628", "CC99", "P01", "10", "0", "centro que no existe"],
    ], columns=asi.columns)
    pd.concat([asi, malas_asi]).to_csv(dir_lote3 / "asientos_contables.csv", index=False)
    pre = pd.read_csv(dir_lote3 / "presupuesto.csv", dtype=str, keep_default_na=False)
    malas_pre = pd.DataFrame([
        ["2026", "13", "700", "CC01", "100"],
        ["2026", "3", "700", "CC01", ""],
        ["2026", "3", "999", "CC01", "100"],
        ["2026", "3", "700", "CC99", "100"],
    ], columns=pre.columns)
    dup_pre = pre.iloc[[0]]
    pd.concat([pre, malas_pre, dup_pre]).to_csv(dir_lote3 / "presupuesto.csv", index=False)

    # Calidad: sobre una fila buena se cambia un campo cada vez. Son los motivos
    # que los datos sintéticos no traen.
    def con_filas_malas(tabla: str, cambios: list[tuple[str, dict]]) -> dict[str, int]:
        df = pd.read_csv(dir_lote3 / f"{tabla}.csv", dtype=str, keep_default_na=False)
        buena = df.iloc[0].to_dict()
        malas = pd.DataFrame([{**buena, **campos} for _, campos in cambios], columns=df.columns)
        pd.concat([df, malas]).to_csv(dir_lote3 / f"{tabla}.csv", index=False)
        return {motivo: 1 for motivo, _ in cambios}

    claves_malas_qms = [("cliente_huerfano", {"cliente_id": "CLI-9999"}),
                        ("articulo_huerfano", {"articulo_id": "ART-99999"}),
                        ("planta_huerfana", {"planta_id": "P99"}),
                        ("defecto_huerfano", {"defecto_id": "DEF-99"}),
                        ("cierre_anterior", {"fecha_cierre": "2020-01-01"})]
    nuevos_qms = {
        "no_conformidades": con_filas_malas("no_conformidades", [
            *claves_malas_qms, ("fecha_invalida", {"fecha_deteccion": "2026-13-45"}),
            ("coste_invalido", {"coste_retrabajo": "-5"}),
            ("disposicion_desconocida", {"disposicion": "REGALO"})]),
        "reclamaciones": con_filas_malas("reclamaciones", [
            *claves_malas_qms, ("fecha_invalida", {"fecha_reclamacion": "2026-13-45"}),
            ("unidades_invalidas", {"unidades_reclamadas": "0"}),
            ("coste_invalido", {"cargo_cliente": ""}),
            ("estado_desconocido", {"estado": "PERDIDA"})]),
        "compras": con_filas_malas("compras", [
            ("fecha_invalida", {"fecha_recepcion": "2026-13-45"}),
            ("recepcion_anterior_al_pedido", {"fecha_pedido": "2030-01-01"}),
            ("precio_invalido", {"precio_kg": "-1"}),
            ("material_huerfano", {"material_id": "MAT-99"}),
            ("planta_huerfana", {"planta_id": "P99"}),
            ("sin_precio_estandar", {"fecha_recepcion": "2035-01-01"})]),
    }

    cfg3 = Config.local(str(dir_lote3), LOTE3)
    bronze_ingesta.ingestar(spark, cfg3)
    silver3 = silver_transform.ejecutar(spark, cfg3)
    print("\nLOTE 3 (filas malas a propósito)")
    comprueba("lote 3 · contabilidad: 5 filas malas a cuarentena, silver igual que antes",
              silver3["cuarentena_asientos"] == 5 and silver3["asientos"] == silver2["asientos"],
              f"{silver3['cuarentena_asientos']} en cuarentena, {silver3['asientos']} en silver")
    comprueba("lote 3 · presupuesto: 4 filas malas a cuarentena y silver igual que antes",
              silver3["cuarentena_presupuesto"] == 4 and silver3["presupuesto"] == silver2["presupuesto"],
              f"{silver3['cuarentena_presupuesto']} en cuarentena, {silver3['presupuesto']} en silver")
    motivos_asi = {r[0]: r[1] for r in spark.table(f"{s}.cuarentena_asientos")
                   .groupBy("_motivo").count().collect()}
    comprueba("lote 3 · contabilidad: cada fila mala cae en su motivo",
              motivos_asi == {"fecha_invalida": 1, "importe_nulo": 1, "importe_negativo": 1,
                              "cuenta_huerfana": 1, "centro_coste_huerfano": 1}, str(motivos_asi))
    motivos_pre = {r[0]: r[1] for r in spark.table(f"{s}.cuarentena_presupuesto")
                   .groupBy("_motivo").count().collect()}
    comprueba("lote 3 · presupuesto: cada fila mala cae en su motivo (la nula choca con una buena y no la desplaza)",
              motivos_pre == {"periodo_invalido": 1, "importe_nulo": 1,
                              "cuenta_huerfana": 1, "centro_coste_huerfano": 1}, str(motivos_pre))
    dq3 = {(r.tabla, r.regla): r.filas_afectadas
           for r in spark.table(f"{s}.dq_resultados").filter(f"lote = '{LOTE3}'").collect()}
    comprueba("lote 3 · el registro de calidad anota la clave duplicada del presupuesto",
              dq3.get(("presupuesto", "clave_duplicada")) == 1, str(dq3.get(("presupuesto", "clave_duplicada"))))

    for tabla, nuevos in nuevos_qms.items():
        motivos = {r[0]: r[1] for r in spark.table(f"{s}.cuarentena_{tabla}")
                   .groupBy("_motivo").count().collect()}
        previos = {t: n for (tb, t), n in esperado.items() if tb == tabla
                   and t != "fila_duplicada" and not t.startswith("formato_")}
        comprueba(f"lote 3 · {tabla}: cada fila mala cae en su motivo y silver no cambia",
                  motivos == {**previos, **nuevos} and silver3[tabla] == silver2[tabla],
                  f"{len(nuevos)} motivos nuevos, {silver3[tabla]} en silver")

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
