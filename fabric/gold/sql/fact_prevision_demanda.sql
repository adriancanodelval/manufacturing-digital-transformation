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
    FROM {gold}.dim_fecha AS f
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
    FROM {gold}.fact_pedidos AS p
    INNER JOIN {gold}.dim_cliente  AS c ON c.cliente_sk  = p.cliente_sk
    INNER JOIN {gold}.dim_articulo AS a ON a.articulo_sk = p.articulo_sk
    GROUP BY c.cliente_id, a.articulo_id,
             YEAR(p.fecha_pedido) * 12 + MONTH(p.fecha_pedido),
             YEAR(p.fecha_entrega_solicitada) * 12 + MONTH(p.fecha_entrega_solicitada)
),
-- Último mes cerrado, y primer mes con toda su demanda: el plazo llega a 45 días,
-- así que a los dos primeros meses les faltan pedidos anteriores a los datos.
limites AS (
    SELECT
        (SELECT MAX(m.idx) FROM meses AS m
         WHERE m.fin <= (SELECT MAX(x.fecha_pedido) FROM {gold}.fact_pedidos AS x)) AS ultimo,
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
INNER JOIN {gold}.dim_cliente AS c
        ON c.cliente_id = s.cliente_id
       AND o.periodo >= c.effective_from
       AND o.periodo <= c.effective_to
INNER JOIN {gold}.dim_articulo AS a
        ON a.articulo_id = s.articulo_id
       AND o.periodo >= a.effective_from
       AND o.periodo <= a.effective_to
