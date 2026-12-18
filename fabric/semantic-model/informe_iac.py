"""Informe de Power BI de IAC: tema corporativo y cinco páginas, solo con visuales nativos.

Lo usa generar_proyecto.py. Cada función devuelve el JSON de un fichero del
formato PBIR (carpeta IAC.Report/definition).
"""
from __future__ import annotations

import json
from pathlib import Path

ESQUEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"

# Imagen corporativa de IAC (ficticia). Ver docs/04-modelo-semantico/dashboard.md
AZUL_NOCHE = "#0F2A43"   # cabeceras y texto principal
AZUL_IAC = "#1F6FB2"     # serie principal
NARANJA = "#E8731A"      # acento y presupuesto
GRIS_ACERO = "#8D99AE"   # series secundarias
VERDE = "#2E9E6B"        # favorable
ROJO = "#C8453B"         # desfavorable
FONDO = "#F3F5F7"
BORDE = "#DDE3EA"


def _lit(valor: str) -> dict:
    return {"expr": {"Literal": {"Value": valor}}}


def _txt(texto: str) -> dict:
    return _lit("'" + texto.replace("'", "''") + "'")


def _color(hex_: str) -> dict:
    return {"solid": {"color": _txt(hex_)}}


def tema() -> dict:
    texto = lambda tam, negrita=False: {  # noqa: E731
        "fontFace": "Segoe UI", "fontSize": tam, "color": AZUL_NOCHE,
        **({"fontFace": "Segoe UI Semibold"} if negrita else {})}
    return {
        "name": "IAC",
        "dataColors": [AZUL_IAC, NARANJA, GRIS_ACERO, AZUL_NOCHE, VERDE, ROJO, "#5BA3D9", "#F2B880"],
        "background": "#FFFFFF", "foreground": AZUL_NOCHE, "tableAccent": AZUL_IAC,
        "good": VERDE, "bad": ROJO, "neutral": GRIS_ACERO,
        "maximum": AZUL_IAC, "center": "#F2B880", "minimum": "#D6E6F4",
        "textClasses": {
            "label": texto(10), "callout": texto(28, True),
            "title": texto(12, True), "header": texto(12, True),
        },
        "visualStyles": {
            "*": {"*": {
                "background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                "border": [{"show": True, "color": {"solid": {"color": BORDE}}, "radius": 6}],
                "title": [{"show": True, "fontColor": {"solid": {"color": AZUL_NOCHE}},
                           "fontSize": 11, "bold": True, "alignment": "left"}],
            }},
            "page": {"*": {"background": [{"color": {"solid": {"color": FONDO}}, "transparency": 0}]}},
        },
    }


# ----------------------------------------------------------------------------- #
# Piezas
# ----------------------------------------------------------------------------- #
def col(entidad: str, prop: str) -> dict:
    return {"field": {"Column": {"Expression": {"SourceRef": {"Entity": entidad}}, "Property": prop}},
            "queryRef": f"{entidad}.{prop}", "nativeQueryRef": prop}


def med(prop: str) -> dict:
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": "_Medidas"}}, "Property": prop}},
            "queryRef": f"_Medidas.{prop}", "nativeQueryRef": prop}


def visual(nombre: str, tipo: str, x: int, y: int, ancho: int, alto: int, consulta: dict | None = None,
           titulo: str | None = None, objetos: dict | None = None, orden: dict | None = None,
           contenedor: dict | None = None) -> dict:
    cuerpo: dict = {"visualType": tipo, "drillFilterOtherVisuals": True}
    if consulta:
        cuerpo["query"] = {"queryState": consulta}
        if orden:
            cuerpo["query"]["sortDefinition"] = {"sort": [{"field": orden["field"], "direction": "Descending"}]}
    if objetos:
        cuerpo["objects"] = objetos
    cont = dict(contenedor or {})
    if titulo:
        cont["title"] = [{"properties": {"show": _lit("true"), "text": _txt(titulo)}}]
    elif tipo in ("card", "slicer"):
        cont["title"] = [{"properties": {"show": _lit("false")}}]
    if cont:
        cuerpo["visualContainerObjects"] = cont
    return {"$schema": f"{ESQUEMA}/visualContainer/2.0.0/schema.json", "name": nombre,
            "position": {"x": x, "y": y, "z": 0, "height": alto, "width": ancho, "tabOrder": 0},
            "visual": cuerpo}


def cabecera(titulo: str, subtitulo: str) -> list[dict]:
    fondo = {"background": [{"properties": {"show": _lit("true"), "color": _color(AZUL_NOCHE)}}],
             "border": [{"properties": {"show": _lit("false")}}]}

    def caja(nombre, x, ancho, texto, tam, negrita, color):
        return visual(nombre, "textbox", x, 0, ancho, 56, objetos={"general": [{"properties": {"paragraphs": [
            {"textRuns": [{"value": texto, "textStyle": {
                "fontFamily": "Segoe UI Semibold" if negrita else "Segoe UI",
                "fontSize": f"{tam}pt", "fontWeight": "bold" if negrita else "normal", "color": color}}]}]}}]},
            contenedor=fondo)
    return [caja("cab_titulo", 0, 820, f"IAC  |  {titulo}", 20, True, "#FFFFFF"),
            caja("cab_sub", 820, 460, subtitulo, 11, False, "#BFD4E8")]


def tarjeta(nombre, x, y, ancho, medida):
    return visual(nombre, "card", x, y, ancho, 92, {"Values": {"projections": [med(medida)]}})


def segmentador(nombre, x, ancho, entidad, prop, titulo):
    return visual(nombre, "slicer", x, 68, ancho, 48, {"Values": {"projections": [col(entidad, prop)]}},
                  objetos={"data": [{"properties": {"mode": _txt("Dropdown")}}]},
                  contenedor={"title": [{"properties": {"show": _lit("true"), "text": _txt(titulo)}}]})


def grafico(nombre, tipo, x, y, ancho, alto, titulo, categoria, medidas, orden=None):
    return visual(nombre, tipo, x, y, ancho, alto,
                  {"Category": {"projections": [categoria]}, "Y": {"projections": [med(m) for m in medidas]}},
                  titulo, orden=orden)


def tabla(nombre, x, y, ancho, alto, titulo, columnas, medidas, orden=None):
    return visual(nombre, "tableEx", x, y, ancho, alto,
                  {"Values": {"projections": [*columnas, *[med(m) for m in medidas]]}}, titulo, orden=orden)


def _orden(medida: str) -> dict:
    return {"field": med(medida)["field"]}


def _fila_tarjetas(prefijo: str, medidas: list[str], y: int = 124) -> list[dict]:
    n = len(medidas)
    ancho = int((1240 - 12 * (n - 1)) / n)
    return [tarjeta(f"{prefijo}_{i}", 20 + i * (ancho + 12), y, ancho, m) for i, m in enumerate(medidas)]


# ----------------------------------------------------------------------------- #
# Páginas
# ----------------------------------------------------------------------------- #
def paginas() -> list[tuple[str, str, list[dict]]]:
    anio = ("dim_fecha", "anio")
    mes = col("dim_fecha", "nombre_mes")

    resumen = [
        *cabecera("Resumen ejecutivo", "Ventas, margen, EBITDA y pedidos"),
        segmentador("seg_anio", 20, 200, *anio, "Año"),
        *_fila_tarjetas("kpi", ["Ventas netas", "Margen bruto %", "EBITDA real", "EBITDA % real",
                                "Entrada de pedidos", "Desviación EBITDA %"]),
        grafico("ventas_mes", "lineChart", 20, 230, 610, 230, "Ventas netas por mes frente al año anterior",
                mes, ["Ventas netas", "Ventas netas año anterior"]),
        grafico("ebitda_mes", "clusteredColumnChart", 650, 230, 610, 230, "EBITDA real y presupuesto por mes",
                mes, ["EBITDA real", "EBITDA presupuesto"]),
        grafico("ventas_planta", "clusteredBarChart", 20, 474, 400, 226, "Ventas netas por planta",
                col("dim_planta", "ciudad"), ["Ventas netas"]),
        grafico("ventas_pais", "clusteredBarChart", 440, 474, 400, 226, "Ventas netas por país",
                col("dim_cliente", "pais"), ["Ventas netas"], orden=_orden("Ventas netas")),
        grafico("margen_familia", "clusteredBarChart", 860, 474, 400, 226, "Margen bruto % por familia",
                col("dim_articulo", "familia"), ["Margen bruto %"], orden=_orden("Margen bruto %")),
    ]

    comercial = [
        *cabecera("Comercial", "Clientes, mercados y cartera de pedidos"),
        segmentador("seg_anio", 20, 200, *anio, "Año"),
        segmentador("seg_segmento", 232, 200, "dim_cliente", "segmento", "Segmento de cliente"),
        segmentador("seg_planta", 444, 200, "dim_planta", "ciudad", "Planta"),
        *_fila_tarjetas("kpi", ["Ventas netas", "Peso exportación", "Concentración top 10", "Book-to-bill"]),
        grafico("ventas_pais", "clusteredBarChart", 20, 230, 400, 230, "Ventas netas por país",
                col("dim_cliente", "pais"), ["Ventas netas"], orden=_orden("Ventas netas")),
        grafico("ventas_familia", "clusteredBarChart", 432, 230, 400, 230, "Ventas netas por familia",
                col("dim_articulo", "familia"), ["Ventas netas"], orden=_orden("Ventas netas")),
        grafico("pedidos_ventas", "clusteredColumnChart", 844, 230, 416, 230, "Pedidos y ventas por mes",
                mes, ["Entrada de pedidos", "Ventas netas"]),
        tabla("clientes", 20, 474, 1240, 226, "Clientes",
              [col("dim_cliente", "nombre"), col("dim_cliente", "segmento")],
              ["Ventas netas", "Margen bruto %", "Entrada de pedidos", "Variación ventas %"],
              orden=_orden("Ventas netas")),
    ]

    finanzas = [
        *cabecera("Finanzas", "Resultado real contra presupuesto"),
        segmentador("seg_anio", 20, 200, *anio, "Año"),
        *_fila_tarjetas("kpi", ["Ingresos real", "EBITDA real", "EBITDA presupuesto",
                                "Desviación EBITDA", "Desviación EBITDA %"]),
        grafico("ebitda_mes", "clusteredColumnChart", 20, 230, 610, 230, "EBITDA real y presupuesto por mes",
                mes, ["EBITDA real", "EBITDA presupuesto"]),
        grafico("desv_mes", "clusteredColumnChart", 650, 230, 610, 230, "Desviación del EBITDA por mes",
                mes, ["Desviación EBITDA"]),
        visual("pyg", "pivotTable", 20, 474, 1240, 226,
               {"Rows": {"projections": [col("dim_cuenta", "grupo"), col("dim_cuenta", "descripcion")]},
                "Values": {"projections": [med("Importe real"), med("Importe presupuesto"),
                                           med("Desviación favorable")]}},
               "Cuenta de resultados: real, presupuesto y desviación favorable"),
    ]

    calidad = [
        *cabecera("Calidad del dato", "Reglas de silver y filas en cuarentena"),
        segmentador("seg_lote", 20, 200, "fact_calidad_dato", "fecha_lote", "Día de carga"),
        *_fila_tarjetas("kpi", ["Reglas evaluadas", "Reglas con incidencias", "Filas afectadas",
                                "Filas en cuarentena"]),
        grafico("por_tabla", "clusteredBarChart", 20, 230, 500, 470, "Filas afectadas por tabla",
                col("fact_calidad_dato", "tabla"), ["Filas afectadas"], orden=_orden("Filas afectadas")),
        tabla("reglas", 540, 230, 720, 470, "Reglas y acción aplicada",
              [col("fact_calidad_dato", "tabla"), col("fact_calidad_dato", "regla"),
               col("fact_calidad_dato", "accion")], ["Filas afectadas"], orden=_orden("Filas afectadas")),
    ]

    control = [
        *cabecera("Control del modelo", "Comprobaciones: las diferencias deben ser cero"),
        tabla("kpi_anuales", 20, 70, 1240, 200, "Indicadores por año", [col("dim_fecha", "anio")],
              ["Ventas netas", "Margen bruto %", "Peso exportación", "Entrada de pedidos", "Book-to-bill",
               "EBITDA real", "EBITDA % real", "Desviación EBITDA %"]),
        tabla("control_mensual", 20, 290, 1240, 410, "Conciliación mensual contabilidad y ventas",
              [col("dim_fecha", "anio"), col("dim_fecha", "mes")],
              ["Ventas netas", "Ingresos real", "Diferencia contabilidad - ventas"]),
    ]
    return [("resumen", "Resumen ejecutivo", resumen), ("comercial", "Comercial", comercial),
            ("finanzas", "Finanzas", finanzas), ("calidad", "Calidad del dato", calidad),
            ("pagina1", "Control del modelo", control)]


def _escribe(ruta: Path, contenido: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(contenido, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def escribe_informe(informe: Path) -> None:
    definicion = informe / "definition"
    # Se borran las páginas anteriores para no dejar visuales huérfanos.
    antiguas = definicion / "pages"
    if antiguas.exists():
        for f in sorted(antiguas.rglob("*"), reverse=True):
            f.unlink() if f.is_file() else f.rmdir()

    _escribe(informe / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": "../IAC.SemanticModel"}}})
    _escribe(definicion / "version.json", {"$schema": f"{ESQUEMA}/versionMetadata/1.0.0/schema.json",
                                           "version": "2.0.0"})
    version = {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"}
    _escribe(definicion / "report.json", {
        "$schema": f"{ESQUEMA}/report/3.4.0/schema.json",
        "themeCollection": {
            "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": version, "type": "SharedResources"},
            "customTheme": {"name": "IAC_theme.json", "reportVersionAtImport": version,
                            "type": "RegisteredResources"}},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources", "items": [
                {"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources", "items": [
                {"name": "IAC_theme.json", "path": "IAC_theme.json", "type": "CustomTheme"}]}],
        "settings": {"useEnhancedTooltips": False},
        "linguisticSchemaSyncVersion": 2})
    _escribe(informe / "StaticResources" / "RegisteredResources" / "IAC_theme.json", tema())

    pags = paginas()
    _escribe(definicion / "pages" / "pages.json", {
        "$schema": f"{ESQUEMA}/pagesMetadata/1.0.0/schema.json",
        "pageOrder": [p[0] for p in pags], "activePageName": pags[0][0]})
    for pid, nombre, visuales in pags:
        _escribe(definicion / "pages" / pid / "page.json", {
            "$schema": f"{ESQUEMA}/page/2.0.0/schema.json", "name": pid, "displayName": nombre,
            "displayOption": "FitToPage", "height": 720, "width": 1280})
        for v in visuales:
            _escribe(definicion / "pages" / pid / "visuals" / v["name"] / "visual.json", v)
