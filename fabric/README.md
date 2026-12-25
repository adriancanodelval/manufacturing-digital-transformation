# Capas de datos en Fabric: ventas, pedidos, finanzas, costes, compras y calidad

Código de las fases 1 y 2 y de la parte de calidad de la fase 3. Lleva ventas, clientes, pedidos, contabilidad, presupuesto, producción, costes, compras de materia prima, no conformidades y reclamaciones de IAC de punta a punta: desde el CSV de origen hasta un modelo en estrella listo para Power BI. También prepara las tablas de la seguridad por filas.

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
| `fact_ventas` | Una línea de factura o abono, con importe, coste, margen bruto y coste variable (para el margen de contribución) |
| `fact_pedidos` | Una línea de pedido. Importe bruto y neto estimado con el descuento del cliente en esa fecha |
| `fact_prevision_demanda` | Demanda prevista por mes de entrega, cliente y artículo: 6 meses futuros y 12 pasados con su dato real |
| `dim_cuenta` | Plan de cuentas, con `signo` (+1 ingresos, −1 gastos) y `orden_grupo` (orden de la cuenta de resultados) |
| `dim_centro_coste` | Centros de coste y su planta |
| `fact_contabilidad` | Un apunte del mayor, con `importe_resultado` = haber − debe y `periodo` (primer día del mes) |
| `fact_presupuesto` | Presupuesto por mes, cuenta y centro de coste, con `periodo` (primer día del mes) |
| `fact_produccion` | Piezas fabricadas, rechazadas y buenas por mes y artículo, con coste estándar y coste real por componente |
| `dim_defecto` | Catálogo de defectos del QMS, con su categoría |
| `fact_no_conformidades` | Una no conformidad interna, ligada a pedido, cliente y artículo, con coste de chatarra o de retrabajo |
| `fact_reclamaciones` | Una reclamación de cliente, con piezas confirmadas, estado y coste (reposición, logística y cargo) |
| `dim_proveedor` y `dim_material` | Proveedores y materias primas |
| `fact_compras` | Una entrega de materia prima, con kilos, precio pagado, precio estándar del año y si llegó a tiempo |
| `seguridad_cliente` | Qué clientes ve cada usuario. La usa el rol Comercial |
| `seguridad_planta` | Qué plantas ve cada usuario. La usa el rol Planta |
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

## Coste por pieza y margen de contribución

| Concepto | Cómo se calcula |
|---|---|
| Coste estándar | Piezas buenas × escandallo del año, por componente: materia prima, mano de obra, energía y amortización |
| Coste real | Coste contable de producción del mes (cuentas 600, 640, 642, 628 y 681 de los centros con planta), repartido entre artículos en proporción a su coste estándar, componente a componente |
| Coste por pieza | Coste (estándar o real) entre piezas buenas. El coste de las rechazadas queda dentro del real |
| Coste variable | Parte del coste estándar de cada venta que es materia prima, mano de obra directa y energía. La amortización es el coste fijo |
| Margen de contribución | Ventas netas − coste variable |

El coste real de todos los artículos suma lo mismo que la contabilidad, mes a mes.

**Decisión a validar con finanzas.** La mano de obra directa se trata como coste variable. Si se considera fija, el margen de contribución sube unos 15 puntos (del 30 % al 45 % aproximadamente).

## PPM y coste de no calidad

| Concepto | Cómo se calcula |
|---|---|
| PPM de cliente | Piezas defectuosas confirmadas en reclamaciones ÷ piezas entregadas en facturas × 1.000.000. Las reclamaciones cuentan por su fecha y las entregas por la de factura. Los abonos no restan entregas |
| Reclamación abierta | Cuenta todas las piezas reclamadas hasta que se cierre. Es un dato provisional |
| Reclamación rechazada | No suma piezas ni coste |
| Coste de chatarra | Piezas perdidas × coste estándar del escandallo del año |
| Coste de retrabajo | El que informa el QMS |
| Coste de reclamaciones | Reposición de las piezas a coste estándar + logística urgente + cargo del cliente |
| Coste de no calidad | Chatarra + retrabajo + reclamaciones |

**No es un gasto añadido.** El coste de la chatarra ya está dentro del coste real de producción y del EBITDA. Este KPI lo saca a la luz, pero no se debe restar otra vez del margen. La contabilidad sintética no separa los cargos de cliente, así que esa parte no se puede conciliar con el mayor.

Las piezas de chatarra del QMS son las mismas que las rechazadas en `fact_produccion`. La prueba local comprueba que cuadran por mes y artículo.

## Precio y consumo de la materia prima

El coste real de la materia prima se separa del estándar por dos motivos:

```
precio  = importe pagado − kilos comprados × precio estándar
consumo = kilos comprados × precio estándar − estándar de las piezas buenas
```

| Año | Precio | Consumo | Total |
|---|---|---|---|
| 2024 | 23.643 € | 466.319 € | 489.962 € |
| 2025 | −180.819 € | 484.545 € | 303.727 € |
| 2026 | 196.385 € | 475.415 € | 671.800 € |

- Las compras suman la cuenta 600 de contabilidad, por mes y planta.
- El consumo incluye el material de las piezas rechazadas: el estándar solo cuenta las buenas. Por eso está cerca del 1,6 % todos los años, como el rechazo.
- El precio de cada material y año lo fija el generador (`DESVIO_PRECIO`). El consumo no se fija: es lo que queda.

## Previsión de demanda

La demanda son las **piezas pedidas**, en el mes en que el cliente quiere recibirlas.

| Paso | Cómo se calcula |
|---|---|
| Último mes cerrado | El último mes completo con pedidos. Desde ahí se prevén los 6 siguientes |
| Media mensual | Piezas de los últimos 12 meses ÷ 12, por cliente y artículo |
| Índice del mes | Cada mes frente a la media de los 12 que lo rodean, para toda la empresa y en euros, que es más estable que en piezas |
| Cartera | Lo que ya está pedido con entrega en ese mes |
| Cobertura | Parte de la demanda que suele estar pedida con esa antelación: un 85 % con un mes, un 11 % con dos y nada con tres |
| Previsión | Cartera + media × índice × (1 − cobertura) |

**Cuánto se equivoca.** Cada mes de 2026 se prevé con los datos que había 3 meses antes y se compara con lo real. Error absoluto sobre la demanda real, en piezas:

| Nivel | Previsión | Repetir el año anterior |
|---|---|---|
| Total empresa, por mes | 6,8 % | 12,1 % |
| Familia y mes | 16,7 % | 25,2 % |
| Cliente y mes | 39,5 % | 55,7 % |
| Cliente, artículo y mes | 129 % | 147 % |

- Por cliente y artículo, mes a mes, **no es fiable con ningún método**: cada pareja pide unas pocas veces al año. Ese detalle existe para poder sumar por familia, planta o cliente grande.
- El método se eligió comparando varias alternativas sobre esos mismos 12 meses, así que el error de meses nuevos puede ser algo mayor.
- La previsión no añade crecimiento: en 2026 se quedó un 2 % corta de media.
- Los datos son sintéticos y su estacionalidad es regular. Con datos reales el error será otro.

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
| Escandallos | Año inválido, componente nulo o negativo, artículo inexistente | A cuarentena con su motivo |
| Escandallos | Mismo artículo y año repetidos | Se conserva una, entre las filas válidas |
| Producción | Periodo inválido, unidades nulas o negativas, más rechazadas que fabricadas, artículo o planta inexistente | A cuarentena con su motivo |
| Producción | Mismo mes y artículo repetidos | Se conserva una, entre las filas válidas |
| Asignaciones | Usuario en mayúsculas o con espacios | Se pasa a minúsculas sin espacios |
| Asignaciones | Usuario vacío, cliente o planta inexistente | A cuarentena con su motivo |
| Asignaciones | Asignación repetida | Se descarta la copia |
| No conformidades y reclamaciones | Fecha en dd/mm/aaaa, código de defecto en minúsculas o con espacios | Se convierte |
| No conformidades y reclamaciones | Fecha inválida, unidades o coste no válidos, cierre anterior a la apertura | A cuarentena con su motivo |
| No conformidades y reclamaciones | Pedido, cliente, artículo, planta o defecto inexistente, o cliente distinto del que hizo el pedido | A cuarentena con su motivo. Una línea de pedido en cuarentena sí cuenta como existente |
| No conformidades | Disposición distinta de chatarra o retrabajo | A cuarentena con su motivo |
| Reclamaciones | Más piezas confirmadas que reclamadas, estado desconocido | A cuarentena con su motivo |
| No conformidades y reclamaciones | Mismo número repetido | Se conserva una, entre las filas válidas |
| Compras | Fecha en dd/mm/aaaa, código de material en minúsculas o con espacios | Se convierte |
| Compras | Fecha, cantidad o precio inválidos, recepción anterior al pedido, importe que no es cantidad por precio | A cuarentena con su motivo |
| Compras | Proveedor, material, planta o precio estándar inexistente | A cuarentena con su motivo |
| Compras | Entrega repetida | Se conserva una, entre las filas válidas |

Cada ejecución guarda en `silver.dq_resultados` cuántas filas revisó y cuántas afectó cada regla.

## Probarlo en local

Hace falta Python, Java y PySpark.

```bash
pip install -r fabric/requirements.txt
python3 data/synthetic/generate.py --out /tmp/iac_err --seed 42
python3 data/synthetic/generate.py --out /tmp/iac_clean --seed 42 --sin-errores
python3 -m fabric.local.run_local --data /tmp/iac_err --limpio /tmp/iac_clean
```

La prueba hace tres cargas:

1. **Lote 1**: datos **con errores**, comparados con los mismos datos **sin errores**. Si silver funciona, el resultado es idéntico. También comprueba que cada error registrado por el generador lo detecta su regla, y que gold cuadra con silver.
2. **Lote 2**: cambia 5 clientes y 8 artículos y vuelve a cargar. Comprueba el historial: versiones nuevas, fechas sin huecos ni solapes, una sola versión vigente, claves únicas y estables, y que cada venta cae dentro de la vigencia de la versión que enlaza.

3. **Fase 2** (sobre el lote 2): comprueba pedidos (fechas, duplicados, cuarentena), que silver de contabilidad y presupuesto igualan a la referencia, que los **ingresos contables cuadran con las ventas mes a mes**, que real y presupuesto no pierden ni duplican filas, que el EBITDA y el resultado salen de las cuentas y que la entrada de pedidos es razonable frente a las ventas. También que repetir la carga da las mismas filas en todas las tablas.
   Además comprueba escandallos, producción y asignaciones: silver igual que la referencia, cuarentena y duplicados detectados, tablas de seguridad, que el **coste real de producción cuadra con la contabilidad mes a mes** y que el coste variable de cada venta es menor que su coste estándar.
   Y de la fase 3: no conformidades y reclamaciones igual que la referencia, cada fila mala en su motivo, que la **chatarra cuadra con el rechazo de producción**, y que el PPM y el coste de no calidad coinciden con un cálculo aparte hecho con pandas.
   Y la **previsión de demanda**: ventana de meses, cartera y demanda real iguales que los pedidos, piezas previstas iguales que un cálculo aparte en pandas que solo usa los datos de cada corte, y error menor que el de repetir el año anterior.
   Y las **compras**: igual que la referencia, cada fila mala en su motivo, que **cuadran con la cuenta 600** por mes y planta, y que precio y consumo suman el sobrecoste de materia prima.
4. **Lote 3**: añade a propósito filas malas en asientos, presupuesto, no conformidades, reclamaciones y compras (fecha rota, importe vacío o negativo, claves que no existen, mes 13, clave repetida, estado desconocido) y comprueba que cada una cae en su motivo de cuarentena y no contamina silver. Los datos sintéticos no traen estos errores, por eso se inyectan aquí.

Resultado esperado: todas las comprobaciones correctas (118).

> **Probado el 2026-12-25** con PySpark 3.5 y Java 21: 118 de 118, incluidas las 17 de costes y seguridad que estaban sin ejecutar. Los CSV de `powerbi/datos` que se habían calculado con pandas coinciden con la exportación de Spark, salvo redondeo (menos de 0,0001 €).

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
| Gold en Spark SQL | Probado en local, completo |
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
- El coste real se reparte a nivel de empresa, no de planta: la contabilidad sintética imputa las compras de materia prima a partes iguales entre las dos plantas. Cuando el ERP impute por planta, basta con añadir la planta al reparto de `fact_produccion.sql`.
- No hay existencias de materia prima: lo que se compra en el mes se consume en el mes. Por eso el consumo solo es fiable por año o trimestre, no mes a mes.
- La producción del mes es lo vendido ese mes más el rechazo: no hay stock de producto terminado.
- Si dos filas válidas del presupuesto chocan en la clave con importes distintos, se conserva la de menor importe. Falta decidir con finanzas cómo tratar ese conflicto.
