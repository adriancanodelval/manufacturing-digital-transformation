-- Plan de cuentas. `signo` dice cómo se lee cada cuenta en el resultado:
-- +1 en ingresos (suman) y -1 en gastos (restan).
SELECT
    c.cuenta,
    c.descripcion,
    c.grupo,
    CASE WHEN c.grupo = 'Ingresos' THEN 1 ELSE -1 END AS signo
FROM {silver}.cuentas AS c
