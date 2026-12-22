-- Dimensión de defectos (catálogo del QMS). Una fila por tipo de defecto.
SELECT
    d.defecto_id,
    d.descripcion AS defecto,
    d.categoria
FROM {silver}.defectos AS d
