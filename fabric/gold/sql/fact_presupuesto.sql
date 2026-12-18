-- Hecho de presupuesto. Una fila por mes, cuenta y centro de coste.
-- El importe va en positivo, tanto en ingresos como en gastos.
-- periodo = primer día del mes, para enlazar con dim_fecha.
WITH meses AS (
    SELECT f.anio, f.mes, MIN(f.fecha) AS periodo
    FROM {gold}.dim_fecha AS f
    GROUP BY f.anio, f.mes
)
SELECT
    p.anio,
    p.mes,
    m.periodo,
    p.cuenta,
    p.centro_coste_id,
    p.importe_presupuesto
FROM {silver}.presupuesto AS p
INNER JOIN meses AS m
        ON m.anio = p.anio AND m.mes = p.mes
