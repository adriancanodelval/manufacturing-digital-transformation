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
FROM {silver}.pedidos AS p
INNER JOIN {gold}.dim_cliente AS c
        ON c.cliente_id = p.cliente_id
       AND p.fecha_pedido >= c.effective_from
       AND p.fecha_pedido <= c.effective_to
INNER JOIN {gold}.dim_articulo AS a
        ON a.articulo_id = p.articulo_id
       AND p.fecha_pedido >= a.effective_from
       AND p.fecha_pedido <= a.effective_to
