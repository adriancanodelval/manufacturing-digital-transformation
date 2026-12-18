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
FROM {silver}.articulos AS a
