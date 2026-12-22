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
LOGO = "logo_iac.svg"


def logo_svg() -> str:
    """Logo inventado de IAC: una tuerca hexagonal con un trazo de movimiento y el nombre."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="350" height="104" viewBox="0 0 350 104">
  <defs>
    <linearGradient id="metal" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{CIAN}"/>
      <stop offset="1" stop-color="{AZUL_IAC}"/>
    </linearGradient>
  </defs>
  <polygon points="52,12 86.6,32 86.6,72 52,92 17.4,72 17.4,32" fill="url(#metal)"/>
  <circle cx="52" cy="52" r="15" fill="#FFFFFF"/>
  <path d="M 96 40 A 46 46 0 0 1 64 96" fill="none" stroke="{NARANJA}" stroke-width="6" stroke-linecap="round"/>
  <text x="112" y="60" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="42"
        font-weight="700" letter-spacing="3" fill="{AZUL_NOCHE}">IAC</text>
  <text x="114" y="84" font-family="Segoe UI, Arial, sans-serif" font-size="13"
        letter-spacing="0.6" fill="{TEXTO_SUAVE}">Industrial Automotive Components</text>
</svg>
"""


def _lit(valor: str) -> dict:
    return {"expr": {"Literal": {"Value": valor}}}


def _txt(texto: str) -> dict:
    return _lit("'" + texto.replace("'", "''") + "'")


def _color(hex_: str) -> dict:
    return {"solid": {"color": _txt(hex_)}}


def tema() -> dict:
    texto = lambda tam, negrita=False, color=AZUL_NOCHE: {  # noqa: E731
        "fontFace": "Segoe UI Semibold" if negrita else "Segoe UI", "fontSize": tam, "color": color}
    return {
        "name": "IAC",
        "dataColors": [AZUL_IAC, NARANJA, CIAN, GRIS_ACERO, AZUL_NOCHE, VERDE, ROJO, "#F6C28B"],
        "background": "#FFFFFF", "foreground": AZUL_NOCHE, "tableAccent": AZUL_IAC,
        "good": VERDE, "bad": ROJO, "neutral": GRIS_ACERO,
        "maximum": AZUL_IAC, "center": "#F6C28B", "minimum": "#DCEBF7",
        "textClasses": {
            "label": texto(10, color="#334155"), "callout": texto(26, True),
            "title": texto(11, True, "#334155"), "header": texto(11, True, "#334155"),
        },
        "visualStyles": {
            "*": {"*": {
                "background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                "border": [{"show": True, "color": {"solid": {"color": BORDE}}, "radius": 12}],
                "title": [{"show": True, "fontColor": {"solid": {"color": "#334155"}},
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
           contenedor: dict | None = None, z: int = 0) -> dict:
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
            "position": {"x": x, "y": y, "z": z, "height": alto, "width": ancho, "tabOrder": z},
            "visual": cuerpo}


# Diseño: cabecera blanca horizontal (logo, título, filtros y menú de páginas) y
# contenido en rejilla con márgenes de 24 px y huecos de 16 px.
MARGEN, HUECO = 24, 16
X0, ANCHO_C = MARGEN, 1280 - 2 * MARGEN   # área de contenido (x inicial, ancho)
ALTO_CABECERA = 84
Y0, Y_FIN = 144, 704                       # inicio y final del contenido
PAGINAS_MENU = ["Resumen ejecutivo", "Comercial", "Finanzas", "Costes y producción",
                "Calidad y reclamaciones", "Calidad del dato", "Control del modelo"]


def _sin_caja() -> dict:
    return {"background": [{"properties": {"show": _lit("false")}}],
            "border": [{"properties": {"show": _lit("false")}}]}


def _texto(nombre, x, y, ancho, alto, texto, tam, negrita, color, contenedor, z=0):
    return visual(nombre, "textbox", x, y, ancho, alto, objetos={"general": [{"properties": {"paragraphs": [
        {"textRuns": [{"value": texto, "textStyle": {
            "fontFamily": "Segoe UI Semibold" if negrita else "Segoe UI",
            "fontSize": f"{tam}pt", "fontWeight": "bold" if negrita else "normal", "color": color}}]}]}}]},
        contenedor=contenedor, z=z)


def _logo(x, y, ancho, alto) -> dict:
    imagen = {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources",
                                               "PackageType": 1, "ItemName": LOGO}}}
    return visual("cab_logo", "image", x, y, ancho, alto,
                  objetos={"general": [{"properties": {"imageUrl": imagen}}],
                           "imageScaling": [{"properties": {"imageScalingType": _txt("Fit")}}]},
                  contenedor={**_sin_caja(), "title": [{"properties": {"show": _lit("false")}}]}, z=1)


def cabecera(titulo: str, subtitulo: str) -> list[dict]:
    """Franja blanca con logo, título y subtítulo; debajo, el menú de páginas."""
    franja = {"background": [{"properties": {"show": _lit("true"), "color": _color("#FFFFFF")}}],
              "border": [{"properties": {"show": _lit("false")}}]}
    return [
        _texto("cab_fondo", 0, 0, 1280, ALTO_CABECERA, " ", 9, False, AZUL_NOCHE, franja),
        _logo(MARGEN - 6, 10, 260, 64),
        _texto("cab_titulo", 290, 8, 340, 44, titulo, 15, True, AZUL_NOCHE, _sin_caja(), z=1),
        _texto("cab_sub", 290, 44, 340, 32, subtitulo, 9, False, TEXTO_SUAVE, _sin_caja(), z=1),
        visual("menu_paginas", "pageNavigator", X0, ALTO_CABECERA + 12, ANCHO_C, 32,
               contenedor=_sin_caja(), z=1),
    ]


def tarjeta(nombre, x, y, ancho, medida, alto=88, contenedor=None, z=0, objetos=None):
    return visual(nombre, "card", x, y, ancho, alto, {"Values": {"projections": [med(medida)]}},
                  contenedor=contenedor, z=z, objetos=objetos)


ALTO_TARJETA = 100  # alto de cada recuadro de KPI
ALTO_COMPARA = 22   # franja inferior con la comparación con el año anterior


def tarjeta_kpi(nombre, x, y, ancho, medida, comparativa=None, alto=ALTO_TARJETA):
    """Recuadro de KPI: valor arriba y, debajo, la variación frente al año anterior.

    El recuadro es un cuadro de texto vacío con el fondo y el borde del tema. Encima
    van la tarjeta del valor y, si hay comparativa, una tarjeta pequeña con la
    medida de texto «... vs año anterior».
    """
    vis = [_texto(f"{nombre}_marco", x, y, ancho, alto, " ", 9, False, AZUL_NOCHE, None),
           tarjeta(nombre, x, y, ancho, medida, alto - ALTO_COMPARA + 4, _sin_caja(), z=1)]
    if comparativa:
        objetos = {"labels": [{"properties": {"fontSize": _lit("9D"), "color": _color(GRIS_ACERO)}}],
                   "categoryLabels": [{"properties": {"show": _lit("false")}}]}
        vis.append(tarjeta(f"{nombre}_vs", x, y + alto - ALTO_COMPARA - 3, ancho, comparativa,
                           ALTO_COMPARA, _sin_caja(), z=2, objetos=objetos))
    return vis


def segmentador(nombre, x, ancho, entidad, prop, titulo):
    campo = {**col(entidad, prop), "displayName": titulo}
    return visual(nombre, "slicer", x, 6, ancho, 72, {"Values": {"projections": [campo]}},
                  objetos={"data": [{"properties": {"mode": _txt("Dropdown")}}]},
                  contenedor={"title": [{"properties": {"show": _lit("true"), "text": _txt(titulo)}}]},
                  z=3)  # por encima de la franja de la cabecera


def segmentadores(lista: list[tuple]) -> list[dict]:
    """Segmentadores alineados a la derecha de la cabecera. lista = [(nombre, entidad, prop, título)]."""
    ancho = 180
    x = X0 + ANCHO_C - ancho * len(lista) - 12 * (len(lista) - 1)
    return [segmentador(n, x + i * (ancho + 12), ancho, e, p, t) for i, (n, e, p, t) in enumerate(lista)]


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


def _tarjetas(prefijo: str, medidas: list, por_fila: int, y: int = Y0, alto: int = ALTO_TARJETA):
    """Rejilla de recuadros de KPI; devuelve (visuales, y donde empieza lo siguiente).

    Cada elemento es el nombre de una medida o (medida, comparativa).
    """
    ancho = int((ANCHO_C - HUECO * (por_fila - 1)) / por_fila)
    vis = []
    for i, m in enumerate(medidas):
        medida, comparativa = m if isinstance(m, tuple) else (m, None)
        f, c = divmod(i, por_fila)
        vis += tarjeta_kpi(f"{prefijo}_{i}", X0 + c * (ancho + HUECO), y + f * (alto + HUECO), ancho,
                           medida, comparativa, alto)
    filas = -(-len(medidas) // por_fila)
    return vis, y + filas * (alto + HUECO)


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


def _vs(medida: str) -> tuple[str, str]:
    return (medida, f"{medida} vs año anterior")


# ----------------------------------------------------------------------------- #
# Páginas
# ----------------------------------------------------------------------------- #
def paginas() -> list[tuple[str, str, list[dict]]]:
    seg_anio = ("seg_anio", "dim_fecha", "anio", "Año")
    seg_planta = ("seg_planta", "dim_planta", "ciudad", "Planta")
    seg_segmento = ("seg_segmento", "dim_cliente", "segmento", "Segmento")
    mes = col("dim_fecha", "nombre_mes")
    familia = col("dim_articulo", "familia")

    # Resumen ejecutivo
    k, y = _tarjetas("kpi", [_vs("Ventas netas"), _vs("Margen bruto %"), _vs("EBITDA real"),
                             _vs("EBITDA % real"), _vs("Entrada de pedidos"), "Desviación EBITDA %"], 6)
    (y1, h1), (y2, h2) = _filas(y, 1, 1)
    (xa, wa), (xb, wb) = _cols(3, 2)
    (xc, wc), (xd, wd), (xe, we) = _cols(5, 2.5, 2.5)
    resumen = [
        *cabecera("Resumen ejecutivo", "Ventas, margen, EBITDA y pedidos"),
        *segmentadores([seg_anio, seg_planta, seg_segmento]), *k,
        grafico("ventas_mes", "lineChart", xa, y1, wa, h1, "Ventas netas por mes frente al año anterior",
                mes, ["Ventas netas", "Ventas netas año anterior"]),
        grafico("ventas_pais", "clusteredBarChart", xb, y1, wb, h1, "Ventas netas por país",
                col("dim_cliente", "pais"), ["Ventas netas"], orden=_orden("Ventas netas")),
        grafico("ebitda_mes", "clusteredColumnChart", xc, y2, wc, h2, "EBITDA real y presupuesto por mes",
                mes, ["EBITDA real", "EBITDA presupuesto"]),
        grafico("ventas_planta", "clusteredBarChart", xd, y2, wd, h2, "Ventas netas por planta",
                col("dim_planta", "ciudad"), ["Ventas netas"]),
        grafico("margen_familia", "clusteredBarChart", xe, y2, we, h2, "Margen bruto % por familia",
                familia, ["Margen bruto %"], orden=_orden("Margen bruto %")),
    ]

    # Comercial
    k, y = _tarjetas("kpi", [_vs("Ventas netas"), _vs("Peso exportación"), "Concentración top 10",
                             "Book-to-bill"], 4)
    (y1, h1), (y2, h2) = _filas(y, 1, 1)
    (xa, wa), (xb, wb), (xc, wc) = _cols(1, 1, 1)
    comercial = [
        *cabecera("Comercial", "Clientes, mercados y cartera de pedidos"),
        *segmentadores([seg_anio, seg_segmento, seg_planta]), *k,
        grafico("ventas_pais", "clusteredBarChart", xa, y1, wa, h1, "Ventas netas por país",
                col("dim_cliente", "pais"), ["Ventas netas"], orden=_orden("Ventas netas")),
        grafico("ventas_familia", "clusteredBarChart", xb, y1, wb, h1, "Ventas netas por familia",
                familia, ["Ventas netas"], orden=_orden("Ventas netas")),
        grafico("pedidos_ventas", "clusteredColumnChart", xc, y1, wc, h1,
                "Pedidos y ventas por mes", mes, ["Entrada de pedidos", "Ventas netas"]),
        tabla("clientes", X0, y2, ANCHO_C, h2, "Clientes",
              [col("dim_cliente", "nombre"), col("dim_cliente", "segmento")],
              ["Ventas netas", "Margen bruto %", "Entrada de pedidos", "Variación ventas %"],
              orden=_orden("Ventas netas")),
    ]

    # Finanzas
    k, y = _tarjetas("kpi", [_vs("Ingresos real"), _vs("EBITDA real"), "EBITDA presupuesto",
                             "Desviación EBITDA", "Desviación EBITDA %"], 5)
    (y1, h1), (y2, h2) = _filas(y, 1, 1)
    (xa, wa), (xb, wb) = _cols(1, 1)
    finanzas = [
        *cabecera("Finanzas", "Resultado real contra presupuesto"),
        *segmentadores([seg_anio, ("seg_centro", "dim_centro_coste", "descripcion", "Centro de coste")]), *k,
        grafico("ebitda_mes", "clusteredColumnChart", xa, y1, wa, h1, "EBITDA real y presupuesto por mes",
                mes, ["EBITDA real", "EBITDA presupuesto"]),
        grafico("desv_mes", "clusteredColumnChart", xb, y1, wb, h1, "Desviación del EBITDA por mes",
                mes, ["Desviación EBITDA"]),
        visual("pyg", "pivotTable", X0, y2, ANCHO_C, h2,
               {"Rows": {"projections": [col("dim_cuenta", "grupo"), col("dim_cuenta", "descripcion")]},
                "Values": {"projections": [med("Importe real"), med("Importe presupuesto"),
                                           med("Desviación favorable")]}},
               "Cuenta de resultados: real, presupuesto y desviación favorable"),
    ]

    # Costes y producción
    k, y = _tarjetas("kpi", [_vs("Unidades producidas"), _vs("Tasa de rechazo %"), "Coste por pieza real",
                             "Desviación coste %", _vs("Margen de contribución %")], 5)
    (y1, h1), (y2, h2) = _filas(y, 1, 1)
    (xa, wa), (xb, wb) = _cols(1, 1)
    (xc, wc), (xd, wd) = _cols(7.6, 2.4)
    costes = [
        *cabecera("Costes y producción", "Coste por pieza, rechazo y margen de contribución"),
        *segmentadores([seg_anio, seg_planta, ("seg_familia", "dim_articulo", "familia", "Familia")]), *k,
        grafico("coste_mes", "clusteredColumnChart", xa, y1, wa, h1,
                "Coste real y estándar de producción por mes", mes,
                ["Coste real producción", "Coste estándar producción"]),
        grafico("coste_componente", "columnChart", xb, y1, wb, h1,
                "Coste real por componente y planta", col("dim_planta", "ciudad"),
                ["Coste real materia prima", "Coste real mano de obra", "Coste real energía",
                 "Coste real amortización"]),
        tabla("coste_familia", xc, y2, wc, h2, "Coste por pieza y margen por familia",
              [familia], ["Unidades buenas", "Coste por pieza estándar", "Coste por pieza real",
                          "Desviación coste %", "Tasa de rechazo %", "Margen de contribución %"],
              orden=_orden("Unidades buenas")),
        grafico("contribucion_familia", "clusteredBarChart", xd, y2, wd, h2,
                "Margen de contribución % por familia", familia,
                ["Margen de contribución %"], orden=_orden("Margen de contribución %")),
    ]

    # Calidad y reclamaciones
    k, y = _tarjetas("kpi", [_vs("PPM de cliente"), _vs("Reclamaciones"), "Reclamaciones abiertas",
                             _vs("Coste de no calidad"), _vs("Coste de no calidad %")], 5)
    (y1, h1), (y2, h2) = _filas(y, 1, 1)
    (xa, wa), (xb, wb) = _cols(1, 1)
    (xc, wc), (xd, wd) = _cols(3, 7)
    no_calidad = [
        *cabecera("Calidad y reclamaciones", "PPM de cliente y coste de no calidad"),
        *segmentadores([seg_anio, seg_planta, ("seg_familia", "dim_articulo", "familia", "Familia")]), *k,
        grafico("ppm_mes", "lineChart", xa, y1, wa, h1, "PPM de cliente por mes",
                mes, ["PPM de cliente"]),
        grafico("coste_mes", "columnChart", xb, y1, wb, h1, "Coste de no calidad por mes",
                mes, ["Coste de chatarra", "Coste de retrabajo", "Coste de reclamaciones"]),
        grafico("coste_defecto", "clusteredBarChart", xc, y2, wc, h2, "Coste de no calidad por defecto",
                col("dim_defecto", "defecto"), ["Coste de no calidad"], orden=_orden("Coste de no calidad")),
        tabla("clientes", xd, y2, wd, h2, "Calidad y margen por cliente",
              [col("dim_cliente", "nombre")],
              ["Ventas netas", "Margen bruto %", "PPM de cliente", "Reclamaciones",
               "Coste de reclamaciones", "Coste de no calidad", "Coste de no calidad %"],
              orden=_orden("Coste de no calidad")),
    ]

    # Calidad del dato
    k, y = _tarjetas("kpi", ["Reglas evaluadas", "Reglas con incidencias", "Filas afectadas",
                             "Filas en cuarentena"], 4)
    (xa, wa), (xb, wb) = _cols(1, 2)
    calidad = [
        *cabecera("Calidad del dato", "Reglas de silver y filas en cuarentena"),
        *segmentadores([("seg_lote", "fact_calidad_dato", "fecha_lote", "Día de carga"),
                       ("seg_tabla", "fact_calidad_dato", "tabla", "Tabla")]), *k,
        grafico("por_tabla", "clusteredBarChart", xa, y, wa, Y_FIN - y, "Filas afectadas por tabla",
                col("fact_calidad_dato", "tabla"), ["Filas afectadas"], orden=_orden("Filas afectadas")),
        tabla("reglas", xb, y, wb, Y_FIN - y, "Reglas y acción aplicada",
              [col("fact_calidad_dato", "tabla"), col("fact_calidad_dato", "regla"),
               col("fact_calidad_dato", "accion")], ["Filas afectadas"], orden=_orden("Filas afectadas")),
    ]

    # Control del modelo
    (y1, h1), (y2, h2) = _filas(Y0, 1, 2)
    (xa, wa), (xb, wb) = _cols(1, 1)
    control = [
        *cabecera("Control del modelo", "Comprobaciones: las diferencias deben ser cero"),
        tabla("kpi_anuales", X0, y1, ANCHO_C, h1, "Indicadores por año", [col("dim_fecha", "anio")],
              ["Ventas netas", "Margen bruto %", "Margen de contribución %", "Peso exportación",
               "Entrada de pedidos", "Book-to-bill", "EBITDA real", "EBITDA % real",
               "Desviación EBITDA %", "Tasa de rechazo %", "Desviación coste %",
               "PPM de cliente", "Coste de no calidad %", "Diferencia chatarra - rechazo"]),
        tabla("control_mensual", xa, y2, wa, h2, "Conciliación mensual contabilidad y ventas",
              [col("dim_fecha", "anio"), col("dim_fecha", "mes")],
              ["Ventas netas", "Ingresos real", "Diferencia contabilidad - ventas"]),
        tabla("control_coste", xb, y2, wb, h2,
              "Conciliación mensual coste de producción y contabilidad",
              [col("dim_fecha", "anio"), col("dim_fecha", "mes")],
              ["Coste real producción", "Coste producción contabilidad",
               "Diferencia coste producción - contabilidad"]),
    ]
    return [("resumen", "Resumen ejecutivo", resumen), ("comercial", "Comercial", comercial),
            ("finanzas", "Finanzas", finanzas), ("costes", "Costes y producción", costes),
            ("no_calidad", "Calidad y reclamaciones", no_calidad),
            ("calidad", "Calidad del dato", calidad),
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
                {"name": LOGO, "path": LOGO, "type": "Image"}]}],
        "settings": {"useEnhancedTooltips": False},
        "linguisticSchemaSyncVersion": 2})
    recursos = informe / "StaticResources" / "RegisteredResources"
    _escribe(recursos / "IAC_theme.json", tema())
    recursos.mkdir(parents=True, exist_ok=True)
    (recursos / LOGO).write_text(logo_svg(), encoding="utf-8", newline="\n")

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
