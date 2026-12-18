-- Centros de coste. Los de producción tienen planta; los generales, no.
SELECT
    cc.centro_coste_id,
    cc.descripcion,
    cc.planta_id,
    p.ciudad AS planta_ciudad
FROM {silver}.centros_coste AS cc
LEFT JOIN {silver}.plantas AS p ON p.planta_id = cc.planta_id
