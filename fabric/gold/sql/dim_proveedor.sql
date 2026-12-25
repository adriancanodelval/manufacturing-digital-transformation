-- Dimensión de proveedores de materia prima. Una fila por proveedor.
SELECT
    p.proveedor_id,
    p.nombre AS proveedor,
    p.pais   AS pais_proveedor
FROM {silver}.proveedores AS p
