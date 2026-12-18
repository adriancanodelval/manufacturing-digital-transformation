-- Hecho de presupuesto. Una fila por mes, cuenta y centro de coste.
-- El importe va en positivo, tanto en ingresos como en gastos.
SELECT
    p.anio,
    p.mes,
    p.cuenta,
    p.centro_coste_id,
    p.importe_presupuesto
FROM {silver}.presupuesto AS p
