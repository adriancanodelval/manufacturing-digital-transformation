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

DROP TABLE IF EXISTS wh_gold.dbo.dim_cuenta;
CREATE TABLE wh_gold.dbo.dim_cuenta AS
-- Plan de cuentas. `signo` dice cómo se lee cada cuenta en el resultado:
-- +1 en ingresos (suman) y -1 en gastos (restan).
SELECT
    c.cuenta,
    c.descripcion,
    c.grupo,
    CASE WHEN c.grupo = 'Ingresos' THEN 1 ELSE -1 END AS signo
FROM lh_silver.dbo.cuentas AS c;

DROP TABLE IF EXISTS wh_gold.dbo.dim_centro_coste;
CREATE TABLE wh_gold.dbo.dim_centro_coste AS
-- Centros de coste. Los de producción tienen planta; los generales, no.
SELECT
    cc.centro_coste_id,
    cc.descripcion,
    cc.planta_id,
    p.ciudad AS planta_ciudad
FROM lh_silver.dbo.centros_coste AS cc
LEFT JOIN lh_silver.dbo.plantas AS p ON p.planta_id = cc.planta_id;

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

DROP TABLE IF EXISTS wh_gold.dbo.fact_pedidos;
CREATE TABLE wh_gold.dbo.fact_pedidos AS
-- Hecho de pedidos. Una fila por línea de pedido (entrada de pedidos).
-- Cliente y artículo se enlazan con la versión vigente en la fecha del pedido.
-- El pedido no trae descuento: se estima con el descuento pactado del cliente
-- en esa fecha, igual que hace la facturación.
SELECT
    p.pedido_id,
    p.linea,
    p.fecha_pedido,
    p.fecha_entrega_solicitada,
    c.cliente_sk,
    a.articulo_sk,
    a.planta_id,
    p.cantidad,
    p.precio_unitario,
    c.descuento_pct,
    p.cantidad * p.precio_unitario                              AS importe_bruto,
    p.cantidad * p.precio_unitario * (1 - c.descuento_pct / 100.0) AS importe_neto_estimado
FROM lh_silver.dbo.pedidos AS p
INNER JOIN wh_gold.dbo.dim_cliente AS c
        ON c.cliente_id = p.cliente_id
       AND p.fecha_pedido >= c.effective_from
       AND p.fecha_pedido <= c.effective_to
INNER JOIN wh_gold.dbo.dim_articulo AS a
        ON a.articulo_id = p.articulo_id
       AND p.fecha_pedido >= a.effective_from
       AND p.fecha_pedido <= a.effective_to;

DROP TABLE IF EXISTS wh_gold.dbo.fact_contabilidad;
CREATE TABLE wh_gold.dbo.fact_contabilidad AS
-- Hecho contable. Una fila por apunte del mayor.
-- importe_resultado = haber - debe: positivo en ingresos, negativo en gastos.
-- periodo = primer día del mes. Sirve para enlazar con dim_fecha en el modelo
-- semántico, igual que fact_presupuesto, que solo conoce año y mes.
WITH meses AS (
    SELECT f.anio, f.mes, MIN(f.fecha) AS periodo
    FROM wh_gold.dbo.dim_fecha AS f
    GROUP BY f.anio, f.mes
)
SELECT
    YEAR(a.fecha)  AS anio,
    MONTH(a.fecha) AS mes,
    m.periodo,
    a.fecha,
    a.cuenta,
    a.centro_coste_id,
    a.planta_id,
    a.importe_debe,
    a.importe_haber,
    a.importe_haber - a.importe_debe AS importe_resultado
FROM lh_silver.dbo.asientos AS a
INNER JOIN meses AS m
        ON m.anio = YEAR(a.fecha) AND m.mes = MONTH(a.fecha);

DROP TABLE IF EXISTS wh_gold.dbo.fact_presupuesto;
CREATE TABLE wh_gold.dbo.fact_presupuesto AS
-- Hecho de presupuesto. Una fila por mes, cuenta y centro de coste.
-- El importe va en positivo, tanto en ingresos como en gastos.
-- periodo = primer día del mes, para enlazar con dim_fecha.
WITH meses AS (
    SELECT f.anio, f.mes, MIN(f.fecha) AS periodo
    FROM wh_gold.dbo.dim_fecha AS f
    GROUP BY f.anio, f.mes
)
SELECT
    p.anio,
    p.mes,
    m.periodo,
    p.cuenta,
    p.centro_coste_id,
    p.importe_presupuesto
FROM lh_silver.dbo.presupuesto AS p
INNER JOIN meses AS m
        ON m.anio = p.anio AND m.mes = p.mes;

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

DROP TABLE IF EXISTS wh_gold.dbo.agg_real_vs_presupuesto;
CREATE TABLE wh_gold.dbo.agg_real_vs_presupuesto AS
-- Real contra presupuesto, por mes, cuenta y centro de coste.
-- Real y presupuesto van en positivo (ingresos y gastos en su sentido natural).
-- desviacion_favorable > 0 significa que el resultado es mejor que el previsto:
-- más ingreso o menos gasto.
WITH real AS (
    SELECT f.anio, f.mes, f.cuenta, f.centro_coste_id,
           SUM(f.importe_resultado) AS resultado
    FROM wh_gold.dbo.fact_contabilidad AS f
    GROUP BY f.anio, f.mes, f.cuenta, f.centro_coste_id
),
pres AS (
    SELECT p.anio, p.mes, p.cuenta, p.centro_coste_id,
           SUM(p.importe_presupuesto) AS importe_presupuesto
    FROM wh_gold.dbo.fact_presupuesto AS p
    GROUP BY p.anio, p.mes, p.cuenta, p.centro_coste_id
)
SELECT
    COALESCE(r.anio, p.anio)                       AS anio,
    COALESCE(r.mes, p.mes)                         AS mes,
    COALESCE(r.cuenta, p.cuenta)                   AS cuenta,
    COALESCE(r.centro_coste_id, p.centro_coste_id) AS centro_coste_id,
    c.grupo,
    c.signo,
    COALESCE(r.resultado, 0) * c.signo             AS importe_real,
    COALESCE(p.importe_presupuesto, 0)             AS importe_presupuesto,
    c.signo * (COALESCE(r.resultado, 0) * c.signo
               - COALESCE(p.importe_presupuesto, 0)) AS desviacion_favorable
FROM real AS r
FULL OUTER JOIN pres AS p
        ON p.anio = r.anio AND p.mes = r.mes
       AND p.cuenta = r.cuenta AND p.centro_coste_id = r.centro_coste_id
INNER JOIN wh_gold.dbo.dim_cuenta AS c
        ON c.cuenta = COALESCE(r.cuenta, p.cuenta);

DROP TABLE IF EXISTS wh_gold.dbo.agg_pyg_mes;
CREATE TABLE wh_gold.dbo.agg_pyg_mes AS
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
FROM wh_gold.dbo.agg_real_vs_presupuesto AS a
GROUP BY a.anio, a.mes;

DROP TABLE IF EXISTS wh_gold.dbo.fact_calidad_dato;
CREATE TABLE wh_gold.dbo.fact_calidad_dato AS
-- Resultado de las reglas de calidad de silver, una fila por lote, tabla y regla.
-- Si un lote se ejecuta más de una vez, se conserva el último resultado.
-- fecha_lote es el día del lote en formato aaaa-mm-dd (texto).
WITH ordenado AS (
    SELECT
        d.*,
        ROW_NUMBER() OVER (PARTITION BY d.lote, d.tabla, d.regla ORDER BY d._ts DESC) AS _orden
    FROM lh_silver.dbo.dq_resultados AS d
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
WHERE o._orden = 1;

