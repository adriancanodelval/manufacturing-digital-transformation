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


# Diseño: menú lateral oscuro a la izquierda y área de contenido a la derecha.
X0, ANCHO_C = 216, 1048          # área de contenido (x inicial, ancho)
PAGINAS_MENU = ["Resumen ejecutivo", "Comercial", "Finanzas", "Calidad del dato", "Control del modelo"]


def _sin_caja() -> dict:
    return {"background": [{"properties": {"show": _lit("false")}}],
            "border": [{"properties": {"show": _lit("false")}}]}


def _texto(nombre, x, y, ancho, alto, texto, tam, negrita, color, contenedor):
    return visual(nombre, "textbox", x, y, ancho, alto, objetos={"general": [{"properties": {"paragraphs": [
        {"textRuns": [{"value": texto, "textStyle": {
            "fontFamily": "Segoe UI Semibold" if negrita else "Segoe UI",
            "fontSize": f"{tam}pt", "fontWeight": "bold" if negrita else "normal", "color": color}}]}]}}]},
        contenedor=contenedor)


def _estado(prop: str, valor: dict, estado: str) -> dict:
    return {"properties": {prop: valor}, "selector": {"id": estado}}


def _estilo_menu() -> dict:
    """Botones del menú lateral: uno debajo de otro, sin relleno y con la página activa resaltada."""
    fondo = {"default": AZUL_NOCHE, "hover": "#1B4468", "selected": AZUL_IAC}
    return {
        "layout": [{"properties": {"orientation": _txt("Vertical"), "verticalAlignment": _txt("Top")}}],
        "shape": [{"properties": {"tileShape": _txt("rectangle")}, "selector": {"id": "default"}}],
        "fill": [{"properties": {"show": _lit("true")}},
                 *[_estado("fillColor", _color(c), e) for e, c in fondo.items()]],
        "text": [{"properties": {"show": _lit("true")}},
                 *[_estado("fontColor", _color("#FFFFFF"), e) for e in fondo],
                 *[_estado("fontSize", _lit("11D"), e) for e in fondo],
                 *[_estado("horizontalAlignment", _txt("Left"), e) for e in fondo]],
        "outline": [{"properties": {"show": _lit("false")}}],
    }


def cabecera(titulo: str, subtitulo: str) -> list[dict]:
    """Menú lateral (marca y navegación entre páginas) y título de la página."""
    lateral = {"background": [{"properties": {"show": _lit("true"), "color": _color(AZUL_NOCHE)}}],
               "border": [{"properties": {"show": _lit("false")}}]}
    return [
        _texto("menu_fondo", 0, 0, 200, 720, "IAC", 24, True, "#FFFFFF", lateral),
        visual("menu_paginas", "pageNavigator", 0, 80, 200, 260, objetos=_estilo_menu(), contenedor=_sin_caja()),
        _texto("cab_titulo", X0, 4, 420, 42, titulo, 16, True, AZUL_NOCHE, _sin_caja()),
        _texto("cab_sub", X0, 44, 420, 28, subtitulo, 9, False, GRIS_ACERO, _sin_caja()),
    ]


def tarjeta(nombre, x, y, ancho, medida, alto=92):
    return visual(nombre, "card", x, y, ancho, alto, {"Values": {"projections": [med(medida)]}})


def segmentador(nombre, x, ancho, entidad, prop, titulo):
    campo = {**col(entidad, prop), "displayName": titulo}
    return visual(nombre, "slicer", x, 8, ancho, 64, {"Values": {"projections": [campo]}},
                  objetos={"data": [{"properties": {"mode": _txt("Dropdown")}}]},
                  contenedor={"title": [{"properties": {"show": _lit("true"), "text": _txt(titulo)}}]})


def segmentadores(lista: list[tuple]) -> list[dict]:
    """Segmentadores alineados a la derecha de la cabecera. lista = [(nombre, entidad, prop, título)]."""
    ancho = 190
    x = X0 + ANCHO_C - ancho * len(lista) - 10 * (len(lista) - 1)
    return [segmentador(n, x + i * (ancho + 10), ancho, e, p, t) for i, (n, e, p, t) in enumerate(lista)]


def grafico(nombre, tipo, x, y, ancho, alto, titulo, categoria, medidas, orden=None):
    sin_titulo = {"properties": {"showAxisTitle": _lit("false")}}
    return visual(nombre, tipo, x, y, ancho, alto,
                  {"Category": {"projections": [categoria]}, "Y": {"projections": [med(m) for m in medidas]}},
                  titulo, orden=orden, objetos={"categoryAxis": [sin_titulo], "valueAxis": [sin_titulo]})


def tabla(nombre, x, y, ancho, alto, titulo, columnas, medidas, orden=None):
    return visual(nombre, "tableEx", x, y, ancho, alto,
                  {"Values": {"projections": [*columnas, *[med(m) for m in medidas]]}}, titulo, orden=orden)


def _orden(medida: str) -> dict:
    return {"field": med(medida)["field"]}


def _tarjetas(prefijo: str, medidas: list[str], por_fila: int, y: int = 80, alto: int = 92):
    """Rejilla de tarjetas; devuelve (visuales, y donde acaba)."""
    ancho = int((ANCHO_C - 12 * (por_fila - 1)) / por_fila)
    vis = []
    for i, m in enumerate(medidas):
        f, c = divmod(i, por_fila)
        vis.append(tarjeta(f"{prefijo}_{i}", X0 + c * (ancho + 12), y + f * (alto + 8), ancho, m, alto))
    filas = -(-len(medidas) // por_fila)
    return vis, y + filas * (alto + 8)


def _partir(n: int, huecos: int = 12) -> list[int]:
    """Anchos de n columnas iguales dentro del área de contenido."""
    ancho = int((ANCHO_C - huecos * (n - 1)) / n)
    return [ancho] * n


# ----------------------------------------------------------------------------- #
# Páginas
# ----------------------------------------------------------------------------- #
def paginas() -> list[tuple[str, str, list[dict]]]:
    seg_anio = ("seg_anio", "dim_fecha", "anio", "Año")
    mes = col("dim_fecha", "nombre_mes")

    k, y = _tarjetas("kpi", ["Ventas netas", "Margen bruto %", "EBITDA real", "EBITDA % real",
                             "Entrada de pedidos", "Desviación EBITDA %"], 3)
    resumen = [
        *cabecera("Resumen ejecutivo", "Ventas, margen, EBITDA y pedidos"), *segmentadores([seg_anio]), *k,
        grafico("ventas_mes", "lineChart", X0, y, 624, 226, "Ventas netas por mes frente al año anterior",
                mes, ["Ventas netas", "Ventas netas año anterior"]),
        grafico("ventas_pais", "clusteredBarChart", X0 + 636, y, 412, 226, "Ventas netas por país",
                col("dim_cliente", "pais"), ["Ventas netas"], orden=_orden("Ventas netas")),
        grafico("ebitda_mes", "clusteredColumnChart", X0, y + 238, 520, 708 - y - 238, "EBITDA real y presupuesto por mes",
                mes, ["EBITDA real", "EBITDA presupuesto"]),
        grafico("ventas_planta", "clusteredBarChart", X0 + 532, y + 238, 240, 708 - y - 238, "Ventas netas por planta",
                col("dim_planta", "ciudad"), ["Ventas netas"]),
        grafico("margen_familia", "clusteredBarChart", X0 + 784, y + 238, 264, 708 - y - 238, "Margen bruto % por familia",
                col("dim_articulo", "familia"), ["Margen bruto %"], orden=_orden("Margen bruto %")),
    ]

    k, y = _tarjetas("kpi", ["Ventas netas", "Peso exportación", "Concentración top 10", "Book-to-bill"], 4)
    a = _partir(3)
    comercial = [
        *cabecera("Comercial", "Clientes, mercados y cartera de pedidos"),
        *segmentadores([seg_anio, ("seg_segmento", "dim_cliente", "segmento", "Segmento"),
                        ("seg_planta", "dim_planta", "ciudad", "Planta")]), *k,
        grafico("ventas_pais", "clusteredBarChart", X0, y, a[0], 220, "Ventas netas por país",
                col("dim_cliente", "pais"), ["Ventas netas"], orden=_orden("Ventas netas")),
        grafico("ventas_familia", "clusteredBarChart", X0 + a[0] + 12, y, a[1], 220, "Ventas netas por familia",
                col("dim_articulo", "familia"), ["Ventas netas"], orden=_orden("Ventas netas")),
        grafico("pedidos_ventas", "clusteredColumnChart", X0 + 2 * (a[0] + 12), y, a[2], 220,
                "Pedidos y ventas por mes", mes, ["Entrada de pedidos", "Ventas netas"]),
        tabla("clientes", X0, y + 232, ANCHO_C, 708 - y - 232, "Clientes",
              [col("dim_cliente", "nombre"), col("dim_cliente", "segmento")],
              ["Ventas netas", "Margen bruto %", "Entrada de pedidos", "Variación ventas %"],
              orden=_orden("Ventas netas")),
    ]

    k, y = _tarjetas("kpi", ["Ingresos real", "EBITDA real", "EBITDA presupuesto",
                             "Desviación EBITDA", "Desviación EBITDA %"], 5)
    a = _partir(2)
    finanzas = [
        *cabecera("Finanzas", "Resultado real contra presupuesto"), *segmentadores([seg_anio]), *k,
        grafico("ebitda_mes", "clusteredColumnChart", X0, y, a[0], 220, "EBITDA real y presupuesto por mes",
                mes, ["EBITDA real", "EBITDA presupuesto"]),
        grafico("desv_mes", "clusteredColumnChart", X0 + a[0] + 12, y, a[1], 220, "Desviación del EBITDA por mes",
                mes, ["Desviación EBITDA"]),
        visual("pyg", "pivotTable", X0, y + 232, ANCHO_C, 708 - y - 232,
               {"Rows": {"projections": [col("dim_cuenta", "grupo"), col("dim_cuenta", "descripcion")]},
                "Values": {"projections": [med("Importe real"), med("Importe presupuesto"),
                                           med("Desviación favorable")]}},
               "Cuenta de resultados: real, presupuesto y desviación favorable"),
    ]

    k, y = _tarjetas("kpi", ["Reglas evaluadas", "Reglas con incidencias", "Filas afectadas",
                             "Filas en cuarentena"], 4)
    calidad = [
        *cabecera("Calidad del dato", "Reglas de silver y filas en cuarentena"),
        *segmentadores([("seg_lote", "fact_calidad_dato", "fecha_lote", "Día de carga")]), *k,
        grafico("por_tabla", "clusteredBarChart", X0, y, 400, 708 - y, "Filas afectadas por tabla",
                col("fact_calidad_dato", "tabla"), ["Filas afectadas"], orden=_orden("Filas afectadas")),
        tabla("reglas", X0 + 412, y, ANCHO_C - 412, 708 - y, "Reglas y acción aplicada",
              [col("fact_calidad_dato", "tabla"), col("fact_calidad_dato", "regla"),
               col("fact_calidad_dato", "accion")], ["Filas afectadas"], orden=_orden("Filas afectadas")),
    ]

    control = [
        *cabecera("Control del modelo", "Comprobaciones: las diferencias deben ser cero"),
        tabla("kpi_anuales", X0, 80, ANCHO_C, 200, "Indicadores por año", [col("dim_fecha", "anio")],
              ["Ventas netas", "Margen bruto %", "Peso exportación", "Entrada de pedidos", "Book-to-bill",
               "EBITDA real", "EBITDA % real", "Desviación EBITDA %"]),
        tabla("control_mensual", X0, 292, ANCHO_C, 416, "Conciliación mensual contabilidad y ventas",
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
