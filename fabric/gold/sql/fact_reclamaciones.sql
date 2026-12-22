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
    FROM {silver}.reclamaciones AS r
    LEFT JOIN {silver}.escandallos AS e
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
INNER JOIN {gold}.dim_cliente AS c
        ON c.cliente_id = r.cliente_id
       AND r.fecha_reclamacion >= c.effective_from
       AND r.fecha_reclamacion <= c.effective_to
INNER JOIN {gold}.dim_articulo AS a
        ON a.articulo_id = r.articulo_id
       AND r.fecha_reclamacion >= a.effective_from
       AND r.fecha_reclamacion <= a.effective_to
