-- Dimensión de materias primas. Una fila por material.
SELECT
    m.material_id,
    m.descripcion AS material,
    m.grupo       AS grupo_material
FROM {silver}.materiales AS m
