-- Hecho de ventas. Una fila por línea de factura o abono.
-- Los abonos llevan cantidad e importe en negativo.
-- Cada línea enlaza con la versión del cliente y del artículo vigente
-- en la fecha de la factura (join temporal de SCD2).
-- coste_variable = parte variable del coste estándar (materia prima, mano de
-- obra directa y energía) según el escandallo del artículo. Sirve para el
-- margen de contribución. La amortización es el coste fijo que queda fuera.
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
    v.importe_neto - v.coste_estandar AS margen_bruto,
    v.coste_estandar * (e.materia_prima + e.mano_obra + e.energia)
        / NULLIF(e.materia_prima + e.mano_obra + e.energia + e.amortizacion, 0) AS coste_variable
FROM {silver}.ventas AS v
LEFT JOIN {silver}.escandallos AS e
       ON e.articulo_id = v.articulo_id
      AND e.anio = YEAR(v.fecha_factura)
INNER JOIN {gold}.dim_cliente AS c
        ON c.cliente_id = v.cliente_id
       AND v.fecha_factura >= c.effective_from
       AND v.fecha_factura <= c.effective_to
INNER JOIN {gold}.dim_articulo AS a
        ON a.articulo_id = v.articulo_id
       AND v.fecha_factura >= a.effective_from
       AND v.fecha_factura <= a.effective_to
