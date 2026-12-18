#!/usr/bin/env python3
"""Generador de datos sintéticos de Industrial Automotive Components (IAC).

Produce CSV con maestros, pedidos, ventas, contabilidad y presupuesto de
una empresa ficticia de componentes metálicos para automoción (~60 M€).

Uso:
    python3 generate.py --out output --seed 42

Todo es ficticio. Con la misma semilla se obtiene siempre el mismo resultado.
"""
from __future__ import annotations

import argparse
import os

import numpy as np
import pandas as pd

START_YEAR = 2024
N_YEARS = 3
ANNUAL_REVENUE = {2024: 54e6, 2025: 57e6, 2026: 60e6}  # € netos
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

NOMBRE_A = ["Nord", "Iber", "Euro", "Alpen", "Baltic", "Rhein", "Atlan",
            "Meseta", "Lusi", "Gallia", "Tatra", "Vistula", "Adria", "Danub"]
NOMBRE_B = ["Motors", "Automotive", "Systems", "Chassis", "Drive", "Mobility"]


def build_fecha() -> pd.DataFrame:
    dates = pd.date_range(f"{START_YEAR - 1}-12-01",
                          f"{START_YEAR + N_YEARS - 1}-12-31", freq="D")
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


def build_pedidos_y_ventas(rng, clientes, share, articulos):
    portafolio = {}
    for i, cid in enumerate(clientes["cliente_id"]):
        n_art = int(np.clip(6 + share[i] * 400, 6, 30))
        portafolio[cid] = rng.choice(articulos.index, n_art, replace=False)

    factor_precio = dict(zip(clientes["cliente_id"],
                             rng.uniform(0.95, 1.05, N_CLIENTES)))
    dto = dict(zip(clientes["cliente_id"], clientes["descuento_pct"]))
    pedidos, ventas = [], []
    n_pedido = n_factura = 0

    # Se empieza en diciembre del año anterior: sus pedidos se facturan en enero.
    periodos = [(START_YEAR - 1, 12)] + [
        (a, m) for a in range(START_YEAR, START_YEAR + N_YEARS) for m in range(1, 13)]
    for anio, mes in periodos:
        anio_ref = max(anio, START_YEAR)
        inflacion = 1.01 ** (anio_ref - START_YEAR)
        for i, cid in enumerate(clientes["cliente_id"]):
            objetivo = (ANNUAL_REVENUE[anio_ref] * ORDER_SCALE * share[i]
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
    # Solo se contabilizan facturas dentro del periodo.
    inicio = f"{START_YEAR}-01-01"
    limite = f"{START_YEAR + N_YEARS - 1}-12-31"
    ventas = ventas[(ventas.fecha_factura >= inicio)
                    & (ventas.fecha_factura <= limite)].reset_index(drop=True)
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


def inject_errors(rng, clientes, articulos, pedidos, ventas):
    """Inserta errores de calidad realistas y devuelve un registro de ellos."""
    log = []

    def anota(tabla, clave, tipo, detalle):
        log.append((tabla, clave, tipo, detalle))

    clientes = clientes.copy()
    articulos = articulos.copy()
    pedidos = pedidos.copy()
    ventas = ventas.copy()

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

    # Pedidos: cantidad inválida, fecha en otro formato, cliente inexistente, duplicados.
    n = len(pedidos)
    for i in rng.choice(pedidos.index, max(3, int(n * 0.003)), replace=False):
        pedidos.at[i, "cantidad"] = int(rng.choice([0, -1]))
        anota("pedidos", f"{pedidos.at[i, 'pedido_id']}-{pedidos.at[i, 'linea']}",
              "cantidad_invalida", "Cantidad cero o negativa")
    pedidos["fecha_pedido"] = pedidos["fecha_pedido"].astype(object)
    for i in rng.choice(pedidos.index, max(3, int(n * 0.005)), replace=False):
        f = pd.Timestamp(pedidos.at[i, "fecha_pedido"])
        pedidos.at[i, "fecha_pedido"] = f.strftime("%d/%m/%Y")
        anota("pedidos", f"{pedidos.at[i, 'pedido_id']}-{pedidos.at[i, 'linea']}",
              "formato_fecha", "Fecha en formato dd/mm/aaaa")
    for i in rng.choice(pedidos.index, max(2, int(n * 0.002)), replace=False):
        pedidos.at[i, "cliente_id"] = "CLI-9999"
        anota("pedidos", f"{pedidos.at[i, 'pedido_id']}-{pedidos.at[i, 'linea']}",
              "cliente_huerfano", "Cliente que no existe en el maestro")
    dup_p = pedidos.loc[rng.choice(pedidos.index, max(3, int(n * 0.003)),
                                   replace=False)]
    for _, r in dup_p.iterrows():
        anota("pedidos", f"{r.pedido_id}-{r.linea}", "fila_duplicada",
              "Línea de pedido repetida")
    pedidos = pd.concat([pedidos, dup_p], ignore_index=True)

    # Ventas: código en minúsculas y filas duplicadas.
    m = len(ventas)
    for i in rng.choice(ventas.index, max(3, int(m * 0.005)), replace=False):
        ventas.at[i, "articulo_id"] = ventas.at[i, "articulo_id"].lower()
        anota("ventas", ventas.at[i, "factura_id"], "codigo_minusculas",
              "Código de artículo en minúsculas")
    dup_v = ventas.loc[rng.choice(ventas.index, max(3, int(m * 0.003)),
                                  replace=False)]
    for _, r in dup_v.iterrows():
        anota("ventas", r.factura_id, "fila_duplicada", "Factura repetida")
    ventas = pd.concat([ventas, dup_v], ignore_index=True)

    registro = pd.DataFrame(log, columns=["tabla", "clave", "tipo_error", "detalle"])
    return clientes, articulos, pedidos, ventas, registro


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="output", help="carpeta de salida")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--sin-errores", action="store_true",
                    help="genera datos limpios, sin errores inyectados")
    args = ap.parse_args()

    rng = np.random.default_rng(args.seed)
    os.makedirs(args.out, exist_ok=True)

    fecha = build_fecha()
    cuentas = build_cuentas()
    articulos = build_articulos(rng)
    clientes, share = build_clientes(rng)
    pedidos, ventas = build_pedidos_y_ventas(rng, clientes, share, articulos)
    mayor, presupuesto = build_contabilidad(rng, ventas)

    registro = pd.DataFrame(columns=["tabla", "clave", "tipo_error", "detalle"])
    if not args.sin_errores:
        clientes, articulos, pedidos, ventas, registro = inject_errors(
            rng, clientes, articulos, pedidos, ventas)

    salidas = {
        "dim_fecha": fecha, "dim_planta": PLANTAS,
        "dim_centro_coste": CENTROS_COSTE, "dim_cuenta": cuentas,
        "dim_cliente": clientes, "dim_articulo": articulos,
        "pedidos": pedidos, "ventas": ventas,
        "asientos_contables": mayor, "presupuesto": presupuesto,
        "errores_inyectados": registro,
    }
    for nombre, df in salidas.items():
        df.to_csv(os.path.join(args.out, f"{nombre}.csv"), index=False)
        print(f"{nombre:22s} {len(df):>8,d} filas")


if __name__ == "__main__":
    main()
