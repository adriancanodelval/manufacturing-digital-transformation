-- Dimensión de clientes con historia (SCD tipo 2). Una fila por versión.
-- cliente_sk = cliente_id + '_' + effective_from: única por versión y estable entre cargas.
-- La versión vigente tiene is_current = 1 y effective_to = 9999-12-31.
SELECT
    c.cliente_sk,
    c.cliente_id,
    c.nombre,
    c.pais,
    CASE WHEN c.pais = 'España' THEN 0 ELSE 1 END AS es_exportacion,
    c.segmento,
    c.condiciones_pago_dias,
    c.descuento_pct,
    c.effective_from,
    c.effective_to,
    c.is_current
FROM {silver}.clientes AS c
