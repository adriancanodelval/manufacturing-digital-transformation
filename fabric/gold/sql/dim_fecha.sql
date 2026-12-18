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
FROM {silver}.fecha AS f
