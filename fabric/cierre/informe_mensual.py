"""Resumen del mes y avisos, a partir de los CSV de la capa gold.

- El resumen se escribe siempre: informes/resumen-mensual/aaaa-mm.md
- Las incidencias, solo si algún indicador pasa su límite: informes/incidencias/aaaa-mm.md
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

# Límites de los avisos. Los de cuarentena vienen de docs/03-gobierno/gobierno-del-dato.md.
MAX_CUARENTENA = 0.01          # filas apartadas sobre las recibidas en el mes, por tabla
MIN_APARTADAS = 5              # con menos filas apartadas no se avisa: en tablas pequeñas, 1 fila ya pasa del límite
MAX_DESVIO_EBITDA_MES = -0.15  # EBITDA del mes frente a su presupuesto
MAX_PPM = 300                  # piezas defectuosas por millón entregadas en el mes

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


@dataclass
class Aviso:
    titulo: str
    detalle: str
    responsable: str
    accion: str


def nombre_mes(mes: pd.Period) -> str:
    return f"{MESES[mes.month - 1]} de {mes.year}"


def miles(x: float, dec: int = 0) -> str:
    return f"{x:,.{dec}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def meur(x: float) -> str:
    return f"{miles(x / 1e6, 2)} M€"


def pct(x: float, signo: bool = False) -> str:
    if pd.isna(x):
        return "sin dato"
    texto = miles(abs(x) * 100, 1)
    menos = "−" if x < 0 and texto != "0,0" else "+" if signo and x > 0 and texto != "0,0" else ""
    return f"{menos}{texto} %"


def indicadores(datos: Path, mes: pd.Period) -> dict:
    """Indicadores del mes, del mismo mes del año anterior y del año hasta ese mes."""
    def lee(tabla, fecha=None):
        df = pd.read_csv(datos / f"{tabla}.csv", low_memory=False)
        df["m"] = (pd.PeriodIndex(df[fecha], freq="M") if fecha
                   else pd.PeriodIndex.from_fields(year=df.anio, month=df.mes, freq="M"))
        return df
    ventas, pedidos = lee("fact_ventas", "fecha_factura"), lee("fact_pedidos", "fecha_pedido")
    pyg, reclam = lee("agg_pyg_mes"), lee("fact_reclamaciones", "fecha_reclamacion")
    desvio = lee("agg_real_vs_presupuesto")
    articulos = pd.read_csv(datos / "dim_articulo.csv")[["articulo_sk", "familia"]]
    clientes = pd.read_csv(datos / "dim_cliente.csv")[["cliente_sk", "cliente_id", "nombre", "is_current"]]
    nombres = clientes[clientes.is_current == 1].set_index("cliente_id").nombre
    ventas = ventas.merge(articulos, on="articulo_sk").merge(clientes[["cliente_sk", "cliente_id"]], on="cliente_sk")

    def bloque(desde: pd.Period, hasta: pd.Period) -> dict | None:
        def entre(df):
            return df[(df.m >= desde) & (df.m <= hasta)]
        v, p = entre(ventas), entre(pyg)
        if v.empty:
            return None
        piezas = v[v.tipo_doc == "FACTURA"].cantidad.sum()
        return {"ventas": v.importe_neto.sum(), "ventas_ppto": p.ingresos_presupuesto.sum(),
                "margen": 1 - v.coste_estandar.sum() / v.importe_neto.sum(),
                "ebitda": p.ebitda.sum(), "ebitda_ppto": p.ebitda_presupuesto.sum(),
                "pedidos": entre(pedidos).importe_neto_estimado.sum(),
                "ppm": entre(reclam).unidades_defectuosas.sum() / piezas * 1e6}

    enero = pd.Period(f"{mes.year}-01", freq="M")
    grupos = desvio[desvio.m == mes].groupby("grupo").desviacion_favorable.sum()
    grupos = grupos[["Ingresos", "Aprovisionamientos", "Personal", "Otros gastos"]]

    def variacion(campo):
        actual = ventas[ventas.m == mes].groupby(campo).importe_neto.sum()
        previo = ventas[ventas.m == mes - 12].groupby(campo).importe_neto.sum()
        return actual.sub(previo, fill_value=0).sort_values()
    por_cliente = variacion("cliente_id")
    por_cliente.index = por_cliente.index.map(nombres)
    return {"mes": bloque(mes, mes), "mes_ant": bloque(mes - 12, mes - 12),
            "anio": bloque(enero, mes), "anio_ant": bloque(enero - 12, mes - 12),
            "grupos": grupos, "familias": variacion("familia"), "clientes": por_cliente}


def busca_avisos(ind: dict, cuarentena: pd.DataFrame) -> list[Aviso]:
    """`cuarentena`: tabla, recibidas, apartadas y motivo principal del mes."""
    avisos = []
    for r in cuarentena.itertuples():
        if r.apartadas >= MIN_APARTADAS and r.apartadas / r.recibidas > MAX_CUARENTENA:
            avisos.append(Aviso(
                f"Calidad del dato: demasiadas filas apartadas en {r.tabla}",
                f"{r.apartadas} de {r.recibidas} filas del mes ({pct(r.apartadas / r.recibidas)}) están en "
                f"cuarentena. El límite es el {pct(MAX_CUARENTENA)}. Motivo principal: `{r.motivo}`.",
                "Gestor del dato del dominio",
                "Corregir las filas en el origen (ERP o CRM) y volver a cargar."))
    m = ind["mes"]
    dif = m["ebitda"] - m["ebitda_ppto"]
    desvio = dif / abs(m["ebitda_ppto"])
    if desvio < MAX_DESVIO_EBITDA_MES:
        peor = ind["grupos"].idxmin()
        avisos.append(Aviso(
            "Finanzas: EBITDA por debajo del presupuesto",
            f"El EBITDA del mes es de {meur(m['ebitda'])}, {pct(desvio, True)} frente al presupuesto "
            f"({miles(dif).replace('-', '−')} €). El límite es {pct(MAX_DESVIO_EBITDA_MES)}. La partida que más resta "
            f"es {peor} ({miles(ind['grupos'][peor]).replace('-', '−')} €).",
            "Dirección financiera",
            "Revisar la partida que más resta y decidir si se corrige el gasto o la previsión del año."))
    if m["ppm"] > MAX_PPM:
        avisos.append(Aviso(
            "Calidad: demasiadas piezas defectuosas en cliente",
            f"El mes cierra con {miles(m['ppm'])} piezas defectuosas por millón entregadas. "
            f"El límite es {MAX_PPM}.",
            "Dirección de calidad",
            "Revisar las reclamaciones del mes por defecto y artículo."))
    return avisos


def texto_resumen(mes: pd.Period, ind: dict, avisos: list[Aviso], cuarentena: pd.DataFrame) -> str:
    def filas(actual, anterior):
        previo = anterior or {}
        def var(clave):
            return pct(actual[clave] / previo[clave] - 1, True) if previo.get(clave) else "sin dato"
        puntos = (f"{'+' if actual['margen'] >= previo['margen'] else '−'}"
                  f"{miles(abs(actual['margen'] - previo['margen']) * 100, 1)} pp" if previo else "sin dato")
        return [
            f"| Ventas netas | {meur(actual['ventas'])} | {pct(actual['ventas'] / actual['ventas_ppto'] - 1, True)} | {var('ventas')} |",
            f"| Margen bruto | {pct(actual['margen'])} | — | {puntos} |",
            f"| EBITDA | {meur(actual['ebitda'])} | "
            f"{pct((actual['ebitda'] - actual['ebitda_ppto']) / abs(actual['ebitda_ppto']), True)} | {var('ebitda')} |",
            f"| Entrada de pedidos | {meur(actual['pedidos'])} | — | {var('pedidos')} |",
            f"| Piezas defectuosas por millón | {miles(actual['ppm'])} | — | {var('ppm')} |"]

    m = ind["mes"]
    grupos = ind["grupos"].sort_values()
    cabecera = ["| Indicador | Valor | Frente al presupuesto | Frente al año anterior |", "|---|---|---|---|"]
    lineas = [
        f"# Resumen de {nombre_mes(mes)}", "",
        f"Las ventas suman {meur(m['ventas'])} y el EBITDA {meur(m['ebitda'])}, el "
        f"{pct(m['ebitda'] / m['ventas'])} de las ventas.",
        (f"**Hay {len(avisos)} {'aviso' if len(avisos) == 1 else 'avisos'}:** ver "
         f"[incidencias del mes](../incidencias/{mes}.md)." if avisos else "Ningún indicador ha pasado su límite."),
        "", "## El mes", "", *cabecera, *filas(m, ind["mes_ant"]),
        "", f"## El año, hasta {MESES[mes.month - 1]}", "", *cabecera, *filas(ind["anio"], ind["anio_ant"]),
        "", "## Por qué el EBITDA se separa del presupuesto", "",
        "| Partida | Efecto en el mes |", "|---|---|",
        *[f"| {g} | {'+' if x > 0 else '−'}{miles(abs(x))} € |" for g, x in grupos.items()],
        "", "Más ingresos o menos gasto de lo previsto suma; lo contrario resta.",
        "", "## Qué ha cambiado en las ventas frente al año anterior", "",
        "| | Más sube | Más baja |", "|---|---|---|"]
    for nombre, serie in (("Familia", ind["familias"]), ("Cliente", ind["clientes"])):
        sube, baja = serie.index[-1], serie.index[0]
        lineas.append(f"| {nombre} | {sube} (+{miles(serie.iloc[-1])} €) | {baja} (−{miles(abs(serie.iloc[0]))} €) |"
                      if serie.iloc[-1] > 0 > serie.iloc[0] else
                      f"| {nombre} | {sube} ({miles(serie.iloc[-1])} €) | {baja} ({miles(serie.iloc[0])} €) |")
    lineas += ["", "## Calidad del dato", "", "| Tabla | Filas del mes | Apartadas |", "|---|---|---|",
               *[f"| {r.tabla} | {miles(r.recibidas)} | {r.apartadas} ({pct(r.apartadas / r.recibidas)}) |"
                 for r in cuarentena.itertuples() if r.recibidas],
               "", "---", "", "Datos sintéticos de una empresa ficticia. Generado por `fabric/cierre/`.", ""]
    return "\n".join(lineas)


def texto_incidencias(mes: pd.Period, avisos: list[Aviso]) -> str:
    lineas = [f"# Incidencias de {nombre_mes(mes)}", "",
              f"Contexto: [resumen del mes](../resumen-mensual/{mes}.md)."]
    for i, a in enumerate(avisos, 1):
        lineas += ["", f"## {i}. {a.titulo}", "", a.detalle, "",
                   f"- **Responsable:** {a.responsable}", f"- **Qué hacer:** {a.accion}"]
    return "\n".join([*lineas, "", "---", "", "Datos sintéticos de una empresa ficticia. Generado por `fabric/cierre/`.", ""])


def escribe(datos: Path, informes: Path, mes: pd.Period, cuarentena: pd.DataFrame) -> list[Aviso]:
    ind = indicadores(datos, mes)
    avisos = busca_avisos(ind, cuarentena)
    resumen = informes / "resumen-mensual" / f"{mes}.md"
    incidencias = informes / "incidencias" / f"{mes}.md"
    for f in (resumen, incidencias):
        f.parent.mkdir(parents=True, exist_ok=True)
    resumen.write_text(texto_resumen(mes, ind, avisos, cuarentena), encoding="utf-8")
    if avisos:
        incidencias.write_text(texto_incidencias(mes, avisos), encoding="utf-8")
    else:
        incidencias.unlink(missing_ok=True)
    return avisos
