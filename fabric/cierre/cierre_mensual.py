"""Cierre mensual: añade un mes de datos, actualiza el informe y escribe el resumen.

Uso, desde la raíz del repositorio:
    python3 -m fabric.cierre.cierre_mensual               # último mes terminado
    python3 -m fabric.cierre.cierre_mensual --mes 2027-01

Pasos:
1. Genera los datos hasta ese mes y quita los años que ya no se conservan.
2. Los pasa por bronze, silver y gold.
3. Comprueba que cuadran. Si algo falla, se para y no toca lo publicado.
4. Sustituye los CSV de `powerbi/datos` y regenera el proyecto de Power BI.
5. Escribe el resumen del mes y, si hay avisos, las incidencias. Al cerrar un trimestre,
   también las conclusiones con sus pruebas.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "data" / "synthetic"), str(RAIZ / "fabric" / "semantic-model")]

from generar_proyecto import exportar_gold  # noqa: E402
from generate import FIN_BASE, genera, primer_anio  # noqa: E402

from fabric.bronze import bronze_ingesta  # noqa: E402
from fabric.cierre import conclusiones, informe_mensual  # noqa: E402
from fabric.common.config import Config  # noqa: E402
from fabric.gold import gold_build  # noqa: E402
from fabric.local.run_local import LOTE1, LOTE2, crear_lote_con_cambios, crear_spark  # noqa: E402
from fabric.silver import silver_transform  # noqa: E402

RUTA_DATOS = ("https://raw.githubusercontent.com/adriancanodelval/"
              "manufacturing-digital-transformation/main/powerbi/datos")
# Tabla de silver y columna con el mes de cada fila, para medir la cuarentena del mes.
TABLAS_MES = {"ventas": "fecha_factura", "pedidos": "fecha_pedido", "asientos": "fecha",
              "no_conformidades": "fecha_deteccion", "reclamaciones": "fecha_reclamacion",
              "compras": "fecha_recepcion"}


def guarda_csv(tablas: dict[str, pd.DataFrame], carpeta: Path) -> str:
    carpeta.mkdir(parents=True)
    for nombre, df in tablas.items():
        df.to_csv(carpeta / f"{nombre}.csv", index=False)
    return str(carpeta)


def procesa(mes: pd.Period, trabajo: Path) -> tuple[Path, pd.DataFrame]:
    """Bronze, silver y gold con datos hasta `mes`. Devuelve los CSV de gold y la cuarentena."""
    origen = guarda_csv(genera(hasta=str(mes)), trabajo / "origen")
    crear_lote_con_cambios(origen, trabajo / "cambios")
    lote = (mes + 1).strftime("%Y%m01000000")

    spark = crear_spark(trabajo)
    spark.sparkContext.setLogLevel("ERROR")
    # Las dos primeras cargas solo hacen falta para el historial de clientes y artículos.
    maestros = ["dim_cliente", "dim_articulo"]
    bronze_ingesta.ingestar(spark, Config.local(origen, LOTE1), maestros)
    bronze_ingesta.ingestar(spark, Config.local(str(trabajo / "cambios"), LOTE2), maestros)
    cfg = Config.local(str(trabajo / "cambios"), lote)
    bronze_ingesta.ingestar(spark, cfg)
    silver_transform.ejecutar(spark, cfg)
    gold_build.ejecutar(spark, cfg)

    filas = []
    for tabla, fecha in TABLAS_MES.items():
        filtro = f"date_format({fecha}, 'yyyy-MM') = '{mes}'"
        apartadas = (spark.table(f"{cfg.silver}.cuarentena_{tabla}").filter(filtro)
                     .select("_motivo").toPandas()["_motivo"])
        buenas = spark.table(f"{cfg.silver}.{tabla}").filter(filtro).count()
        filas.append((tabla, buenas + len(apartadas), len(apartadas),
                      apartadas.mode().iloc[0] if len(apartadas) else ""))
    spark.stop()
    exportar_gold(trabajo / "warehouse" / "gold.db", trabajo / "datos")
    return trabajo / "datos", pd.DataFrame(filas, columns=["tabla", "recibidas", "apartadas", "motivo"])


def une_historial_calidad(nuevos: Path, publicados: Path, mes: pd.Period) -> None:
    """La carga solo mide su lote: se añaden los resultados de las cargas anteriores."""
    actual = pd.read_csv(nuevos / "fact_calidad_dato.csv", dtype=str)
    antes = pd.read_csv(publicados / "fact_calidad_dato.csv", dtype=str)
    antes = antes[(antes.lote < actual.lote.min()) & (antes.fecha_lote >= f"{primer_anio(mes)}-01-01")]
    pd.concat([antes, actual]).to_csv(nuevos / "fact_calidad_dato.csv", index=False)


def comprueba(nuevos: Path, publicados: Path, mes: pd.Period) -> list[str]:
    """Problemas que impiden publicar. Lista vacía si todo cuadra."""
    def suma(carpeta, tabla, fecha, valor, filtro=None):
        df = pd.read_csv(carpeta / f"{tabla}.csv", low_memory=False)
        df = df.query(filtro) if filtro else df
        return df.groupby(df[fecha].str[:7])[valor].sum()

    def distintos(a, b, margen):
        return a.sub(b, fill_value=0).abs().loc[lambda x: x > margen].index.tolist()

    problemas = []
    ventas = suma(nuevos, "fact_ventas", "fecha_factura", "importe_neto")
    esperados = [str(m) for m in pd.period_range(f"{primer_anio(mes)}-01", mes, freq="M")]
    if ventas.index.tolist() != esperados:
        problemas.append(f"Los meses con ventas no van de {esperados[0]} a {esperados[-1]} sin saltos")

    limpias = genera(hasta=str(mes), errores=False)["ventas"]
    if fallan := distintos(ventas, limpias.groupby(limpias.fecha_factura.str[:7]).importe_neto.sum(), 0.01):
        problemas.append(f"Las ventas no coinciden con los datos sin errores: {fallan}")
    ingresos = suma(nuevos, "fact_contabilidad", "periodo", "importe_resultado", "cuenta in ('700', 700)")
    if fallan := distintos(ventas, ingresos, 0.05):
        problemas.append(f"Ventas y contabilidad no cuadran: {fallan}")
    chatarra = suma(nuevos, "fact_no_conformidades", "fecha_deteccion", "unidades_chatarra")
    rechazo = suma(nuevos, "fact_produccion", "periodo", "unidades_rechazadas")
    if fallan := distintos(chatarra, rechazo, 0):
        problemas.append(f"Chatarra y rechazo de producción no cuadran: {fallan}")

    compras = suma(nuevos, "fact_compras", "fecha_recepcion", "importe")
    materia = -suma(nuevos, "fact_contabilidad", "periodo", "importe_resultado", "cuenta in ('600', 600)")
    if fallan := distintos(compras, materia, 0.05):
        problemas.append(f"Compras y contabilidad no cuadran: {fallan}")

    futura = pd.read_csv(nuevos / "fact_prevision_demanda.csv").query("es_futura == 1").periodo
    if (futura.min()[:7], futura.max()[:7]) != (str(mes + 1), str(mes + 6)):
        problemas.append(f"La previsión no cubre de {mes + 1} a {mes + 6}")

    # Lo ya publicado no puede cambiar: solo se añaden meses y se quitan años.
    antes = suma(publicados, "fact_ventas", "fecha_factura", "importe_neto")
    comunes = antes.index.intersection(ventas.index)
    if fallan := distintos(antes[comunes], ventas[comunes], 0.01):
        problemas.append(f"Han cambiado ventas de meses ya publicados: {fallan}")
    return problemas


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mes", help="mes que se cierra, aaaa-mm (por defecto, el último terminado)")
    ap.add_argument("--salida", type=Path, default=RAIZ, help="carpeta con powerbi/ e informes/")
    args = ap.parse_args()
    mes = pd.Period(args.mes, freq="M") if args.mes else pd.Timestamp.today().to_period("M") - 1
    publicados = args.salida / "powerbi" / "datos"
    ultimo = pd.Period(pd.read_csv(publicados / "fact_ventas.csv", usecols=["fecha_factura"])
                       .fecha_factura.max(), freq="M")
    if mes < max(FIN_BASE, ultimo):
        print(f"Los datos publicados ya llegan a {ultimo}: no hay nada que hacer.")
        return 0

    trabajo = Path(tempfile.mkdtemp(prefix="iac_cierre_"))
    try:
        nuevos, cuarentena = procesa(mes, trabajo)
        une_historial_calidad(nuevos, publicados, mes)
        if problemas := comprueba(nuevos, publicados, mes):
            print("El cierre no se publica:", *problemas, sep="\n- ")
            return 1
        for f in nuevos.glob("*.csv"):
            shutil.copy(f, publicados / f.name)
        subprocess.run([sys.executable, str(RAIZ / "fabric/semantic-model/generar_proyecto.py"),
                        "--salida", str(args.salida / "powerbi"), "--ruta-datos", RUTA_DATOS], check=True)
        avisos = informe_mensual.escribe(publicados, args.salida / "informes", mes, cuarentena)
        if conclusiones.toca(mes):
            conclusiones.escribe(publicados, args.salida / "informes", mes, primer_anio(mes))
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)
    print(f"Cierre de {mes} terminado con {len(avisos)} avisos.")
    for a in avisos:
        print("-", a.titulo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
