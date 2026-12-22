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
FROM {silver}.no_conformidades AS n
LEFT JOIN {silver}.escandallos AS e
       ON e.articulo_id = n.articulo_id
      AND e.anio = YEAR(n.fecha_deteccion)
INNER JOIN {gold}.dim_cliente AS c
        ON c.cliente_id = n.cliente_id
       AND n.fecha_deteccion >= c.effective_from
       AND n.fecha_deteccion <= c.effective_to
INNER JOIN {gold}.dim_articulo AS a
        ON a.articulo_id = n.articulo_id
       AND n.fecha_deteccion >= a.effective_from
       AND n.fecha_deteccion <= a.effective_to
