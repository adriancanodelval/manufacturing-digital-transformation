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
FROM {silver}.compras AS c
INNER JOIN {silver}.precios_estandar AS e
        ON e.material_id = c.material_id
       AND e.anio = YEAR(c.fecha_recepcion)
