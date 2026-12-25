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

DROP TABLE IF EXISTS wh_gold.dbo.dim_defecto;
CREATE TABLE wh_gold.dbo.dim_defecto AS
-- Dimensión de defectos (catálogo del QMS). Una fila por tipo de defecto.
SELECT
    d.defecto_id,
    d.descripcion AS defecto,
    d.categoria
FROM lh_silver.dbo.defectos AS d;

DROP TABLE IF EXISTS wh_gold.dbo.dim_proveedor;
CREATE TABLE wh_gold.dbo.dim_proveedor AS
-- Dimensión de proveedores de materia prima. Una fila por proveedor.
SELECT
    p.proveedor_id,
    p.nombre AS proveedor,
    p.pais   AS pais_proveedor
FROM lh_silver.dbo.proveedores AS p;

DROP TABLE IF EXISTS wh_gold.dbo.dim_material;
CREATE TABLE wh_gold.dbo.dim_material AS
-- Dimensión de materias primas. Una fila por material.
SELECT
    m.material_id,
    m.descripcion AS material,
    m.grupo       AS grupo_material
FROM lh_silver.dbo.materiales AS m;

DROP TABLE IF EXISTS wh_gold.dbo.seguridad_cliente;
CREATE TABLE wh_gold.dbo.seguridad_cliente AS
-- Seguridad por filas: qué clientes ve cada usuario. Una fila por usuario y cliente.
-- La usa el rol Comercial del modelo semántico, que filtra dim_cliente por el
-- usuario conectado (USERPRINCIPALNAME). La mantiene el custodio del dato.
SELECT
    a.usuario,
    a.cliente_id
FROM lh_silver.dbo.asignacion_clientes AS a;

DROP TABLE IF EXISTS wh_gold.dbo.seguridad_planta;
CREATE TABLE wh_gold.dbo.seguridad_planta AS
-- Seguridad por filas: qué plantas ve cada usuario. Una fila por usuario y planta.
-- La usa el rol Planta del modelo semántico, que filtra dim_planta por el
-- usuario conectado (USERPRINCIPALNAME). La mantiene el custodio del dato.
SELECT
    a.usuario,
    a.planta_id
FROM lh_silver.dbo.asignacion_plantas AS a;

DROP TABLE IF EXISTS wh_gold.dbo.fact_ventas;
CREATE TABLE wh_gold.dbo.fact_ventas AS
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
FROM lh_silver.dbo.ventas AS v
LEFT JOIN lh_silver.dbo.escandallos AS e
       ON e.articulo_id = v.articulo_id
      AND e.anio = YEAR(v.fecha_factura)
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

DROP TABLE IF EXISTS wh_gold.dbo.fact_prevision_demanda;
CREATE TABLE wh_gold.dbo.fact_prevision_demanda AS
-- Hecho de previsión de demanda. Una fila por mes de entrega, cliente y artículo.
-- Demanda = piezas pedidas, en el mes en que el cliente quiere recibirlas.
-- Dos tramos:
--   es_futura = 1: los 6 meses siguientes al último mes cerrado.
--   es_futura = 0: los últimos 12 meses cerrados, previstos como se habría hecho
--                  3 meses antes, solo con los datos de entonces. Miden el error.
-- Método:
--   estadística = (piezas de los 12 meses anteriores / 12) × índice del mes
--   previsión   = cartera + estadística × (1 − cobertura)
-- Índice del mes: estacionalidad de toda la empresa, en euros porque es más estable
-- que en piezas. Cobertura: parte de la demanda de un mes que suele estar ya pedida
-- con esa antelación. Los meses se numeran con idx = año × 12 + mes.
WITH meses AS (
    SELECT f.anio * 12 + f.mes AS idx, f.mes, MIN(f.fecha) AS periodo, MAX(f.fecha) AS fin
    FROM wh_gold.dbo.dim_fecha AS f
    GROUP BY f.anio, f.mes
),
pedidos AS (
    SELECT
        c.cliente_id,
        a.articulo_id,
        YEAR(p.fecha_pedido) * 12 + MONTH(p.fecha_pedido)                         AS idx_pedido,
        YEAR(p.fecha_entrega_solicitada) * 12 + MONTH(p.fecha_entrega_solicitada) AS idx,
        SUM(p.cantidad * 1.0)                                                     AS unidades,
        SUM(p.importe_neto_estimado)                                              AS importe
    FROM wh_gold.dbo.fact_pedidos AS p
    INNER JOIN wh_gold.dbo.dim_cliente  AS c ON c.cliente_sk  = p.cliente_sk
    INNER JOIN wh_gold.dbo.dim_articulo AS a ON a.articulo_sk = p.articulo_sk
    GROUP BY c.cliente_id, a.articulo_id,
             YEAR(p.fecha_pedido) * 12 + MONTH(p.fecha_pedido),
             YEAR(p.fecha_entrega_solicitada) * 12 + MONTH(p.fecha_entrega_solicitada)
),
-- Último mes cerrado, y primer mes con toda su demanda: el plazo llega a 45 días,
-- así que a los dos primeros meses les faltan pedidos anteriores a los datos.
limites AS (
    SELECT
        (SELECT MAX(m.idx) FROM meses AS m
         WHERE m.fin <= (SELECT MAX(x.fecha_pedido) FROM wh_gold.dbo.fact_pedidos AS x)) AS ultimo,
        (SELECT MIN(p.idx_pedido) + 2 FROM pedidos AS p)                            AS primero
),
objetivos AS (
    SELECT
        m.idx,
        m.mes,
        m.periodo,
        CASE WHEN m.idx > l.ultimo THEN 1 ELSE 0 END                AS es_futura,
        CASE WHEN m.idx > l.ultimo THEN l.ultimo ELSE m.idx - 3 END AS corte
    FROM meses AS m
    CROSS JOIN limites AS l
    WHERE m.idx > l.ultimo - 12
      AND m.idx <= l.ultimo + 6
),
cortes AS (
    SELECT DISTINCT o.corte FROM objetivos AS o
),
-- Estacionalidad vista desde cada corte: cada mes frente a la media de los 12 que lo rodean.
total_mes AS (
    SELECT k.corte, p.idx, SUM(p.importe) AS importe
    FROM cortes AS k
    CROSS JOIN limites AS l
    INNER JOIN pedidos AS p ON p.idx >= l.primero AND p.idx <= k.corte
    GROUP BY k.corte, p.idx
),
relativo AS (
    SELECT
        t.corte,
        (t.idx - 1) % 12 + 1 AS mes,
        t.importe / AVG(t.importe) OVER (PARTITION BY t.corte ORDER BY t.idx
                                         ROWS BETWEEN 6 PRECEDING AND 5 FOLLOWING) AS relativo
    FROM total_mes AS t
),
indice_bruto AS (
    SELECT r.corte, r.mes, AVG(r.relativo) AS indice
    FROM relativo AS r
    GROUP BY r.corte, r.mes
),
indice AS (
    SELECT i.corte, i.mes, i.indice / AVG(i.indice) OVER (PARTITION BY i.corte) AS indice
    FROM indice_bruto AS i
),
-- Qué parte de la demanda estaba pedida con la misma antelación, en los 12 meses anteriores.
cobertura AS (
    SELECT
        o.idx,
        SUM(CASE WHEN p.idx_pedido <= p.idx - (o.idx - o.corte) THEN p.unidades ELSE 0 END)
            / SUM(p.unidades) AS cobertura
    FROM objetivos AS o
    INNER JOIN pedidos AS p ON p.idx > o.corte - 12 AND p.idx <= o.corte
    GROUP BY o.idx
),
base AS (
    SELECT
        k.corte,
        p.cliente_id,
        p.articulo_id,
        SUM(p.unidades) / 12              AS unidades_mes,
        SUM(p.importe) / SUM(p.unidades)  AS precio
    FROM cortes AS k
    INNER JOIN pedidos AS p ON p.idx > k.corte - 12 AND p.idx <= k.corte
    GROUP BY k.corte, p.cliente_id, p.articulo_id
),
-- Una fila por concepto; después se suman por mes, cliente y artículo.
partes AS (
    SELECT o.idx, b.cliente_id, b.articulo_id,
           b.unidades_mes * i.indice * (1 - v.cobertura)            AS u_estadistica,
           b.unidades_mes * i.indice * (1 - v.cobertura) * b.precio AS i_estadistica,
           0.0 AS u_cartera, 0.0 AS i_cartera, 0.0 AS u_real, 0.0 AS i_real, 0.0 AS u_anterior, 0.0 AS i_anterior
    FROM objetivos AS o
    INNER JOIN base      AS b ON b.corte = o.corte
    INNER JOIN indice    AS i ON i.corte = o.corte AND i.mes = o.mes
    INNER JOIN cobertura AS v ON v.idx = o.idx
    UNION ALL
    SELECT o.idx, p.cliente_id, p.articulo_id, 0.0, 0.0, p.unidades, p.importe, 0.0, 0.0, 0.0, 0.0
    FROM objetivos AS o
    INNER JOIN pedidos AS p ON p.idx = o.idx AND p.idx_pedido <= o.corte
    UNION ALL
    SELECT o.idx, p.cliente_id, p.articulo_id, 0.0, 0.0, 0.0, 0.0, p.unidades, p.importe, 0.0, 0.0
    FROM objetivos AS o
    INNER JOIN pedidos AS p ON p.idx = o.idx
    WHERE o.es_futura = 0
    UNION ALL
    SELECT o.idx, p.cliente_id, p.articulo_id, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, p.unidades, p.importe
    FROM objetivos AS o
    INNER JOIN pedidos AS p ON p.idx = o.idx - 12
),
sumado AS (
    SELECT
        x.idx, x.cliente_id, x.articulo_id,
        SUM(x.u_estadistica) AS u_estadistica, SUM(x.i_estadistica) AS i_estadistica,
        SUM(x.u_cartera)     AS u_cartera,     SUM(x.i_cartera)     AS i_cartera,
        SUM(x.u_real)        AS u_real,        SUM(x.i_real)        AS i_real,
        SUM(x.u_anterior)    AS u_anterior,    SUM(x.i_anterior)    AS i_anterior
    FROM partes AS x
    GROUP BY x.idx, x.cliente_id, x.articulo_id
)
SELECT
    o.periodo,
    o.es_futura,
    o.idx - o.corte                                       AS meses_antelacion,
    c.cliente_sk,
    a.articulo_sk,
    a.planta_id,
    ROUND(s.u_cartera + s.u_estadistica, 2)                AS unidades_prevision,
    ROUND(s.i_cartera + s.i_estadistica, 2)                AS importe_prevision,
    ROUND(s.u_cartera, 2)                                  AS unidades_cartera,
    ROUND(s.i_cartera, 2)                                  AS importe_cartera,
    CASE WHEN o.es_futura = 0 THEN ROUND(s.u_real, 2) END  AS unidades_real,
    CASE WHEN o.es_futura = 0 THEN ROUND(s.i_real, 2) END  AS importe_real,
    ROUND(s.u_anterior, 2)                                 AS unidades_anio_anterior,
    ROUND(s.i_anterior, 2)                                 AS importe_anio_anterior
FROM sumado AS s
INNER JOIN objetivos AS o ON o.idx = s.idx
INNER JOIN wh_gold.dbo.dim_cliente AS c
        ON c.cliente_id = s.cliente_id
       AND o.periodo >= c.effective_from
       AND o.periodo <= c.effective_to
INNER JOIN wh_gold.dbo.dim_articulo AS a
        ON a.articulo_id = s.articulo_id
       AND o.periodo >= a.effective_from
       AND o.periodo <= a.effective_to;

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

DROP TABLE IF EXISTS wh_gold.dbo.fact_produccion;
CREATE TABLE wh_gold.dbo.fact_produccion AS
-- Hecho de producción y coste por pieza. Una fila por mes y artículo.
-- Coste estándar = piezas buenas × escandallo del año, por componente.
-- Coste real = coste contable de producción del mes (apuntes de los centros con
-- planta), repartido entre artículos en proporción a su coste estándar, componente
-- a componente. Así el coste real de todos los artículos suma lo mismo que la
-- contabilidad. Las piezas rechazadas no tienen coste estándar: su coste queda
-- dentro del real y aparece como desviación.
-- Componentes: materia prima (600), mano de obra (640 y 642), energía (628) y
-- amortización (681).
-- El reparto se hace a nivel de empresa, no de planta: la contabilidad sintética
-- imputa las compras de materia prima a partes iguales entre las dos plantas.
WITH meses AS (
    SELECT f.anio, f.mes, MIN(f.fecha) AS periodo
    FROM wh_gold.dbo.dim_fecha AS f
    GROUP BY f.anio, f.mes
),
prod AS (
    SELECT
        p.periodo,
        p.planta_id,
        p.articulo_id,
        p.unidades_producidas,
        p.unidades_rechazadas,
        p.unidades_producidas - p.unidades_rechazadas                   AS unidades_buenas,
        (p.unidades_producidas - p.unidades_rechazadas) * e.materia_prima AS estandar_materia_prima,
        (p.unidades_producidas - p.unidades_rechazadas) * e.mano_obra     AS estandar_mano_obra,
        (p.unidades_producidas - p.unidades_rechazadas) * e.energia       AS estandar_energia,
        (p.unidades_producidas - p.unidades_rechazadas) * e.amortizacion  AS estandar_amortizacion
    FROM lh_silver.dbo.produccion AS p
    INNER JOIN lh_silver.dbo.escandallos AS e
            ON e.articulo_id = p.articulo_id
           AND e.anio = YEAR(p.periodo)
),
estandar_mes AS (
    SELECT
        periodo,
        SUM(estandar_materia_prima) AS materia_prima,
        SUM(estandar_mano_obra)     AS mano_obra,
        SUM(estandar_energia)       AS energia,
        SUM(estandar_amortizacion)  AS amortizacion
    FROM prod
    GROUP BY periodo
),
real_mes AS (
    SELECT
        m.periodo,
        SUM(CASE WHEN a.cuenta = '600'          THEN a.importe_debe - a.importe_haber ELSE 0 END) AS materia_prima,
        SUM(CASE WHEN a.cuenta IN ('640', '642') THEN a.importe_debe - a.importe_haber ELSE 0 END) AS mano_obra,
        SUM(CASE WHEN a.cuenta = '628'          THEN a.importe_debe - a.importe_haber ELSE 0 END) AS energia,
        SUM(CASE WHEN a.cuenta = '681'          THEN a.importe_debe - a.importe_haber ELSE 0 END) AS amortizacion
    FROM lh_silver.dbo.asientos AS a
    INNER JOIN meses AS m
            ON m.anio = YEAR(a.fecha) AND m.mes = MONTH(a.fecha)
    WHERE a.planta_id IS NOT NULL
    GROUP BY m.periodo
),
repartido AS (
    SELECT
        p.*,
        p.estandar_materia_prima * r.materia_prima / NULLIF(s.materia_prima, 0) AS real_materia_prima,
        p.estandar_mano_obra     * r.mano_obra     / NULLIF(s.mano_obra, 0)     AS real_mano_obra,
        p.estandar_energia       * r.energia       / NULLIF(s.energia, 0)       AS real_energia,
        p.estandar_amortizacion  * r.amortizacion  / NULLIF(s.amortizacion, 0)  AS real_amortizacion
    FROM prod AS p
    INNER JOIN estandar_mes AS s ON s.periodo = p.periodo
    INNER JOIN real_mes     AS r ON r.periodo = p.periodo
)
SELECT
    YEAR(x.periodo)  AS anio,
    MONTH(x.periodo) AS mes,
    x.periodo,
    x.planta_id,
    a.articulo_sk,
    x.unidades_producidas,
    x.unidades_rechazadas,
    x.unidades_buenas,
    x.estandar_materia_prima,
    x.estandar_mano_obra,
    x.estandar_energia,
    x.estandar_amortizacion,
    x.estandar_materia_prima + x.estandar_mano_obra + x.estandar_energia + x.estandar_amortizacion AS coste_estandar,
    x.real_materia_prima,
    x.real_mano_obra,
    x.real_energia,
    x.real_amortizacion,
    x.real_materia_prima + x.real_mano_obra + x.real_energia + x.real_amortizacion AS coste_real
FROM repartido AS x
INNER JOIN wh_gold.dbo.dim_articulo AS a
        ON a.articulo_id = x.articulo_id
       AND x.periodo >= a.effective_from
       AND x.periodo <= a.effective_to;

DROP TABLE IF EXISTS wh_gold.dbo.fact_no_conformidades;
CREATE TABLE wh_gold.dbo.fact_no_conformidades AS
-- Hecho de no conformidades internas. Una fila por no conformidad.
-- Cliente y artículo se enlazan con la versión vigente en la fecha de detección.
-- coste_chatarra = piezas perdidas × coste estándar del escandallo de ese año.
-- coste_retrabajo = lo que costó recuperar las piezas, según el QMS.
-- El coste de la chatarra ya está dentro del coste real de fact_produccion: aquí
-- se pone en euros para medirlo, no es un gasto añadido.
SELECT
    n.nc_id,
    n.fecha_deteccion,
    n.fecha_cierre,
    n.pedido_id,
    n.linea_pedido,
    c.cliente_sk,
    a.articulo_sk,
    n.planta_id,
    n.defecto_id,
    n.disposicion,
    n.unidades_afectadas,
    CASE WHEN n.disposicion = 'CHATARRA' THEN n.unidades_afectadas ELSE 0 END AS unidades_chatarra,
    CASE WHEN n.disposicion = 'CHATARRA'
         THEN n.unidades_afectadas * (e.materia_prima + e.mano_obra + e.energia + e.amortizacion)
         ELSE 0 END AS coste_chatarra,
    n.coste_retrabajo
FROM lh_silver.dbo.no_conformidades AS n
LEFT JOIN lh_silver.dbo.escandallos AS e
       ON e.articulo_id = n.articulo_id
      AND e.anio = YEAR(n.fecha_deteccion)
INNER JOIN wh_gold.dbo.dim_cliente AS c
        ON c.cliente_id = n.cliente_id
       AND n.fecha_deteccion >= c.effective_from
       AND n.fecha_deteccion <= c.effective_to
INNER JOIN wh_gold.dbo.dim_articulo AS a
        ON a.articulo_id = n.articulo_id
       AND n.fecha_deteccion >= a.effective_from
       AND n.fecha_deteccion <= a.effective_to;

DROP TABLE IF EXISTS wh_gold.dbo.fact_reclamaciones;
CREATE TABLE wh_gold.dbo.fact_reclamaciones AS
-- Hecho de reclamaciones de cliente. Una fila por reclamación.
-- Cliente y artículo se enlazan con la versión vigente en la fecha de la reclamación.
-- unidades_defectuosas son las confirmadas: 0 si se rechaza y, mientras sigue
-- abierta, las reclamadas (dato provisional). Es el numerador del PPM de cliente.
-- coste_reposicion = piezas defectuosas × coste estándar del escandallo de ese año.
WITH valoradas AS (
    SELECT
        r.*,
        r.unidades_defectuosas
            * (e.materia_prima + e.mano_obra + e.energia + e.amortizacion) AS coste_reposicion
    FROM lh_silver.dbo.reclamaciones AS r
    LEFT JOIN lh_silver.dbo.escandallos AS e
           ON e.articulo_id = r.articulo_id
          AND e.anio = YEAR(r.fecha_reclamacion)
)
SELECT
    r.reclamacion_id,
    r.fecha_reclamacion,
    r.fecha_cierre,
    r.estado,
    r.pedido_id,
    r.linea_pedido,
    r.factura_id,
    c.cliente_sk,
    a.articulo_sk,
    r.planta_id,
    r.defecto_id,
    r.unidades_reclamadas,
    r.unidades_defectuosas,
    r.coste_reposicion,
    r.coste_logistica,
    r.cargo_cliente,
    r.coste_reposicion + r.coste_logistica + r.cargo_cliente AS coste_reclamacion
FROM valoradas AS r
INNER JOIN wh_gold.dbo.dim_cliente AS c
        ON c.cliente_id = r.cliente_id
       AND r.fecha_reclamacion >= c.effective_from
       AND r.fecha_reclamacion <= c.effective_to
INNER JOIN wh_gold.dbo.dim_articulo AS a
        ON a.articulo_id = r.articulo_id
       AND r.fecha_reclamacion >= a.effective_from
       AND r.fecha_reclamacion <= a.effective_to;

DROP TABLE IF EXISTS wh_gold.dbo.fact_compras;
CREATE TABLE wh_gold.dbo.fact_compras AS
-- Hecho de compras de materia prima. Una fila por entrega recibida.
-- importe_estandar = los mismos kilos al precio estándar de ese año.
-- importe - importe_estandar es lo que se paga de más o de menos por el precio.
-- El resto del sobrecoste de materia prima es consumo: importe_estandar menos el
-- estándar de fact_produccion, que solo cuenta el material de las piezas buenas.
SELECT
    c.compra_id,
    c.fecha_pedido,
    c.fecha_prevista,
    c.fecha_recepcion,
    c.proveedor_id,
    c.material_id,
    c.planta_id,
    c.cantidad_kg,
    c.precio_kg,
    e.precio_estandar,
    c.importe,
    c.cantidad_kg * e.precio_estandar                                    AS importe_estandar,
    DATEDIFF(day, c.fecha_pedido, c.fecha_recepcion)                     AS plazo_dias,
    CASE WHEN c.fecha_recepcion <= c.fecha_prevista THEN 1 ELSE 0 END    AS a_tiempo
FROM lh_silver.dbo.compras AS c
INNER JOIN lh_silver.dbo.precios_estandar AS e
        ON e.material_id = c.material_id
       AND e.anio = YEAR(c.fecha_recepcion);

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

