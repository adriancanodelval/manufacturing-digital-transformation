-- Seguridad por filas: qué clientes ve cada usuario. Una fila por usuario y cliente.
-- La usa el rol Comercial del modelo semántico, que filtra dim_cliente por el
-- usuario conectado (USERPRINCIPALNAME). La mantiene el custodio del dato.
SELECT
    a.usuario,
    a.cliente_id
FROM {silver}.asignacion_clientes AS a
