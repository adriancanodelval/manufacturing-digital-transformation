-- Real contra presupuesto, por mes, cuenta y centro de coste.
-- Real y presupuesto van en positivo (ingresos y gastos en su sentido natural).
-- desviacion_favorable > 0 significa que el resultado es mejor que el previsto:
-- más ingreso o menos gasto.
WITH real AS (
    SELECT f.anio, f.mes, f.cuenta, f.centro_coste_id,
           SUM(f.importe_resultado) AS resultado
    FROM {gold}.fact_contabilidad AS f
    GROUP BY f.anio, f.mes, f.cuenta, f.centro_coste_id
),
pres AS (
    SELECT p.anio, p.mes, p.cuenta, p.centro_coste_id,
           SUM(p.importe_presupuesto) AS importe_presupuesto
    FROM {gold}.fact_presupuesto AS p
    GROUP BY p.anio, p.mes, p.cuenta, p.centro_coste_id
)
SELECT
    COALESCE(r.anio, p.anio)                       AS anio,
    COALESCE(r.mes, p.mes)                         AS mes,
    COALESCE(r.cuenta, p.cuenta)                   AS cuenta,
    COALESCE(r.centro_coste_id, p.centro_coste_id) AS centro_coste_id,
    c.grupo,
    c.signo,
    COALESCE(r.resultado, 0) * c.signo             AS importe_real,
    COALESCE(p.importe_presupuesto, 0)             AS importe_presupuesto,
    c.signo * (COALESCE(r.resultado, 0) * c.signo
               - COALESCE(p.importe_presupuesto, 0)) AS desviacion_favorable
FROM real AS r
FULL OUTER JOIN pres AS p
        ON p.anio = r.anio AND p.mes = r.mes
       AND p.cuenta = r.cuenta AND p.centro_coste_id = r.centro_coste_id
INNER JOIN {gold}.dim_cuenta AS c
        ON c.cuenta = COALESCE(r.cuenta, p.cuenta)
