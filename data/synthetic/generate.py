#!/usr/bin/env python3
"""Generador de datos sintéticos de Industrial Automotive Components (IAC).

Produce CSV con maestros, pedidos, ventas, contabilidad, presupuesto,
producción, compras y calidad de una empresa ficticia de componentes metálicos para automoción (~60 M€).

Uso:
    python3 generate.py --out output --seed 42
    python3 generate.py --out output --hasta 2027-01

Todo es ficticio. Con la misma semilla se obtiene siempre el mismo resultado.

Los años 2024 a 2026 son la base. Con --hasta se añaden meses detrás: cada mes nuevo
usa su propio generador aleatorio, así que los meses anteriores no cambian. Solo se
conservan los tres últimos años completos y el que está en curso.
"""
from __future__ import annotations

import argparse
import os

import numpy as np
import pandas as pd

START_YEAR = 2024
N_YEARS = 3
ANNUAL_REVENUE = {2024: 54e6, 2025: 57e6, 2026: 60e6}  # € netos
CRECIMIENTO = 0.04   # crecimiento anual de los meses añadidos después de la base
FIN_BASE = pd.Period(f"{START_YEAR + N_YEARS - 1}-12", freq="M")
ANIOS_COMPLETOS = 3  # años cerrados que se conservan, además del año en curso
# Uno de cada cuatro meses nuevos trae una incidencia: un lote de pedidos con un
# cliente que no existe. Sirve para probar los avisos.
PROB_INCIDENCIA = 0.25
N_CLIENTES = 60
N_ARTICULOS = 400
EXPORT_SHARE = 0.65
# Compensa el retraso pedido→factura y los abonos para cuadrar la facturación anual.
ORDER_SCALE = 1.04

MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
            "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
# Estacionalidad: agosto y diciembre bajos por paradas de planta.
SEASON = np.array([1.00, 1.05, 1.10, 1.00, 1.05, 1.05, 0.95, 0.55,
                   1.05, 1.10, 1.05, 0.80])
SEASON = SEASON / SEASON.mean()

PLANTAS = pd.DataFrame([
    ("P01", "Logroño", "Mecanizado", "La Rioja"),
    ("P02", "Calahorra", "Estampación y soldadura", "La Rioja"),
], columns=["planta_id", "ciudad", "proceso", "region"])

FAMILIAS = {
    "P01": [("Eje", (15, 60)), ("Carcasa", (25, 90)),
            ("Casquillo", (4, 18)), ("Brida", (8, 35))],
    "P02": [("Soporte", (3, 14)), ("Refuerzo", (4, 20)),
            ("Subconjunto soldado", (12, 55)), ("Travesaño", (8, 30))],
}

CENTROS_COSTE = pd.DataFrame([
    ("CC01", "Producción Logroño", "P01"),
    ("CC02", "Producción Calahorra", "P02"),
    ("CC03", "Mantenimiento", None),
    ("CC04", "Calidad", None),
    ("CC05", "Logística", None),
    ("CC06", "Comercial", None),
    ("CC07", "Administración y finanzas", None),
    ("CC08", "Recursos humanos", None),
    ("CC09", "Sistemas de información", None),
    ("CC10", "Compras", None),
], columns=["centro_coste_id", "descripcion", "planta_id"])

# cuenta: (descripcion, grupo, % sobre ventas netas, reparto por centro de coste)
CUENTAS = {
    "700": ("Ventas de productos", "Ingresos", None, None),
    "600": ("Compras de materias primas", "Aprovisionamientos", 0.520,
            {"CC01": 0.5, "CC02": 0.5}),
    "640": ("Sueldos y salarios", "Personal", 0.200,
            {"CC01": 0.28, "CC02": 0.28, "CC03": 0.08, "CC04": 0.08,
             "CC05": 0.06, "CC06": 0.07, "CC07": 0.06, "CC08": 0.03,
             "CC09": 0.03, "CC10": 0.03}),
    "642": ("Seguridad social a cargo de la empresa", "Personal", 0.062,
            {"CC01": 0.28, "CC02": 0.28, "CC03": 0.08, "CC04": 0.08,
             "CC05": 0.06, "CC06": 0.07, "CC07": 0.06, "CC08": 0.03,
             "CC09": 0.03, "CC10": 0.03}),
    "628": ("Suministros (energía)", "Otros gastos", 0.055,
            {"CC01": 0.5, "CC02": 0.45, "CC07": 0.05}),
    "621": ("Arrendamientos", "Otros gastos", 0.012,
            {"CC01": 0.4, "CC02": 0.4, "CC07": 0.2}),
    "622": ("Reparaciones y mantenimiento", "Otros gastos", 0.030,
            {"CC03": 0.8, "CC01": 0.1, "CC02": 0.1}),
    "623": ("Servicios de profesionales", "Otros gastos", 0.016,
            {"CC07": 0.4, "CC09": 0.3, "CC08": 0.15, "CC06": 0.15}),
    "631": ("Tributos", "Otros gastos", 0.006, {"CC07": 1.0}),
    "681": ("Amortización del inmovilizado", "Amortización", 0.040,
            {"CC01": 0.5, "CC02": 0.45, "CC07": 0.05}),
    "662": ("Gastos financieros", "Financieros", 0.008, {"CC07": 1.0}),
}

PAISES_EXPORT = [("Alemania", 0.30), ("Francia", 0.20), ("Portugal", 0.12),
                 ("Italia", 0.10), ("Polonia", 0.08), ("Chequia", 0.06),
                 ("Reino Unido", 0.06), ("México", 0.05), ("Estados Unidos", 0.03)]

# Escandallo: reparto del coste estándar de cada pieza por componente, según
# el proceso de la planta. El mecanizado lleva más mano de obra y máquina.
COMPONENTES = ["materia_prima", "mano_obra", "energia", "amortizacion"]
REPARTO_COSTE = {
    "P01": (0.62, 0.24, 0.080, 0.060),
    "P02": (0.77, 0.14, 0.055, 0.035),
}
# Piezas rechazadas en producción sobre el total fabricado.
TASA_RECHAZO = {"P01": 0.012, "P02": 0.020}
# Usuarios ficticios para la seguridad por filas (dominio reservado .example).
N_COMERCIALES = 6
JEFES_PLANTA = [("jefe.logrono@iac.example", "P01"),
                ("jefe.calahorra@iac.example", "P02"),
                ("director.operaciones@iac.example", "P01"),
                ("director.operaciones@iac.example", "P02")]

# Calidad (QMS). Catálogo de defectos: código, descripción y categoría.
DEFECTOS = pd.DataFrame([
    ("DEF-01", "Fuera de cota", "Dimensional"),
    ("DEF-02", "Rebaba", "Acabado"),
    ("DEF-03", "Rugosidad excesiva", "Acabado"),
    ("DEF-04", "Poro o grieta de material", "Material"),
    ("DEF-05", "Soldadura defectuosa", "Proceso"),
    ("DEF-06", "Deformación de estampación", "Proceso"),
    ("DEF-07", "Golpe o daño de transporte", "Logística"),
    ("DEF-08", "Pieza mezclada o mal etiquetada", "Logística"),
], columns=["defecto_id", "descripcion", "categoria"])
# Peso de cada defecto según el proceso de la planta. En fábrica no aparecen
# los de logística, que solo ve el cliente.
PESO_DEFECTO_INTERNO = {
    "P01": (0.45, 0.20, 0.22, 0.13, 0.00, 0.00, 0.00, 0.00),
    "P02": (0.18, 0.15, 0.00, 0.07, 0.35, 0.25, 0.00, 0.00),
}
PESO_DEFECTO_CLIENTE = {
    "P01": (0.36, 0.16, 0.12, 0.12, 0.00, 0.00, 0.12, 0.12),
    "P02": (0.16, 0.12, 0.00, 0.06, 0.28, 0.16, 0.11, 0.11),
}
# Parte de los lotes mensuales con piezas que se recuperan con retrabajo.
TASA_RETRABAJO = {"P01": 0.10, "P02": 0.16}
# Probabilidad de que una línea de factura acabe en reclamación. Mejora cada año.
TASA_RECLAMACION = {"P01": 0.020, "P02": 0.032}
MEJORA_RECLAMACION = {2024: 1.10, 2025: 1.00, 2026: 0.90}

# Compras de materia prima. Precio estándar en €/kg de 2024 (sube un 1 % al año, como el
# escandallo) y peso de cada material en las compras de su planta.
MATERIALES = pd.DataFrame([
    ("MAT-01", "Barra de acero al carbono", "Acero en barra", "P01", 1.05, 0.40),
    ("MAT-02", "Barra de acero inoxidable", "Acero en barra", "P01", 3.10, 0.15),
    ("MAT-03", "Barra de aluminio", "Aluminio", "P01", 2.95, 0.25),
    ("MAT-04", "Pieza de fundición en bruto", "Fundición", "P01", 1.60, 0.20),
    ("MAT-05", "Chapa de acero laminada en frío", "Acero en chapa", "P02", 0.88, 0.50),
    ("MAT-06", "Chapa de acero galvanizada", "Acero en chapa", "P02", 0.98, 0.28),
    ("MAT-07", "Tubo de acero", "Acero en tubo", "P02", 1.15, 0.17),
    ("MAT-08", "Hilo de soldadura", "Consumible", "P02", 2.10, 0.05),
], columns=["material_id", "descripcion", "grupo", "planta_id", "precio", "peso"])
# Proveedores ficticios: plazo de entrega en días y parte de las entregas que llega tarde.
PROVEEDORES = pd.DataFrame([
    ("PRV-001", "Aceros Valdoria", "España", 21, 0.08),
    ("PRV-002", "Laminados Ternia", "España", 28, 0.22),
    ("PRV-003", "Stahl Norddorf", "Alemania", 35, 0.06),
    ("PRV-004", "Inoxidables Brenal", "España", 30, 0.10),
    ("PRV-005", "Aluminios Corvex", "Portugal", 25, 0.12),
    ("PRV-006", "Fundiciones Arlena", "España", 40, 0.18),
    ("PRV-007", "Acciai Valmonte", "Italia", 38, 0.14),
    ("PRV-008", "Tubos Selvaro", "España", 18, 0.09),
    ("PRV-009", "Soldaduras Eskalte", "España", 10, 0.04),
], columns=["proveedor_id", "nombre", "pais", "plazo_dias", "tasa_retraso"])
# material: [(proveedor, parte de las compras, diferencia de precio con la media del material)]
SUMINISTRO = {
    "MAT-01": [("PRV-001", 0.65, -0.002), ("PRV-003", 0.35, 0.004)],
    "MAT-02": [("PRV-004", 0.75, 0.001), ("PRV-007", 0.25, -0.003)],
    "MAT-03": [("PRV-005", 1.00, 0.0)],
    "MAT-04": [("PRV-006", 1.00, 0.0)],
    "MAT-05": [("PRV-002", 0.60, 0.006), ("PRV-003", 0.40, -0.009)],
    "MAT-06": [("PRV-002", 0.45, 0.004), ("PRV-007", 0.55, -0.003)],
    "MAT-07": [("PRV-008", 1.00, 0.0)],
    "MAT-08": [("PRV-009", 1.00, 0.0)],
}
# Precio pagado sobre el estándar, media del año, en el orden de MATERIALES. El consumo no
# se fija: sale de la contabilidad y del precio. El rechazo de las plantas ya explica que
# se gaste entre un 1 y un 2 % más de material que el estándar, que solo cuenta piezas buenas.
DESVIO_PRECIO = {
    2024: (0.002, 0.004, 0.001, 0.000, 0.004, 0.002, 0.000, 0.001),
    2025: (-0.007, -0.004, -0.010, 0.001, -0.007, -0.006, -0.003, 0.002),
    2026: (0.002, -0.003, -0.004, 0.003, 0.018, 0.009, 0.001, 0.002),
}
COMPRA_MEDIA = 45_000  # € por entrega

NOMBRE_A = ["Nord", "Iber", "Euro", "Alpen", "Baltic", "Rhein", "Atlan",
            "Meseta", "Lusi", "Gallia", "Tatra", "Vistula", "Adria", "Danub"]
NOMBRE_B = ["Motors", "Automotive", "Systems", "Chassis", "Drive", "Mobility"]


def ingresos_anuales(anio: int) -> float:
    ultimo = max(ANNUAL_REVENUE)
    return ANNUAL_REVENUE.get(anio, ANNUAL_REVENUE[ultimo] * (1 + CRECIMIENTO) ** (anio - ultimo))


def primer_anio(hasta: pd.Period) -> int:
    """Primer año que se conserva. En diciembre el año en curso ya cuenta como completo."""
    return (hasta + 1).year - ANIOS_COMPLETOS


def primer_mes_pedidos(hasta: pd.Period) -> pd.Period:
    """Las ventas de enero vienen de pedidos de noviembre y diciembre anteriores."""
    return max(pd.Period(f"{START_YEAR - 1}-12", freq="M"),
               pd.Period(f"{primer_anio(hasta) - 1}-11", freq="M"))


def rng_mes(seed: int, mes: pd.Period, uso: int) -> np.random.Generator:
    """Generador propio de cada mes añadido y de cada uso (ventas, contabilidad...)."""
    return np.random.default_rng([seed, mes.year, mes.month, uso])


def build_fecha(hasta: pd.Period) -> pd.DataFrame:
    # Llega hasta final del año que alcanza la previsión de demanda, a seis meses.
    dates = pd.date_range(primer_mes_pedidos(hasta).start_time,
                          f"{(hasta + 6).year}-12-31", freq="D")
    return pd.DataFrame({
        "fecha": dates.strftime("%Y-%m-%d"),
        "anio": dates.year,
        "trimestre": dates.quarter,
        "mes": dates.month,
        "nombre_mes": [MESES_ES[m - 1] for m in dates.month],
        "semana_iso": dates.isocalendar().week.values,
        "dia_semana": dates.dayofweek + 1,
        "es_laborable": (dates.dayofweek < 5).astype(int),
    })


def build_cuentas() -> pd.DataFrame:
    return pd.DataFrame(
        [(c, d, g) for c, (d, g, _, _) in CUENTAS.items()],
        columns=["cuenta", "descripcion", "grupo"])


def build_articulos(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    n = 0
    for planta, fams in FAMILIAS.items():
        per_fam = N_ARTICULOS // (2 * len(fams))
        for fam, (lo, hi) in fams:
            for _ in range(per_fam):
                n += 1
                precio = float(np.exp(rng.uniform(np.log(lo), np.log(hi))))
                margen = rng.uniform(0.18, 0.35)
                rows.append((f"ART-{n:05d}", f"{fam} {n:04d}", fam, planta,
                             "UD", round(precio, 2),
                             round(precio * (1 - margen), 2),
                             int(rng.random() < 0.12)))
    return pd.DataFrame(rows, columns=[
        "articulo_id", "descripcion", "familia", "planta_id",
        "unidad_medida", "precio_lista", "coste_estandar", "es_postventa"])


def build_clientes(rng: np.random.Generator):
    pares = [f"{a} {b}" for a in NOMBRE_A for b in NOMBRE_B]
    nombres = rng.choice(pares, N_CLIENTES, replace=False)
    w = np.sort(rng.pareto(1.15, N_CLIENTES) + 1)[::-1]
    share = w / w.sum()

    # Asigna país hasta cumplir el reparto España / exportación.
    orden = rng.permutation(N_CLIENTES)
    pais = [None] * N_CLIENTES
    acumulado_es = 0.0
    objetivo_es = 1 - EXPORT_SHARE
    nombres_p = [p for p, _ in PAISES_EXPORT]
    pesos_p = np.array([x for _, x in PAISES_EXPORT])
    for i in orden:
        if acumulado_es + share[i] <= objetivo_es:
            pais[i] = "España"
            acumulado_es += share[i]
        else:
            pais[i] = rng.choice(nombres_p, p=pesos_p / pesos_p.sum())

    segmento = ["OEM" if s > np.quantile(share, 0.7) else "Tier-1"
                for s in share]
    clientes = pd.DataFrame({
        "cliente_id": [f"CLI-{i + 1:04d}" for i in range(N_CLIENTES)],
        "nombre": nombres,
        "pais": pais,
        "segmento": segmento,
        "condiciones_pago_dias": rng.choice([30, 60, 90], N_CLIENTES,
                                            p=[0.2, 0.5, 0.3]),
        "descuento_pct": np.where(share > np.quantile(share, 0.8),
                                  rng.uniform(1.0, 3.0, N_CLIENTES), 0.0).round(2),
    })
    return clientes, share


def build_condiciones(rng, clientes, share, articulos):
    """Artículos que compra cada cliente y su factor de precio."""
    portafolio = {}
    for i, cid in enumerate(clientes["cliente_id"]):
        n_art = int(np.clip(6 + share[i] * 400, 6, 30))
        portafolio[cid] = rng.choice(articulos.index, n_art, replace=False)

    factor_precio = dict(zip(clientes["cliente_id"],
                             rng.uniform(0.95, 1.05, N_CLIENTES)))
    return portafolio, factor_precio


def build_pedidos_y_ventas(rng, clientes, share, articulos, condiciones, periodos,
                           n_pedido=0, n_factura=0):
    """Pedidos de los meses indicados y sus facturas, también las que caen después."""
    portafolio, factor_precio = condiciones
    dto = dict(zip(clientes["cliente_id"], clientes["descuento_pct"]))
    pedidos, ventas = [], []
    for periodo in periodos:
        anio, mes = periodo.year, periodo.month
        anio_ref = max(anio, START_YEAR)
        inflacion = 1.01 ** (anio_ref - START_YEAR)
        for i, cid in enumerate(clientes["cliente_id"]):
            objetivo = (ingresos_anuales(anio_ref) * ORDER_SCALE * share[i]
                        * SEASON[mes - 1] / 12 * rng.uniform(0.88, 1.12))
            k = int(np.clip(objetivo / 15000, 1, 60))
            reparto = rng.dirichlet(np.ones(k)) * objetivo
            n_ped = max(1, int(np.ceil(k / 3)))
            grupo = rng.integers(0, n_ped, k)
            ids_ped = {g: None for g in range(n_ped)}
            dias_mes = pd.Period(f"{anio}-{mes:02d}").days_in_month
            for g in ids_ped:
                n_pedido += 1
                ids_ped[g] = f"PED-{n_pedido:07d}"
            linea_n = {g: 0 for g in ids_ped}
            for j in range(k):
                art = articulos.loc[rng.choice(portafolio[cid])]
                precio = round(art.precio_lista * factor_precio[cid]
                               * inflacion, 2)
                descuento = dto[cid]
                neto_unit = precio * (1 - descuento / 100)
                cantidad = max(1, int(round(reparto[j] / neto_unit)))
                g = int(grupo[j])
                linea_n[g] += 1
                f_ped = pd.Timestamp(anio, mes, int(rng.integers(1, dias_mes + 1)))
                f_ent = f_ped + pd.Timedelta(days=int(rng.integers(14, 46)))
                f_fac = f_ent + pd.Timedelta(days=int(rng.integers(0, 6)))
                pedidos.append((ids_ped[g], linea_n[g], f_ped.strftime("%Y-%m-%d"),
                                cid, art.articulo_id, cantidad, precio,
                                f_ent.strftime("%Y-%m-%d")))
                n_factura += 1
                tipo = "ABONO" if rng.random() < 0.01 else "FACTURA"
                signo = -1 if tipo == "ABONO" else 1
                ventas.append((f"FAC-{n_factura:07d}", 1, f_fac.strftime("%Y-%m-%d"),
                               ids_ped[g], cid, art.articulo_id, art.planta_id,
                               signo * cantidad, precio, descuento,
                               round(signo * cantidad * neto_unit, 2),
                               round(signo * cantidad * art.coste_estandar * inflacion, 2),
                               tipo))

    pedidos = pd.DataFrame(pedidos, columns=[
        "pedido_id", "linea", "fecha_pedido", "cliente_id", "articulo_id",
        "cantidad", "precio_unitario", "fecha_entrega_solicitada"])
    ventas = pd.DataFrame(ventas, columns=[
        "factura_id", "linea", "fecha_factura", "pedido_id", "cliente_id",
        "articulo_id", "planta_id", "cantidad", "precio_unitario",
        "descuento_pct", "importe_neto", "coste_estandar", "tipo_doc"])
    return pedidos, ventas


def build_contabilidad(rng, ventas):
    v = ventas.copy()
    v["periodo"] = v.fecha_factura.str[:7]
    base = v.groupby(["periodo", "planta_id"]).importe_neto.sum().reset_index()
    cc_planta = {"P01": "CC01", "P02": "CC02"}

    mayor, presupuesto = [], []
    for periodo, grupo in base.groupby("periodo"):
        anio, mes = int(periodo[:4]), int(periodo[5:])
        fecha = pd.Period(periodo).end_time.strftime("%Y-%m-%d")
        # Ingresos: una línea por planta, igual a las ventas netas facturadas.
        ingreso_mes = ppto_ingreso_mes = 0.0
        for _, r in grupo.iterrows():
            ingreso = round(r.importe_neto, 2)
            mayor.append((fecha, "700", cc_planta[r.planta_id], r.planta_id,
                          0.0, ingreso, "Ventas del mes"))
            ppto_ingreso = round(ingreso * (1 + rng.normal(0.03, 0.03)), 2)
            presupuesto.append((anio, mes, "700", cc_planta[r.planta_id], ppto_ingreso))
            ingreso_mes += ingreso
            ppto_ingreso_mes += ppto_ingreso
        # El presupuesto de gastos acompaña al de ventas: si se prevé vender un
        # 3 % más, se prevén más compras y más horas. Así el EBITDA presupuestado
        # se parece al real y la desviación sale de las diferencias de cada línea.
        factor_volumen = ppto_ingreso_mes / ingreso_mes
        # Costes: se calculan una vez al mes sobre las ventas totales.
        ventas_mes = grupo.importe_neto.sum()
        for cuenta, (desc, _, pct, reparto) in CUENTAS.items():
            if reparto is None:
                continue
            total = ventas_mes * pct
            if cuenta == "628":  # energía: picos de precio en invierno
                total *= 1.0 + 0.12 * (mes in (12, 1, 2))
            for cc, frac in reparto.items():
                importe = round(total * frac * rng.uniform(0.96, 1.04), 2)
                planta = {"CC01": "P01", "CC02": "P02"}.get(cc)
                mayor.append((fecha, cuenta, cc, planta, importe, 0.0, desc))
                presupuesto.append((anio, mes, cuenta, cc,
                                    round(importe * factor_volumen
                                          * (1 + rng.normal(-0.005, 0.03)), 2)))

    mayor = pd.DataFrame(mayor, columns=[
        "fecha", "cuenta", "centro_coste_id", "planta_id",
        "importe_debe", "importe_haber", "descripcion"])
    presupuesto = pd.DataFrame(presupuesto, columns=[
        "anio", "mes", "cuenta", "centro_coste_id", "importe_presupuesto"])
    return mayor, presupuesto


def build_escandallos(rng, articulos, anios):
    """Coste estándar de cada artículo por componente y año.

    La suma de los componentes es el coste estándar del artículo con la subida
    anual del 1 %, el mismo que usa la facturación.
    """
    rows = []
    for a in articulos.itertuples():
        reparto = np.array(REPARTO_COSTE[a.planta_id]) * rng.uniform(0.9, 1.1, 4)
        reparto = reparto / reparto.sum()
        for anio in anios:
            total = a.coste_estandar * 1.01 ** (anio - START_YEAR)
            rows.append((anio, a.articulo_id, *[round(total * s, 4) for s in reparto]))
    return pd.DataFrame(rows, columns=["anio", "articulo_id", *COMPONENTES])


def build_produccion(rng, ventas, articulos):
    """Producción mensual por artículo: lo vendido en el mes más el rechazo."""
    v = ventas[ventas.tipo_doc == "FACTURA"]
    vendidas = (v.assign(periodo=v.fecha_factura.str[:7])
                 .groupby(["periodo", "articulo_id"], as_index=False).cantidad.sum())
    planta = articulos.set_index("articulo_id").planta_id
    rows = []
    for r in vendidas.itertuples():
        p = planta[r.articulo_id]
        buenas = max(1, int(round(r.cantidad * rng.uniform(0.97, 1.03))))
        tasa = TASA_RECHAZO[p] * rng.uniform(0.5, 1.5)
        rechazadas = int(round(buenas * tasa / (1 - tasa)))
        rows.append((r.periodo, p, r.articulo_id, buenas + rechazadas, rechazadas))
    return pd.DataFrame(rows, columns=["periodo", "planta_id", "articulo_id",
                                       "unidades_producidas", "unidades_rechazadas"])


def desvio_precio(seed: int, anio: int) -> np.ndarray:
    """Desvío medio de cada material. Los años posteriores a la base se sortean una vez por año."""
    if anio in DESVIO_PRECIO:
        return np.array(DESVIO_PRECIO[anio])
    return np.random.default_rng([seed, anio, 6]).normal(0.002, 0.008, len(MATERIALES))


def build_precios_estandar(anios):
    return pd.DataFrame(
        [(anio, m.material_id, round(m.precio * 1.01 ** (anio - START_YEAR), 4))
         for anio in anios for m in MATERIALES.itertuples()],
        columns=["anio", "material_id", "precio_estandar"])


def build_compras(rng, mayor, seed, n_compra=0):
    """Entregas de materia prima. Cada mes y planta suman la cuenta 600 de contabilidad.

    No hay existencias: lo que se compra en el mes se consume en el mes.
    """
    proveedores = PROVEEDORES.set_index("proveedor_id")
    gasto = mayor[mayor.cuenta == "600"]
    rows = []
    for g in gasto.itertuples():
        mes = pd.Period(g.fecha, freq="M")
        desvios = desvio_precio(seed, mes.year)
        materiales = MATERIALES[MATERIALES.planta_id == g.planta_id]
        pesos = materiales.peso.to_numpy() * rng.uniform(0.9, 1.1, len(materiales))
        entregas = []
        for m, peso in zip(materiales.itertuples(), pesos / pesos.sum()):
            estandar = round(m.precio * 1.01 ** (mes.year - START_YEAR), 4)
            desvio = desvios[m.Index] + rng.normal(0, 0.006)
            n = max(1, int(round(g.importe_debe * peso / COMPRA_MEDIA)))
            origen = SUMINISTRO[m.material_id]
            for parte in rng.dirichlet(np.full(n, 8.0)):
                i = int(rng.choice(len(origen), p=[o[1] for o in origen]))
                precio = round(estandar * (1 + desvio + origen[i][2] + rng.normal(0, 0.002)), 4)
                entregas.append([origen[i][0], m.material_id, precio,
                                 round(g.importe_debe * peso * parte, 2)])
        # Los céntimos del redondeo van a la última entrega.
        entregas[-1][3] = round(entregas[-1][3] + g.importe_debe - sum(e[3] for e in entregas), 2)
        for proveedor, material, precio, importe in entregas:
            p = proveedores.loc[proveedor]
            recepcion = mes.start_time + pd.Timedelta(days=int(rng.integers(0, mes.days_in_month)))
            retraso = int(rng.integers(1, 13)) if rng.random() < p.tasa_retraso else -int(rng.integers(0, 3))
            prevista = recepcion - pd.Timedelta(days=retraso)
            pedido = prevista - pd.Timedelta(days=int(p.plazo_dias + rng.integers(-3, 4)))
            rows.append((pedido.strftime("%Y-%m-%d"), prevista.strftime("%Y-%m-%d"),
                         recepcion.strftime("%Y-%m-%d"), proveedor, material, g.planta_id,
                         round(importe / precio, 2), precio, importe))
    compras = pd.DataFrame(rows, columns=[
        "fecha_pedido", "fecha_prevista", "fecha_recepcion", "proveedor_id", "material_id",
        "planta_id", "cantidad_kg", "precio_kg", "importe"])
    compras = compras.sort_values("fecha_recepcion", kind="stable").reset_index(drop=True)
    compras.insert(0, "compra_id", [f"COM-{n_compra + i + 1:06d}" for i in compras.index])
    return compras


def inject_errors_compras(rng, compras, n):
    """Errores de compras. Las filas malas se añaden; los formatos se corrigen en silver."""
    log = []

    def anota(filas, tipo, detalle):
        log.extend(("compras", c, tipo, detalle) for c in filas.compra_id)

    def muestra(k):
        return compras.loc[rng.choice(compras.index, k, replace=False)].copy()

    cantidad, precio, proveedor, repetidas = muestra(n), muestra(n), muestra(n), muestra(n)
    cantidad["cantidad_kg"] = 0.0
    anota(cantidad, "cantidad_invalida", "Cantidad igual a cero")
    precio["precio_kg"] = (precio.precio_kg * 10).round(4)
    anota(precio, "importe_incoherente", "El importe no es cantidad por precio")
    proveedor["proveedor_id"] = "PRV-999"
    anota(proveedor, "proveedor_huerfano", "Proveedor que no existe en el maestro")
    anota(repetidas, "fila_duplicada", "Entrega repetida")

    compras = compras.copy()
    idx = rng.choice(compras.index, 2 * n, replace=False)
    compras.loc[idx, "fecha_recepcion"] = pd.to_datetime(
        compras.loc[idx, "fecha_recepcion"]).dt.strftime("%d/%m/%Y")
    anota(compras.loc[idx], "formato_fecha", "Fecha en formato dd/mm/aaaa")
    idx = rng.choice(compras.index, 2 * n, replace=False)
    compras.loc[idx, "material_id"] = " " + compras.loc[idx, "material_id"].str.lower()
    anota(compras.loc[idx], "formato_material", "Código de material en minúsculas y con espacios")
    return (pd.concat([compras, cantidad, precio, proveedor, repetidas], ignore_index=True),
            pd.DataFrame(log, columns=["tabla", "clave", "tipo_error", "detalle"]))


def build_asignaciones(clientes):
    """Cartera de cada comercial (por mercado) y planta de cada jefe de planta."""
    orden = clientes.sort_values(["pais", "cliente_id"]).cliente_id.tolist()
    tramo = -(-len(orden) // N_COMERCIALES)
    cartera = [(f"comercial{i // tramo + 1:02d}@iac.example", c) for i, c in enumerate(orden)]
    # La dirección comercial ve todos los clientes.
    cartera += [("director.comercial@iac.example", c) for c in sorted(orden)]
    clientes_asig = pd.DataFrame(cartera, columns=["usuario", "cliente_id"])
    plantas_asig = pd.DataFrame(JEFES_PLANTA, columns=["usuario", "planta_id"])
    return clientes_asig, plantas_asig


def _linea_de_pedido(ventas, pedidos):
    """Añade a cada factura la línea y la fecha del pedido que factura.

    El generador crea una factura por línea de pedido, en el mismo orden: la
    factura número n corresponde a la fila n de pedidos.
    """
    n = ventas.factura_id.str.removeprefix("FAC-").astype(int) - 1
    ped = pedidos.loc[n]
    return ventas.assign(linea_pedido=ped.linea.values, fecha_pedido=ped.fecha_pedido.values)


def _cierre(rng, fecha, minimo, maximo):
    return fecha + pd.Timedelta(days=int(rng.integers(minimo, maximo + 1)))


def build_no_conformidades(rng, produccion, ventas, pedidos, articulos):
    """No conformidades internas: lo que la fábrica detecta antes de entregar.

    - CHATARRA: una por artículo y mes con rechazo. Sus unidades son las
      rechazadas en producción, así las dos fuentes deben cuadrar.
    - RETRABAJO: piezas recuperadas. No cuentan como rechazo y llevan el coste
      de repasarlas.
    Cada una se asigna a una línea de pedido servida ese mes.
    """
    v = _linea_de_pedido(ventas, pedidos)
    v = v[v.tipo_doc == "FACTURA"].assign(periodo=v.fecha_factura.str[:7])
    lineas = {k: g.to_dict("records") for k, g in v.groupby(["periodo", "articulo_id"])}
    coste = articulos.set_index("articulo_id").coste_estandar
    codigos = DEFECTOS.defecto_id.to_numpy()

    rows = []

    def anade(r, disposicion, unidades, coste_retrabajo):
        candidatas = lineas[(r.periodo, r.articulo_id)]
        lin = candidatas[int(rng.integers(len(candidatas)))]
        # Se detecta al fabricar: dentro del mes, tras el pedido y antes de facturar.
        desde = max(pd.Timestamp(f"{r.periodo}-01"),
                    pd.Timestamp(lin["fecha_pedido"]) + pd.Timedelta(days=1))
        dias = (pd.Timestamp(lin["fecha_factura"]) - desde).days
        fecha = desde + pd.Timedelta(days=int(rng.integers(0, dias + 1)))
        rows.append((fecha.strftime("%Y-%m-%d"), r.planta_id, r.articulo_id,
                     lin["pedido_id"], lin["linea_pedido"], lin["cliente_id"],
                     rng.choice(codigos, p=PESO_DEFECTO_INTERNO[r.planta_id]),
                     disposicion, unidades, coste_retrabajo,
                     _cierre(rng, fecha, 1, 20).strftime("%Y-%m-%d")))

    for r in produccion.itertuples():
        if r.unidades_rechazadas > 0:
            anade(r, "CHATARRA", r.unidades_rechazadas, 0.0)
        if rng.random() < TASA_RETRABAJO[r.planta_id]:
            unidades = max(1, int(round(r.unidades_producidas * rng.uniform(0.01, 0.05))))
            anade(r, "RETRABAJO", unidades,
                  round(unidades * coste[r.articulo_id] * rng.uniform(0.15, 0.40), 2))

    nc = pd.DataFrame(rows, columns=[
        "fecha_deteccion", "planta_id", "articulo_id", "pedido_id", "linea_pedido",
        "cliente_id", "defecto_id", "disposicion", "unidades_afectadas",
        "coste_retrabajo", "fecha_cierre"])
    return nc.sort_values("fecha_deteccion", kind="stable")


def build_reclamaciones(rng, ventas, pedidos, seed):
    """Reclamaciones de cliente sobre líneas ya entregadas, con su desenlace.

    `unidades_defectuosas` son las confirmadas tras el análisis: cero si la
    reclamación se rechaza. Lo que ocurre después de la base se sortea con un
    generador propio de cada factura, para no mover los sorteos de las demás.
    """
    v = _linea_de_pedido(ventas, pedidos)
    v = v[v.tipo_doc == "FACTURA"]
    codigos = DEFECTOS.defecto_id.to_numpy()
    fin_base = FIN_BASE.end_time
    mejora_final = MEJORA_RECLAMACION[max(MEJORA_RECLAMACION)]
    rows = []
    for r in v.itertuples():
        prob = (TASA_RECLAMACION[r.planta_id]
                * MEJORA_RECLAMACION.get(int(r.fecha_factura[:4]), mejora_final))
        if rng.random() >= prob:
            continue
        fecha = pd.Timestamp(r.fecha_factura) + pd.Timedelta(days=int(rng.integers(3, 46)))
        propio = np.random.default_rng([seed, int(r.factura_id.removeprefix("FAC-"))])
        sorteo = propio if fecha > fin_base else rng
        reclamadas = max(1, int(round(r.cantidad * sorteo.uniform(0.002, 0.012))))
        cierre = _cierre(sorteo, fecha, 10, 60)
        desenlace = propio if cierre > fin_base else rng
        if desenlace.random() < 0.12:
            estado, defectuosas = "RECHAZADA", 0
        else:
            estado = "ACEPTADA"
            defectuosas = max(1, int(round(reclamadas * desenlace.uniform(0.6, 1.0))))
        logistica = cargo = 0.0
        if estado == "ACEPTADA":
            # Transporte urgente y selección; y lo que factura el cliente por la
            # incidencia, con pocos casos caros (parada de su línea).
            logistica = round(float(desenlace.uniform(120, 900)), 2)
            cargo = round(float(min(desenlace.lognormal(6.6, 0.9), 25000)), 2)
        rows.append((fecha.strftime("%Y-%m-%d"), r.cliente_id, r.pedido_id, r.linea_pedido,
                     r.factura_id, r.articulo_id, r.planta_id,
                     sorteo.choice(codigos, p=PESO_DEFECTO_CLIENTE[r.planta_id]),
                     reclamadas, defectuosas, estado, cierre.strftime("%Y-%m-%d"),
                     logistica, cargo))
    rec = pd.DataFrame(rows, columns=[
        "fecha_reclamacion", "cliente_id", "pedido_id", "linea_pedido", "factura_id",
        "articulo_id", "planta_id", "defecto_id", "unidades_reclamadas",
        "unidades_defectuosas", "estado", "fecha_cierre", "coste_logistica", "cargo_cliente"])
    return rec


def casos_a_fecha(nc, rec, fin: str):
    """Numera los casos y los deja como se veían el día `fin`: lo que se cierra después
    sigue abierto, sin piezas confirmadas ni costes."""
    nc = nc.reset_index(drop=True)
    nc.insert(0, "nc_id", [f"NC-{i + 1:06d}" for i in nc.index])
    nc["fecha_cierre"] = nc.fecha_cierre.where(nc.fecha_cierre <= fin, None)

    rec = rec.sort_values("fecha_reclamacion", kind="stable").reset_index(drop=True)
    rec.insert(0, "reclamacion_id", [f"REC-{i + 1:05d}" for i in rec.index])
    rec = rec[rec.fecha_reclamacion <= fin].copy()
    abierta = rec.fecha_cierre > fin
    rec.loc[abierta, "estado"] = "ABIERTA"
    rec.loc[abierta, "unidades_defectuosas"] = rec.loc[abierta, "unidades_reclamadas"]
    rec.loc[abierta, ["coste_logistica", "cargo_cliente"]] = 0.0
    rec["fecha_cierre"] = rec.fecha_cierre.where(~abierta, None)
    return nc, rec


def inject_errors_calidad(rng, no_conformidades, reclamaciones):
    """Errores de calidad en no conformidades y reclamaciones.

    Los errores de formato se corrigen en silver. Las filas malas se añaden (no
    sustituyen a una buena), así silver debe dar lo mismo que sin errores.
    """
    log = []

    def anota(tabla, claves, tipo, detalle):
        log.extend((tabla, c, tipo, detalle) for c in claves)

    nc, rec = no_conformidades.copy(), reclamaciones.copy()

    def muestra(df, n):
        return df.loc[rng.choice(df.index, n, replace=False)].copy()

    # Filas malas, tomadas de las buenas antes de tocar los formatos.
    nc_unid = muestra(nc, 4)
    nc_unid["unidades_afectadas"] = 0
    anota("no_conformidades", nc_unid.nc_id, "unidades_invalidas", "Unidades afectadas igual a cero")
    nc_ped = muestra(nc, 3)
    nc_ped["pedido_id"] = "PED-9999999"
    anota("no_conformidades", nc_ped.nc_id, "pedido_huerfano", "Pedido que no existe")
    nc_dup = muestra(nc, 6)
    anota("no_conformidades", nc_dup.nc_id, "fila_duplicada", "No conformidad repetida")

    rec_unid = muestra(rec, 2)
    rec_unid["unidades_defectuosas"] = rec_unid["unidades_reclamadas"] + 3
    anota("reclamaciones", rec_unid.reclamacion_id, "defectuosas_mayor_que_reclamadas",
          "Más piezas confirmadas que reclamadas")
    rec_ped = muestra(rec, 2)
    rec_ped["pedido_id"] = "PED-9999999"
    anota("reclamaciones", rec_ped.reclamacion_id, "pedido_huerfano", "Pedido que no existe")
    rec_cli = muestra(rec, 2)
    rec_cli["cliente_id"] = np.where(rec_cli.cliente_id == "CLI-0001", "CLI-0002", "CLI-0001")
    anota("reclamaciones", rec_cli.reclamacion_id, "cliente_distinto_del_pedido",
          "El cliente no es el del pedido")
    rec_dup = muestra(rec, 3)
    anota("reclamaciones", rec_dup.reclamacion_id, "fila_duplicada", "Reclamación repetida")

    # Formatos: defecto en minúsculas y fecha en dd/mm/aaaa.
    idx = rng.choice(nc.index, 15, replace=False)
    nc.loc[idx, "defecto_id"] = " " + nc.loc[idx, "defecto_id"].str.lower()
    anota("no_conformidades", nc.loc[idx, "nc_id"], "formato_defecto",
          "Código de defecto en minúsculas y con espacios")
    idx = rng.choice(rec.index, 6, replace=False)
    rec.loc[idx, "fecha_reclamacion"] = pd.to_datetime(
        rec.loc[idx, "fecha_reclamacion"]).dt.strftime("%d/%m/%Y")
    anota("reclamaciones", rec.loc[idx, "reclamacion_id"], "formato_fecha",
          "Fecha en formato dd/mm/aaaa")

    nc = pd.concat([nc, nc_unid, nc_ped, nc_dup], ignore_index=True)
    rec = pd.concat([rec, rec_unid, rec_ped, rec_cli, rec_dup], ignore_index=True)
    registro = pd.DataFrame(log, columns=["tabla", "clave", "tipo_error", "detalle"])
    return nc, rec, registro


def inject_errors_costes(rng, escandallos, produccion, asig_clientes):
    """Errores de calidad en escandallos, producción y asignaciones.

    Las filas malas se añaden (no sustituyen a una buena), así silver debe dar
    lo mismo que los datos sin errores.
    """
    log = []
    esc, prod, asig = escandallos.copy(), produccion.copy(), asig_clientes.copy()

    # Escandallos: componente negativo y fila repetida.
    malas = esc.loc[rng.choice(esc.index, 2, replace=False)].copy()
    malas["energia"] = -malas["energia"]
    dup = esc.loc[rng.choice(esc.index, 2, replace=False)]
    for r in malas.itertuples():
        log.append(("escandallos", f"{r.articulo_id}-{r.anio}", "componente_negativo",
                    "Coste de energía negativo"))
    for r in dup.itertuples():
        log.append(("escandallos", f"{r.articulo_id}-{r.anio}", "fila_duplicada",
                    "Escandallo repetido"))
    esc = pd.concat([esc, malas, dup], ignore_index=True)

    # Producción: rechazo mayor que lo fabricado, artículo inexistente y repetidas.
    rech = prod.loc[rng.choice(prod.index, 3, replace=False)].copy()
    rech["unidades_rechazadas"] = rech["unidades_producidas"] + 5
    huerf = prod.loc[rng.choice(prod.index, 2, replace=False)].copy()
    huerf["articulo_id"] = "ART-99999"
    dup = prod.loc[rng.choice(prod.index, 3, replace=False)]
    for r in rech.itertuples():
        log.append(("produccion", f"{r.periodo}-{r.articulo_id}", "rechazo_mayor_que_produccion",
                    "Más piezas rechazadas que fabricadas"))
    for r in huerf.itertuples():
        log.append(("produccion", f"{r.periodo}-{r.articulo_id}", "articulo_huerfano",
                    "Artículo que no existe en el maestro"))
    for r in dup.itertuples():
        log.append(("produccion", f"{r.periodo}-{r.articulo_id}", "fila_duplicada",
                    "Línea de producción repetida"))
    prod = pd.concat([prod, rech, huerf, dup], ignore_index=True)

    # Asignaciones: usuario en mayúsculas y con espacios, cliente inexistente y repetidas.
    for i in rng.choice(asig.index, 3, replace=False):
        asig.at[i, "usuario"] = "  " + asig.at[i, "usuario"].upper() + " "
        log.append(("asignacion_clientes", asig.at[i, "cliente_id"], "formato_usuario",
                    "Usuario en mayúsculas y con espacios"))
    huerf = pd.DataFrame([("comercial01@iac.example", "CLI-9999")], columns=asig.columns)
    log.append(("asignacion_clientes", "CLI-9999", "cliente_huerfano",
                "Cliente que no existe en el maestro"))
    dup = asig.loc[rng.choice(asig.index, 2, replace=False)].copy()
    dup["usuario"] = dup["usuario"].str.strip().str.lower()
    for r in dup.itertuples():
        log.append(("asignacion_clientes", r.cliente_id, "fila_duplicada", "Asignación repetida"))
    asig = pd.concat([asig, huerf, dup], ignore_index=True)

    registro = pd.DataFrame(log, columns=["tabla", "clave", "tipo_error", "detalle"])
    return esc, prod, asig, registro


def _errores_pedidos(rng, pedidos, anota, huerfanos=0.002, minimo=3):
    """Cantidad inválida, fecha en otro formato, cliente inexistente y duplicados."""
    pedidos = pedidos.copy()
    n = len(pedidos)
    for i in rng.choice(pedidos.index, max(minimo, int(n * 0.003)), replace=False):
        pedidos.at[i, "cantidad"] = int(rng.choice([0, -1]))
        anota("pedidos", f"{pedidos.at[i, 'pedido_id']}-{pedidos.at[i, 'linea']}",
              "cantidad_invalida", "Cantidad cero o negativa")
    pedidos["fecha_pedido"] = pedidos["fecha_pedido"].astype(object)
    for i in rng.choice(pedidos.index, max(minimo, int(n * 0.005)), replace=False):
        f = pd.Timestamp(pedidos.at[i, "fecha_pedido"])
        pedidos.at[i, "fecha_pedido"] = f.strftime("%d/%m/%Y")
        anota("pedidos", f"{pedidos.at[i, 'pedido_id']}-{pedidos.at[i, 'linea']}",
              "formato_fecha", "Fecha en formato dd/mm/aaaa")
    for i in rng.choice(pedidos.index, max(min(2, minimo), int(n * huerfanos)), replace=False):
        pedidos.at[i, "cliente_id"] = "CLI-9999"
        anota("pedidos", f"{pedidos.at[i, 'pedido_id']}-{pedidos.at[i, 'linea']}",
              "cliente_huerfano", "Cliente que no existe en el maestro")
    dup_p = pedidos.loc[rng.choice(pedidos.index, max(minimo, int(n * 0.003)),
                                   replace=False)]
    for _, r in dup_p.iterrows():
        anota("pedidos", f"{r.pedido_id}-{r.linea}", "fila_duplicada",
              "Línea de pedido repetida")
    return pd.concat([pedidos, dup_p], ignore_index=True)


def _errores_ventas(rng, ventas, anota):
    """Código en minúsculas y filas duplicadas."""
    ventas = ventas.copy()
    m = len(ventas)
    for i in rng.choice(ventas.index, max(3, int(m * 0.005)), replace=False):
        ventas.at[i, "articulo_id"] = ventas.at[i, "articulo_id"].lower()
        anota("ventas", ventas.at[i, "factura_id"], "codigo_minusculas",
              "Código de artículo en minúsculas")
    dup_v = ventas.loc[rng.choice(ventas.index, max(3, int(m * 0.003)),
                                  replace=False)]
    for _, r in dup_v.iterrows():
        anota("ventas", r.factura_id, "fila_duplicada", "Factura repetida")
    return pd.concat([ventas, dup_v], ignore_index=True)


def inject_errors_mes(rng, pedidos, ventas):
    """Errores de un mes añadido. A veces, una incidencia: un lote con cliente inexistente."""
    log = []

    def anota(*fila):
        log.append(fila)

    huerfanos = rng.uniform(0.04, 0.08) if rng.random() < PROB_INCIDENCIA else 0.002
    pedidos = _errores_pedidos(rng, pedidos, anota, huerfanos, minimo=1)
    ventas = _errores_ventas(rng, ventas, anota)
    return pedidos, ventas, pd.DataFrame(log, columns=["tabla", "clave", "tipo_error", "detalle"])


def inject_errors(rng, clientes, articulos, pedidos, ventas):
    """Inserta errores de calidad realistas y devuelve un registro de ellos."""
    log = []

    def anota(tabla, clave, tipo, detalle):
        log.append((tabla, clave, tipo, detalle))

    clientes = clientes.copy()
    articulos = articulos.copy()

    # Clientes: país nulo, nombre con espacios, duplicados con variante.
    for i in rng.choice(clientes.index, 3, replace=False):
        anota("dim_cliente", clientes.at[i, "cliente_id"], "pais_nulo",
              "País sin informar")
        clientes.at[i, "pais"] = None
    for i in rng.choice(clientes.index, 4, replace=False):
        clientes.at[i, "nombre"] = "  " + clientes.at[i, "nombre"].upper() + " "
        anota("dim_cliente", clientes.at[i, "cliente_id"], "formato_nombre",
              "Nombre en mayúsculas y con espacios")
    dup = clientes.loc[rng.choice(clientes.index, 2, replace=False)].copy()
    dup["cliente_id"] = dup["cliente_id"] + "-B"
    for _, r in dup.iterrows():
        anota("dim_cliente", r.cliente_id, "duplicado_logico",
              "Mismo cliente con otro código")
    clientes = pd.concat([clientes, dup], ignore_index=True)

    # Artículos: unidad nula y coste cero.
    for i in rng.choice(articulos.index, 6, replace=False):
        anota("dim_articulo", articulos.at[i, "articulo_id"], "unidad_nula",
              "Unidad de medida sin informar")
        articulos.at[i, "unidad_medida"] = None
    for i in rng.choice(articulos.index, 4, replace=False):
        anota("dim_articulo", articulos.at[i, "articulo_id"], "coste_cero",
              "Coste estándar igual a cero")
        articulos.at[i, "coste_estandar"] = 0.0

    pedidos = _errores_pedidos(rng, pedidos, anota)
    ventas = _errores_ventas(rng, ventas, anota)

    registro = pd.DataFrame(log, columns=["tabla", "clave", "tipo_error", "detalle"])
    return clientes, articulos, pedidos, ventas, registro


def _iso(fechas: pd.Series) -> pd.Series:
    """Fecha en aaaa-mm-dd, también si venía en dd/mm/aaaa."""
    f = fechas.astype(str)
    return f.where(~f.str.contains("/"), f.str[6:] + "-" + f.str[3:5] + "-" + f.str[:2])


def quita_anios_antiguos(t: dict[str, pd.DataFrame], hasta: pd.Period) -> dict[str, pd.DataFrame]:
    """Deja solo los años que se conservan. Un año sale entero: si saliera mes a mes, la
    comparación con el año anterior enfrentaría un año completo con uno a medias."""
    anio = primer_anio(hasta)
    inicio = f"{anio}-01-01"
    facturas = t["ventas"].loc[t["ventas"].fecha_factura >= inicio, "factura_id"]
    filtros = {
        "pedidos": lambda d: _iso(d.fecha_pedido) >= primer_mes_pedidos(hasta).strftime("%Y-%m-01"),
        "ventas": lambda d: d.fecha_factura >= inicio,
        "asientos_contables": lambda d: d.fecha >= inicio,
        "presupuesto": lambda d: d.anio >= anio,
        "escandallos": lambda d: d.anio >= anio,
        "produccion": lambda d: d.periodo >= inicio[:7],
        "no_conformidades": lambda d: _iso(d.fecha_deteccion) >= inicio,
        "precios_estandar": lambda d: d.anio >= anio,
        "compras": lambda d: _iso(d.fecha_recepcion) >= inicio,
        "reclamaciones": lambda d: d.factura_id.isin(facturas),
    }
    return {n: d[filtros[n](d)] if n in filtros else d for n, d in t.items()}


def genera(seed: int = 42, hasta: str | None = None, errores: bool = True) -> dict[str, pd.DataFrame]:
    """Todas las tablas, con datos hasta el mes indicado (por defecto, el fin de la base)."""
    hasta = pd.Period(hasta, freq="M") if hasta else FIN_BASE
    if hasta < FIN_BASE:
        raise ValueError(f"El último mes no puede ser anterior a {FIN_BASE}")
    meses_nuevos = list(pd.period_range(FIN_BASE + 1, hasta, freq="M"))
    fin = hasta.end_time.strftime("%Y-%m-%d")
    rng = np.random.default_rng(seed)

    articulos = build_articulos(rng)
    clientes, share = build_clientes(rng)
    condiciones = build_condiciones(rng, clientes, share, articulos)
    # Se empieza en diciembre del año anterior: sus pedidos se facturan en enero.
    periodos = pd.period_range(f"{START_YEAR - 1}-12", FIN_BASE, freq="M")
    pedidos_base, facturas = build_pedidos_y_ventas(rng, clientes, share, articulos, condiciones, periodos)
    pedidos_mes = {}
    pedidos = pedidos_base
    for mes in meses_nuevos:
        pedidos_mes[mes], nuevas = build_pedidos_y_ventas(
            rng_mes(seed, mes, 1), clientes, share, articulos, condiciones, [mes],
            n_pedido=int(pedidos.pedido_id.iloc[-1].removeprefix("PED-")), n_factura=len(pedidos))
        pedidos = pd.concat([pedidos, pedidos_mes[mes]], ignore_index=True)
        facturas = pd.concat([facturas, nuevas], ignore_index=True)

    # Solo se contabilizan facturas dentro del periodo.
    def ventas_entre(desde, hasta_dia):
        return facturas[(facturas.fecha_factura >= desde)
                        & (facturas.fecha_factura <= hasta_dia)].reset_index(drop=True)

    ventas_base = ventas_entre(f"{START_YEAR}-01-01", FIN_BASE.end_time.strftime("%Y-%m-%d"))
    ventas_mes = {m: ventas_entre(m.strftime("%Y-%m-01"), m.end_time.strftime("%Y-%m-%d"))
                  for m in meses_nuevos}

    # Costes y seguridad usan su propio generador aleatorio: así las tablas
    # anteriores salen idénticas a las de versiones previas del generador.
    # Calidad y compras, igual.
    mayor, presupuesto = build_contabilidad(rng, ventas_base)
    rng_costes = np.random.default_rng(seed + 1000)
    escandallos = build_escandallos(rng_costes, articulos, range(START_YEAR, START_YEAR + N_YEARS))
    produccion = build_produccion(rng_costes, ventas_base, articulos)
    asig_clientes, asig_plantas = build_asignaciones(clientes)
    rng_calidad = np.random.default_rng(seed + 2000)
    nc = build_no_conformidades(rng_calidad, produccion, ventas_base, pedidos, articulos)
    rec = build_reclamaciones(rng_calidad, ventas_base, pedidos, seed + 2000)
    n_nc = len(nc)
    rng_compras = np.random.default_rng(seed + 3000)
    compras = build_compras(rng_compras, mayor, seed)

    mayor_n, presupuesto_n, produccion_n, compras_n = [], [], [], []
    n_compra = len(compras)
    for mes, v in ventas_mes.items():
        m, p = build_contabilidad(rng_mes(seed, mes, 2), v)
        prod = build_produccion(rng_mes(seed, mes, 3), v, articulos)
        rng_qms = rng_mes(seed, mes, 4)
        nc = pd.concat([nc, build_no_conformidades(rng_qms, prod, v, pedidos, articulos)])
        rec = pd.concat([rec, build_reclamaciones(rng_qms, v, pedidos, seed + 2000)])
        com = build_compras(rng_mes(seed, mes, 7), m, seed, n_compra)
        n_compra += len(com)
        compras_n.append(com)
        mayor_n.append(m)
        presupuesto_n.append(p)
        produccion_n.append(prod)
    nc, rec = casos_a_fecha(nc, rec, fin)
    es_base = rec.fecha_reclamacion <= FIN_BASE.end_time.strftime("%Y-%m-%d")
    nc_base, nc_n, rec_base, rec_n = nc[:n_nc], nc[n_nc:], rec[es_base], rec[~es_base]
    # Los años nuevos repiten el reparto de componentes de cada artículo: misma semilla.
    escandallos_n = build_escandallos(np.random.default_rng(seed + 1000), articulos,
                                      range(FIN_BASE.year + 1, hasta.year + 1))

    registros = [pd.DataFrame(columns=["tabla", "clave", "tipo_error", "detalle"])]
    if errores:
        clientes, articulos, pedidos_base, ventas_base, registro = inject_errors(
            rng, clientes, articulos, pedidos_base, ventas_base)
        escandallos, produccion, asig_clientes, registro_costes = inject_errors_costes(
            rng_costes, escandallos, produccion, asig_clientes)
        nc_base, rec_base, registro_calidad = inject_errors_calidad(rng_calidad, nc_base, rec_base)
        compras, registro_compras = inject_errors_compras(rng_compras, compras, 3)
        registros += [registro, registro_costes, registro_calidad, registro_compras]
        for mes in meses_nuevos:
            pedidos_mes[mes], ventas_mes[mes], registro = inject_errors_mes(
                rng_mes(seed, mes, 5), pedidos_mes[mes], ventas_mes[mes])
            registros.append(registro)
        for i, mes in enumerate(meses_nuevos):
            compras_n[i], registro = inject_errors_compras(rng_mes(seed, mes, 8), compras_n[i], 1)
            registros.append(registro)

    def une(*partes):
        return pd.concat([p for p in partes if len(p)], ignore_index=True)

    return quita_anios_antiguos({
        "dim_fecha": build_fecha(hasta), "dim_planta": PLANTAS,
        "dim_centro_coste": CENTROS_COSTE, "dim_cuenta": build_cuentas(),
        "dim_cliente": clientes, "dim_articulo": articulos,
        "pedidos": une(pedidos_base, *pedidos_mes.values()),
        "ventas": une(ventas_base, *ventas_mes.values()),
        "asientos_contables": une(mayor, *mayor_n), "presupuesto": une(presupuesto, *presupuesto_n),
        "escandallos": une(escandallos, escandallos_n), "produccion": une(produccion, *produccion_n),
        "asignacion_clientes": asig_clientes, "asignacion_plantas": asig_plantas,
        "dim_defecto": DEFECTOS, "no_conformidades": une(nc_base, nc_n),
        "reclamaciones": une(rec_base, rec_n),
        "dim_proveedor": PROVEEDORES[["proveedor_id", "nombre", "pais"]],
        "dim_material": MATERIALES[["material_id", "descripcion", "grupo"]],
        "precios_estandar": build_precios_estandar(range(START_YEAR, hasta.year + 1)),
        "compras": une(compras, *compras_n),
        "errores_inyectados": pd.concat(registros, ignore_index=True),
    }, hasta)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="output", help="carpeta de salida")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--hasta", help=f"último mes con datos, aaaa-mm (por defecto, {FIN_BASE})")
    ap.add_argument("--sin-errores", action="store_true",
                    help="genera datos limpios, sin errores inyectados")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    for nombre, df in genera(args.seed, args.hasta, not args.sin_errores).items():
        df.to_csv(os.path.join(args.out, f"{nombre}.csv"), index=False)
        print(f"{nombre:22s} {len(df):>8,d} filas")


if __name__ == "__main__":
    main()
