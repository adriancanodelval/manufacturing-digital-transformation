-- Dimensión de plantas. Una fila por planta.
SELECT
    p.planta_id,
    p.ciudad,
    p.proceso,
    p.region
FROM {silver}.plantas AS p
