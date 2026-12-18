-- Hecho contable. Una fila por apunte del mayor.
-- importe_resultado = haber - debe: positivo en ingresos, negativo en gastos.
SELECT
    YEAR(a.fecha)  AS anio,
    MONTH(a.fecha) AS mes,
    a.fecha,
    a.cuenta,
    a.centro_coste_id,
    a.planta_id,
    a.importe_debe,
    a.importe_haber,
    a.importe_haber - a.importe_debe AS importe_resultado
FROM {silver}.asientos AS a
