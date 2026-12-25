"""Informe de Power BI de IAC: tema corporativo y siete páginas, solo con visuales nativos.

Lo usa generar_proyecto.py. Cada función devuelve el JSON de un fichero del
formato PBIR (carpeta IAC.Report/definition).
"""
from __future__ import annotations

import json
from pathlib import Path

ESQUEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"

# Imagen corporativa de IAC (ficticia). Ver docs/04-modelo-semantico/dashboard.md
AZUL_NOCHE = "#13293D"   # texto principal
AZUL_IAC = "#1F6FB2"     # serie principal y marca
CIAN = "#4FB3E3"         # serie secundaria de la marca
NARANJA = "#F28C28"      # acento y presupuesto
GRIS_ACERO = "#94A3B8"   # series secundarias
TEXTO_SUAVE = "#64748B"  # subtítulos y etiquetas
VERDE = "#22A06B"        # favorable
ROJO = "#D64545"         # desfavorable
FONDO = "#F4F6FA"
BORDE = "#E3E8EF"
# Barra superior y banda de indicadores: degradado oscuro y colores que se leen encima.
AZUL_BARRA = "#0B1D33"
AZUL_BANDA = "#1B5E9B"
VERDE_CLARO = "#6EE7B7"
ROJO_CLARO = "#FDA4AF"
SUAVE_CLARO = "#C7D7E8"
AZUL_PALIDO = "#A9D3EE"  # extremo claro de las barras degradadas
LOGO = "logo_iac.svg"


def _lit(valor: str) -> dict:
    return {"expr": {"Literal": {"Value": valor}}}


def _txt(texto: str) -> dict:
    return _lit("'" + texto.replace("'", "''") + "'")


def _color(hex_: str) -> dict:
    return {"solid": {"color": _txt(hex_)}}


# ----------------------------------------------------------------------------- #
# Imágenes: logo, barra superior, banda de indicadores e iconos
# ----------------------------------------------------------------------------- #
def logo_svg() -> str:
    """Logo inventado de IAC para fondo oscuro: una tuerca con un trazo de movimiento."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="230" height="104" viewBox="0 0 230 104">
  <defs>
    <linearGradient id="metal" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{CIAN}"/>
      <stop offset="1" stop-color="{AZUL_IAC}"/>
    </linearGradient>
  </defs>
  <polygon points="52,12 86.6,32 86.6,72 52,92 17.4,72 17.4,32" fill="url(#metal)"/>
  <circle cx="52" cy="52" r="15" fill="{AZUL_BARRA}"/>
  <path d="M 96 40 A 46 46 0 0 1 64 96" fill="none" stroke="{NARANJA}" stroke-width="6" stroke-linecap="round"/>
  <text x="114" y="69" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="48"
        font-weight="700" letter-spacing="3" fill="#FFFFFF">IAC</text>
</svg>
"""


def barra_svg() -> str:
    """Fondo de la barra superior, con un filete de marca abajo."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="{ALTO_BARRA}" viewBox="0 0 1280 {ALTO_BARRA}">
  <defs>
    <linearGradient id="filete" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="{AZUL_IAC}"/>
      <stop offset="0.7" stop-color="{CIAN}"/>
      <stop offset="1" stop-color="{NARANJA}"/>
    </linearGradient>
  </defs>
  <rect width="1280" height="{ALTO_BARRA}" fill="{AZUL_BARRA}"/>
  <rect y="{ALTO_BARRA - 3}" width="1280" height="3" fill="url(#filete)"/>
</svg>
"""


def banda_svg(n: int) -> str:
    """Banda redondeada con degradado para n indicadores y sus separadores."""
    celda = ANCHO_C / n
    lineas = "\n".join(
        f'  <line x1="{celda * i:.1f}" y1="22" x2="{celda * i:.1f}" y2="{ALTO_BANDA - 22}" '
        f'stroke="#FFFFFF" stroke-opacity="0.22"/>' for i in range(1, n))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ANCHO_C}" height="{ALTO_BANDA}" viewBox="0 0 {ANCHO_C} {ALTO_BANDA}">
  <defs>
    <linearGradient id="fondo" x1="0" y1="0" x2="1" y2="0.25">
      <stop offset="0" stop-color="{AZUL_BARRA}"/>
      <stop offset="0.55" stop-color="#123F6E"/>
      <stop offset="1" stop-color="{AZUL_BANDA}"/>
    </linearGradient>
  </defs>
  <rect width="{ANCHO_C}" height="{ALTO_BANDA}" rx="14" fill="url(#fondo)"/>
{lineas}
</svg>
"""


# Trazos de cada icono sobre una rejilla de 24 × 24.
ICONOS = {
    "euro": '<path d="M17 6.5A7 7 0 1 0 17 17.5M4 10.5h9M4 13.5h9"/>',
    "porcentaje": '<path d="M6 18 18 6"/><circle cx="7.5" cy="7.5" r="2.5"/><circle cx="16.5" cy="16.5" r="2.5"/>',
    "barras": '<path d="M4 20h16M7 20v-6M12 20V9M17 20V4"/>',
    "tendencia": '<path d="M3 17l6-6 4 4 8-9M15 6h6v6"/>',
    "pedidos": '<path d="M6 4h12v17l-3-2-3 2-3-2-3 2zM9 9h6M9 13h6"/>',
    "calendario": '<path d="M4 6h16v14H4zM4 10h16M8 3.5v4M16 3.5v4"/>',
    "objetivo": '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1"/>',
    "mundo": '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c5 5 5 12 0 17M12 3.5c-5 5-5 12 0 17"/>',
    "personas": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-8 13-8 13 0M16 5a3.5 3.5 0 0 1 0 6.500M18 14.500c2.500.8 3.500 2.800 3.500 5.500"/>',
    "balanza": '<path d="M12 4v16M7 20h10M5 7h14M5 7l-3 7h6zM19 7l-3 7h6z"/>',
    "pieza": '<path d="M12 3l8 4.500v9L12 21l-8-4.500v-9z"/><circle cx="12" cy="12" r="3.200"/>',
    "alerta": '<path d="M12 4 21 20H3zM12 10v5M12 17.500v.3"/>',
    "mensaje": '<path d="M4 5h16v11h-9l-4 4v-4H4zM8 9h8M8 12h5"/>',
    "reloj": '<circle cx="12" cy="12" r="8.500"/><path d="M12 7v5l3.500 2"/>',
    "lista": '<path d="M9 6h11M9 12h11M9 18h11M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2"/>',
    "filtro": '<path d="M4 5h16l-6 8v6l-4-2v-4z"/>',
}


def icono_svg(trazos: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="80" height="80" viewBox="0 0 40 40">
  <rect width="40" height="40" rx="11" fill="#FFFFFF" fill-opacity="0.13"/>
  <g transform="translate(8 8)" fill="none" stroke="{CIAN}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{trazos}</g>
</svg>
"""


def imagenes() -> dict[str, str]:
    """Todas las imágenes del informe: nombre de fichero y contenido."""
    return {LOGO: logo_svg(), "barra.svg": barra_svg(),
            **{f"banda_{n}.svg": banda_svg(n) for n in (3, 4, 5, 6)},
            **{f"icono_{n}.svg": icono_svg(t) for n, t in ICONOS.items()}}


def tema() -> dict:
    texto = lambda tam, negrita=False, color=AZUL_NOCHE: {  # noqa: E731
        "fontFace": "Segoe UI Semibold" if negrita else "Segoe UI", "fontSize": tam, "color": color}
    return {
        "name": "IAC",
        "dataColors": [AZUL_IAC, NARANJA, CIAN, AZUL_NOCHE, GRIS_ACERO, VERDE, ROJO, "#F6C28B"],
        "background": "#FFFFFF", "foreground": AZUL_NOCHE, "tableAccent": AZUL_IAC,
        "good": VERDE, "bad": ROJO, "neutral": GRIS_ACERO,
        "maximum": AZUL_IAC, "center": "#F6C28B", "minimum": "#DCEBF7",
        "textClasses": {
            "label": texto(9, color="#475569"), "callout": texto(24, True),
            "title": texto(12, True), "header": texto(11, True, "#334155"),
        },
        "visualStyles": {
            "*": {"*": {
                "background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                "border": [{"show": True, "color": {"solid": {"color": BORDE}}, "radius": 14}],
                "title": [{"show": True, "fontColor": {"solid": {"color": AZUL_NOCHE}},
                           "fontSize": 12, "bold": True, "alignment": "left"}],
            }},
            "page": {"*": {"background": [{"color": {"solid": {"color": FONDO}}, "transparency": 0}]}},
        },
    }


# ----------------------------------------------------------------------------- #
# Piezas
# ----------------------------------------------------------------------------- #
def col(entidad: str, prop: str, titulo: str | None = None) -> dict:
    campo = {"field": {"Column": {"Expression": {"SourceRef": {"Entity": entidad}}, "Property": prop}},
             "queryRef": f"{entidad}.{prop}", "nativeQueryRef": prop}
    return {**campo, "displayName": titulo} if titulo else campo


def med(prop: str, titulo: str | None = None) -> dict:
    campo = {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": "_Medidas"}}, "Property": prop}},
             "queryRef": f"_Medidas.{prop}", "nativeQueryRef": prop}
    return {**campo, "displayName": titulo} if titulo else campo


def _props(**valores) -> dict:
    """Propiedades de formato: bool, entero, decimal, color (#...) o texto."""
    def expresion(v):
        if isinstance(v, dict):
            return v
        if isinstance(v, bool):
            return _lit(str(v).lower())
        if isinstance(v, int):
            return _lit(f"{v}L")
        if isinstance(v, float):
            return _lit(f"{v:g}D")
        return _color(v) if v.startswith("#") else _txt(v)
    return {"properties": {k: expresion(v) for k, v in valores.items()}}


def _color_medida(medida: str) -> dict:
    """Color que decide una medida (formato condicional)."""
    return {"solid": {"color": {"expr": {"Measure": {
        "Expression": {"SourceRef": {"Entity": "_Medidas"}}, "Property": medida}}}}}


CADA_FILA = {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}


def _de(medida: str) -> dict:
    return {"metadata": f"_Medidas.{medida}"}


def visual(nombre: str, tipo: str, x: int, y: int, ancho: int, alto: int, consulta: dict | None = None,
           objetos: dict | None = None, orden: dict | None = None,
           contenedor: dict | None = None, z: int = 0) -> dict:
    cuerpo: dict = {"visualType": tipo, "drillFilterOtherVisuals": True}
    if consulta:
        cuerpo["query"] = {"queryState": consulta}
        if orden:
            cuerpo["query"]["sortDefinition"] = {"sort": [{"field": orden["field"], "direction": "Descending"}]}
    if objetos:
        cuerpo["objects"] = objetos
    if contenedor:
        cuerpo["visualContainerObjects"] = contenedor
    return {"$schema": f"{ESQUEMA}/visualContainer/2.0.0/schema.json", "name": nombre,
            "position": {"x": x, "y": y, "z": z, "height": alto, "width": ancho, "tabOrder": z},
            "visual": cuerpo}


# Diseño: barra superior oscura con el logo y el menú, título y filtros, banda de
# indicadores y contenido en rejilla con márgenes de 24 px y huecos de 16 px.
MARGEN, HUECO = 24, 16
X0, ANCHO_C = MARGEN, 1280 - 2 * MARGEN   # área de contenido (x inicial, ancho)
ALTO_BARRA = 52
Y_FILTROS, ALTO_FILTROS = 58, 72           # menos alto recorta el desplegable en Desktop
Y_BANDA, ALTO_BANDA = 138, 104
Y0, Y_FIN = Y_BANDA + ALTO_BANDA + HUECO, 704   # inicio y final del contenido
ANIO_INICIAL = 2026                       # año elegido al abrir el informe (lo fija escribe_informe)


def _sin_caja() -> dict:
    return {"background": [_props(show=False)], "border": [_props(show=False)],
            "title": [_props(show=False)], "padding": [_props(top=0.0, bottom=0.0, left=0.0, right=0.0)]}


def _caja(titulo: str, subtitulo: str | None = None) -> dict:
    """Recuadro blanco con sombra suave, título y subtítulo."""
    caja = {
        "background": [_props(show=True, color="#FFFFFF", transparency=0.0)],
        "border": [_props(show=True, color=BORDE, radius=14.0)],
        "dropShadow": [_props(show=True, color=AZUL_NOCHE, position="Outer", preset="Custom", angle=90.0,
                              shadowDistance=3.0, shadowBlur=12.0, shadowSpread=0.0, transparency=90.0)],
        "padding": [_props(top=8.0, bottom=6.0, left=12.0, right=12.0)],
        "title": [_props(show=True, text=titulo, fontColor=AZUL_NOCHE, fontSize=12.0, bold=True)],
    }
    if subtitulo:
        caja["subTitle"] = [_props(show=True, text=subtitulo, fontColor=TEXTO_SUAVE, fontSize=9.0)]
    return caja


def _texto(nombre, x, y, ancho, alto, texto, tam, negrita, color, z=1, centrado=False, contenedor=None):
    parrafo = {"textRuns": [{"value": texto, "textStyle": {
        "fontFamily": "Segoe UI Semibold" if negrita else "Segoe UI",
        "fontSize": f"{tam}pt", "fontWeight": "bold" if negrita else "normal", "color": color}}]}
    if centrado:
        parrafo["horizontalTextAlignment"] = "center"
    return visual(nombre, "textbox", x, y, ancho, alto,
                  objetos={"general": [{"properties": {"paragraphs": [parrafo]}}]},
                  contenedor=contenedor or _sin_caja(), z=z)


def _imagen(nombre, x, y, ancho, alto, fichero, z=1, escala="Fit") -> dict:
    imagen = {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources",
                                               "PackageType": 1, "ItemName": fichero}}}
    return visual(nombre, "image", x, y, ancho, alto,
                  objetos={"general": [{"properties": {"imageUrl": imagen}}],
                           "imageScaling": [_props(imageScalingType=escala)]},
                  contenedor=_sin_caja(), z=z)


def _menu() -> dict:
    """Menú de páginas sobre la barra oscura; la página abierta va resaltada."""
    def estados(**por_estado):
        return [{**_props(**v), "selector": {"id": k}} for k, v in por_estado.items()]
    fuente = {"fontFamily": "Segoe UI Semibold", "fontSize": 8.0, "leftMargin": 0, "rightMargin": 0}
    objetos = {
        "text": [_props(show=True), *estados(
            default={"fontColor": SUAVE_CLARO, **fuente}, hover={"fontColor": "#FFFFFF", **fuente},
            press={"fontColor": "#FFFFFF", **fuente}, selected={"fontColor": "#FFFFFF", **fuente})],
        "fill": [_props(show=True), *estados(
            default={"fillColor": AZUL_BARRA, "transparency": 0.0},
            hover={"fillColor": "#17375A", "transparency": 0.0},
            press={"fillColor": AZUL_BANDA, "transparency": 0.0},
            selected={"fillColor": AZUL_BANDA, "transparency": 0.0})],
        "outline": [_props(show=False), *estados(
            **{e: {"show": False} for e in ("default", "hover", "press", "selected")})],
        "shape": [_props(tileShape="rectangleRounded", rectangleRoundedCurve=20)],
        "layout": [_props(cellPadding=4)],
    }
    x = 140
    return visual("menu_paginas", "pageNavigator", x, 9, 1280 - MARGEN - x, 30, objetos=objetos,
                  contenedor=_sin_caja(), z=2)


def cabecera(titulo: str, subtitulo: str) -> list[dict]:
    """Barra oscura con logo y menú; debajo, título y subtítulo de la página.

    `menu_fondo` y `menu_marca` conservan el nombre que tenían la franja y la marca
    del menú lateral: si alguien copia el proyecto encima de una versión antigua,
    las sustituyen en vez de quedarse debajo.
    """
    return [
        _imagen("menu_fondo", 0, 0, 1280, ALTO_BARRA, "barra.svg", z=0, escala="Fill"),
        _imagen("menu_marca", 18, 3, 98, 44, LOGO),
        _menu(),
        _texto("cab_titulo", X0, 66, 560, 36, titulo, 18, True, AZUL_NOCHE),
        _texto("cab_sub", X0, 100, 560, 24, subtitulo, 10, False, TEXTO_SUAVE),
    ]


def segmentador(nombre, x, ancho, entidad, prop, titulo):
    campo = {**col(entidad, prop), "displayName": titulo}
    objetos = {"data": [_props(mode="Dropdown")], "header": [_props(show=False)],
               "items": [_props(textSize=10.0, fontColor=AZUL_NOCHE)]}
    if prop == "anio":
        # El informe se abre con un año elegido: las tarjetas ya comparan.
        objetos["general"] = [{"properties": {"filter": {"filter": {
            "Version": 2, "From": [{"Name": "d", "Entity": entidad, "Type": 0}],
            "Where": [{"Condition": {"In": {
                "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": prop}}],
                "Values": [[{"Literal": {"Value": f"{ANIO_INICIAL}L"}}]]}}}]}}}}]
    caja = _caja(titulo)
    caja["title"] = [_props(show=True, text=titulo, fontColor=TEXTO_SUAVE, fontSize=9.0, bold=False)]
    caja["padding"] = [_props(top=3.0, bottom=2.0, left=8.0, right=8.0)]
    vis = visual(nombre, "slicer", x, Y_FILTROS, ancho, ALTO_FILTROS, {"Values": {"projections": [campo]}},
                 objetos=objetos, contenedor=caja, z=3)
    # El mismo filtro se comparte entre las páginas que lo tienen.
    vis["visual"]["syncGroup"] = {"groupName": prop, "fieldChanges": True, "filterChanges": True}
    return vis


def segmentadores(lista: list[tuple]) -> list[dict]:
    """Segmentadores alineados a la derecha del título. lista = [(nombre, entidad, prop, título)]."""
    ancho = 170
    x = X0 + ANCHO_C - ancho * len(lista) - 12 * (len(lista) - 1)
    return [segmentador(n, x + i * (ancho + 12), ancho, e, p, t) for i, (n, e, p, t) in enumerate(lista)]


# Indicadores en euros o piezas: se abrevian (mil, mill.) con un decimal.
ABREVIADAS = {"Ventas netas", "EBITDA real", "Entrada de pedidos", "Ingresos real", "EBITDA presupuesto",
              "Desviación EBITDA", "Unidades producidas", "Coste de no calidad",
              "Importe previsto 6 meses", "Piezas previstas 6 meses", "Importe en cartera 6 meses",
              "Ahorro en materia prima", "Ahorro en rechazo", "Mejora en precios", "Mejora posible",
              "Compras", "Sobrecoste por precio", "Sobrecoste por consumo"}


def _tarjeta(nombre, x, y, ancho, alto, medida, tam, color, z, abreviar=False) -> dict:
    etiqueta = {"fontSize": float(tam), "color": color, "fontFamily": "Segoe UI Semibold"}
    if abreviar:
        etiqueta["labelPrecision"] = 1
    return visual(nombre, "card", x, y, ancho, alto, {"Values": {"projections": [med(medida)]}},
                  objetos={"labels": [_props(**etiqueta)], "categoryLabels": [_props(show=False)]},
                  contenedor=_sin_caja(), z=z)


def banda(indicadores: list[dict]) -> list[dict]:
    """Banda oscura de indicadores: icono, nombre, valor y una línea de contexto.

    Cada indicador: medida, icono y, según el caso, `vs` (medida de texto con su
    medida de color), o `nota` (texto fijo). `titulo` cambia el nombre que se ve y
    `color` da el color del valor con una medida.
    """
    n = len(indicadores)
    celda = ANCHO_C / n
    vis = [_imagen("banda_fondo", X0, Y_BANDA, ANCHO_C, ALTO_BANDA, f"banda_{n}.svg", z=0, escala="Fill")]
    for i, k in enumerate(indicadores):
        x = int(X0 + celda * i)
        xt, ancho = x + 50, int(celda) - 58
        vis += [
            _imagen(f"kpi_{i}_icono", x + 12, Y_BANDA + 33, 38, 38, f"icono_{k['icono']}.svg", z=1),
            _texto(f"kpi_{i}_nombre", xt, Y_BANDA + 9, ancho, 24, k.get("titulo", k["medida"]), 9.5, False,
                   SUAVE_CLARO, z=2, centrado=True),
            _tarjeta(f"kpi_{i}", xt, Y_BANDA + 31, ancho, 42, k["medida"], 21,
                     _color_medida(k["color"]) if "color" in k else "#FFFFFF", 3,
                     k["medida"] in ABREVIADAS),
        ]
        if "vs" in k:
            texto, color = k["vs"]
            vis.append(_tarjeta(f"kpi_{i}_vs", xt, Y_BANDA + 73, ancho, 22, texto, 9, _color_medida(color), 4))
        else:
            vis.append(_texto(f"kpi_{i}_nota", xt, Y_BANDA + 73, ancho, 22, k["nota"], 9, False, SUAVE_CLARO,
                              z=4, centrado=True))
    return vis


def _kpi(medida: str, icono: str, nota: str | None = None, **extra) -> dict:
    """Indicador de la banda. Sin nota, compara con el año anterior."""
    if nota:
        return {"medida": medida, "icono": icono, "nota": nota, **extra}
    texto = f"{medida} vs año anterior"
    return {"medida": medida, "icono": icono, "vs": (texto, f"Color {texto}"), **extra}





def _ejes(valor_visible: bool, horizontal: bool = False) -> dict:
    fuente = {"labelColor": TEXTO_SUAVE, "fontSize": 9.0}
    categoria = {"showAxisTitle": False, **fuente}
    if horizontal:
        categoria["maxMarginFactor"] = 45  # sitio para nombres largos
    valor = {"showAxisTitle": False, "gridlineColor": BORDE, "gridlineStyle": "solid", **fuente} \
        if valor_visible else {"show": False, "showAxisTitle": False, "gridlineShow": False}
    return {"categoryAxis": [_props(**categoria)], "valueAxis": [_props(**valor)]}


def _etiquetas(unidades: float | None = None, decimales: int | None = None, **extra) -> list[dict]:
    p = {"show": True, "fontSize": 9.0, "color": "#334155", **extra}
    if unidades is not None:
        p["labelDisplayUnits"] = unidades
    if decimales is not None:
        p["labelPrecision"] = decimales
    return [_props(**p)]


MILES, MILLONES = 1000.0, 1000000.0
LEYENDA = [_props(show=True, position="Top", showTitle=False, fontSize=9.0, labelColor="#475569")]


def _series(colores: dict[str, str]) -> list[dict]:
    return [{**_props(fill=c), "selector": _de(m)} for m, c in colores.items()]


def _consulta(categoria: dict | None, medidas: list) -> dict:
    q = {"Y": {"projections": [m if isinstance(m, dict) else med(m) for m in medidas]}}
    return {"Category": {"projections": [categoria]}, **q} if categoria else q


def barras(nombre, x, y, ancho, alto, titulo, subtitulo, categoria, medida, unidades=None, decimales=None,
           dentro=False):
    """Barras horizontales ordenadas, con el color más intenso cuanto mayor es el valor.

    `dentro` pone el valor en blanco al final de la barra. Es para medidas con
    valores parecidos: todas las barras son largas y fuera no cabe la etiqueta.
    """
    etiquetas = _etiquetas(unidades, decimales, **({"color": "#FFFFFF", "labelPosition": "InsideEnd"} if dentro else {}))
    degradado = {"solid": {"color": {"expr": {"FillRule": {
        "Input": med(medida)["field"], "FillRule": {"linearGradient2": {
            "min": {"color": {"Literal": {"Value": f"'{AZUL_IAC if dentro else CIAN}'"}}},
            "max": {"color": {"Literal": {"Value": f"'{AZUL_BANDA}'"}}},
            "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}}}}
    return visual(nombre, "clusteredBarChart", x, y, ancho, alto, _consulta(categoria, [medida]),
                  objetos={**_ejes(False, True), "legend": [_props(show=False)],
                           "labels": etiquetas,
                           "dataPoint": [{"properties": {"fill": degradado}, "selector": CADA_FILA}]},
                  orden=_orden(medida), contenedor=_caja(titulo, subtitulo))


def columnas(nombre, x, y, ancho, alto, titulo, subtitulo, categoria, colores, apiladas=False,
             unidades=None, decimales=None, nombres=None, etiquetas=False):
    """Columnas agrupadas o apiladas; colores = {medida: color}, nombres = {medida: texto de la leyenda}."""
    ejes = _ejes(True)
    # Un eje de años es un número: sin esto, Power BI lo dibuja como una escala continua.
    ejes["categoryAxis"][0]["properties"].update(_props(axisType="Categorical")["properties"])
    if unidades is not None:
        ejes["valueAxis"][0]["properties"].update(
            _props(labelDisplayUnits=unidades, labelPrecision=decimales or 0)["properties"])
    objetos = {**ejes, "legend": LEYENDA, "dataPoint": _series(colores)}
    if etiquetas:
        objetos["labels"] = _etiquetas(unidades, decimales)
    return visual(nombre, "columnChart" if apiladas else "clusteredColumnChart", x, y, ancho, alto,
                  _consulta(categoria, [med(m, (nombres or {}).get(m)) for m in colores]),
                  objetos=objetos,
                  contenedor=_caja(titulo, subtitulo))


def columnas_signo(nombre, x, y, ancho, alto, titulo, subtitulo, categoria, medida, color):
    """Una serie en columnas: verde si es favorable y roja si no."""
    return visual(nombre, "clusteredColumnChart", x, y, ancho, alto, _consulta(categoria, [medida]),
                  objetos={**_ejes(False), "legend": [_props(show=False)], "labels": _etiquetas(MILES, 0),
                           "dataPoint": [{"properties": {"fill": _color_medida(color)}, "selector": CADA_FILA}]},
                  contenedor=_caja(titulo, subtitulo))


def area(nombre, x, y, ancho, alto, titulo, subtitulo, categoria, colores, etiquetas=False,
         unidades=None, decimales=None):
    """Evolución: la primera medida es la protagonista; las demás, de referencia en discontinua."""
    ejes = _ejes(True)
    ejes["valueAxis"][0]["properties"].update(_props(start=0.0)["properties"])  # sin esto, Desktop recorta el eje
    if unidades is not None:
        ejes["valueAxis"][0]["properties"].update(
            _props(labelDisplayUnits=unidades, labelPrecision=decimales or 0)["properties"])
    estilos = [{**_props(strokeWidth=3.0 if i == 0 else 2.0, lineStyle="solid" if i == 0 else "dashed",
                         showMarker=i == 0, markerSize=6.0, lineChartType="smooth"),
                "selector": _de(m)} for i, m in enumerate(colores)]
    objetos = {**ejes, "legend": LEYENDA if len(colores) > 1 else [_props(show=False)],
               "dataPoint": _series(colores), "lineStyles": estilos}
    if etiquetas:
        objetos["labels"] = _etiquetas()
    return visual(nombre, "areaChart", x, y, ancho, alto, _consulta(categoria, list(colores)),
                  objetos=objetos, contenedor=_caja(titulo, subtitulo))


def anillo(nombre, x, y, ancho, alto, titulo, subtitulo, categoria, medidas):
    return visual(nombre, "donutChart", x, y, ancho, alto, _consulta(categoria, medidas),
                  objetos={"legend": [_props(show=True, position="Bottom", showTitle=False, fontSize=9.0)],
                           "labels": [_props(show=True, labelStyle="Percent of total", fontSize=10.0,
                                             percentageLabelPrecision=0)],
                           "slices": [_props(innerRadiusRatio=65)]},
                  contenedor=_caja(titulo, subtitulo))


def cascada(nombre, x, y, ancho, alto, titulo, subtitulo, categoria, medida):
    return visual(nombre, "waterfallChart", x, y, ancho, alto, _consulta(categoria, [medida]),
                  objetos={**_ejes(False), "legend": [_props(show=False)], "labels": _etiquetas(MILES, 0),
                           "sentimentColors": [_props(increaseFill=VERDE, decreaseFill=ROJO, totalFill=AZUL_IAC)]},
                  contenedor=_caja(titulo, subtitulo))


def _estilo_tabla() -> dict:
    return {
        "grid": [_props(gridHorizontal=True, gridHorizontalColor="#EDF1F6", gridHorizontalWeight=1,
                        gridVertical=False, rowPadding=4, outlineColor=BORDE)],
        "columnHeaders": [_props(fontColor="#FFFFFF", backColor="#123F6E", bold=True, fontSize=9.0, wordWrap=True,
                                 autoSizeColumnWidth=True, columnAdjustment="growToFit")],
        "values": [_props(fontColorPrimary="#334155", fontColorSecondary="#334155",
                          backColorPrimary="#FFFFFF", backColorSecondary="#F7FAFD", fontSize=9.0)],
    }


def _formato_columnas(medidas: list[str], barras_en=()) -> list[dict]:
    """Cabecera de las columnas numéricas a la derecha, como sus cifras, y barras de datos."""
    barras_datos = {"dataBars": {
        "positiveColor": _color(AZUL_PALIDO), "negativeColor": _color("#F3B4B4"), "axisColor": _color(BORDE),
        "reverseDirection": _lit("false"), "hideText": _lit("false")}}
    return [{"properties": {**_props(alignment="Right", styleHeader=True)["properties"],
                            **(barras_datos if m in barras_en else {})}, "selector": _de(m)} for m in medidas]


def tabla(nombre, x, y, ancho, alto, titulo, subtitulo, columnas_, medidas, orden=None, barras_en=(),
          colores=None, totales=True):
    """Tabla con cabecera oscura, barras de datos en `barras_en` y color por medida en `colores`."""
    objetos = _estilo_tabla()
    objetos["total"] = [_props(totals=totales, fontColor=AZUL_NOCHE, backColor="#E8F1F9", bold=True)]
    nombres = [m["nativeQueryRef"] if isinstance(m, dict) else m for m in medidas]
    objetos["columnFormatting"] = _formato_columnas(nombres, barras_en)
    for m, c in (colores or {}).items():
        objetos["values"].append({"properties": {"fontColor": _color_medida(c)},
                                  "selector": {**CADA_FILA, **_de(m)}})
    return visual(nombre, "tableEx", x, y, ancho, alto,
                  {"Values": {"projections": [*columnas_, *[m if isinstance(m, dict) else med(m) for m in medidas]]}},
                  objetos=objetos, orden=orden, contenedor=_caja(titulo, subtitulo))


def _orden(medida: str) -> dict:
    return {"field": med(medida)["field"]}


def _cols(*pesos: float) -> list[tuple[int, int]]:
    """Reparte el ancho del contenido en columnas según sus pesos: [(x, ancho)]."""
    libre = ANCHO_C - HUECO * (len(pesos) - 1)
    total = sum(pesos)
    out, x = [], X0
    for i, w in enumerate(pesos):
        ancho = int(libre * w / total) if i < len(pesos) - 1 else X0 + ANCHO_C - x
        out.append((x, ancho))
        x += ancho + HUECO
    return out


def _filas(y: int, *pesos: float) -> list[tuple[int, int]]:
    """Reparte el alto que queda desde y hasta el final en filas: [(y, alto)]."""
    libre = Y_FIN - y - HUECO * (len(pesos) - 1)
    total = sum(pesos)
    out = []
    for i, w in enumerate(pesos):
        alto = int(libre * w / total) if i < len(pesos) - 1 else Y_FIN - y
        out.append((y, alto))
        y += alto + HUECO
    return out


# ----------------------------------------------------------------------------- #
# Páginas
# ----------------------------------------------------------------------------- #
def paginas() -> list[tuple[str, str, list[dict]]]:
    seg_anio = ("seg_anio", "dim_fecha", "anio", "Año")
    seg_planta = ("seg_planta", "dim_planta", "ciudad", "Planta")
    seg_segmento = ("seg_segmento", "dim_cliente", "segmento", "Segmento")
    seg_familia = ("seg_familia", "dim_articulo", "familia", "Familia")
    mes = col("dim_fecha", "mes_corto", "Mes")
    familia = col("dim_articulo", "familia", "Familia")
    pais = col("dim_cliente", "pais", "País")
    ciudad = col("dim_planta", "ciudad", "Planta")
    cliente = col("dim_cliente", "nombre", "Cliente")
    (y1, h1), (y2, h2) = _filas(Y0, 1, 1)

    # Resumen ejecutivo
    (xa, wa), (xb, wb) = _cols(3, 2)
    (xc, wc), (xd, wd), (xe, we) = _cols(5, 2.6, 3)
    resumen = [
        *cabecera("Resumen ejecutivo", "Ventas, margen, EBITDA y pedidos de un vistazo"),
        *segmentadores([seg_anio, seg_planta, seg_segmento]),
        *banda([_kpi("Ventas netas", "euro"), _kpi("Margen bruto %", "porcentaje"), _kpi("EBITDA real", "barras"),
                _kpi("EBITDA % real", "tendencia"), _kpi("Entrada de pedidos", "pedidos"),
                _kpi("Desviación EBITDA %", "objetivo", "frente al presupuesto",
                     color="Color Desviación EBITDA % en banda")]),
        area("ventas_mes", xa, y1, wa, h1, "Evolución de las ventas netas", "Por mes, frente al año anterior",
             mes, {"Ventas netas": AZUL_IAC, "Ventas netas año anterior": GRIS_ACERO},
             unidades=MILLONES, decimales=1),
        barras("ventas_pais", xb, y1, wb, h1, "Ventas por país", "Ventas netas, de mayor a menor",
               pais, "Ventas netas", MILLONES, 1),
        columnas("ebitda_mes", xc, y2, wc, h2, "EBITDA real y presupuesto", "Por mes",
                 mes, {"EBITDA real": AZUL_IAC, "EBITDA presupuesto": NARANJA}, unidades=MILES),
        anillo("ventas_planta", xd, y2, wd, h2, "Ventas por planta", "Peso sobre el total", ciudad, ["Ventas netas"]),
        barras("margen_familia", xe, y2, we, h2, "Margen bruto por familia", "% sobre ventas netas",
               familia, "Margen bruto %", dentro=True),
    ]

    # Comercial
    (xa, wa), (xb, wb), (xc, wc) = _cols(5, 2.6, 3)
    (xd, wd), (xe, we) = _cols(7, 3)
    comercial = [
        *cabecera("Comercial", "Clientes, mercados y cartera de pedidos"),
        *segmentadores([seg_anio, seg_segmento, seg_planta]),
        *banda([_kpi("Ventas netas", "euro"), _kpi("Peso exportación", "mundo"),
                _kpi("Concentración top 10", "personas", "de las ventas, en 10 clientes"),
                _kpi("Book-to-bill", "balanza", "pedidos entre ventas")]),
        columnas("pedidos_ventas", xa, y1, wa, h1, "Pedidos y ventas", "Por mes",
                 mes, {"Entrada de pedidos": CIAN, "Ventas netas": AZUL_IAC}, unidades=MILLONES, decimales=1),
        anillo("ventas_segmento", xb, y1, wb, h1, "Ventas por segmento", "Peso sobre el total",
               col("dim_cliente", "segmento", "Segmento"), ["Ventas netas"]),
        barras("ventas_pais", xc, y1, wc, h1, "Ventas por país", "Ventas netas, de mayor a menor",
               pais, "Ventas netas", MILLONES, 1),
        tabla("clientes", xd, y2, wd, h2, "Clientes", "Ordenados por ventas netas",
              [cliente, col("dim_cliente", "segmento", "Segmento")],
              ["Ventas netas", "Margen bruto %", "Entrada de pedidos", med("Variación ventas %", "Variación anual")],
              orden=_orden("Ventas netas"), barras_en=["Ventas netas"],
              colores={"Variación ventas %": "Color Variación ventas %"}),
        barras("ventas_familia", xe, y2, we, h2, "Ventas por familia", "Ventas netas, de mayor a menor",
               familia, "Ventas netas", MILLONES, 1),
    ]

    # Previsión de demanda. Sin filtro de año: la página enseña 12 meses pasados y 6 futuros.
    mes_anio = col("dim_fecha", "mes_anio", "Mes")
    (xa, wa), (xb, wb) = _cols(2, 1)
    (xc, wc), (xd, wd) = _cols(1, 1)
    demanda_mes = area("demanda_mes", xa, y1, wa, h1, "Demanda real y prevista",
                       "Piezas por mes. Lo ya pasado, previsto con 3 meses de antelación",
                       mes_anio, {"Demanda real": AZUL_IAC, "Demanda prevista": NARANJA}, unidades=MILES)
    # Son 18 meses con su año: con letra más pequeña caben en horizontal.
    demanda_mes["visual"]["objects"]["categoryAxis"][0]["properties"].update(_props(fontSize=8.0)["properties"])
    prevision = [
        *cabecera("Previsión de demanda", "Próximos 6 meses, por mes de entrega"),
        *segmentadores([seg_planta, seg_segmento, seg_familia]),
        *banda([_kpi("Importe previsto 6 meses", "euro", titulo="Previsto a 6 meses",
                     vs=("Previsto vs año anterior", "Color Previsto vs año anterior")),
                _kpi("Piezas previstas 6 meses", "pieza", "a entregar en 6 meses", titulo="Piezas previstas"),
                _kpi("Importe en cartera 6 meses", "pedidos", "ya pedido por los clientes", titulo="En cartera"),
                _kpi("Error de previsión %", "objetivo", "por familia y mes, a 3 meses", titulo="Error de previsión"),
                _kpi("Error repitiendo el año anterior %", "calendario", "para comparar",
                     titulo="Error si se repite el año")]),
        demanda_mes,
        columnas("cartera_mes", xb, y1, wb, h1, "Lo pedido y lo que falta por pedir", "Importe previsto por mes",
                 mes_anio, {"Importe en cartera 6 meses": AZUL_BANDA, "Importe por pedir 6 meses": CIAN},
                 apiladas=True, unidades=MILLONES, decimales=1,
                 nombres={"Importe en cartera 6 meses": "En cartera", "Importe por pedir 6 meses": "Por pedir"}),
        tabla("clientes", xc, y2, wc, h2, "Clientes", "Previsión a 6 meses, y cuánto se han desviado en los últimos 12",
              [cliente], [med("Importe previsto 6 meses", "Previsto"), med("Importe en cartera 6 meses", "En cartera"),
                          med("Variación prevista %", "vs año ant."),
                          med("Real frente a lo previsto %", "Desvío 12 m")],
              orden=_orden("Importe previsto 6 meses"), barras_en=["Importe previsto 6 meses"],
              colores={"Variación prevista %": "Color Variación prevista %",
                       "Real frente a lo previsto %": "Color Real frente a lo previsto %"}),
        tabla("familias", xd, y2, wd, h2, "Familias", "Piezas a 6 meses y fiabilidad de la previsión",
              [familia], [med("Piezas previstas 6 meses", "Piezas"), med("Variación prevista %", "vs año ant."),
                          med("Error de previsión %", "Error"), med("Sesgo de previsión %", "Sesgo")],
              orden=_orden("Piezas previstas 6 meses"), barras_en=["Piezas previstas 6 meses", "Error de previsión %"],
              colores={"Variación prevista %": "Color Variación prevista %"}),
    ]

    # Conclusiones: las causas de la desviación y las tres decisiones, con su efecto en euros
    (xa, wa), (xb, wb) = _cols(1, 1)
    conclusiones = [
        *cabecera("Conclusiones", "Por qué no se llega al presupuesto y tres decisiones para corregirlo"),
        *segmentadores([seg_anio]),
        *banda([_kpi("Desviación EBITDA", "balanza", "real menos presupuesto",
                     color="Color Desviación EBITDA % en banda"),
                _kpi("Ahorro en materia prima", "euro", "volver al nivel del año anterior",
                     titulo="1. Materia prima"),
                _kpi("Ahorro en rechazo", "alerta", "igualar a la mejor planta", titulo="2. Rechazo"),
                _kpi("Mejora en precios", "porcentaje", "24 % de margen mínimo", titulo="3. Precios"),
                _kpi("Mejora posible", "objetivo", "suma de las tres decisiones")]),
        cascada("causas", xa, y1, wa, h1, "Por qué se desvía el EBITDA",
                "Miles de euros. Ingresos: por vender menos. Gastos: gastado de más para esas ventas",
                col("dim_cuenta", "grupo", "Grupo"), "Efecto en EBITDA"),
        columnas("materia_prima", xb, y1, wb, h1, "1. Materia prima: ¿precio o consumo?",
                 "Miles de euros por encima del estándar, por año", col("dim_fecha", "anio", "Año"),
                 {"Sobrecoste por consumo": CIAN, "Sobrecoste por precio": NARANJA},
                 unidades=MILES, nombres={"Sobrecoste por consumo": "Consumo: gastar más kilos",
                                          "Sobrecoste por precio": "Precio: pagar más por kilo"}, etiquetas=True),
        tabla("rechazo", xa, y2, wa, h2, "2. Rechazo por planta y familia",
              "Ahorro si cada planta rechazara lo mismo que la mejor", [ciudad, familia],
              ["Tasa de rechazo %", med("Coste de chatarra", "Chatarra (€)"), med("Ahorro en rechazo", "Ahorro (€)")],
              orden=_orden("Ahorro en rechazo"), barras_en=["Ahorro en rechazo"]),
        tabla("precios", xb, y2, wb, h2, "3. Clientes con margen bajo",
              "Subida de precio para llegar al 24 % de margen bruto", [cliente],
              [med("Ventas con margen bajo", "Ventas (€)"), med("Subida de precio necesaria %", "Subida"),
               med("Mejora en precios", "Mejora (€)")],
              orden=_orden("Mejora en precios"), barras_en=["Mejora en precios"]),
    ]

    # Finanzas
    (xa, wa), (xb, wb) = _cols(1, 1)
    (xc, wc), (xd, wd) = _cols(3, 2)
    pyg_objetos = _estilo_tabla()
    pyg_objetos["columnFormatting"] = _formato_columnas(["Importe real", "Importe presupuesto", "Desviación favorable"])
    pyg_objetos["values"].append({"properties": {"fontColor": _color_medida("Color Desviación favorable")},
                                  "selector": {**CADA_FILA, **_de("Desviación favorable")}})
    finanzas = [
        *cabecera("Finanzas", "Resultado real contra presupuesto"),
        *segmentadores([seg_anio, ("seg_centro", "dim_centro_coste", "descripcion", "Centro de coste")]),
        *banda([_kpi("Ingresos real", "euro", titulo="Ingresos"), _kpi("EBITDA real", "barras"),
                _kpi("EBITDA presupuesto", "objetivo", "previsto para el periodo"),
                _kpi("Desviación EBITDA", "balanza", "real menos presupuesto",
                     color="Color Desviación EBITDA % en banda"),
                _kpi("Desviación EBITDA %", "porcentaje", "sobre el presupuesto",
                     color="Color Desviación EBITDA % en banda")]),
        columnas("ebitda_mes", xa, y1, wa, h1, "EBITDA real y presupuesto", "Por mes",
                 mes, {"EBITDA real": AZUL_IAC, "EBITDA presupuesto": NARANJA}, unidades=MILES),
        cascada("desv_grupo", xb, y1, wb, h1, "De dónde sale la desviación",
                "Miles de euros por grupo de cuentas. Verde: mejor que el presupuesto",
                col("dim_cuenta", "grupo", "Grupo"), "Desviación favorable"),
        visual("pyg", "pivotTable", xc, y2, wc, h2,
               {"Rows": {"projections": [col("dim_cuenta", "grupo", "Grupo"),
                                         col("dim_cuenta", "descripcion", "Cuenta")]},
                "Values": {"projections": [med("Importe real", "Real"), med("Importe presupuesto", "Presupuesto"),
                                           med("Desviación favorable")]}},
               objetos=pyg_objetos,
               contenedor=_caja("Cuenta de resultados", "Real, presupuesto y desviación favorable")),
        columnas_signo("desv_mes", xd, y2, wd, h2, "Desviación del EBITDA", "Por mes, en miles de euros",
                       mes, "Desviación EBITDA", "Color Desviación EBITDA"),
    ]

    # Costes y producción
    (xa, wa), (xb, wb) = _cols(3, 2)
    (xc, wc), (xd, wd) = _cols(7, 3)
    costes = [
        *cabecera("Costes y producción", "Coste por pieza, rechazo y margen de contribución"),
        *segmentadores([seg_anio, seg_planta, seg_familia]),
        *banda([_kpi("Unidades producidas", "pieza"), _kpi("Tasa de rechazo %", "alerta"),
                _kpi("Coste por pieza real", "euro", "euros por pieza buena"),
                _kpi("Desviación coste %", "objetivo", "real frente a estándar"),
                _kpi("Margen de contribución %", "porcentaje")]),
        area("coste_mes", xa, y1, wa, h1, "Coste real y estándar de producción", "Por mes",
             mes, {"Coste real producción": AZUL_IAC, "Coste estándar producción": NARANJA},
             unidades=MILLONES, decimales=1),
        columnas("coste_componente", xb, y1, wb, h1, "Coste real por componente", "Por planta", ciudad,
                 {"Coste real materia prima": AZUL_BANDA, "Coste real mano de obra": CIAN,
                  "Coste real energía": NARANJA, "Coste real amortización": GRIS_ACERO},
                 apiladas=True, unidades=MILLONES,
                 nombres={"Coste real materia prima": "Materia prima", "Coste real mano de obra": "Mano de obra",
                          "Coste real energía": "Energía", "Coste real amortización": "Amortización"}),
        tabla("coste_familia", xc, y2, wc, h2, "Coste por pieza y margen por familia", "Euros por pieza buena",
              [familia], ["Unidades buenas", med("Coste por pieza estándar", "Coste estándar"),
                          med("Coste por pieza real", "Coste real"), "Desviación coste %", "Tasa de rechazo %",
                          med("Margen de contribución %", "Margen contribución %")],
              orden=_orden("Unidades buenas"), barras_en=["Unidades buenas", "Tasa de rechazo %"]),
        barras("contribucion_familia", xd, y2, wd, h2, "Margen de contribución", "% por familia",
               familia, "Margen de contribución %", dentro=True),
    ]

    # Compras de materia prima
    (xa, wa), (xb, wb) = _cols(1, 1)
    (xc, wc), (xd, wd) = _cols(1, 1)
    compras = [
        *cabecera("Compras", "Precio de la materia prima y cumplimiento de los proveedores"),
        *segmentadores([seg_anio, seg_planta, ("seg_material", "dim_material", "grupo_material", "Material")]),
        *banda([_kpi("Compras", "euro", "materia prima recibida"),
                _kpi("Sobrecoste por precio", "balanza", "pagado de más frente al estándar",
                     color="Color Sobrecoste por precio en banda"),
                _kpi("Sobrecoste por precio %", "porcentaje", "sobre el precio estándar",
                     titulo="Precio frente al estándar", color="Color Sobrecoste por precio en banda"),
                _kpi("Entregas a tiempo %", "reloj", "recibidas en la fecha prevista", titulo="Entregas a tiempo"),
                _kpi("Peso de los 3 mayores proveedores", "objetivo", "sobre el total comprado",
                     titulo="Los 3 mayores")]),
        area("compras_mes", xa, y1, wa, h1, "Compras de materia prima", "Por mes de recepción", mes,
             {"Compras": AZUL_IAC}, unidades=MILLONES, decimales=1),
        columnas_signo("precio_mes", xb, y1, wb, h1, "Sobrecoste por precio",
                       "Por mes, en miles de euros. Rojo: se paga más que el estándar", mes,
                       "Sobrecoste por precio", "Color Sobrecoste por precio"),
        tabla("materiales", xc, y2, wc, h2, "Materiales", "Precio en euros por kilo",
              [col("dim_material", "material", "Material")],
              ["Compras", med("Precio estándar de compra", "Estándar"), med("Precio medio de compra", "Pagado"),
               med("Sobrecoste por precio", "Sobrecoste (€)")],
              orden=_orden("Sobrecoste por precio"), barras_en=["Compras"],
              colores={"Sobrecoste por precio": "Color Sobrecoste por precio"}),
        tabla("proveedores", xd, y2, wd, h2, "Proveedores", "Lo que cuestan y cómo cumplen",
              [col("dim_proveedor", "proveedor", "Proveedor")],
              ["Compras", med("Sobrecoste por precio", "Sobrecoste (€)"),
               med("Entregas a tiempo %", "A tiempo"), med("Plazo de entrega", "Plazo (días)")],
              orden=_orden("Sobrecoste por precio"), barras_en=["Compras"],
              colores={"Sobrecoste por precio": "Color Sobrecoste por precio"}),
    ]

    # Calidad y reclamaciones
    (xa, wa), (xb, wb) = _cols(1, 1)
    (xc, wc), (xd, wd) = _cols(2, 3)
    no_calidad = [
        *cabecera("Calidad y reclamaciones", "PPM de cliente y coste de no calidad"),
        *segmentadores([seg_anio, seg_planta, seg_familia]),
        *banda([_kpi("PPM de cliente", "objetivo"), _kpi("Reclamaciones", "mensaje"),
                _kpi("Reclamaciones abiertas", "reloj", "pendientes de cerrar"),
                _kpi("Coste de no calidad", "euro"),
                _kpi("Coste de no calidad %", "porcentaje", titulo="No calidad sobre ventas")]),
        area("ppm_mes", xa, y1, wa, h1, "PPM de cliente", "Piezas defectuosas por millón entregadas, por mes",
             mes, {"PPM de cliente": AZUL_IAC}, etiquetas=True),
        columnas("coste_mes", xb, y1, wb, h1, "Coste de no calidad", "Por mes y tipo, en miles de euros", mes,
                 {"Coste de chatarra": AZUL_IAC, "Coste de retrabajo": NARANJA, "Coste de reclamaciones": CIAN},
                 apiladas=True, unidades=MILES),
        barras("coste_defecto", xc, y2, wc, h2, "Qué defectos cuestan más", "Coste de no calidad por defecto",
               col("dim_defecto", "defecto", "Defecto"), "Coste de no calidad", MILES, 0),
        tabla("clientes", xd, y2, wd, h2, "Calidad por cliente", "Ordenados por coste de no calidad",
              [cliente], ["Ventas netas", med("PPM de cliente", "PPM"), "Reclamaciones",
                          "Coste de no calidad", med("Coste de no calidad %", "% ventas")],
              orden=_orden("Coste de no calidad"), barras_en=["Coste de no calidad", "PPM de cliente"]),
    ]

    # Calidad del dato
    (xa, wa), (xb, wb) = _cols(1, 2)
    alto = Y_FIN - Y0
    calidad = [
        *cabecera("Calidad del dato", "Reglas de silver y filas en cuarentena"),
        *segmentadores([("seg_lote", "fact_calidad_dato", "fecha_lote", "Día de carga"),
                        ("seg_tabla", "fact_calidad_dato", "tabla", "Tabla")]),
        *banda([_kpi("Reglas evaluadas", "lista", "en la última carga"),
                _kpi("Reglas con incidencias", "alerta", "con alguna fila afectada"),
                _kpi("Filas afectadas", "filtro", "corregidas o apartadas"),
                _kpi("Filas en cuarentena", "reloj", "pendientes de revisar")]),
        barras("por_tabla", xa, Y0, wa, alto, "Filas afectadas por tabla", "De mayor a menor",
               col("fact_calidad_dato", "tabla", "Tabla"), "Filas afectadas"),
        tabla("reglas", xb, Y0, wb, alto, "Reglas y acción aplicada", "Ordenadas por filas afectadas",
              [col("fact_calidad_dato", "tabla", "Tabla"), col("fact_calidad_dato", "regla", "Regla"),
               col("fact_calidad_dato", "accion", "Acción")], ["Filas afectadas"],
              orden=_orden("Filas afectadas"), barras_en=["Filas afectadas"]),
    ]

    # Control del modelo
    def control_kpi(medida, icono, titulo):
        return {"medida": medida, "icono": icono, "titulo": titulo,
                "vs": (f"Estado {medida}", f"Color {medida}")}
    (y1, h1), (y2, h2) = _filas(Y0, 1, 1.5)
    (xa, wa), (xb, wb) = _cols(1, 1)
    anio, num_mes = col("dim_fecha", "anio", "Año"), col("dim_fecha", "mes", "Mes")
    control = [
        *cabecera("Control del modelo", "Comprobaciones: las diferencias deben ser cero"),
        *banda([control_kpi("Diferencia contabilidad - ventas", "balanza", "Contabilidad menos ventas (€)"),
                control_kpi("Diferencia coste producción - contabilidad", "euro",
                            "Coste de producción menos contabilidad (€)"),
                control_kpi("Diferencia chatarra - rechazo", "pieza", "Chatarra menos rechazo (piezas)")]),
        tabla("kpi_anuales", X0, y1, ANCHO_C, h1, "Indicadores por año", "Para contrastar con el glosario", [anio],
              ["Ventas netas", "Margen bruto %", med("Margen de contribución %", "Margen contrib. %"),
               "Peso exportación", "Entrada de pedidos", "Book-to-bill", "EBITDA real", "EBITDA % real",
               "Desviación EBITDA %", "Tasa de rechazo %", "Desviación coste %",
               "PPM de cliente", "Coste de no calidad %"]),
        tabla("control_mensual", xa, y2, wa, h2, "Contabilidad y ventas", "Conciliación mensual", [anio, num_mes],
              ["Ventas netas", "Ingresos real", med("Diferencia contabilidad - ventas", "Diferencia")]),
        tabla("control_coste", xb, y2, wb, h2, "Coste de producción y contabilidad", "Conciliación mensual",
              [anio, num_mes],
              ["Coste real producción", med("Coste producción contabilidad", "Coste en contabilidad"),
               med("Diferencia coste producción - contabilidad", "Diferencia")]),
    ]
    return [("resumen", "Resumen ejecutivo", resumen),
            ("conclusiones", "Conclusiones", conclusiones), ("comercial", "Comercial", comercial),
            ("prevision", "Previsión de demanda", prevision),
            ("finanzas", "Finanzas", finanzas), ("costes", "Costes y producción", costes),
            ("compras", "Compras", compras),
            ("no_calidad", "Calidad y reclamaciones", no_calidad),
            ("calidad", "Calidad del dato", calidad),
            ("pagina1", "Control del modelo", control)]


def _escribe(ruta: Path, contenido: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(contenido, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def escribe_informe(informe: Path, anio_inicial: int) -> None:
    global ANIO_INICIAL
    ANIO_INICIAL = anio_inicial
    definicion = informe / "definition"
    # Se borran las páginas anteriores para no dejar visuales huérfanos.
    antiguas = definicion / "pages"
    if antiguas.exists():
        for f in sorted(antiguas.rglob("*"), reverse=True):
            if f.is_file():
                f.unlink()
            else:
                # Una carpeta vacía bloqueada (por ejemplo, por OneDrive) no impide
                # generar el informe: Git no guarda carpetas vacías.
                try:
                    f.rmdir()
                except OSError:
                    pass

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
                {"name": "IAC_theme.json", "path": "IAC_theme.json", "type": "CustomTheme"},
                *[{"name": n, "path": n, "type": "Image"} for n in imagenes()]]}],
        "settings": {"useEnhancedTooltips": False},
        "linguisticSchemaSyncVersion": 2})
    recursos = informe / "StaticResources" / "RegisteredResources"
    _escribe(recursos / "IAC_theme.json", tema())
    recursos.mkdir(parents=True, exist_ok=True)
    for nombre, svg in imagenes().items():
        (recursos / nombre).write_text(svg, encoding="utf-8", newline="\n")

    # Visuales a los que no les afecta el filtro de año, porque comparan años.
    sin_filtro = {"conclusiones": [("seg_anio", "materia_prima")]}
    pags = paginas()
    _escribe(definicion / "pages" / "pages.json", {
        "$schema": f"{ESQUEMA}/pagesMetadata/1.0.0/schema.json",
        "pageOrder": [p[0] for p in pags], "activePageName": pags[0][0]})
    for pid, nombre, visuales in pags:
        _escribe(definicion / "pages" / pid / "page.json", {
            "$schema": f"{ESQUEMA}/page/2.0.0/schema.json", "name": pid, "displayName": nombre,
            "displayOption": "FitToPage", "height": 720, "width": 1280,
            **({"visualInteractions": [{"source": s, "target": t, "type": "NoFilter"} for s, t in sin_filtro[pid]]}
               if pid in sin_filtro else {})})
        for v in visuales:
            _escribe(definicion / "pages" / pid / "visuals" / v["name"] / "visual.json", v)
