-- Resultado de las reglas de calidad de silver, una fila por lote, tabla y regla.
-- Si un lote se ejecuta más de una vez, se conserva el último resultado.
-- fecha_lote es el día del lote en formato aaaa-mm-dd (texto).
WITH ordenado AS (
    SELECT
        d.*,
        ROW_NUMBER() OVER (PARTITION BY d.lote, d.tabla, d.regla ORDER BY d._ts DESC) AS _orden
    FROM {silver}.dq_resultados AS d
)
SELECT
    o.lote,
    CONCAT(SUBSTRING(o.lote, 1, 4), '-', SUBSTRING(o.lote, 5, 2), '-', SUBSTRING(o.lote, 7, 2)) AS fecha_lote,
    o.tabla,
    o.regla,
    o.accion,
    o.filas_revisadas,
    o.filas_afectadas,
    o.filas_afectadas * 100.0 / NULLIF(o.filas_revisadas, 0) AS pct_afectado
FROM ordenado AS o
WHERE o._orden = 1
