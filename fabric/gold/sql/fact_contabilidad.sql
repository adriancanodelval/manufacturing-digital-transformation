-- Hecho contable. Una fila por apunte del mayor.
-- importe_resultado = haber - debe: positivo en ingresos, negativo en gastos.
-- periodo = primer día del mes. Sirve para enlazar con dim_fecha en el modelo
-- semántico, igual que fact_presupuesto, que solo conoce año y mes.
WITH meses AS (
    SELECT f.anio, f.mes, MIN(f.fecha) AS periodo
    FROM {gold}.dim_fecha AS f
    GROUP BY f.anio, f.mes
)
SELECT
    YEAR(a.fecha)  AS anio,
    MONTH(a.fecha) AS mes,
    m.periodo,
    a.fecha,
    a.cuenta,
    a.centro_coste_id,
    a.planta_id,
    a.importe_debe,
    a.importe_haber,
    a.importe_haber - a.importe_debe AS importe_resultado
FROM {silver}.asientos AS a
INNER JOIN meses AS m
        ON m.anio = YEAR(a.fecha) AND m.mes = MONTH(a.fecha)
