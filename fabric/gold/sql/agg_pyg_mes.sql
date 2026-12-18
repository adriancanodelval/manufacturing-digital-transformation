-- Cuenta de resultados por mes, a nivel empresa, con real y presupuesto.
-- EBITDA = ingresos - aprovisionamientos - personal - otros gastos.
-- Amortización y gastos financieros se muestran aparte y no entran en el EBITDA.
-- El resultado antes de impuestos es EBITDA - amortización - financieros.
SELECT
    a.anio,
    a.mes,
    SUM(CASE WHEN a.grupo = 'Ingresos'           THEN a.importe_real ELSE 0 END) AS ingresos,
    SUM(CASE WHEN a.grupo = 'Aprovisionamientos' THEN a.importe_real ELSE 0 END) AS aprovisionamientos,
    SUM(CASE WHEN a.grupo = 'Personal'           THEN a.importe_real ELSE 0 END) AS personal,
    SUM(CASE WHEN a.grupo = 'Otros gastos'       THEN a.importe_real ELSE 0 END) AS otros_gastos,
    SUM(CASE WHEN a.grupo IN ('Ingresos', 'Aprovisionamientos', 'Personal', 'Otros gastos')
             THEN a.signo * a.importe_real ELSE 0 END)                           AS ebitda,
    SUM(CASE WHEN a.grupo = 'Amortización'       THEN a.importe_real ELSE 0 END) AS amortizacion,
    SUM(CASE WHEN a.grupo = 'Financieros'        THEN a.importe_real ELSE 0 END) AS financieros,
    SUM(a.signo * a.importe_real)                                                AS resultado_antes_impuestos,
    SUM(CASE WHEN a.grupo = 'Ingresos' THEN a.importe_presupuesto ELSE 0 END)    AS ingresos_presupuesto,
    SUM(CASE WHEN a.grupo IN ('Ingresos', 'Aprovisionamientos', 'Personal', 'Otros gastos')
             THEN a.signo * a.importe_presupuesto ELSE 0 END)                    AS ebitda_presupuesto
FROM {gold}.agg_real_vs_presupuesto AS a
GROUP BY a.anio, a.mes
