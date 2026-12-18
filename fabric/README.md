# Capas de datos en Fabric: ventas, pedidos y finanzas

Código de las fases 1 y 2. Lleva ventas, clientes, pedidos, contabilidad y presupuesto de IAC de punta a punta: desde el CSV de origen hasta un modelo en estrella listo para Power BI.

Diseño general en [arquitectura-fabric](../docs/02-arquitectura/arquitectura-fabric.md).

## Flujo

```
CSV de origen → bronze → silver → gold
                 texto    limpio   estrella
```

| Capa | Dónde | Qué hace | Código |
|---|---|---|---|
| Bronze | Lakehouse `lh_bronze` | Copia fiel del origen, todo como texto, con lote y fecha de carga. Solo añade filas. | `bronze/bronze_ingesta.py` |
| Silver | Lakehouse `lh_silver` | Tipa, normaliza, quita duplicados, aparta filas malas a cuarentena, registra cada regla y construye el historial (SCD2) de clientes y artículos. | `silver/silver_transform.py` |
| Gold | Warehouse `wh_gold` | Dimensiones, hechos y agregados de margen, real contra presupuesto y cuenta de resultados. | `gold/sql/*.sql` |

## Tablas de gold

| Tabla | Contenido |
|---|---|
| `dim_cliente` | Una **versión** de cliente por fila (SCD2), con país, segmento y si es exportación |
| `dim_articulo` | Una **versión** de artículo por fila (SCD2), con familia, planta y coste estándar |
| `dim_planta` | Logroño y Calahorra |
| `dim_fecha` | Un día por fila |
| `fact_ventas` | Una línea de factura o abono, con importe, coste y margen bruto |
| `fact_pedidos` | Una línea de pedido. Importe bruto y neto estimado con el descuento del cliente en esa fecha |
| `dim_cuenta` | Plan de cuentas, con `signo` (+1 ingresos, −1 gastos) |
| `dim_centro_coste` | Centros de coste y su planta |
| `fact_contabilidad` | Un apunte del mayor, con `importe_resultado` = haber − debe y `periodo` (primer día del mes) |
| `fact_presupuesto` | Presupuesto por mes, cuenta y centro de coste, con `periodo` (primer día del mes) |
| `fact_calidad_dato` | Resultado de las reglas de calidad: última ejecución por lote, tabla y regla, con filas revisadas y afectadas |
| `agg_margen_cliente_anio` | Ventas, coste y margen por cliente y año |
| `agg_real_vs_presupuesto` | Real, presupuesto y desviación favorable por mes, cuenta y centro |
| `agg_pyg_mes` | Cuenta de resultados mensual: ingresos, gastos, EBITDA y resultado antes de impuestos, con presupuesto |

## Historial de cambios (SCD tipo 2)

Clientes y artículos guardan su historia. Si cambia un atributo (por ejemplo, el segmento de un cliente o el precio de un artículo), no se pisa el valor: se cierra la versión antigua y se abre una nueva.

| Columna | Significado |
|---|---|
| `cliente_sk` / `articulo_sk` | Clave de la versión: `código_effective_from`, por ejemplo `CLI-0003_2026-06-01`. Única y estable entre cargas |
| `effective_from` | Primer día en que vale esta versión. La primera versión de cada código empieza el `1900-01-01` |
| `effective_to` | Último día en que vale. Es el día anterior al inicio de la versión siguiente. La vigente termina el `9999-12-31` |
| `is_current` | 1 en la versión vigente, 0 en las antiguas |

Ejemplo de un cliente cuyo segmento cambió el 1 de junio de 2026:

| cliente_sk | segmento | effective_from | effective_to | is_current |
|---|---|---|---|---|
| CLI-0003_1900-01-01 | OEM | 1900-01-01 | 2026-05-31 | 0 |
| CLI-0003_2026-06-01 | Tier-1 | 2026-06-01 | 9999-12-31 | 1 |

**Cómo se calcula.** Bronze guarda todos los lotes. Silver compara lote a lote y crea una versión cada vez que cambia algún atributo. Como se reconstruye entero desde bronze, repetir la carga da siempre el mismo resultado y no hace falta `MERGE`.

**Cómo se usa.** `fact_ventas` enlaza cada línea con la versión vigente en la fecha de la factura:

```sql
INNER JOIN dim_cliente c
        ON c.cliente_id = v.cliente_id
       AND v.fecha_factura BETWEEN c.effective_from AND c.effective_to
```

Así, una venta de mayo de 2026 sigue mostrando al cliente como OEM, aunque hoy sea Tier-1. Para ver solo los datos actuales, se filtra `is_current = 1`.

**Atributos que crean versión nueva**

| Dimensión | Atributos vigilados |
|---|---|
| Clientes | nombre, país, segmento, condiciones de pago, descuento |
| Artículos | descripción, familia, planta, unidad, precio de lista, coste estándar, postventa |

## Reglas de calidad en silver

| Tabla | Regla | Qué ocurre |
|---|---|---|
| Clientes | País nulo | Se pone `Desconocido` |
| Clientes | Mismo nombre con otro código | Se conserva el código más bajo y se descarta el otro |
| Clientes | Nombre en mayúsculas o con espacios | Se normaliza |
| Artículos | Unidad de medida nula | Se pone `UD` |
| Artículos | Coste estándar igual a cero | Pasa a nulo: se desconoce, no vale cero |
| Ventas | Código de artículo en minúsculas | Se pasa a mayúsculas |
| Ventas | Línea de factura repetida | Se descarta la copia |
| Ventas | Cliente o artículo inexistente, fecha inválida, importe nulo, signo incoherente | A cuarentena con su motivo |
| Pedidos | Fecha en dd/mm/aaaa | Se convierte a aaaa-mm-dd |
| Pedidos | Línea repetida | Se descarta la copia |
| Pedidos | Cantidad o precio no positivos, fecha inválida, cliente o artículo inexistente | A cuarentena con su motivo |
| Asientos | Fecha inválida, importe nulo o negativo, cuenta o centro de coste inexistente | A cuarentena con su motivo |
| Presupuesto | Periodo inválido, importe nulo, cuenta o centro inexistente | A cuarentena con su motivo |
| Presupuesto | Misma clave repetida | Se conserva una. Se mira solo entre filas válidas, para que una fila mala no desplace a la buena |

Cada ejecución guarda en `silver.dq_resultados` cuántas filas revisó y cuántas afectó cada regla.

## Probarlo en local

Hace falta Python, Java y PySpark.

```bash
pip install pyspark numpy pandas
python3 data/synthetic/generate.py --out /tmp/iac_err --seed 42
python3 data/synthetic/generate.py --out /tmp/iac_clean --seed 42 --sin-errores
python3 -m fabric.local.run_local --data /tmp/iac_err --limpio /tmp/iac_clean
```

La prueba hace tres cargas:

1. **Lote 1**: datos **con errores**, comparados con los mismos datos **sin errores**. Si silver funciona, el resultado es idéntico. También comprueba que cada error registrado por el generador lo detecta su regla, y que gold cuadra con silver.
2. **Lote 2**: cambia 5 clientes y 8 artículos y vuelve a cargar. Comprueba el historial: versiones nuevas, fechas sin huecos ni solapes, una sola versión vigente, claves únicas y estables, y que cada venta cae dentro de la vigencia de la versión que enlaza.

3. **Fase 2** (sobre el lote 2): comprueba pedidos (fechas, duplicados, cuarentena), que silver de contabilidad y presupuesto igualan a la referencia, que los **ingresos contables cuadran con las ventas mes a mes**, que real y presupuesto no pierden ni duplican filas, que el EBITDA y el resultado salen de las cuentas y que la entrada de pedidos es razonable frente a las ventas. También que repetir la carga da las mismas filas en todas las tablas.
4. **Lote 3**: añade a propósito filas malas en asientos y presupuesto (fecha rota, importe vacío o negativo, cuenta y centro que no existen, mes 13, clave repetida) y comprueba que cada una cae en su motivo de cuarentena y no contamina silver. Los datos sintéticos no traen estos errores, por eso se inyectan aquí.

Resultado esperado: 67 de 67 comprobaciones correctas.

## Llevarlo a Fabric

1. Crear `lh_bronze` y `lh_silver` (con esquemas habilitados) y el Warehouse `wh_gold`.
2. Subir los CSV a `Files/raw` de `lh_bronze`.
3. Crear notebooks que importen las funciones de estas carpetas:
   - bronze: `ingestar(spark, Config.fabric())`
   - silver: `ejecutar(spark, Config.fabric())`
4. Ejecutar `gold/warehouse_gold.sql` en el Warehouse.
5. Crear un pipeline que encadene los tres pasos.

El script `gold/warehouse_gold.sql` se regenera con `python3 -m fabric.gold.gold_build > fabric/gold/warehouse_gold.sql`. No se edita a mano: se cambian los ficheros de `gold/sql/`.

## Qué está probado y qué no

| Elemento | Estado |
|---|---|
| Bronze y silver con PySpark | Probado en local, con datos con y sin errores |
| Gold en Spark SQL | Probado en local |
| Gold en T-SQL del Warehouse | **Sin probar.** Se genera con la misma consulta, pero hay que ejecutarlo en Fabric |
| Nombres `lh_silver.dbo` y similares | **A confirmar** en el espacio de trabajo real |
| Formato Delta | Localmente se usa Parquet. Delta se usa en Fabric |

## Limitaciones conocidas

- La fecha de inicio de una versión nueva es el día del lote que trajo el cambio, no el día real del cambio en el origen. Si el sistema origen informa de la fecha de modificación, conviene usarla.
- Si un código cambia varias veces el mismo día, solo se conserva el último estado del día.
- Si un código desaparece del origen, su última versión sigue como vigente. Falta tratar los borrados.
- Silver se reconstruye entero desde el último lote. No hay carga incremental todavía.
- El pedido no trae descuento. La entrada de pedidos lo estima con el descuento pactado del cliente en la fecha del pedido, así que es una estimación del neto.
- El modelo contable es simple: no hay balance, ni amortización calculada, ni cierre por periodos. Los gastos están repartidos por centro de coste con porcentajes fijos del generador.
- Si dos filas válidas del presupuesto chocan en la clave con importes distintos, se conserva la de menor importe. Falta decidir con finanzas cómo tratar ese conflicto.
