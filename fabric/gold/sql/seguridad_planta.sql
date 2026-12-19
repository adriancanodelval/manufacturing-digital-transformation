-- Seguridad por filas: qué plantas ve cada usuario. Una fila por usuario y planta.
-- La usa el rol Planta del modelo semántico, que filtra dim_planta por el
-- usuario conectado (USERPRINCIPALNAME). La mantiene el custodio del dato.
SELECT
    a.usuario,
    a.planta_id
FROM {silver}.asignacion_plantas AS a
