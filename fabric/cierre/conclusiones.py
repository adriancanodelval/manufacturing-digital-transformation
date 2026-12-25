"""Conclusiones de cada trimestre y las pruebas que las sostienen, a partir de los CSV de gold.

Se escriben al cerrar marzo, junio, septiembre y diciembre. Cada una tiene su carpeta, que no cambia cuando llegan datos nuevos:
    informes/conclusiones/2026-12-diciembre/
        conclusiones.md     el porqué del resultado y tres decisiones, con su efecto en euros
        pruebas/            las tablas (CSV) y los gráficos (SVG) de donde sale cada cifra

Las cifras son del año hasta ese mes y siguen las medidas de la página Conclusiones
del informe de Power BI (carpeta *Conclusiones* de `generar_proyecto.py`).

Uso, para repetir las de un trimestre ya publicado:
    python3 -m fabric.cierre.conclusiones --mes 2026-12
"""
from __future__ import annotations

import argparse
import shutil
import sys
from html import escape
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "fabric" / "semantic-model"))

from generar_proyecto import MARGEN_MINIMO  # noqa: E402

from fabric.cierre.informe_mensual import MESES, meur, miles, nombre_mes, pct  # noqa: E402

GASTOS = ["Aprovisionamientos", "Personal", "Otros gastos"]
CAUSAS = {"Ingresos": "se ha vendido menos de lo previsto",
          "Aprovisionamientos": "se ha gastado en materia prima más de lo que tocaba para esas ventas",
          "Personal": "el gasto de personal es mayor del que tocaba para esas ventas",
          "Otros gastos": "los demás gastos son mayores de lo que tocaba para esas ventas"}
MESES_CIERRE = (3, 6, 9, 12)  # último mes de cada trimestre
VERDE, ROJO, AZUL = "#22A06B", "#D64545", "#1F6FB2"


def euros(x: float, signo: bool = False) -> str:
    texto = miles(abs(x))
    menos = "" if texto == "0" else "−" if x < 0 else "+" if signo else ""
    return f"{menos}{texto} €"


def toca(mes: pd.Period) -> bool:
    """Las conclusiones son trimestrales; el resumen, mensual."""
    return mes.month in MESES_CIERRE


def carpeta_mes(mes: pd.Period) -> str:
    return f"{mes}-{MESES[mes.month - 1]}"


def _precio_y_consumo(compras: pd.DataFrame, materia: pd.DataFrame) -> dict | None:
    """Reparte el sobrecoste de materia prima: pagar más por kilo o gastar más kilos."""
    if materia.empty:
        return None
    estandar = materia.estandar_materia_prima.sum()
    precio = compras.sobrecoste_precio.sum()
    consumo = compras.importe_estandar.sum() - estandar
    return {"precio": precio, "consumo": consumo, "precio_pct": precio / estandar, "consumo_pct": consumo / estandar}


def _por_sobrecoste(compras: pd.DataFrame, campo: str) -> pd.DataFrame:
    columnas = ["cantidad_kg", "importe", "importe_estandar", "sobrecoste_precio"]
    return (compras.groupby(campo)[columnas].sum().sort_values("sobrecoste_precio", ascending=False)
            .reset_index())


def calcula(datos: Path, mes: pd.Period) -> dict:
    """Tablas de prueba y totales, con datos del año hasta `mes`."""
    def lee(tabla, fecha=None):
        df = pd.read_csv(datos / f"{tabla}.csv", low_memory=False)
        df["m"] = (pd.PeriodIndex(df[fecha], freq="M") if fecha
                   else pd.PeriodIndex.from_fields(year=df.anio, month=df.mes, freq="M"))
        return df

    enero = pd.Period(f"{mes.year}-01", freq="M")

    def entre(df, atras=0):
        return df[(df.m >= enero - atras) & (df.m <= mes - atras)]

    familias = pd.read_csv(datos / "dim_articulo.csv")[["articulo_sk", "familia"]]
    plantas = pd.read_csv(datos / "dim_planta.csv").set_index("planta_id").ciudad
    clientes = pd.read_csv(datos / "dim_cliente.csv")
    nombres = clientes[clientes.is_current == 1].set_index("cliente_id").nombre

    # Causas: presupuesto ajustado a las ventas reales. Ver la medida «Efecto en EBITDA».
    pyg = entre(lee("agg_pyg_mes"))
    ppto = entre(lee("agg_real_vs_presupuesto")).groupby("grupo")[["importe_real", "importe_presupuesto"]].sum()
    desviacion = pyg.ebitda.sum() - pyg.ebitda_presupuesto.sum()
    actividad = pyg.ingresos.sum() / pyg.ingresos_presupuesto.sum()
    efecto = {"Ingresos": (actividad - 1) * pyg.ebitda_presupuesto.sum()}
    efecto |= {g: actividad * ppto.importe_presupuesto[g] - ppto.importe_real[g] for g in GASTOS}
    causas = ppto.loc[list(efecto)].assign(efecto_ebitda=pd.Series(efecto))

    # Decisión 1: materia prima por encima del estándar, frente a los mismos meses del año anterior.
    produccion = lee("fact_produccion").merge(familias, on="articulo_sk")
    materia = []
    for atras in (0, 12):
        p = entre(produccion, atras).groupby("mes")[["real_materia_prima", "estandar_materia_prima"]].sum()
        p["sobrecoste"] = p.real_materia_prima - p.estandar_materia_prima
        materia.append(p)
    actual, anterior = materia
    sobre = actual.sobrecoste.sum() / actual.estandar_materia_prima.sum()
    sobre_ant = anterior.sobrecoste.sum() / anterior.estandar_materia_prima.sum() if len(anterior) else None
    compras = lee("fact_compras", "fecha_recepcion").merge(
        pd.read_csv(datos / "dim_material.csv"), on="material_id").merge(
        pd.read_csv(datos / "dim_proveedor.csv"), on="proveedor_id")
    compras["sobrecoste_precio"] = compras.importe - compras.importe_estandar
    reparto = [_precio_y_consumo(entre(compras, atras), p) for atras, p in ((0, actual), (12, anterior))]
    ahorro_materia = (max(0.0, (sobre - sobre_ant) * actual.estandar_materia_prima.sum())
                      if sobre_ant is not None else 0.0)

    # Decisión 2: todas las plantas con la tasa de rechazo de la mejor.
    nc = entre(lee("fact_no_conformidades", "fecha_deteccion")).merge(familias, on="articulo_sk")
    nc = nc.merge(pd.read_csv(datos / "dim_defecto.csv"), on="defecto_id")
    fabricado = entre(produccion)
    piezas = ["unidades_producidas", "unidades_rechazadas"]
    por_planta = fabricado.groupby("planta_id")[piezas].sum()
    tasa = por_planta.unidades_rechazadas / por_planta.unidades_producidas
    rechazo = fabricado.groupby(["planta_id", "familia"])[piezas].sum()
    rechazo["tasa_rechazo"] = rechazo.unidades_rechazadas / rechazo.unidades_producidas
    rechazo["coste_chatarra"] = nc.groupby(["planta_id", "familia"]).coste_chatarra.sum()
    rechazo = rechazo.fillna({"coste_chatarra": 0}).reset_index()
    rechazo["ahorro"] = rechazo.coste_chatarra * (1 - tasa.min() / rechazo.planta_id.map(tasa))
    rechazo["planta"] = rechazo.pop("planta_id").map(plantas)
    rechazo = rechazo[["planta", "familia", *piezas, "tasa_rechazo", "coste_chatarra", "ahorro"]]
    peor = tasa.idxmax()
    defectos = (nc[nc.planta_id == peor].groupby("defecto").coste_chatarra.sum()
                .sort_values(ascending=False))

    # Decisión 3: clientes por debajo del margen mínimo.
    ventas = entre(lee("fact_ventas", "fecha_factura")).merge(clientes[["cliente_sk", "cliente_id"]], on="cliente_sk")
    por_cliente = ventas.groupby("cliente_id")[["importe_neto", "coste_estandar"]].sum()
    por_cliente["margen"] = 1 - por_cliente.coste_estandar / por_cliente.importe_neto
    precios = por_cliente[(por_cliente.importe_neto > 0) & (por_cliente.margen < MARGEN_MINIMO)].copy()
    precios["mejora"] = precios.coste_estandar / (1 - MARGEN_MINIMO) - precios.importe_neto
    precios["subida"] = precios.mejora / precios.importe_neto
    precios.insert(0, "cliente", precios.index.map(nombres))
    precios = precios.sort_values("mejora", ascending=False)
    mayor = por_cliente.importe_neto.idxmax()

    return {
        "desviacion": desviacion, "ebitda": pyg.ebitda.sum(), "ebitda_ppto": pyg.ebitda_presupuesto.sum(),
        "ventas": pyg.ingresos.sum(), "actividad": actividad, "causas": causas,
        "meses_bajo_ppto": int((pyg.ingresos < pyg.ingresos_presupuesto).sum()), "meses": len(pyg),
        "materia": actual.join(anterior.sobrecoste.rename("sobrecoste_anio_anterior")).reset_index(),
        "sobre": sobre, "sobre_ant": sobre_ant, "reparto": reparto[0], "reparto_ant": reparto[1],
        "materiales": _por_sobrecoste(entre(compras), "material"),
        "proveedores": _por_sobrecoste(entre(compras), "proveedor"),
        "rechazo": rechazo.sort_values("ahorro", ascending=False), "defectos": defectos,
        "tasa": tasa.rename(index=plantas), "precios": precios,
        "mayor_cliente": nombres[mayor], "peso_mayor": por_cliente.importe_neto[mayor] / por_cliente.importe_neto.sum(),
        "mejoras": {"Materia prima": ahorro_materia, "Rechazo": rechazo.ahorro.sum(), "Precios": precios.mejora.sum()},
        # Diferencias que deben ser cero (salvo redondeos) para que las conclusiones valgan.
        "comprobaciones": {
            "La suma de las causas es la desviación del EBITDA": (causas.efecto_ebitda.sum() - desviacion, "€"),
            "Las ventas coinciden con la contabilidad": (ventas.importe_neto.sum() - pyg.ingresos.sum(), "€"),
            "Las compras coinciden con la contabilidad":
                (entre(compras).importe.sum() - ppto.importe_real["Aprovisionamientos"], "€"),
            "Precio y consumo suman el sobrecoste de materia prima":
                (reparto[0]["precio"] + reparto[0]["consumo"] - actual.sobrecoste.sum(), "€"),
            "La chatarra coincide con las piezas rechazadas":
                (nc.unidades_chatarra.sum() - fabricado.unidades_rechazadas.sum(), "piezas")},
    }


def grafico(titulo: str, filas: list[tuple[str, float]], signo: bool = False) -> str:
    """Barras horizontales en SVG. Con `signo`, verde lo que suma y rojo lo que resta."""
    izq, ancho, alto = 190, 480, 34
    tope = max([abs(v) for _, v in filas] + [1])
    # Con valores negativos, el cero va en el centro; si no, a la izquierda.
    cero, escala = (izq + ancho / 2, ancho / 2 / tope) if signo else (izq, ancho / tope)
    margen = 95
    total = izq + ancho + 2 * margen
    cero += margen if signo else 0
    fin = 50 + alto * len(filas) + 10
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {fin}" width="{total}" height="{fin}" '
           'font-family="Segoe UI, Arial, sans-serif" font-size="14">',
           f'<rect width="{total}" height="{fin}" fill="#FFFFFF"/>',
           f'<text x="16" y="28" font-size="16" font-weight="600" fill="#13293D">{escape(titulo)}</text>']
    for i, (nombre, valor) in enumerate(filas):
        y = 50 + alto * i
        largo = abs(valor) * escala
        x = cero - largo if valor < 0 else cero
        color = AZUL if not signo else ROJO if valor < 0 else VERDE
        texto_x, ancla = (x - 8, "end") if valor < 0 else (x + largo + 8, "start")
        out += [f'<text x="{izq - 12}" y="{y + 19}" text-anchor="end" fill="#64748B">{escape(nombre)}</text>',
                f'<rect x="{x:.1f}" y="{y + 4}" width="{largo:.1f}" height="{alto - 12}" rx="3" fill="{color}"/>',
                f'<text x="{texto_x:.1f}" y="{y + 19}" text-anchor="{ancla}" fill="#334155">'
                f'{euros(valor, signo)}</text>']
    return "\n".join([*out, "</svg>", ""])


def _lista(nombres) -> str:
    nombres = list(nombres)
    if len(nombres) < 2:
        return "".join(nombres)
    # «e» delante de i- o hi-: «Danub Automotive e Iber Drive».
    union = " e " if nombres[-1].lower().startswith(("i", "hi")) else " y "
    return union.join([", ".join(nombres[:-1]), nombres[-1]])


def decisiones(r: dict) -> list[tuple[str, str, str, str, str]]:
    """(clave, título, motivo, qué hacer, responsable) de cada decisión."""
    materia, tasa, precios = r["materia"], r["tasa"], r["precios"]
    exceso = materia.sobrecoste.sum()
    motivo_materia = (f"La materia prima ha costado {euros(abs(exceso))} {'más' if exceso > 0 else 'menos'} que el "
                      f"estándar ({pct(r['sobre'], True)}).")
    if r["sobre_ant"] is not None:
        motivo_materia += f" En los mismos meses del año anterior la diferencia fue del {pct(r['sobre_ant'], True)}."
    else:
        motivo_materia += " No hay año anterior con el que comparar."
    hoy, antes = r["reparto"], r["reparto_ant"]
    motivo_materia += (f"\n\n- **Precio:** {euros(hoy['precio'], True)}. Lo que se paga de más o de menos por kilo."
                       f"\n- **Consumo:** {euros(hoy['consumo'], True)}. Los kilos que se gastan de más. "
                       "Incluye el material de las piezas rechazadas.")
    sube_precio = hoy["precio_pct"] - (antes["precio_pct"] if antes else 0)
    sube_consumo = hoy["consumo_pct"] - (antes["consumo_pct"] if antes else 0)
    if antes and r["mejoras"]["Materia prima"] >= 1:
        if sube_precio >= sube_consumo:
            causa = "es el precio" if sube_consumo <= 0 else "es sobre todo el precio"
        else:
            causa = "es el consumo" if sube_precio <= 0 else "es sobre todo el consumo"
        motivo_materia += (f"\n\nLo que empeora frente al año anterior {causa}: el precio pasa del "
                           f"{pct(antes['precio_pct'], True)} al {pct(hoy['precio_pct'], True)} y el consumo, del "
                           f"{pct(antes['consumo_pct'], True)} al {pct(hoy['consumo_pct'], True)}.")
    material, proveedor = r["materiales"].iloc[0], r["proveedores"].iloc[0]
    if sube_precio >= sube_consumo:
        motivo_materia += (f"\n\nEl material que más encarece la compra: {material.material.lower()} "
                           f"({euros(material.sobrecoste_precio, True)}). El proveedor: {proveedor.proveedor} "
                           f"({euros(proveedor.sobrecoste_precio, True)}).")
        accion_materia = (f"Renegociar la compra de {material.material.lower()}, empezando por {proveedor.proveedor}, "
                          "o repartirla entre más proveedores.")
    else:
        accion_materia = "Revisar en planta en qué se van los kilos de más: rechazo, recortes y mermas."
    peor, mejor = tasa.idxmax(), tasa.idxmin()
    motivo_rechazo = (f"{peor} rechaza el {miles(tasa[peor] * 100, 2)} % de lo que fabrica y {mejor}, el "
                      f"{miles(tasa[mejor] * 100, 2)} %. Los defectos que más cuestan en {peor}: "
                      f"{_lista(d.lower() for d in r['defectos'].index[:2])}.")
    if len(precios):
        motivo_precios = (f"{len(precios)} {'cliente no llega' if len(precios) == 1 else 'clientes no llegan'} al "
                          f"{pct(MARGEN_MINIMO).replace(',0', '')} de margen bruto y "
                          f"{'compra' if len(precios) == 1 else 'compran'} {meur(precios.importe_neto.sum())}. "
                          f"Haría falta subirles el precio un {pct(precios.mejora.sum() / precios.importe_neto.sum())} "
                          f"de media. Los de mayor efecto: {_lista(precios.cliente[:3])}.")
    else:
        motivo_precios = f"Todos los clientes superan el {pct(MARGEN_MINIMO).replace(',0', '')} de margen bruto."
    return [
        ("Materia prima", "Frenar el sobrecoste de la materia prima", motivo_materia,
         accion_materia, "Compras"),
        ("Rechazo", f"Bajar el rechazo de {peor} al nivel de {mejor}", motivo_rechazo,
         "Empezar por esos dos defectos y llevar a la planta los controles de la otra.", "Dirección de calidad"),
        ("Precios", "Revisar los precios de los clientes con poco margen", motivo_precios,
         "Subir tarifas o recortar descuentos en la próxima negociación.", "Dirección comercial"),
    ]


def texto(mes: pd.Period, r: dict) -> str:
    causas = r["causas"].efecto_ebitda.sort_values()
    bajo = r["desviacion"] < 0
    periodo = f"de enero a {MESES[mes.month - 1]} de {mes.year}" if mes.month > 1 else f"de enero de {mes.year}"
    total = sum(r["mejoras"].values())
    lineas = [
        f"# Conclusiones de {nombre_mes(mes)}", "",
        f"Datos {periodo}. El EBITDA es de {meur(r['ebitda'])}, **{euros(abs(r['desviacion']))} por "
        f"{'debajo' if bajo else 'encima'} del presupuesto** ({pct(r['desviacion'] / abs(r['ebitda_ppto']), True)}). "
        f"Las tres decisiones de abajo valen {euros(total)} en ese mismo periodo.",
        "", "## Por qué", ""]
    if causas.iloc[0] < 0:
        lineas += [f"Lo que más resta: {CAUSAS[causas.index[0]]} ({euros(causas.iloc[0])}).", ""]
    lineas += ["![Causas de la desviación](pruebas/causas.svg)", "",
               "En *Ingresos* está lo que se pierde o se gana por la diferencia de ventas. En cada gasto, la "
               "diferencia con lo que tocaba gastar para las ventas reales.",
               "", "## Tres decisiones", "", "| Decisión | Efecto | Responsable |", "|---|---|---|"]
    lista = decisiones(r)
    lineas += [f"| {i}. {t} | {euros(r['mejoras'][c])} | {quien} |" for i, (c, t, _, _, quien) in enumerate(lista, 1)]
    lineas += [f"| **Total** | **{euros(total)}** | |", "", "![Efecto de cada decisión](pruebas/decisiones.svg)"]
    for i, (clave, titulo, motivo, accion, _) in enumerate(lista, 1):
        prueba = ["![Precio y consumo](pruebas/materia-prima.svg)", ""] if clave == "Materia prima" else []
        lineas += ["", f"### {i}. {titulo}", "", motivo, "", *prueba,
                   f"**Qué hacer:** {accion}" if r["mejoras"][clave] >= 1 else "**Con estos datos no hay mejora que calcular.**"]
    lineas += ["", "## A vigilar", "",
               f"- Las ventas han quedado por debajo del presupuesto en {r['meses_bajo_ppto']} de "
               f"{r['meses']} {'mes' if r['meses'] == 1 else 'meses'} "
               f"({pct(r['actividad'] - 1, True)} en total)."
               + (" El presupuesto de ventas es optimista: conviene revisarlo cada trimestre."
                  if r["meses"] >= 6 and r["meses_bajo_ppto"] / r["meses"] > 0.75 else ""),
               f"- {r['mayor_cliente']} supone el {pct(r['peso_mayor'])} de las ventas.",
               "", "## Pruebas", "", "| Comprobación | Diferencia | Resultado |", "|---|---|---|"]
    lineas += [f"| {n} | {miles(abs(d), 2 if u == '€' else 0)} {u} | {'Cuadra' if abs(d) < 1 else '**No cuadra**'} |"
               for n, (d, u) in r["comprobaciones"].items()]
    lineas += ["", "Las tablas de donde sale cada cifra están en [`pruebas/`](pruebas/): "
               "[causas](pruebas/causas.csv), [materia prima](pruebas/materia-prima.csv), "
               "[compras por material](pruebas/compras-material.csv), [compras por proveedor](pruebas/compras-proveedor.csv), "
               "[rechazo](pruebas/rechazo.csv) y [precios](pruebas/precios.csv).",
               "", "Los efectos son estimaciones: suponen que cada objetivo se cumple entero y que los clientes "
               "compran lo mismo.",
               "", "---", "", "Datos sintéticos de una empresa ficticia. Generado por `fabric/cierre/`.", ""]
    return "\n".join(lineas)


def escribe_indice(carpeta: Path) -> None:
    """Índice con un trimestre por fila, del más reciente al más antiguo, y su evolución."""
    lineas = ["# Conclusiones por trimestre", "",
              "Por qué el resultado se separa del presupuesto y tres decisiones para dirección, con su efecto en "
              "euros. Las escribe el [cierre mensual](../../docs/05-automatizacion/automatizacion.md) al terminar "
              "cada trimestre: no se editan a mano.",
              "", "| Hasta | EBITDA del año frente al presupuesto | Lo que más resta | Valor de las tres decisiones |",
              "|---|---|---|---|"]
    evolucion = []
    for f in sorted(carpeta.glob("*/pruebas/resumen.csv"), reverse=True):
        r = pd.read_csv(f).iloc[0]
        nombre = f.parents[1].name
        lineas.append(f"| [{nombre_mes(pd.Period(r.mes, freq='M')).capitalize()}]({nombre}/conclusiones.md) | "
                      f"{euros(r.desviacion_ebitda, True)} | {r.causa_principal} | {euros(r.mejora_posible)} |")
        evolucion.append(f"| {nombre_mes(pd.Period(r.mes, freq='M')).capitalize()} | {pct(r.ventas_sobre_presupuesto, True)} | "
                         f"{pct(r.sobrecoste_materia_prima, True)} | {pct(r.sobrecoste_precio, True)} | "
                         f"{pct(r.sobrecoste_consumo, True)} | {miles(r.tasa_rechazo_peor_planta * 100, 2)} % | "
                         f"{r.clientes_margen_bajo} |")
    lineas += ["", "## Evolución", "",
               "| Hasta | Ventas frente al presupuesto | Materia prima sobre el estándar | Por precio | Por consumo | "
               "Rechazo de la peor planta | Clientes con margen bajo |", "|---|---|---|---|---|---|---|", *evolucion,
               "", "Las cifras van de enero al mes indicado. Los importes crecen durante el año; los porcentajes sí se "
               "pueden comparar entre trimestres.",
               "", "Cada carpeta guarda las pruebas de su trimestre, con los datos que había entonces.", ""]
    (carpeta / "README.md").write_text("\n".join(lineas), encoding="utf-8")


def quita_antiguas(carpeta: Path, primer_anio: int) -> None:
    """Las conclusiones se conservan los mismos años que los datos."""
    for f in carpeta.glob("20*"):
        if f.is_dir() and int(f.name[:4]) < primer_anio:
            shutil.rmtree(f)


def escribe(datos: Path, informes: Path, mes: pd.Period, primer_anio: int) -> Path:
    r = calcula(datos, mes)
    if fallan := [n for n, (d, _) in r["comprobaciones"].items() if abs(d) >= 1]:
        raise ValueError(f"Las conclusiones de {mes} no cuadran: {fallan}")
    destino = informes / "conclusiones" / carpeta_mes(mes)
    pruebas = destino / "pruebas"
    pruebas.mkdir(parents=True, exist_ok=True)
    causas = r["causas"].efecto_ebitda
    resumen = pd.DataFrame([{
        "mes": str(mes), "ebitda": r["ebitda"], "ebitda_presupuesto": r["ebitda_ppto"],
        "desviacion_ebitda": r["desviacion"],
        "causa_principal": causas.idxmin() if causas.min() < 0 else "Ninguna",
        "ahorro_materia_prima": r["mejoras"]["Materia prima"], "ahorro_rechazo": r["mejoras"]["Rechazo"],
        "mejora_precios": r["mejoras"]["Precios"], "mejora_posible": sum(r["mejoras"].values()),
        "ventas_sobre_presupuesto": r["actividad"] - 1, "sobrecoste_materia_prima": r["sobre"],
        "sobrecoste_precio": r["reparto"]["precio_pct"], "sobrecoste_consumo": r["reparto"]["consumo_pct"],
        "tasa_rechazo_peor_planta": r["tasa"].max(), "clientes_margen_bajo": len(r["precios"])}])
    for nombre, tabla in (("resumen", resumen), ("causas", r["causas"].rename_axis("grupo").reset_index()),
                          ("materia-prima", r["materia"]), ("compras-material", r["materiales"]),
                          ("compras-proveedor", r["proveedores"]), ("rechazo", r["rechazo"]),
                          ("precios", r["precios"])):
        # Dos decimales en euros y cuatro en tasas, márgenes y subidas.
        tasas = {c: 4 for c in ("tasa_rechazo", "margen", "subida", "ventas_sobre_presupuesto",
                                "sobrecoste_materia_prima", "sobrecoste_precio", "sobrecoste_consumo",
                                "tasa_rechazo_peor_planta") if c in tabla}
        tabla.round({c: tasas.get(c, 2) for c in tabla.select_dtypes("float")}).to_csv(
            pruebas / f"{nombre}.csv", index=False, lineterminator="\n")
    (pruebas / "causas.svg").write_text(
        grafico("Efecto de cada causa en el EBITDA", list(causas.items()), signo=True), encoding="utf-8")
    (pruebas / "decisiones.svg").write_text(
        grafico("Efecto de cada decisión", list(r["mejoras"].items())), encoding="utf-8")
    reparto = r["reparto"]
    (pruebas / "materia-prima.svg").write_text(
        grafico("Materia prima: efecto en el EBITDA de precio y consumo",
                [("Precio", -reparto["precio"]), ("Consumo", -reparto["consumo"])], signo=True), encoding="utf-8")
    (destino / "conclusiones.md").write_text(texto(mes, r), encoding="utf-8")
    quita_antiguas(informes / "conclusiones", primer_anio)
    escribe_indice(informes / "conclusiones")
    return destino


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mes", required=True, help="último mes del trimestre, aaaa-mm")
    mes_pedido = pd.Period(ap.parse_args().mes, freq="M")
    if not toca(mes_pedido):
        ap.error("el mes tiene que cerrar un trimestre: marzo, junio, septiembre o diciembre")
    carpeta_datos = RAIZ / "powerbi" / "datos"
    anio = int(pd.read_csv(carpeta_datos / "agg_pyg_mes.csv").anio.min())
    print("Escrito en", escribe(carpeta_datos, RAIZ / "informes", mes_pedido, anio))
