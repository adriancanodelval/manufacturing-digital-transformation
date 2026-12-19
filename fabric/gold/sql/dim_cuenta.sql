-- Plan de cuentas. `signo` dice cómo se lee cada cuenta en el resultado:
-- +1 en ingresos (suman) y -1 en gastos (restan).
-- `orden_grupo` ordena los grupos como en una cuenta de resultados.
SELECT
    c.cuenta,
    c.descripcion,
    c.grupo,
    CASE WHEN c.grupo = 'Ingresos' THEN 1 ELSE -1 END AS signo,
    CASE c.grupo
        WHEN 'Ingresos'           THEN 1
        WHEN 'Aprovisionamientos' THEN 2
        WHEN 'Personal'           THEN 3
        WHEN 'Otros gastos'       THEN 4
        WHEN 'Amortización'       THEN 5
        WHEN 'Financieros'        THEN 6
        ELSE 9
    END AS orden_grupo
FROM {silver}.cuentas AS c
