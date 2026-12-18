"""Genera el proyecto de Power BI (PBIP con modelo en TMDL) de `sm_iac_ventas_finanzas`.

Uso:
    python3 fabric/semantic-model/generar_proyecto.py --salida CARPETA \
        --ruta-datos "C:\\ruta\\a\\datos" [--gold-parquet RUTA/gold.db]

- Crea CARPETA/IAC.pbip, IAC.SemanticModel y IAC.Report.
- Con --gold-parquet, además exporta las tablas gold a CSV en CARPETA/datos.
- Las tablas se leen de CSV con un parámetro `RutaDatos`. Para cambiar de
  carpeta basta editar ese parámetro en Power BI Desktop.

El diseño está en docs/04-modelo-semantico/modelo-semantico.md.
"""
from __future__ import annotations

import argparse
import json
import uuid
from pathlib import Path

import pandas as pd

TABLAS = ["dim_fecha", "dim_cliente", "dim_articulo", "dim_planta", "dim_cuenta",
          "dim_centro_coste", "fact_ventas", "fact_pedidos", "fact_contabilidad",
          "fact_presupuesto"]

# Columnas que siempre son texto, aunque parezcan números (700, CC01...).
TEXTO = {"cuenta", "centro_coste_id", "planta_id", "cliente_id", "articulo_id",
         "pedido_id", "factura_id", "cliente_sk", "articulo_sk"}
ENTERAS = {"anio", "mes", "trimestre", "semana_iso", "dia_semana", "es_laborable",
           "linea", "cantidad", "es_exportacion", "is_current", "signo",
           "condiciones_pago_dias", "es_postventa"}
# Columnas que no se enseñan: claves técnicas e importes que se usan vía medidas.
OCULTAS = {
    "dim_cliente": {"cliente_sk", "effective_from", "effective_to", "is_current"},
    "dim_articulo": {"articulo_sk", "effective_from", "effective_to", "is_current"},
    "fact_ventas": {"cliente_sk", "articulo_sk", "importe_neto", "coste_estandar",
                    "margen_bruto", "precio_unitario", "descuento_pct", "cantidad"},
    "fact_pedidos": {"cliente_sk", "articulo_sk", "importe_bruto", "importe_neto_estimado",
                     "precio_unitario", "descuento_pct", "cantidad"},
    "fact_contabilidad": {"periodo", "importe_debe", "importe_haber", "importe_resultado",
                          "anio", "mes", "fecha"},
    "fact_presupuesto": {"periodo", "importe_presupuesto", "anio", "mes"},
}


def tipo(tabla: str, col: str, serie: pd.Series) -> str:
    if col in TEXTO:
        return "text"
    if col in ENTERAS:
        return "int"
    if col == "fecha" or col.startswith("fecha_") or col in {"periodo", "effective_from", "effective_to"}:
        return "date"
    if pd.api.types.is_float_dtype(serie):
        return "decimal"
    if pd.api.types.is_integer_dtype(serie):
        return "int"
    return "text"


M_TIPO = {"text": "type text", "int": "Int64.Type", "decimal": "type number", "date": "type date"}
TMDL_TIPO = {"text": "string", "int": "int64", "decimal": "double", "date": "dateTime"}
FORMATO = {"int": "0", "decimal": "#,0.00", "date": "dd/mm/yyyy"}


def uid(texto: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "iac/" + texto))


def tabla_tmdl(nombre: str, df: pd.DataFrame) -> str:
    cols = {c: tipo(nombre, c, df[c]) for c in df.columns}
    ocultas = OCULTAS.get(nombre, set())
    out = [f"table {nombre}"]
    if nombre == "dim_fecha":
        out.append("\tdataCategory: Time")
    out.append(f"\tlineageTag: {uid('tabla/' + nombre)}\n")
    for c, t in cols.items():
        out.append(f"\tcolumn {c}")
        out.append(f"\t\tdataType: {TMDL_TIPO[t]}")
        if t in FORMATO:
            out.append(f"\t\tformatString: {FORMATO[t]}")
        if c in ocultas:
            out.append("\t\tisHidden")
        if nombre == "dim_fecha" and c == "fecha":
            out.append("\t\tisKey")
        out.append(f"\t\tlineageTag: {uid(f'col/{nombre}/{c}')}")
        out.append("\t\tsummarizeBy: none")
        out.append(f"\t\tsourceColumn: {c}\n")
    tipos_m = ", ".join(f'{{"{c}", {M_TIPO[t]}}}' for c, t in cols.items())
    out += [
        f"\tpartition {nombre} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        f'\t\t\t\t    Origen = Csv.Document(File.Contents(RutaDatos & "\\{nombre}.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        "\t\t\t\t    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars=true]),",
        f'\t\t\t\t    Tipos = Table.TransformColumnTypes(Encabezados, {{{tipos_m}}}, "en-US")',
        "\t\t\t\tin",
        "\t\t\t\t    Tipos\n",
    ]
    return "\n".join(out)


# (nombre, DAX, formato, carpeta)
MEDIDAS = [
    ("Ventas netas", "SUM ( fact_ventas[importe_neto] )", "#,0", "Ventas"),
    ("Coste estándar", "SUM ( fact_ventas[coste_estandar] )", "#,0", "Ventas"),
    ("Margen bruto", "[Ventas netas] - [Coste estándar]", "#,0", "Ventas"),
    ("Margen bruto %", "DIVIDE ( [Margen bruto], [Ventas netas] )", "0.0%", "Ventas"),
    ("Ventas exportación", "CALCULATE ( [Ventas netas], dim_cliente[es_exportacion] = 1 )", "#,0", "Ventas"),
    ("Peso exportación", "DIVIDE ( [Ventas exportación], [Ventas netas] )", "0.0%", "Ventas"),
    ("Ventas top 10 clientes",
     "SUMX (\n\t\t\t\tTOPN ( 10, VALUES ( dim_cliente[cliente_id] ), [Ventas netas] ),\n\t\t\t\t[Ventas netas]\n\t\t\t)",
     "#,0", "Ventas"),
    ("Concentración top 10", "DIVIDE ( [Ventas top 10 clientes], [Ventas netas] )", "0.0%", "Ventas"),
    ("Ventas netas YTD", "TOTALYTD ( [Ventas netas], dim_fecha[fecha] )", "#,0", "Tiempo"),
    ("Ventas netas año anterior",
     "CALCULATE ( [Ventas netas], SAMEPERIODLASTYEAR ( dim_fecha[fecha] ) )", "#,0", "Tiempo"),
    ("Variación ventas %",
     "DIVIDE ( [Ventas netas] - [Ventas netas año anterior], [Ventas netas año anterior] )",
     "0.0%", "Tiempo"),
    ("Entrada de pedidos", "SUM ( fact_pedidos[importe_neto_estimado] )", "#,0", "Pedidos"),
    ("Book-to-bill", "DIVIDE ( [Entrada de pedidos], [Ventas netas] )", "0.00", "Pedidos"),
    ("Pedidos por fecha de entrega",
     "CALCULATE (\n\t\t\t\t[Entrada de pedidos],\n\t\t\t\tUSERELATIONSHIP ( fact_pedidos[fecha_entrega_solicitada], dim_fecha[fecha] )\n\t\t\t)",
     "#,0", "Pedidos"),
    ("Ingresos real",
     'CALCULATE ( SUM ( fact_contabilidad[importe_resultado] ), dim_cuenta[grupo] = "Ingresos" )',
     "#,0", "Finanzas"),
    ("Gastos operativos real",
     '-CALCULATE (\n\t\t\t\tSUM ( fact_contabilidad[importe_resultado] ),\n\t\t\t\tdim_cuenta[grupo] IN { "Aprovisionamientos", "Personal", "Otros gastos" }\n\t\t\t)',
     "#,0", "Finanzas"),
    ("EBITDA real", "[Ingresos real] - [Gastos operativos real]", "#,0", "Finanzas"),
    ("EBITDA % real", "DIVIDE ( [EBITDA real], [Ingresos real] )", "0.0%", "Finanzas"),
    ("Ingresos presupuesto",
     'CALCULATE ( SUM ( fact_presupuesto[importe_presupuesto] ), dim_cuenta[grupo] = "Ingresos" )',
     "#,0", "Finanzas"),
    ("Gastos operativos presupuesto",
     'CALCULATE (\n\t\t\t\tSUM ( fact_presupuesto[importe_presupuesto] ),\n\t\t\t\tdim_cuenta[grupo] IN { "Aprovisionamientos", "Personal", "Otros gastos" }\n\t\t\t)',
     "#,0", "Finanzas"),
    ("EBITDA presupuesto", "[Ingresos presupuesto] - [Gastos operativos presupuesto]", "#,0", "Finanzas"),
    ("Desviación EBITDA", "[EBITDA real] - [EBITDA presupuesto]", "#,0", "Finanzas"),
    ("Desviación EBITDA %", "DIVIDE ( [Desviación EBITDA], [EBITDA presupuesto] )", "0.0%", "Finanzas"),
    ("Desviación favorable",
     "SUMX (\n\t\t\t\tVALUES ( dim_cuenta[cuenta] ),\n\t\t\t\tVAR signo = MAX ( dim_cuenta[signo] )\n"
     "\t\t\t\tVAR real  = signo * CALCULATE ( SUM ( fact_contabilidad[importe_resultado] ) )\n"
     "\t\t\t\tVAR ppto  = CALCULATE ( SUM ( fact_presupuesto[importe_presupuesto] ) )\n"
     "\t\t\t\tRETURN signo * ( real - ppto )\n\t\t\t)", "#,0", "Finanzas"),
    ("Diferencia contabilidad - ventas", "[Ingresos real] - [Ventas netas]", "#,0.00", "Control"),
]


def tabla_medidas() -> str:
    out = ["table _Medidas", f"\tlineageTag: {uid('tabla/_Medidas')}\n"]
    for nombre, dax, fmt, carpeta in MEDIDAS:
        out.append(f"\tmeasure '{nombre}' =")
        out.append(f"\t\t\t{dax}")
        out.append(f"\t\tformatString: {fmt}")
        out.append(f"\t\tdisplayFolder: {carpeta}")
        out.append(f"\t\tlineageTag: {uid('medida/' + nombre)}\n")
    out += ["\tcolumn Columna",
            "\t\tdataType: string",
            "\t\tisHidden",
            f"\t\tlineageTag: {uid('col/_Medidas/Columna')}",
            "\t\tsummarizeBy: none",
            "\t\tsourceColumn: Columna\n",
            "\tpartition _Medidas = m",
            "\t\tmode: import",
            "\t\tsource =",
            "\t\t\t\tlet",
            '\t\t\t\t    Origen = #table(type table [Columna = text], {})',
            "\t\t\t\tin",
            "\t\t\t\t    Origen\n"]
    return "\n".join(out)


RELACIONES = [
    ("fact_ventas.fecha_factura", "dim_fecha.fecha", True),
    ("fact_ventas.cliente_sk", "dim_cliente.cliente_sk", True),
    ("fact_ventas.articulo_sk", "dim_articulo.articulo_sk", True),
    ("fact_ventas.planta_id", "dim_planta.planta_id", True),
    ("fact_pedidos.fecha_pedido", "dim_fecha.fecha", True),
    ("fact_pedidos.fecha_entrega_solicitada", "dim_fecha.fecha", False),
    ("fact_pedidos.cliente_sk", "dim_cliente.cliente_sk", True),
    ("fact_pedidos.articulo_sk", "dim_articulo.articulo_sk", True),
    ("fact_pedidos.planta_id", "dim_planta.planta_id", True),
    ("fact_contabilidad.periodo", "dim_fecha.fecha", True),
    ("fact_contabilidad.cuenta", "dim_cuenta.cuenta", True),
    ("fact_contabilidad.centro_coste_id", "dim_centro_coste.centro_coste_id", True),
    ("fact_contabilidad.planta_id", "dim_planta.planta_id", True),
    ("fact_presupuesto.periodo", "dim_fecha.fecha", True),
    ("fact_presupuesto.cuenta", "dim_cuenta.cuenta", True),
    ("fact_presupuesto.centro_coste_id", "dim_centro_coste.centro_coste_id", True),
]


def relaciones_tmdl() -> str:
    out = []
    for desde, hacia, activa in RELACIONES:
        out.append(f"relationship {uid('rel/' + desde + '/' + hacia)}")
        if not activa:
            out.append("\tisActive: false")
        out.append(f"\tfromColumn: {desde}")
        out.append(f"\ttoColumn: {hacia}\n")
    return "\n".join(out)


def escribe(ruta: Path, texto: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8", newline="\n")


def exportar_gold(gold: Path, destino: Path) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    for tabla in sorted(p.name for p in gold.iterdir()):
        df = pd.read_parquet(gold / tabla)
        for c in df.columns:
            if "date" in str(df[c].dtype):
                df[c] = pd.to_datetime(df[c]).dt.strftime("%Y-%m-%d")
            elif df[c].dtype == object and df[c].map(lambda x: hasattr(x, "isoformat")).any():
                df[c] = df[c].map(lambda x: x.isoformat() if hasattr(x, "isoformat") else x)
        df.to_csv(destino / f"{tabla}.csv", index=False, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--ruta-datos", required=True, help="carpeta con los CSV, tal como la verá Power BI")
    ap.add_argument("--gold-parquet", help="carpeta gold.db local, para exportar los CSV")
    ap.add_argument("--csv", help="carpeta donde leer los CSV para deducir columnas (por defecto, salida/datos)")
    args = ap.parse_args()

    raiz = Path(args.salida)
    if args.gold_parquet:
        exportar_gold(Path(args.gold_parquet), raiz / "datos")
    datos = Path(args.csv) if args.csv else raiz / "datos"

    modelo = raiz / "IAC.SemanticModel"
    informe = raiz / "IAC.Report"
    esquema = "https://developer.microsoft.com/json-schemas/fabric/item"

    escribe(raiz / "IAC.pbip", json.dumps({
        "version": "1.0",
        "artifacts": [{"report": {"path": "IAC.Report"}}],
        "settings": {"enableAutoRecovery": True}}, indent=2) + "\n")
    escribe(raiz / ".gitignore", "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")

    escribe(modelo / "definition.pbism", json.dumps({
        "$schema": f"{esquema}/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.0", "settings": {}}, indent=2) + "\n")
    escribe(modelo / "definition" / "database.tmdl", "database\n\tcompatibilityLevel: 1601\n")
    ruta_m = args.ruta_datos.replace('"', '""')
    escribe(modelo / "definition" / "model.tmdl",
            "model Model\n\tculture: es-ES\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
            "\tdiscourageImplicitMeasures\n\n"
            + "".join(f"ref table {t}\n" for t in [*TABLAS, "_Medidas"])
            + "\nref expression RutaDatos\n")
    escribe(modelo / "definition" / "expressions.tmdl",
            f'expression RutaDatos = "{ruta_m}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
            f"\tlineageTag: {uid('expr/RutaDatos')}\n")
    for t in TABLAS:
        df = pd.read_csv(datos / f"{t}.csv", keep_default_na=False)
        escribe(modelo / "definition" / "tables" / f"{t}.tmdl", tabla_tmdl(t, df))
    escribe(modelo / "definition" / "tables" / "_Medidas.tmdl", tabla_medidas())
    escribe(modelo / "definition" / "relationships.tmdl", relaciones_tmdl())

    escribe(informe / "definition.pbir", json.dumps({
        "$schema": f"{esquema}/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": "../IAC.SemanticModel"}}}, indent=2) + "\n")
    base = f"{esquema}/report/definition"
    escribe(informe / "definition" / "version.json", json.dumps({
        "$schema": f"{base}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"}, indent=2) + "\n")
    # Es el report.json que Power BI Desktop dejó tras reparar el primero.
    escribe(informe / "definition" / "report.json", json.dumps({
        "$schema": f"{base}/report/3.4.0/schema.json",
        "themeCollection": {"baseTheme": {
            "name": "CY24SU10",
            "reportVersionAtImport": {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"},
            "type": "SharedResources"}},
        "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [
            {"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]}],
        "settings": {"useEnhancedTooltips": False},
        "linguisticSchemaSyncVersion": 2}, indent=2) + "\n")
    escribe(informe / "definition" / "pages" / "pages.json", json.dumps({
        "$schema": f"{base}/pagesMetadata/1.0.0/schema.json",
        "pageOrder": ["pagina1"], "activePageName": "pagina1"}, indent=2) + "\n")
    escribe(informe / "definition" / "pages" / "pagina1" / "page.json", json.dumps({
        "$schema": f"{base}/page/2.0.0/schema.json",
        "name": "pagina1", "displayName": "Pagina 1", "displayOption": "FitToPage",
        "height": 720, "width": 1280}, indent=2) + "\n")
    def campo(tipo_campo: str, entidad: str, prop: str) -> dict:
        return {"field": {tipo_campo: {"Expression": {"SourceRef": {"Entity": entidad}}, "Property": prop}},
                "queryRef": f"{entidad}.{prop}", "nativeQueryRef": prop}

    def tabla_visual(nombre: str, x: int, y: int, ancho: int, alto: int, campos: list) -> None:
        escribe(informe / "definition" / "pages" / "pagina1" / "visuals" / nombre / "visual.json",
                json.dumps({
                    "$schema": f"{base}/visualContainer/2.0.0/schema.json",
                    "name": nombre,
                    "position": {"x": x, "y": y, "z": 0, "height": alto, "width": ancho, "tabOrder": 0},
                    "visual": {"visualType": "tableEx",
                               "query": {"queryState": {"Values": {"projections": campos}}},
                               "drillFilterOtherVisuals": True}}, indent=2) + "\n")

    kpi = [campo("Column", "dim_fecha", "anio")] + [
        campo("Measure", "_Medidas", m) for m in
        ["Ventas netas", "Margen bruto %", "Peso exportación", "Entrada de pedidos",
         "Book-to-bill", "EBITDA real", "EBITDA % real", "Desviación EBITDA %"]]
    tabla_visual("kpi_anuales", 20, 20, 1240, 200, kpi)
    mensual = [campo("Column", "dim_fecha", "anio"), campo("Column", "dim_fecha", "mes")] + [
        campo("Measure", "_Medidas", m) for m in
        ["Ventas netas", "Ingresos real", "Diferencia contabilidad - ventas"]]
    tabla_visual("control_mensual", 20, 240, 1240, 460, mensual)
    print("Proyecto escrito en", raiz)


if __name__ == "__main__":
    main()
