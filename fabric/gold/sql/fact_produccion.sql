-- Hecho de producción y coste por pieza. Una fila por mes y artículo.
-- Coste estándar = piezas buenas × escandallo del año, por componente.
-- Coste real = coste contable de producción del mes (apuntes de los centros con
-- planta), repartido entre artículos en proporción a su coste estándar, componente
-- a componente. Así el coste real de todos los artículos suma lo mismo que la
-- contabilidad. Las piezas rechazadas no tienen coste estándar: su coste queda
-- dentro del real y aparece como desviación.
-- Componentes: materia prima (600), mano de obra (640 y 642), energía (628) y
-- amortización (681).
-- El reparto se hace a nivel de empresa, no de planta: la contabilidad sintética
-- imputa las compras de materia prima a partes iguales entre las dos plantas.
WITH meses AS (
    SELECT f.anio, f.mes, MIN(f.fecha) AS periodo
    FROM {gold}.dim_fecha AS f
    GROUP BY f.anio, f.mes
),
prod AS (
    SELECT
        p.periodo,
        p.planta_id,
        p.articulo_id,
        p.unidades_producidas,
        p.unidades_rechazadas,
        p.unidades_producidas - p.unidades_rechazadas                   AS unidades_buenas,
        (p.unidades_producidas - p.unidades_rechazadas) * e.materia_prima AS estandar_materia_prima,
        (p.unidades_producidas - p.unidades_rechazadas) * e.mano_obra     AS estandar_mano_obra,
        (p.unidades_producidas - p.unidades_rechazadas) * e.energia       AS estandar_energia,
        (p.unidades_producidas - p.unidades_rechazadas) * e.amortizacion  AS estandar_amortizacion
    FROM {silver}.produccion AS p
    INNER JOIN {silver}.escandallos AS e
            ON e.articulo_id = p.articulo_id
           AND e.anio = YEAR(p.periodo)
),
estandar_mes AS (
    SELECT
        periodo,
        SUM(estandar_materia_prima) AS materia_prima,
        SUM(estandar_mano_obra)     AS mano_obra,
        SUM(estandar_energia)       AS energia,
        SUM(estandar_amortizacion)  AS amortizacion
    FROM prod
    GROUP BY periodo
),
real_mes AS (
    SELECT
        m.periodo,
        SUM(CASE WHEN a.cuenta = '600'          THEN a.importe_debe - a.importe_haber ELSE 0 END) AS materia_prima,
        SUM(CASE WHEN a.cuenta IN ('640', '642') THEN a.importe_debe - a.importe_haber ELSE 0 END) AS mano_obra,
        SUM(CASE WHEN a.cuenta = '628'          THEN a.importe_debe - a.importe_haber ELSE 0 END) AS energia,
        SUM(CASE WHEN a.cuenta = '681'          THEN a.importe_debe - a.importe_haber ELSE 0 END) AS amortizacion
    FROM {silver}.asientos AS a
    INNER JOIN meses AS m
            ON m.anio = YEAR(a.fecha) AND m.mes = MONTH(a.fecha)
    WHERE a.planta_id IS NOT NULL
    GROUP BY m.periodo
),
repartido AS (
    SELECT
        p.*,
        p.estandar_materia_prima * r.materia_prima / NULLIF(s.materia_prima, 0) AS real_materia_prima,
        p.estandar_mano_obra     * r.mano_obra     / NULLIF(s.mano_obra, 0)     AS real_mano_obra,
        p.estandar_energia       * r.energia       / NULLIF(s.energia, 0)       AS real_energia,
        p.estandar_amortizacion  * r.amortizacion  / NULLIF(s.amortizacion, 0)  AS real_amortizacion
    FROM prod AS p
    INNER JOIN estandar_mes AS s ON s.periodo = p.periodo
    INNER JOIN real_mes     AS r ON r.periodo = p.periodo
)
SELECT
    YEAR(x.periodo)  AS anio,
    MONTH(x.periodo) AS mes,
    x.periodo,
    x.planta_id,
    a.articulo_sk,
    x.unidades_producidas,
    x.unidades_rechazadas,
    x.unidades_buenas,
    x.estandar_materia_prima,
    x.estandar_mano_obra,
    x.estandar_energia,
    x.estandar_amortizacion,
    x.estandar_materia_prima + x.estandar_mano_obra + x.estandar_energia + x.estandar_amortizacion AS coste_estandar,
    x.real_materia_prima,
    x.real_mano_obra,
    x.real_energia,
    x.real_amortizacion,
    x.real_materia_prima + x.real_mano_obra + x.real_energia + x.real_amortizacion AS coste_real
FROM repartido AS x
INNER JOIN {gold}.dim_articulo AS a
        ON a.articulo_id = x.articulo_id
       AND x.periodo >= a.effective_from
       AND x.periodo <= a.effective_to
