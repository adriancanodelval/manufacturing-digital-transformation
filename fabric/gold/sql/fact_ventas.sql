-- Hecho de ventas. Una fila por línea de factura o abono.
-- Los abonos llevan cantidad e importe en negativo.
-- Cada línea enlaza con la versión del cliente y del artículo vigente
-- en la fecha de la factura (join temporal de SCD2).
SELECT
    v.factura_id,
    v.linea,
    v.fecha_factura,
    c.cliente_sk,
    a.articulo_sk,
    v.planta_id,
    v.tipo_doc,
    v.cantidad,
    v.precio_unitario,
    v.descuento_pct,
    v.importe_neto,
    v.coste_estandar,
    v.importe_neto - v.coste_estandar AS margen_bruto
FROM {silver}.ventas AS v
INNER JOIN {gold}.dim_cliente AS c
        ON c.cliente_id = v.cliente_id
       AND v.fecha_factura >= c.effective_from
       AND v.fecha_factura <= c.effective_to
INNER JOIN {gold}.dim_articulo AS a
        ON a.articulo_id = v.articulo_id
       AND v.fecha_factura >= a.effective_from
       AND v.fecha_factura <= a.effective_to
