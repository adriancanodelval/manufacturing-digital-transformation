"""Genera el proyecto de Power BI (PBIP con modelo en TMDL) de `sm_iac_ventas_finanzas`.

Uso:
    python3 fabric/semantic-model/generar_proyecto.py --salida CARPETA \
        --ruta-datos "https://raw.githubusercontent.com/<usuario>/<repo>/<rama>/powerbi/datos" \
        [--gold-parquet RUTA/gold.db]

- Crea CARPETA/IAC.pbip, IAC.SemanticModel y IAC.Report.
- Con --gold-parquet, además exporta las tablas gold a CSV en CARPETA/datos.
- Las tablas se leen de CSV con un parámetro `RutaDatos`: la URL de la carpeta
  `powerbi/datos` del repositorio en GitHub (repositorio público, sin credenciales).

El diseño está en docs/04-modelo-semantico/modelo-semantico.md.
"""
from __future__ import annotations

import argparse
import json
import uuid
from pathlib import Path

import pandas as pd

from informe_iac import (AZUL_NOCHE, ROJO, ROJO_CLARO, SUAVE_CLARO, VERDE, VERDE_CLARO,
                         escribe_informe)

TABLAS = ["dim_fecha", "dim_cliente", "dim_articulo", "dim_planta", "dim_cuenta",
          "dim_centro_coste", "dim_defecto", "dim_proveedor", "dim_material", "fact_ventas", "fact_ventas_costes", "fact_pedidos",
          "fact_prevision_demanda",
          "fact_contabilidad",
          "fact_presupuesto", "fact_produccion", "fact_no_conformidades",
          "fact_reclamaciones", "fact_compras", "fact_calidad_dato",
          "seguridad_cliente", "seguridad_planta"]
# Tablas que se cargan de un CSV compartido, con solo una parte de sus columnas.
# Los costes y el margen de cada venta van en su propia tabla: así un rol puede verla
# vacía entera. Si se vetaran como columnas, las medidas de margen darían error.
COSTES_VENTA = ["coste_estandar", "margen_bruto", "coste_variable"]
ORIGEN = {"fact_ventas_costes": "fact_ventas"}
COLUMNAS = {
    "fact_ventas": lambda cols: [c for c in cols if c not in COSTES_VENTA],
    "fact_ventas_costes": lambda cols: ["fecha_factura", "cliente_sk", "articulo_sk", "planta_id",
                                        *COSTES_VENTA],
}
# Tablas que solo usan los roles de seguridad: no se enseñan en el informe.
TABLAS_OCULTAS = {"seguridad_cliente", "seguridad_planta"}

# Columnas que siempre son texto, aunque parezcan números (700, CC01...).
TEXTO = {"cuenta", "centro_coste_id", "planta_id", "cliente_id", "articulo_id",
         "pedido_id", "factura_id", "cliente_sk", "articulo_sk", "lote", "fecha_lote",
         "usuario", "nc_id", "reclamacion_id", "defecto_id",
         "compra_id", "proveedor_id", "material_id"}
ENTERAS = {"anio", "mes", "trimestre", "semana_iso", "dia_semana", "es_laborable",
           "linea", "cantidad", "es_exportacion", "is_current", "signo",
           "condiciones_pago_dias", "es_postventa", "unidades_producidas",
           "unidades_rechazadas", "unidades_buenas", "orden_grupo",
           "linea_pedido", "unidades_afectadas", "unidades_chatarra", "unidades_reclamadas",
           "unidades_defectuosas", "es_futura", "meses_antelacion", "plazo_dias", "a_tiempo"}
# Columnas que no se enseñan: claves técnicas e importes que se usan vía medidas.
OCULTAS = {
    "dim_cliente": {"cliente_sk", "effective_from", "effective_to", "is_current"},
    "dim_articulo": {"articulo_sk", "effective_from", "effective_to", "is_current"},
    "fact_ventas": {"cliente_sk", "articulo_sk", "importe_neto", "precio_unitario",
                    "descuento_pct", "cantidad"},
    "fact_ventas_costes": {"fecha_factura", "cliente_sk", "articulo_sk", "planta_id",
                           *COSTES_VENTA},
    "fact_pedidos": {"cliente_sk", "articulo_sk", "importe_bruto", "importe_neto_estimado",
                     "precio_unitario", "descuento_pct", "cantidad"},
    "fact_prevision_demanda": {"periodo", "cliente_sk", "articulo_sk", "unidades_prevision", "importe_prevision",
                               "unidades_cartera", "importe_cartera", "unidades_real", "importe_real",
                               "unidades_anio_anterior", "importe_anio_anterior"},
    "fact_contabilidad": {"periodo", "importe_debe", "importe_haber", "importe_resultado",
                          "anio", "mes", "fecha"},
    "fact_presupuesto": {"periodo", "importe_presupuesto", "anio", "mes"},
    "fact_calidad_dato": {"lote", "filas_revisadas", "filas_afectadas", "pct_afectado"},
    "fact_produccion": {"anio", "mes", "periodo", "articulo_sk", "unidades_producidas",
                        "unidades_rechazadas", "unidades_buenas", "estandar_materia_prima",
                        "estandar_mano_obra", "estandar_energia", "estandar_amortizacion",
                        "coste_estandar", "real_materia_prima", "real_mano_obra", "real_energia",
                        "real_amortizacion", "coste_real"},
    "dim_defecto": {"defecto_id"},
    "fact_no_conformidades": {"cliente_sk", "articulo_sk", "defecto_id", "unidades_afectadas",
                              "unidades_chatarra", "coste_chatarra", "coste_retrabajo"},
    "fact_reclamaciones": {"cliente_sk", "articulo_sk", "defecto_id", "unidades_reclamadas",
                           "unidades_defectuosas", "coste_reposicion", "coste_logistica",
                           "cargo_cliente", "coste_reclamacion"},
    "dim_proveedor": {"proveedor_id"},
    "dim_material": {"material_id"},
    "fact_compras": {"proveedor_id", "material_id", "cantidad_kg", "precio_kg", "precio_estandar",
                     "importe", "importe_estandar", "plazo_dias", "a_tiempo"},
}


def tipo(tabla: str, col: str, serie: pd.Series) -> str:
    if col in TEXTO:
        return "text"
    if col in ENTERAS:
        return "int"
    if col == "fecha" or (col.startswith("fecha_") and col != "fecha_lote") or col in {"periodo", "effective_from", "effective_to"}:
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
    origen = ORIGEN.get(nombre, nombre)
    elegidas = COLUMNAS[nombre](list(df.columns)) if nombre in COLUMNAS else None
    if elegidas:
        df = df[elegidas]
    cols = {c: tipo(nombre, c, df[c]) for c in df.columns}
    ocultas = OCULTAS.get(nombre, set())
    out = [f"table {nombre}"]
    if nombre in TABLAS_OCULTAS:
        out.append("\tisHidden")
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
        if nombre == "dim_fecha" and c == "nombre_mes":
            out.append("\t\tsortByColumn: mes")
        if nombre == "dim_cuenta" and c == "grupo":
            out.append("\t\tsortByColumn: orden_grupo")
        if nombre == "dim_cuenta" and c == "orden_grupo":
            out.append("\t\tisHidden")
        out.append(f"\t\tlineageTag: {uid(f'col/{nombre}/{c}')}")
        out.append("\t\tsummarizeBy: none")
        out.append(f"\t\tsourceColumn: {c}\n")
    if nombre == "dim_fecha":
        # Nombre corto para los ejes. Es una columna calculada: no está en el CSV.
        out += ["\tcolumn mes_corto = LEFT ( dim_fecha[nombre_mes], 3 )", "\t\tdataType: string",
                f"\t\tlineageTag: {uid('col/dim_fecha/mes_corto')}", "\t\tsummarizeBy: none",
                "\t\tsortByColumn: mes\n",
                # Mes con año, para ejes que cruzan de un año a otro.
                "\tcolumn mes_anio = LEFT ( dim_fecha[nombre_mes], 3 ) & \" \" & RIGHT ( dim_fecha[anio], 2 )",
                "\t\tdataType: string", f"\t\tlineageTag: {uid('col/dim_fecha/mes_anio')}",
                "\t\tsummarizeBy: none", "\t\tsortByColumn: orden_mes\n",
                "\tcolumn orden_mes = dim_fecha[anio] * 100 + dim_fecha[mes]", "\t\tdataType: int64",
                "\t\tisHidden", "\t\tformatString: 0", f"\t\tlineageTag: {uid('col/dim_fecha/orden_mes')}",
                "\t\tsummarizeBy: none\n",
                # 1 hasta el final del último mes con ventas. Se calcula al cargar los datos,
                # así que vale lo mismo para todos los roles.
                "\tcolumn es_cerrado = IF ( dim_fecha[fecha] <= EOMONTH ( MAX ( fact_ventas[fecha_factura] ), 0 ), 1, 0 )",
                "\t\tdataType: int64", "\t\tisHidden", "\t\tformatString: 0",
                f"\t\tlineageTag: {uid('col/dim_fecha/es_cerrado')}", "\t\tsummarizeBy: none\n"]
    paso, seleccion = "Encabezados", []
    if elegidas:
        paso = "Columnas"
        lista = ", ".join(f'"{c}"' for c in elegidas)
        seleccion = [f"\t\t\t\t    Columnas = Table.SelectColumns(Encabezados, {{{lista}}}),"]
    tipos_m = ", ".join(f'{{"{c}", {M_TIPO[t]}}}' for c, t in cols.items())
    out += [
        f"\tpartition {nombre} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        f'\t\t\t\t    Origen = Csv.Document(Web.Contents(RutaDatos, [RelativePath = "{origen}.csv"]), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        "\t\t\t\t    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars=true]),",
        *seleccion,
        f'\t\t\t\t    Tipos = Table.TransformColumnTypes({paso}, {{{tipos_m}}}, "en-US")',
        "\t\t\t\tin",
        "\t\t\t\t    Tipos\n",
    ]
    return "\n".join(out)


def ultima_carga(expresion: str) -> str:
    """Cada carga revisa todos los datos: se cuenta solo la última de las elegidas."""
    return ("VAR ultima = MAX ( fact_calidad_dato[fecha_lote] )\n"
            f"\t\t\tRETURN CALCULATE ( {expresion}, fact_calidad_dato[fecha_lote] = ultima )")


def futura(columna: str) -> str:
    """Suma de una columna de la previsión, solo en los meses futuros."""
    return (f"CALCULATE ( SUM ( fact_prevision_demanda[{columna}] ), "
            "KEEPFILTERS ( fact_prevision_demanda[es_futura] = 1 ) )")


def error_prevision(columna: str) -> str:
    """Error absoluto por familia y mes, sobre la demanda real (WAPE), en los meses ya cerrados."""
    return ("DIVIDE (\n\t\t\t\tSUMX (\n"
            "\t\t\t\t\tSUMMARIZE (\n"
            "\t\t\t\t\t\tCALCULATETABLE ( fact_prevision_demanda, KEEPFILTERS ( fact_prevision_demanda[es_futura] = 0 ) ),\n"
            "\t\t\t\t\t\tdim_articulo[familia], fact_prevision_demanda[periodo]\n\t\t\t\t\t),\n"
            f"\t\t\t\t\tABS ( CALCULATE ( SUM ( fact_prevision_demanda[{columna}] ) ) - [Demanda real] )\n"
            "\t\t\t\t),\n\t\t\t\t[Demanda real]\n\t\t\t)")


# ALL respeta la seguridad por filas: si el rol no ve la tabla, está vacía.
VE_COSTES = "NOT ISEMPTY ( ALL ( fact_ventas_costes ) )"

# Con un año a medias, se compara solo con los mismos meses del año anterior.
MISMOS_MESES = ("SAMEPERIODLASTYEAR ( CALCULATETABLE ( VALUES ( dim_fecha[fecha] ), "
                "dim_fecha[es_cerrado] = 1 ) )")

# Margen bruto por debajo del cual se revisan los precios de un cliente (página Conclusiones).
MARGEN_MINIMO = 0.24


def clientes_margen_bajo(expresion: str) -> str:
    """Suma la expresión solo en los clientes que no llegan al margen mínimo."""
    return (f"IF (\n\t\t\t\t{VE_COSTES},\n\t\t\t\tSUMX (\n"
            "\t\t\t\t\tFILTER (\n\t\t\t\t\t\tVALUES ( dim_cliente[cliente_id] ),\n"
            f"\t\t\t\t\t\t[Ventas netas] > 0 && [Margen bruto %] < {MARGEN_MINIMO}\n\t\t\t\t\t),\n"
            f"\t\t\t\t\t{expresion}\n\t\t\t\t)\n\t\t\t)")


# (nombre, DAX, formato, carpeta)
MEDIDAS = [
    ("Ventas netas", "SUM ( fact_ventas[importe_neto] )", "#,0", "Ventas"),
    ("Coste estándar", "SUM ( fact_ventas_costes[coste_estandar] )", "#,0", "Ventas"),
    # Sin permiso para ver los costes, el margen queda vacío: restar un coste vacío
    # daría un margen igual a las ventas.
    ("Margen bruto", f"IF ( {VE_COSTES}, [Ventas netas] - [Coste estándar] )", "#,0", "Ventas"),
    ("Margen bruto %", "DIVIDE ( [Margen bruto], [Ventas netas] )", "0.0%", "Ventas"),
    ("Ventas exportación", "CALCULATE ( [Ventas netas], dim_cliente[es_exportacion] = 1 )", "#,0", "Ventas"),
    ("Peso exportación", "DIVIDE ( [Ventas exportación], [Ventas netas] )", "0.0%", "Ventas"),
    ("Ventas top 10 clientes",
     "SUMX (\n\t\t\t\tTOPN ( 10, VALUES ( dim_cliente[cliente_id] ), [Ventas netas] ),\n\t\t\t\t[Ventas netas]\n\t\t\t)",
     "#,0", "Ventas"),
    ("Concentración top 10", "DIVIDE ( [Ventas top 10 clientes], [Ventas netas] )", "0.0%", "Ventas"),
    ("Ventas netas YTD", "TOTALYTD ( [Ventas netas], dim_fecha[fecha] )", "#,0", "Tiempo"),
    ("Ventas netas año anterior",
     f"CALCULATE ( [Ventas netas], {MISMOS_MESES} )", "#,0", "Tiempo"),
    ("Variación ventas %",
     "IF ( HASONEVALUE ( dim_fecha[anio] ),\n"
     "\t\t\t\tDIVIDE ( [Ventas netas] - [Ventas netas año anterior], [Ventas netas año anterior] ) )",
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
    ("Desviación EBITDA %", "DIVIDE ( [Desviación EBITDA], ABS ( [EBITDA presupuesto] ) )", "0.0%", "Finanzas"),
    ("Desviación favorable",
     "SUMX (\n\t\t\t\tVALUES ( dim_cuenta[cuenta] ),\n\t\t\t\tVAR signo = CALCULATE ( MAX ( dim_cuenta[signo] ) )\n"
     "\t\t\t\tVAR real  = signo * CALCULATE ( SUM ( fact_contabilidad[importe_resultado] ) )\n"
     "\t\t\t\tVAR ppto  = CALCULATE ( SUM ( fact_presupuesto[importe_presupuesto] ) )\n"
     "\t\t\t\tRETURN signo * ( real - ppto )\n\t\t\t)", "#,0", "Finanzas"),
    ("Importe real",
     "IF (\n\t\t\t\tISINSCOPE ( dim_cuenta[grupo] ),\n\t\t\t\tSUMX (\n\t\t\t\t\tVALUES ( dim_cuenta[cuenta] ),\n"
     "\t\t\t\t\tCALCULATE ( MAX ( dim_cuenta[signo] ) * SUM ( fact_contabilidad[importe_resultado] ) )\n\t\t\t\t)\n\t\t\t)",
     "#,0", "Finanzas"),
    ("Importe presupuesto",
     "IF ( ISINSCOPE ( dim_cuenta[grupo] ), SUM ( fact_presupuesto[importe_presupuesto] ) )", "#,0", "Finanzas"),
    ("Reglas evaluadas", ultima_carga("COUNTROWS ( fact_calidad_dato )"), "0", "Calidad del dato"),
    ("Reglas con incidencias",
     ultima_carga("COUNTROWS ( FILTER ( fact_calidad_dato, fact_calidad_dato[filas_afectadas] > 0 ) )"), "0", "Calidad del dato"),
    ("Filas afectadas", ultima_carga("SUM ( fact_calidad_dato[filas_afectadas] )"), "#,0", "Calidad del dato"),
    ("Filas en cuarentena",
     ultima_carga('SUM ( fact_calidad_dato[filas_afectadas] ), '
                  'CONTAINSSTRING ( fact_calidad_dato[accion], "cuarentena" )'),
     "#,0", "Calidad del dato"),
    ("Diferencia contabilidad - ventas", "[Ingresos real] - [Ventas netas]", "#,0.00", "Control"),
    # Margen de contribución: ventas menos el coste variable del escandallo.
    ("Coste variable", "SUM ( fact_ventas_costes[coste_variable] )", "#,0", "Ventas"),
    ("Margen de contribución", f"IF ( {VE_COSTES}, [Ventas netas] - [Coste variable] )", "#,0", "Ventas"),
    ("Margen de contribución %", "DIVIDE ( [Margen de contribución], [Ventas netas] )", "0.0%", "Ventas"),
    # Producción y coste por pieza.
    ("Unidades producidas", "SUM ( fact_produccion[unidades_producidas] )", "#,0", "Costes"),
    ("Unidades rechazadas", "SUM ( fact_produccion[unidades_rechazadas] )", "#,0", "Costes"),
    ("Unidades buenas", "SUM ( fact_produccion[unidades_buenas] )", "#,0", "Costes"),
    ("Tasa de rechazo %", "DIVIDE ( [Unidades rechazadas], [Unidades producidas] )", "0.00%", "Costes"),
    ("Coste estándar producción", "SUM ( fact_produccion[coste_estandar] )", "#,0", "Costes"),
    ("Coste real producción", "SUM ( fact_produccion[coste_real] )", "#,0", "Costes"),
    ("Coste real materia prima", "SUM ( fact_produccion[real_materia_prima] )", "#,0", "Costes"),
    ("Coste real mano de obra", "SUM ( fact_produccion[real_mano_obra] )", "#,0", "Costes"),
    ("Coste real energía", "SUM ( fact_produccion[real_energia] )", "#,0", "Costes"),
    ("Coste real amortización", "SUM ( fact_produccion[real_amortizacion] )", "#,0", "Costes"),
    ("Coste por pieza estándar", "DIVIDE ( [Coste estándar producción], [Unidades buenas] )", "#,0.00", "Costes"),
    ("Coste por pieza real", "DIVIDE ( [Coste real producción], [Unidades buenas] )", "#,0.00", "Costes"),
    ("Desviación coste producción", "[Coste real producción] - [Coste estándar producción]", "#,0", "Costes"),
    ("Desviación coste %",
     "DIVIDE ( [Desviación coste producción], [Coste estándar producción] )", "0.0%", "Costes"),
    # Conciliación: el coste real repartido debe sumar lo mismo que la contabilidad.
    ("Coste producción contabilidad",
     '-CALCULATE (\n\t\t\t\tSUM ( fact_contabilidad[importe_resultado] ),\n'
     '\t\t\t\tdim_cuenta[cuenta] IN { "600", "640", "642", "628", "681" },\n'
     '\t\t\t\tLEN ( fact_contabilidad[planta_id] ) > 0\n\t\t\t)', "#,0", "Control"),
    ("Diferencia coste producción - contabilidad",
     "[Coste real producción] - [Coste producción contabilidad]", "#,0.00", "Control"),
    # Calidad (QMS). El PPM cuenta piezas entregadas en facturas: los abonos no restan.
    # Sumar 0 hace que un mes con entregas y sin reclamaciones dé 0 y no vacío. Si el
    # rol del usuario no ve ninguna reclamación, vacío: un 0 parecería un buen dato.
    ("Piezas entregadas",
     'CALCULATE ( SUM ( fact_ventas[cantidad] ), fact_ventas[tipo_doc] = "FACTURA" )', "#,0", "Calidad"),
    ("Piezas defectuosas cliente", "SUM ( fact_reclamaciones[unidades_defectuosas] )", "#,0", "Calidad"),
    ("PPM de cliente",
     "IF (\n\t\t\t\tNOT ISEMPTY ( ALL ( fact_reclamaciones ) ),\n"
     "\t\t\t\tDIVIDE ( [Piezas defectuosas cliente] + 0, [Piezas entregadas] ) * 1000000\n\t\t\t)",
     "#,0", "Calidad"),
    ("Reclamaciones", "COUNTROWS ( fact_reclamaciones )", "#,0", "Calidad"),
    ("Reclamaciones abiertas",
     "IF (\n\t\t\t\tNOT ISEMPTY ( ALL ( fact_reclamaciones ) ),\n"
     '\t\t\t\tCALCULATE ( [Reclamaciones], fact_reclamaciones[estado] = "ABIERTA" ) + 0\n\t\t\t)',
     "#,0", "Calidad"),
    ("No conformidades", "COUNTROWS ( fact_no_conformidades )", "#,0", "Calidad"),
    ("Coste de chatarra", "SUM ( fact_no_conformidades[coste_chatarra] )", "#,0", "Calidad"),
    ("Coste de retrabajo", "SUM ( fact_no_conformidades[coste_retrabajo] )", "#,0", "Calidad"),
    ("Coste de reclamaciones", "SUM ( fact_reclamaciones[coste_reclamacion] )", "#,0", "Calidad"),
    ("Coste de no calidad",
     "[Coste de chatarra] + [Coste de retrabajo] + [Coste de reclamaciones]", "#,0", "Calidad"),
    ("Coste de no calidad %", "DIVIDE ( [Coste de no calidad], [Ventas netas] )", "0.00%", "Calidad"),
    # Conciliación: la chatarra del QMS son las piezas rechazadas en producción.
    ("Diferencia chatarra - rechazo",
     "SUM ( fact_no_conformidades[unidades_chatarra] ) - [Unidades rechazadas]", "#,0", "Control"),
    # Previsión de demanda. La tabla trae 12 meses pasados, previstos con 3 meses de
    # antelación para medir el error, y los 6 futuros. Real y previsión, en piezas.
    ("Demanda prevista", "SUM ( fact_prevision_demanda[unidades_prevision] )", "#,0", "Previsión"),
    ("Demanda real", "SUM ( fact_prevision_demanda[unidades_real] )", "#,0", "Previsión"),
    ("Piezas previstas 6 meses", futura("unidades_prevision"), "#,0", "Previsión"),
    ("Importe previsto 6 meses", futura("importe_prevision"), "#,0", "Previsión"),
    ("Importe en cartera 6 meses", futura("importe_cartera"), "#,0", "Previsión"),
    ("Importe por pedir 6 meses", "[Importe previsto 6 meses] - [Importe en cartera 6 meses]", "#,0", "Previsión"),
    ("Cartera sobre previsión %", "DIVIDE ( [Importe en cartera 6 meses], [Importe previsto 6 meses] )",
     "0.0%", "Previsión"),
    ("Importe mismos meses año anterior", futura("importe_anio_anterior"), "#,0", "Previsión"),
    ("Variación prevista %",
     "DIVIDE ( [Importe previsto 6 meses] - [Importe mismos meses año anterior], [Importe mismos meses año anterior] )",
     "0.0%", "Previsión"),
    ("Error de previsión %", error_prevision("unidades_prevision"), "0.0%", "Previsión"),
    ("Error repitiendo el año anterior %", error_prevision("unidades_anio_anterior"), "0.0%", "Previsión"),
    # Positivo: se previó de más. Negativo: se quedó corta.
    ("Sesgo de previsión %",
     "VAR previsto = CALCULATE ( [Demanda prevista], KEEPFILTERS ( fact_prevision_demanda[es_futura] = 0 ) )\n"
     "\t\t\tRETURN DIVIDE ( previsto - [Demanda real], [Demanda real] )", "0.0%", "Previsión"),
    ("Real frente a lo previsto %",
     "VAR previsto = CALCULATE ( SUM ( fact_prevision_demanda[importe_prevision] ), "
     "KEEPFILTERS ( fact_prevision_demanda[es_futura] = 0 ) )\n"
     "\t\t\tRETURN DIVIDE ( SUM ( fact_prevision_demanda[importe_real] ) - previsto, previsto )",
     "0.0%", "Previsión"),
]

# Comparación con el año anterior: (medida, forma). "pct" = variación en %,
# "pp" = diferencia en puntos porcentuales (para medidas que ya son un %).
COMPARATIVAS = [
    ("Ventas netas", "pct"), ("EBITDA real", "pct"), ("Ingresos real", "pct"),
    ("Entrada de pedidos", "pct"), ("Unidades producidas", "pct"),
    ("Margen bruto %", "pp"), ("EBITDA % real", "pp"), ("Peso exportación", "pp"),
    ("Margen de contribución %", "pp"), ("Tasa de rechazo %", "pp"),
    ("PPM de cliente", "pct"), ("Reclamaciones", "pct"),
    ("Coste de no calidad", "pct"), ("Coste de no calidad %", "pp"),
]
# En estas medidas, bajar es mejorar.
MENOS_ES_MEJOR = {"Tasa de rechazo %", "PPM de cliente", "Reclamaciones", "Coste de no calidad",
                  "Coste de no calidad %"}
# Porcentajes pequeños: la variación necesita dos decimales.
DOS_DECIMALES = {"Tasa de rechazo %", "Coste de no calidad %"}


# El año anterior cuenta si tuvo ventas. Diciembre de 2023 solo tiene pedidos
# sueltos: compararlo con 2024 daría variaciones sin sentido.
# Además solo se compara dentro de un año: sin filtro de año, SAMEPERIODLASTYEAR
# compararía tres años con otros tres.
HAY_ANIO_ANTERIOR = "HASONEVALUE ( dim_fecha[anio] ) && NOT ISBLANK ( [Ventas netas año anterior] )"


def medidas_comparativas() -> list[tuple[str, str, str, str]]:
    """Por cada medida: valor del año anterior, variación y texto para la tarjeta.

    El texto solo compara cuando hay un año elegido. Así una tarjeta sin filtro
    de año no compara tres años con otros tres.
    """
    out = []
    for m, forma in COMPARATIVAS:
        base = m.removesuffix(" %")
        if not base.startswith(("EBITDA", "PPM")):
            base = base[0].lower() + base[1:]
        anterior, var = f"{m} año anterior", f"Variación {base} {'%' if forma == 'pct' else 'pp'}"
        if m == "Ventas netas":
            var = "Variación ventas %"  # ya existía con este nombre
        else:
            fmt_ant = next(f for n, _, f, _ in MEDIDAS if n == m)
            out.append((anterior, f"CALCULATE ( [{m}], {MISMOS_MESES} )",
                        fmt_ant, "Tiempo"))
            if forma == "pct":
                out.append((var, f"IF ( {HAY_ANIO_ANTERIOR}, DIVIDE ( [{m}] - [{anterior}], ABS ( [{anterior}] ) ) )",
                            "0.0%", "Tiempo"))
            else:
                out.append((var, f"IF ( {HAY_ANIO_ANTERIOR} && NOT ISBLANK ( [{anterior}] ), ( [{m}] - [{anterior}] ) * 100 )",
                            "0.0", "Tiempo"))
        formato = '"▲ 0.0%;▼ 0.0%;0.0%"' if forma == "pct" else '"▲ 0.0;▼ 0.0;0.0"'
        if m in DOS_DECIMALES:
            formato = '"▲ 0.00;▼ 0.00;0.00"'
        # Texto y color parten del valor redondeado: 0,004 pp es "0,00" en gris, no una subida.
        redondeo = f"ROUND ( [{var}], {3 if forma == 'pct' else 2 if m in DOS_DECIMALES else 1} )"
        sufijo = '" vs año anterior"' if forma == "pct" else '" pp vs año anterior"'
        out.append((f"{m} vs año anterior",
                    "SWITCH (\n\t\t\t\tTRUE (),\n"
                    '\t\t\t\tNOT HASONEVALUE ( dim_fecha[anio] ), "Elige un año",\n'
                    f'\t\t\t\tISBLANK ( [Ventas netas año anterior] ) || ISBLANK ( [{anterior}] ), "Sin año anterior",\n'
                    f"\t\t\t\tFORMAT ( {redondeo}, {formato} ) & {sufijo}\n\t\t\t)",
                    "", "Tiempo"))
        # Color de esa línea sobre la banda oscura: verde si mejora, rojo si empeora.
        mejor = "<" if m in MENOS_ES_MEJOR else ">"
        out.append((f"Color {m} vs año anterior",
                    f"VAR v = {redondeo}\n\t\t\tRETURN SWITCH ( TRUE (), ISBLANK ( v ) || v = 0, \"{SUAVE_CLARO}\", "
                    f"v {mejor} 0, \"{VERDE_CLARO}\", \"{ROJO_CLARO}\" )", "", "Formato"))
    return out


MEDIDAS += medidas_comparativas()

# Conclusiones: por qué el EBITDA se aparta del presupuesto y cuánto vale cada decisión.
MEDIDAS += [
    # Presupuesto ajustado a las ventas reales. En Ingresos queda lo que se pierde por
    # vender menos; en cada grupo de gastos, lo gastado de más para esas ventas.
    # La suma es la desviación del EBITDA.
    ("Efecto en EBITDA",
     "VAR actividad =\n"
     "\t\t\t\tCALCULATE ( DIVIDE ( [Ingresos real], [Ingresos presupuesto] ), REMOVEFILTERS ( dim_cuenta ) )\n"
     "\t\t\tVAR ebitda_previsto = CALCULATE ( [EBITDA presupuesto], REMOVEFILTERS ( dim_cuenta ) )\n"
     "\t\t\tRETURN\n\t\t\t\tSUMX (\n\t\t\t\t\tVALUES ( dim_cuenta[grupo] ),\n\t\t\t\t\tSWITCH (\n"
     "\t\t\t\t\t\tdim_cuenta[grupo],\n"
     '\t\t\t\t\t\t"Ingresos", ( actividad - 1 ) * ebitda_previsto,\n'
     + "".join(f'\t\t\t\t\t\t"{g}",\n'
               "\t\t\t\t\t\t\tactividad * CALCULATE ( SUM ( fact_presupuesto[importe_presupuesto] ) )\n"
               "\t\t\t\t\t\t\t\t+ CALCULATE ( SUM ( fact_contabilidad[importe_resultado] ) )"
               + ("\n" if g == "Otros gastos" else ",\n")
               for g in ("Aprovisionamientos", "Personal", "Otros gastos"))
     + "\t\t\t\t\t)\n\t\t\t\t)", "#,0", "Conclusiones"),
    ("Coste estándar materia prima", "SUM ( fact_produccion[estandar_materia_prima] )", "#,0", "Costes"),
    ("Sobrecoste de materia prima",
     "[Coste real materia prima] - [Coste estándar materia prima]", "#,0", "Conclusiones"),
    ("Sobrecoste de materia prima %",
     "DIVIDE ( [Sobrecoste de materia prima], [Coste estándar materia prima] )", "0.0%", "Conclusiones"),
    ("Sobrecoste de materia prima año anterior",
     f"CALCULATE ( [Sobrecoste de materia prima], {MISMOS_MESES} )", "#,0", "Conclusiones"),
    # El sobrecoste de materia prima se reparte en precio (pagar más que el estándar por los
    # mismos kilos) y consumo (gastar más kilos de los que llevan las piezas buenas).
    ("Compras", "SUM ( fact_compras[importe] )", "#,0", "Compras"),
    ("Compras a precio estándar", "SUM ( fact_compras[importe_estandar] )", "#,0", "Compras"),
    ("Kilos comprados", "SUM ( fact_compras[cantidad_kg] )", "#,0", "Compras"),
    ("Precio medio de compra", "DIVIDE ( [Compras], [Kilos comprados] )", "#,0.000", "Compras"),
    ("Precio estándar de compra", "DIVIDE ( [Compras a precio estándar], [Kilos comprados] )", "#,0.000", "Compras"),
    ("Sobrecoste por precio", "[Compras] - [Compras a precio estándar]", "#,0", "Compras"),
    ("Sobrecoste por precio %", "DIVIDE ( [Sobrecoste por precio], [Compras a precio estándar] )", "0.0%", "Compras"),
    # El consumo solo tiene sentido para toda la empresa: el estándar de producción no se
    # conoce por proveedor ni por material, y el coste real se reparte entre las plantas.
    ("Sobrecoste por consumo",
     "IF (\n\t\t\t\tNOT ISEMPTY ( ALL ( fact_compras ) ) && NOT ISFILTERED ( dim_proveedor )\n"
     "\t\t\t\t\t&& NOT ISFILTERED ( dim_material ) && NOT ISFILTERED ( dim_planta ),\n"
     "\t\t\t\t[Compras a precio estándar] - [Coste estándar materia prima]\n\t\t\t)", "#,0", "Compras"),
    ("Entregas", "COUNTROWS ( fact_compras )", "#,0", "Compras"),
    ("Entregas a tiempo %", "DIVIDE ( SUM ( fact_compras[a_tiempo] ), [Entregas] )", "0.0%", "Compras"),
    ("Plazo de entrega", "AVERAGE ( fact_compras[plazo_dias] )", "0", "Compras"),
    ("Peso de los 3 mayores proveedores",
     "DIVIDE (\n\t\t\t\tSUMX ( TOPN ( 3, VALUES ( dim_proveedor[proveedor_id] ), [Compras] ), [Compras] ),\n"
     "\t\t\t\t[Compras]\n\t\t\t)", "0.0%", "Compras"),
    # Decisión 1: que la materia prima se desvíe solo lo que se desvió el año anterior.
    ("Ahorro en materia prima",
     f"VAR anterior = CALCULATE ( [Sobrecoste de materia prima %], {MISMOS_MESES} )\n"
     f"\t\t\tRETURN IF (\n\t\t\t\t{HAY_ANIO_ANTERIOR} && NOT ISBLANK ( anterior ),\n"
     "\t\t\t\tMAX ( 0, ( [Sobrecoste de materia prima %] - anterior ) * [Coste estándar materia prima] )\n\t\t\t)",
     "#,0", "Conclusiones"),
    # Decisión 2: que todas las plantas rechacen lo mismo que la mejor. La tasa se
    # compara por planta completa, porque cada una fabrica familias distintas.
    ("Ahorro en rechazo",
     "VAR mejor =\n\t\t\t\tMINX ( ALL ( dim_planta ), CALCULATE ( [Tasa de rechazo %], REMOVEFILTERS ( dim_articulo ) ) )\n"
     "\t\t\tRETURN\n\t\t\t\tSUMX (\n\t\t\t\t\tVALUES ( dim_planta[planta_id] ),\n"
     "\t\t\t\t\tVAR propia = CALCULATE ( [Tasa de rechazo %], REMOVEFILTERS ( dim_articulo ) )\n"
     "\t\t\t\t\tRETURN [Coste de chatarra] * ( 1 - DIVIDE ( mejor, propia ) )\n\t\t\t\t)",
     "#,0", "Conclusiones"),
    # Decisión 3: subir precios a los clientes que no llegan al margen mínimo.
    ("Ventas con margen bajo", clientes_margen_bajo("[Ventas netas]"), "#,0", "Conclusiones"),
    ("Mejora en precios",
     clientes_margen_bajo(f"DIVIDE ( [Coste estándar], 1 - {MARGEN_MINIMO} ) - [Ventas netas]"),
     "#,0", "Conclusiones"),
    ("Subida de precio necesaria %", "DIVIDE ( [Mejora en precios], [Ventas con margen bajo] )",
     "0.0%", "Conclusiones"),
    ("Mejora posible", "[Ahorro en materia prima] + [Ahorro en rechazo] + [Mejora en precios]",
     "#,0", "Conclusiones"),
]


def medidas_formato() -> list[tuple[str, str, str, str]]:
    """Medidas ocultas que solo dan color o estado a los visuales."""
    def color(medida, verde, rojo, neutro):
        return (f"VAR v = [{medida}]\n\t\t\tRETURN SWITCH ( TRUE (), ISBLANK ( v ) || v = 0, "
                f"\"{neutro}\", v > 0, \"{verde}\", \"{rojo}\" )")
    out = [(f"Color {m}", color(m, VERDE, ROJO, AZUL_NOCHE), "", "Formato")
           for m in ("Desviación EBITDA", "Desviación favorable", "Variación ventas %")]
    # Redondeadas como se ven: una variación de 0,0 % va en color neutro, no en rojo.
    out += [(f"Color {m}", color(m, VERDE, ROJO, AZUL_NOCHE).replace(f"[{m}]", f"ROUND ( [{m}], 3 )"), "", "Formato")
            for m in ("Variación prevista %", "Real frente a lo previsto %")]
    out.append(("Color Desviación EBITDA % en banda",
                color("Desviación EBITDA %", VERDE_CLARO, ROJO_CLARO, SUAVE_CLARO), "", "Formato"))
    out.append(("Previsto vs año anterior",
                'IF ( NOT ISBLANK ( [Variación prevista %] ), '
                'FORMAT ( ROUND ( [Variación prevista %], 3 ), "▲ 0.0%;▼ 0.0%;0.0%" ) & " vs año anterior" )',
                "", "Formato"))
    out.append(("Color Previsto vs año anterior",
                color("Variación prevista %", VERDE_CLARO, ROJO_CLARO, SUAVE_CLARO).replace(
                    "[Variación prevista %]", "ROUND ( [Variación prevista %], 3 )"), "", "Formato"))
    # Pagar por encima del estándar es malo: en rojo si es positivo.
    out.append(("Color Sobrecoste por precio", color("Sobrecoste por precio", ROJO, VERDE, AZUL_NOCHE), "", "Formato"))
    out.append(("Color Sobrecoste por precio en banda",
                color("Sobrecoste por precio", ROJO_CLARO, VERDE_CLARO, SUAVE_CLARO), "", "Formato"))
    # Conciliaciones: por debajo de 1 € o 1 pieza se considera cuadrado (redondeo).
    for m in ("Diferencia contabilidad - ventas", "Diferencia coste producción - contabilidad",
              "Diferencia chatarra - rechazo"):
        out.append((f"Estado {m}", f'IF ( ABS ( [{m}] ) < 1, "✔ Cuadra", "✖ Revisar" )', "", "Formato"))
        out.append((f"Color {m}",
                    f'IF ( ABS ( [{m}] ) < 1, "{VERDE_CLARO}", "{ROJO_CLARO}" )', "", "Formato"))
    return out


MEDIDAS += medidas_formato()

# Seguridad por filas. Ver docs/03-gobierno/seguridad-y-accesos.md.
# Dirección y Finanzas no llevan filtro. Los grupos de Entra se asignan a cada
# rol en el servicio de Power BI, no en estos ficheros.
FILTRO_CLIENTE = ("dim_cliente[cliente_id] IN CALCULATETABLE ( VALUES ( seguridad_cliente[cliente_id] ), "
                  "seguridad_cliente[usuario] = USERPRINCIPALNAME () )")
FILTRO_PLANTA = ("dim_planta[planta_id] IN CALCULATETABLE ( VALUES ( seguridad_planta[planta_id] ), "
                 "seguridad_planta[usuario] = USERPRINCIPALNAME () )")
ROLES = {
    "Direccion": {},
    "Finanzas": {},
    # Comercial: solo sus clientes; sin contabilidad, presupuesto, producción, calidad ni compras.
    # Tampoco ve costes, márgenes ni descuentos (fact_ventas_costes y COLUMNAS_VETADAS).
    "Comercial": {
        "dim_cliente": FILTRO_CLIENTE,
        "seguridad_cliente": "seguridad_cliente[usuario] = USERPRINCIPALNAME ()",
        "seguridad_planta": "FALSE ()",
        "fact_ventas_costes": "FALSE ()",
        "fact_contabilidad": "FALSE ()",
        "fact_presupuesto": "FALSE ()",
        "fact_produccion": "FALSE ()",
        "fact_no_conformidades": "FALSE ()",
        "fact_reclamaciones": "FALSE ()",
        "fact_compras": "FALSE ()",
        "dim_proveedor": "FALSE ()",
    },
    # Planta: producción, no conformidades y reclamaciones de su planta; sin ventas ni
    # finanzas. Ve los clientes porque cada fila de calidad cuelga de uno, pero no
    # sus condiciones comerciales. Tampoco ve el coste estándar del catálogo de
    # artículos (COLUMNAS_VETADAS) ni los precios que se pagan a los proveedores.
    "Planta": {
        "dim_planta": FILTRO_PLANTA,
        "seguridad_planta": "seguridad_planta[usuario] = USERPRINCIPALNAME ()",
        "seguridad_cliente": "FALSE ()",
        "fact_ventas": "FALSE ()",
        "fact_ventas_costes": "FALSE ()",
        "fact_pedidos": "FALSE ()",
        "fact_prevision_demanda": "FALSE ()",
        "fact_contabilidad": "FALSE ()",
        "fact_presupuesto": "FALSE ()",
        "fact_compras": "FALSE ()",
        "dim_proveedor": "FALSE ()",
    },
}

# Seguridad a nivel de objeto: columnas que un rol no puede ver ni consultar.
# Ninguna medida ni visual las usa: si alguna lo hiciera, daría error a ese rol.
COLUMNAS_VETADAS = {
    "Comercial": {
        "dim_cliente": ["descuento_pct"],
        "dim_articulo": ["coste_estandar"],
        "fact_ventas": ["descuento_pct"],
        "fact_pedidos": ["descuento_pct"],
    },
    "Planta": {
        "dim_cliente": ["condiciones_pago_dias", "descuento_pct"],
        "dim_articulo": ["coste_estandar"],
    },
}


def rol_tmdl(nombre: str, filtros: dict[str, str]) -> str:
    out = [f"role {nombre}", "\tmodelPermission: read\n"]
    vetadas = COLUMNAS_VETADAS.get(nombre, {})
    # Una tabla con filtro y columnas vetadas lleva las dos cosas en el mismo bloque.
    for tabla in [*filtros, *(t for t in vetadas if t not in filtros)]:
        filtro = f" = {filtros[tabla]}" if tabla in filtros else ""
        out.append(f"\ttablePermission {tabla}{filtro}\n")
        for c in vetadas.get(tabla, []):
            out.append(f"\t\tcolumnPermission {c}\n\t\t\tmetadataPermission: none\n")
    out.append(f"\tannotation PBI_Id = {uid('rol/' + nombre).replace('-', '')}\n")
    return "\n".join(out)


def tabla_medidas() -> str:
    out = ["table _Medidas", f"\tlineageTag: {uid('tabla/_Medidas')}\n"]
    for nombre, dax, fmt, carpeta in MEDIDAS:
        out.append(f"\tmeasure '{nombre}' =")
        out.append(f"\t\t\t{dax}")
        if fmt:
            out.append(f"\t\tformatString: {fmt}")
        if carpeta == "Formato":
            out.append("\t\tisHidden")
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
    ("fact_ventas_costes.fecha_factura", "dim_fecha.fecha", True),
    ("fact_ventas_costes.cliente_sk", "dim_cliente.cliente_sk", True),
    ("fact_ventas_costes.articulo_sk", "dim_articulo.articulo_sk", True),
    ("fact_ventas_costes.planta_id", "dim_planta.planta_id", True),
    ("fact_pedidos.fecha_pedido", "dim_fecha.fecha", True),
    ("fact_pedidos.fecha_entrega_solicitada", "dim_fecha.fecha", False),
    ("fact_pedidos.cliente_sk", "dim_cliente.cliente_sk", True),
    ("fact_pedidos.articulo_sk", "dim_articulo.articulo_sk", True),
    ("fact_pedidos.planta_id", "dim_planta.planta_id", True),
    ("fact_prevision_demanda.periodo", "dim_fecha.fecha", True),
    ("fact_prevision_demanda.cliente_sk", "dim_cliente.cliente_sk", True),
    ("fact_prevision_demanda.articulo_sk", "dim_articulo.articulo_sk", True),
    ("fact_prevision_demanda.planta_id", "dim_planta.planta_id", True),
    ("fact_contabilidad.periodo", "dim_fecha.fecha", True),
    ("fact_contabilidad.cuenta", "dim_cuenta.cuenta", True),
    ("fact_contabilidad.centro_coste_id", "dim_centro_coste.centro_coste_id", True),
    ("fact_contabilidad.planta_id", "dim_planta.planta_id", True),
    ("fact_presupuesto.periodo", "dim_fecha.fecha", True),
    ("fact_presupuesto.cuenta", "dim_cuenta.cuenta", True),
    ("fact_presupuesto.centro_coste_id", "dim_centro_coste.centro_coste_id", True),
    ("fact_produccion.periodo", "dim_fecha.fecha", True),
    ("fact_produccion.articulo_sk", "dim_articulo.articulo_sk", True),
    ("fact_produccion.planta_id", "dim_planta.planta_id", True),
    ("fact_no_conformidades.fecha_deteccion", "dim_fecha.fecha", True),
    ("fact_no_conformidades.cliente_sk", "dim_cliente.cliente_sk", True),
    ("fact_no_conformidades.articulo_sk", "dim_articulo.articulo_sk", True),
    ("fact_no_conformidades.planta_id", "dim_planta.planta_id", True),
    ("fact_no_conformidades.defecto_id", "dim_defecto.defecto_id", True),
    ("fact_reclamaciones.fecha_reclamacion", "dim_fecha.fecha", True),
    ("fact_reclamaciones.cliente_sk", "dim_cliente.cliente_sk", True),
    ("fact_reclamaciones.articulo_sk", "dim_articulo.articulo_sk", True),
    ("fact_reclamaciones.planta_id", "dim_planta.planta_id", True),
    ("fact_reclamaciones.defecto_id", "dim_defecto.defecto_id", True),
    ("fact_compras.fecha_recepcion", "dim_fecha.fecha", True),
    ("fact_compras.proveedor_id", "dim_proveedor.proveedor_id", True),
    ("fact_compras.material_id", "dim_material.material_id", True),
    ("fact_compras.planta_id", "dim_planta.planta_id", True),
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
        # Orden y decimales fijos: así, en Git, cada carga solo enseña las filas que cambian.
        df = df.round(6)
        df = df.sort_values(list(df.columns), kind="stable")
        df.to_csv(destino / f"{tabla}.csv", index=False, encoding="utf-8")


def anio_inicial(datos: Path) -> int:
    """Año con el que se abre el informe: el último con al menos tres meses de ventas."""
    ultimo = pd.Period(pd.read_csv(datos / "fact_ventas.csv", usecols=["fecha_factura"]).fecha_factura.max(), freq="M")
    return ultimo.year if ultimo.month >= 3 else ultimo.year - 1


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
            "\tdiscourageImplicitMeasures\n\tannotation __PBI_TimeIntelligenceEnabled = 0\n\n"
            + "".join(f"ref table {t}\n" for t in [*TABLAS, "_Medidas"])
            + "".join(f"ref role {r}\n" for r in ROLES)
            + "\nref expression RutaDatos\n")
    escribe(modelo / "definition" / "expressions.tmdl",
            f'expression RutaDatos = "{ruta_m}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
            f"\tlineageTag: {uid('expr/RutaDatos')}\n")
    for t in TABLAS:
        df = pd.read_csv(datos / f"{ORIGEN.get(t, t)}.csv", keep_default_na=False)
        escribe(modelo / "definition" / "tables" / f"{t}.tmdl", tabla_tmdl(t, df))
    escribe(modelo / "definition" / "tables" / "_Medidas.tmdl", tabla_medidas())
    escribe(modelo / "definition" / "relationships.tmdl", relaciones_tmdl())
    for nombre, filtros in ROLES.items():
        escribe(modelo / "definition" / "roles" / f"{nombre}.tmdl", rol_tmdl(nombre, filtros))

    escribe_informe(informe, anio_inicial(datos))
    print("Proyecto escrito en", raiz)


if __name__ == "__main__":
    main()
