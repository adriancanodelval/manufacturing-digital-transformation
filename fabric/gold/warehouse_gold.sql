-- Generado por fabric/gold/gold_build.py. No editar a mano.
-- Ejecutar en el Warehouse wh_gold.

DROP TABLE IF EXISTS wh_gold.dbo.dim_planta;
CREATE TABLE wh_gold.dbo.dim_planta AS
-- Dimensión de plantas. Una fila por planta.
SELECT
    p.planta_id,
    p.ciudad,
    p.proceso,
    p.region
FROM lh_silver.dbo.plantas AS p;

DROP TABLE IF EXISTS wh_gold.dbo.dim_fecha;
CREATE TABLE wh_gold.dbo.dim_fecha AS
-- Dimensión de fecha. Una fila por día.
SELECT
    f.fecha,
    f.anio,
    f.trimestre,
    f.mes,
    f.nombre_mes,
    f.semana_iso,
    f.dia_semana,
    f.es_laborable
FROM lh_silver.dbo.fecha AS f;

DROP TABLE IF EXISTS wh_gold.dbo.dim_cliente;
CREATE TABLE wh_gold.dbo.dim_cliente AS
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
FROM lh_silver.dbo.clientes AS c;

DROP TABLE IF EXISTS wh_gold.dbo.dim_articulo;
CREATE TABLE wh_gold.dbo.dim_articulo AS
-- Dimensión de artículos con historia (SCD tipo 2). Una fila por versión.
-- articulo_sk = articulo_id + '_' + effective_from: única por versión y estable entre cargas.
SELECT
    a.articulo_sk,
    a.articulo_id,
    a.descripcion,
    a.familia,
    a.planta_id,
    a.unidad_medida,
    a.precio_lista,
    a.coste_estandar,
    a.es_postventa,
    a.effective_from,
    a.effective_to,
    a.is_current
FROM lh_silver.dbo.articulos AS a;

DROP TABLE IF EXISTS wh_gold.dbo.fact_ventas;
CREATE TABLE wh_gold.dbo.fact_ventas AS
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
FROM lh_silver.dbo.ventas AS v
INNER JOIN wh_gold.dbo.dim_cliente AS c
        ON c.cliente_id = v.cliente_id
       AND v.fecha_factura >= c.effective_from
       AND v.fecha_factura <= c.effective_to
INNER JOIN wh_gold.dbo.dim_articulo AS a
        ON a.articulo_id = v.articulo_id
       AND v.fecha_factura >= a.effective_from
       AND v.fecha_factura <= a.effective_to;

DROP TABLE IF EXISTS wh_gold.dbo.agg_margen_cliente_anio;
CREATE TABLE wh_gold.dbo.agg_margen_cliente_anio AS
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
FROM wh_gold.dbo.fact_ventas AS v
INNER JOIN wh_gold.dbo.dim_fecha   AS f  ON f.fecha        = v.fecha_factura
INNER JOIN wh_gold.dbo.dim_cliente AS cv ON cv.cliente_sk  = v.cliente_sk
INNER JOIN wh_gold.dbo.dim_cliente AS c  ON c.cliente_id   = cv.cliente_id
                                   AND c.is_current   = 1
GROUP BY f.anio, c.cliente_id, c.nombre, c.segmento, c.es_exportacion;

