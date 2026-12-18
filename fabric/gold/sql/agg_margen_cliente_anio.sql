-- Ventas y margen por cliente y año. Responde a "¿cuánto ganamos con cada cliente?".
-- Se agrupa por cliente (no por versión) y se muestran los datos vigentes del cliente.
SELECT
    f.anio,
    c.cliente_id,
    c.nombre,
    c.segmento,
    c.es_exportacion,
    SUM(v.importe_neto)                                    AS ventas_netas,
    SUM(v.coste_estandar)                                  AS coste_estandar,
    SUM(v.margen_bruto)                                    AS margen_bruto,
    SUM(v.margen_bruto) * 100.0 / NULLIF(SUM(v.importe_neto), 0) AS margen_pct
FROM {gold}.fact_ventas AS v
INNER JOIN {gold}.dim_fecha   AS f  ON f.fecha        = v.fecha_factura
INNER JOIN {gold}.dim_cliente AS cv ON cv.cliente_sk  = v.cliente_sk
INNER JOIN {gold}.dim_cliente AS c  ON c.cliente_id   = cv.cliente_id
                                   AND c.is_current   = 1
GROUP BY f.anio, c.cliente_id, c.nombre, c.segmento, c.es_exportacion
