# Modelo semántico `sm_iac_ventas_finanzas`

Empresa: Industrial Automotive Components, S.A. (IAC). Parte de las tablas gold descritas en [fabric/README](../../fabric/README.md). Las definiciones de los KPIs vienen del [glosario](../03-gobierno/glosario-kpis.md) y los permisos de [seguridad y accesos](../03-gobierno/seguridad-y-accesos.md).

> **Estado.** El modelo está generado como proyecto de Power BI en [`powerbi/`](../../powerbi/LEEME.md) y se ha probado en Power BI Desktop, también la página de calidad (fase 3), de la que se han comprobado los totales. Quedan marcadas en el apartado 6 las cifras de calidad por año y por planta, que no se han abierto en Desktop. Las demás medidas del apartado 6 se han comparado, con consultas DAX contra el modelo cargado, con un cálculo independiente en pandas sobre los mismos CSV, y coinciden. Los roles `Comercial` y `Planta` están implementados y probados con usuarios que no tienen asignación. Falta probarlos con usuarios reales de Entra en el servicio. El informe está descrito en [dashboard](dashboard.md).

## 1. Qué es y para qué sirve

Un modelo semántico es la capa entre las tablas de gold y los informes. Guarda tres cosas: **qué tablas se relacionan y cómo**, **cómo se calcula cada KPI** (medidas DAX) y **quién ve qué** (seguridad). Si el KPI se define aquí una sola vez, todos los informes dan la misma cifra.

Este modelo cubre cinco dominios que se cruzan en una sola vista:

| Dominio | Pregunta que responde |
|---|---|
| Comercial | ¿Cuánto vendemos, a quién, con qué margen y cómo evolucionan los pedidos? |
| Finanzas | ¿Cuál es el EBITDA, y cómo se desvía de lo presupuestado? |
| Costes | ¿Cuánto cuesta cada pieza, cuánto se rechaza y cuál es el margen de contribución? |
| Compras | ¿Pagamos la materia prima al precio previsto y cumplen los proveedores? |
| Calidad | ¿Cuántas piezas defectuosas llegan al cliente y cuánto cuesta la no calidad? |

## 2. Decisiones de diseño

| Decisión | Elección | Motivo |
|---|---|---|
| Esquema | Estrella con varias tablas de hechos y dimensiones comunes | Es lo que mejor entiende Power BI. Una dimensión (fecha, planta) sirve a todos los hechos |
| Tablas que entran | Dimensiones y hechos de gold. **No** las tablas `agg_*` | Las medidas DAX calculan el agregado. Así no hay dos fuentes de la misma cifra |
| Modo de almacenamiento | **Direct Lake** sobre `wh_gold` en Fabric. **Importación** para probar en local | Direct Lake lee Delta sin copiar los datos. En local no hay Fabric |
| Historial (SCD2) | Los hechos enlazan con la **versión** de cliente o artículo vigente en su fecha | Una venta de mayo conserva el segmento que el cliente tenía en mayo |
| Cliente actual | Medida y columna con `is_current = 1` cuando se quiere el dato de hoy | Evita que un cliente aparezca duplicado si cambió de nombre |
| Fecha de los hechos mensuales | Contabilidad y presupuesto enlazan con `dim_fecha` por `periodo` (primer día del mes) | Solo conocen año y mes. Así comparten calendario con las ventas |
| Dos fechas en pedidos | La fecha de pedido es la relación activa. La de entrega solicitada, inactiva | Una relación activa por pareja de tablas. La otra se activa con `USERELATIONSHIP` |

## 3. Tablas y relaciones

```mermaid
erDiagram
    dim_fecha ||--o{ fact_ventas : fecha_factura
    dim_fecha ||--o{ fact_ventas_costes : fecha_factura
    dim_fecha ||--o{ fact_pedidos : fecha_pedido
    dim_fecha ||--o{ fact_contabilidad : periodo
    dim_fecha ||--o{ fact_presupuesto : periodo
    dim_cliente ||--o{ fact_ventas : cliente_sk
    dim_cliente ||--o{ fact_ventas_costes : cliente_sk
    dim_cliente ||--o{ fact_pedidos : cliente_sk
    dim_articulo ||--o{ fact_ventas : articulo_sk
    dim_articulo ||--o{ fact_ventas_costes : articulo_sk
    dim_articulo ||--o{ fact_pedidos : articulo_sk
    dim_planta ||--o{ fact_ventas : planta_id
    dim_planta ||--o{ fact_ventas_costes : planta_id
    dim_planta ||--o{ fact_pedidos : planta_id
    dim_planta ||--o{ fact_contabilidad : planta_id
    dim_cuenta ||--o{ fact_contabilidad : cuenta
    dim_cuenta ||--o{ fact_presupuesto : cuenta
    dim_centro_coste ||--o{ fact_contabilidad : centro_coste_id
    dim_centro_coste ||--o{ fact_presupuesto : centro_coste_id
    dim_fecha ||--o{ fact_produccion : periodo
    dim_articulo ||--o{ fact_produccion : articulo_sk
    dim_planta ||--o{ fact_produccion : planta_id
    dim_fecha ||--o{ fact_no_conformidades : fecha_deteccion
    dim_cliente ||--o{ fact_no_conformidades : cliente_sk
    dim_articulo ||--o{ fact_no_conformidades : articulo_sk
    dim_planta ||--o{ fact_no_conformidades : planta_id
    dim_defecto ||--o{ fact_no_conformidades : defecto_id
    dim_fecha ||--o{ fact_reclamaciones : fecha_reclamacion
    dim_cliente ||--o{ fact_reclamaciones : cliente_sk
    dim_articulo ||--o{ fact_reclamaciones : articulo_sk
    dim_planta ||--o{ fact_reclamaciones : planta_id
    dim_defecto ||--o{ fact_reclamaciones : defecto_id
    dim_fecha ||--o{ fact_prevision_demanda : periodo
    dim_cliente ||--o{ fact_prevision_demanda : cliente_sk
    dim_articulo ||--o{ fact_prevision_demanda : articulo_sk
    dim_planta ||--o{ fact_prevision_demanda : planta_id
    dim_fecha ||--o{ fact_compras : fecha_recepcion
    dim_proveedor ||--o{ fact_compras : proveedor_id
    dim_material ||--o{ fact_compras : material_id
    dim_planta ||--o{ fact_compras : planta_id
```

| Desde (muchos) | Hacia (uno) | Columna | Estado |
|---|---|---|---|
| `fact_ventas` | `dim_fecha` | `fecha_factura` → `fecha` | Activa |
| `fact_ventas` | `dim_cliente` | `cliente_sk` | Activa |
| `fact_ventas` | `dim_articulo` | `articulo_sk` | Activa |
| `fact_ventas` | `dim_planta` | `planta_id` | Activa |
| `fact_ventas_costes` | Las mismas cuatro dimensiones | Las mismas que `fact_ventas` | Activas |
| `fact_pedidos` | `dim_fecha` | `fecha_pedido` → `fecha` | Activa |
| `fact_pedidos` | `dim_fecha` | `fecha_entrega_solicitada` → `fecha` | Inactiva |
| `fact_pedidos` | `dim_cliente` | `cliente_sk` | Activa |
| `fact_pedidos` | `dim_articulo` | `articulo_sk` | Activa |
| `fact_pedidos` | `dim_planta` | `planta_id` | Activa |
| `fact_prevision_demanda` | `dim_fecha` | `periodo` → `fecha` (mes de entrega) | Activa |
| `fact_prevision_demanda` | `dim_cliente`, `dim_articulo`, `dim_planta` | `cliente_sk`, `articulo_sk`, `planta_id` | Activas. Versión vigente en el mes |
| `fact_contabilidad` | `dim_fecha` | `periodo` → `fecha` | Activa |
| `fact_contabilidad` | `dim_cuenta` | `cuenta` | Activa |
| `fact_contabilidad` | `dim_centro_coste` | `centro_coste_id` | Activa |
| `fact_contabilidad` | `dim_planta` | `planta_id` | Activa. Los centros generales no tienen planta |
| `fact_presupuesto` | `dim_fecha` | `periodo` → `fecha` | Activa |
| `fact_presupuesto` | `dim_cuenta` | `cuenta` | Activa |
| `fact_presupuesto` | `dim_centro_coste` | `centro_coste_id` | Activa |
| `fact_produccion` | `dim_fecha` | `periodo` → `fecha` | Activa |
| `fact_produccion` | `dim_articulo` | `articulo_sk` | Activa. Versión vigente en el mes |
| `fact_produccion` | `dim_planta` | `planta_id` | Activa |
| `fact_no_conformidades` | `dim_fecha` | `fecha_deteccion` → `fecha` | Activa |
| `fact_reclamaciones` | `dim_fecha` | `fecha_reclamacion` → `fecha` | Activa |
| `fact_no_conformidades` y `fact_reclamaciones` | `dim_cliente`, `dim_articulo`, `dim_planta`, `dim_defecto` | `cliente_sk`, `articulo_sk`, `planta_id`, `defecto_id` | Activas |
| `fact_compras` | `dim_fecha` | `fecha_recepcion` → `fecha` | Activa |
| `fact_compras` | `dim_proveedor`, `dim_material`, `dim_planta` | `proveedor_id`, `material_id`, `planta_id` | Activas |

Reglas: todas las relaciones son de **uno a muchos** con filtro en **un solo sentido** (de la dimensión al hecho). `dim_fecha` se marca como **tabla de fechas** por la columna `fecha`.

`fact_calidad_dato` (resultado de las reglas de calidad de silver: lote, tabla, regla, acción, filas revisadas y afectadas) **no tiene relaciones**. Es una tabla independiente para la página *Calidad del dato*. Tampoco las tienen `seguridad_cliente` y `seguridad_planta`: están ocultas y solo las leen los roles. El modelo tiene **22 tablas** más la de medidas.

`fact_ventas_costes` no existe en gold: sale del mismo `fact_ventas.csv` y lleva las columnas `coste_estandar`, `margen_bruto` y `coste_variable` de cada línea. Está aparte para poder ocultarla entera a los roles que no ven costes (ver [seguridad](#5-seguridad)). El margen se puede cortar por fecha, cliente, artículo y planta, pero no por número de factura ni por tipo de documento.

`dim_cuenta[grupo]` se ordena por `orden_grupo`, para que la cuenta de resultados salga en su orden: ingresos, aprovisionamientos, personal, otros gastos, amortización y financieros.

Dos consecuencias que conviene conocer:

- **Contabilidad y presupuesto no tienen `planta_id` en el presupuesto.** Cortar el presupuesto por planta no es posible con este modelo. Se corta por centro de coste.
- **Los centros de coste generales no tienen planta.** Si se filtra por planta, sus gastos desaparecen del total. Es lo esperado, pero hay que decirlo en el informe.

### Columnas ocultas

Se ocultan las claves técnicas (`cliente_sk`, `articulo_sk`, `periodo`, `effective_from`, `effective_to`) y los importes crudos. Se usa la medida, no la columna. Así nadie suma `importe_resultado` sin saber su signo.

## 4. Medidas

Están agrupadas en carpetas de visualización. Las medidas viven en una tabla vacía `_Medidas`.

### Ventas y margen (carpeta *Ventas*)

```dax
Ventas netas = SUM ( fact_ventas[importe_neto] )

Coste estándar = SUM ( fact_ventas_costes[coste_estandar] )

Margen bruto =
IF ( NOT ISEMPTY ( ALL ( fact_ventas_costes ) ), [Ventas netas] - [Coste estándar] )

Margen bruto % = DIVIDE ( [Margen bruto], [Ventas netas] )

Ventas exportación =
CALCULATE ( [Ventas netas], dim_cliente[es_exportacion] = 1 )

Peso exportación = DIVIDE ( [Ventas exportación], [Ventas netas] )

Ventas top 10 clientes =
SUMX (
    TOPN ( 10, VALUES ( dim_cliente[cliente_id] ), [Ventas netas] ),
    [Ventas netas]
)

Concentración top 10 = DIVIDE ( [Ventas top 10 clientes], [Ventas netas] )

Coste variable = SUM ( fact_ventas_costes[coste_variable] )

Margen de contribución =
IF ( NOT ISEMPTY ( ALL ( fact_ventas_costes ) ), [Ventas netas] - [Coste variable] )

Margen de contribución % = DIVIDE ( [Margen de contribución], [Ventas netas] )
```

El `IF` deja el margen vacío a quien no ve los costes. Sin él, la resta daría un margen igual a las ventas.

`coste_variable` es la parte del coste estándar que es materia prima, mano de obra directa y energía, según el escandallo. Ver [fabric/README](../../fabric/README.md).

### Tiempo (carpeta *Tiempo*)

```dax
Ventas netas YTD = TOTALYTD ( [Ventas netas], dim_fecha[fecha] )

Ventas netas año anterior =
CALCULATE ( [Ventas netas], SAMEPERIODLASTYEAR ( CALCULATETABLE ( VALUES ( dim_fecha[fecha] ), dim_fecha[es_cerrado] = 1 ) ) )

Variación ventas % =
IF ( HASONEVALUE ( dim_fecha[anio] ),
    DIVIDE ( [Ventas netas] - [Ventas netas año anterior], [Ventas netas año anterior] ) )
```

Sin un año elegido, `SAMEPERIODLASTYEAR` compararía tres años con otros tres y daría variaciones del 50 %. Por eso la variación solo se calcula dentro de un año.

`dim_fecha[es_cerrado]` vale 1 hasta el último mes con ventas. Así, con un año a medias, se compara solo con los mismos meses del año anterior.

**Comparación con el año anterior en las tarjetas.** Para ventas, ingresos, EBITDA, entrada de pedidos y unidades producidas hay tres medidas: `<medida> año anterior`, `Variación <medida> %` y un texto `<medida> vs año anterior`. Para las que ya son un porcentaje (margen bruto, EBITDA %, peso de exportación, margen de contribución, tasa de rechazo) la variación va en puntos porcentuales (`pp`). Por ejemplo:

```dax
EBITDA real año anterior = CALCULATE ( [EBITDA real], SAMEPERIODLASTYEAR ( CALCULATETABLE ( VALUES ( dim_fecha[fecha] ), dim_fecha[es_cerrado] = 1 ) ) )

Variación EBITDA real % =
IF ( HASONEVALUE ( dim_fecha[anio] ) && NOT ISBLANK ( [Ventas netas año anterior] ),
    DIVIDE ( [EBITDA real] - [EBITDA real año anterior], ABS ( [EBITDA real año anterior] ) ) )

EBITDA real vs año anterior =
SWITCH ( TRUE (),
    NOT HASONEVALUE ( dim_fecha[anio] ), "Elige un año",
    ISBLANK ( [Ventas netas año anterior] ) || ISBLANK ( [EBITDA real año anterior] ), "Sin año anterior",
    FORMAT ( ROUND ( [Variación EBITDA real %], 3 ), "▲ 0.0%;▼ 0.0%;0.0%" ) & " vs año anterior" )
```

Cada texto tiene una medida oculta `Color <medida> vs año anterior`, en la carpeta *Formato*, que lo pinta en verde si mejora, en rojo si empeora y en gris si no cambia. Texto y color parten del mismo valor redondeado. En la misma carpeta están los colores de las desviaciones y el estado de las conciliaciones.

Se compara solo si el año anterior tuvo ventas. Diciembre de 2023 solo tiene pedidos sueltos: sin esta condición, la entrada de pedidos de 2024 saldría un 1.343 % por encima del año anterior.

### Pedidos (carpeta *Pedidos*)

```dax
Entrada de pedidos = SUM ( fact_pedidos[importe_neto_estimado] )

Book-to-bill = DIVIDE ( [Entrada de pedidos], [Ventas netas] )

Pedidos por fecha de entrega =
CALCULATE (
    [Entrada de pedidos],
    USERELATIONSHIP ( fact_pedidos[fecha_entrega_solicitada], dim_fecha[fecha] )
)
```

### Finanzas (carpeta *Finanzas*)

`importe_resultado` es positivo en ingresos y negativo en gastos. Las medidas devuelven los gastos en positivo.

```dax
Ingresos real =
CALCULATE ( SUM ( fact_contabilidad[importe_resultado] ), dim_cuenta[grupo] = "Ingresos" )

Gastos operativos real =
-CALCULATE (
    SUM ( fact_contabilidad[importe_resultado] ),
    dim_cuenta[grupo] IN { "Aprovisionamientos", "Personal", "Otros gastos" }
)

EBITDA real = [Ingresos real] - [Gastos operativos real]

EBITDA % real = DIVIDE ( [EBITDA real], [Ingresos real] )

Ingresos presupuesto =
CALCULATE ( SUM ( fact_presupuesto[importe_presupuesto] ), dim_cuenta[grupo] = "Ingresos" )

Gastos operativos presupuesto =
CALCULATE (
    SUM ( fact_presupuesto[importe_presupuesto] ),
    dim_cuenta[grupo] IN { "Aprovisionamientos", "Personal", "Otros gastos" }
)

EBITDA presupuesto = [Ingresos presupuesto] - [Gastos operativos presupuesto]

Desviación EBITDA = [EBITDA real] - [EBITDA presupuesto]

Desviación EBITDA % = DIVIDE ( [Desviación EBITDA], ABS ( [EBITDA presupuesto] ) )

Desviación favorable =
SUMX (
    VALUES ( dim_cuenta[cuenta] ),
    VAR signo = CALCULATE ( MAX ( dim_cuenta[signo] ) )
    VAR real  = signo * CALCULATE ( SUM ( fact_contabilidad[importe_resultado] ) )
    VAR ppto  = CALCULATE ( SUM ( fact_presupuesto[importe_presupuesto] ) )
    RETURN signo * ( real - ppto )
)
```

`Desviación favorable` es positiva si el resultado es mejor que lo previsto: más ingreso o menos gasto. Es la misma convención que `agg_real_vs_presupuesto` en gold.

Dos correcciones hechas al probar con datos:

- El signo de cada cuenta se lee con `CALCULATE ( MAX ( dim_cuenta[signo] ) )`. Sin `CALCULATE`, dentro de `SUMX` el `MAX` mira todas las cuentas a la vez: en la fila de total, todos los gastos se leían con signo +1 y la desviación de 2025 salía −114 M€ en lugar de −0,43 M€.
- `Desviación EBITDA %` divide por el valor absoluto del presupuesto. En un centro de coste sin ingresos el EBITDA es negativo, y una desviación favorable salía con signo negativo.

### Importes por cuenta (carpeta *Finanzas*)

Para la cuenta de resultados en matriz, con una fila por grupo y cuenta:

```dax
Importe real = IF ( ISINSCOPE ( dim_cuenta[grupo] ),
    SUMX ( VALUES ( dim_cuenta[cuenta] ),
        CALCULATE ( MAX ( dim_cuenta[signo] ) * SUM ( fact_contabilidad[importe_resultado] ) ) ) )
Importe presupuesto = IF ( ISINSCOPE ( dim_cuenta[grupo] ), SUM ( fact_presupuesto[importe_presupuesto] ) )
```

Devuelven vacío en los totales para no mezclar ingresos y gastos en una sola suma.

### Costes y producción (carpeta *Costes*)

```dax
Unidades producidas = SUM ( fact_produccion[unidades_producidas] )
Unidades buenas = SUM ( fact_produccion[unidades_buenas] )
Tasa de rechazo % = DIVIDE ( [Unidades rechazadas], [Unidades producidas] )
Coste estándar producción = SUM ( fact_produccion[coste_estandar] )
Coste real producción = SUM ( fact_produccion[coste_real] )
Coste por pieza estándar = DIVIDE ( [Coste estándar producción], [Unidades buenas] )
Coste por pieza real = DIVIDE ( [Coste real producción], [Unidades buenas] )
Desviación coste % = DIVIDE ( [Coste real producción] - [Coste estándar producción], [Coste estándar producción] )
```

Además, `Coste real materia prima`, `mano de obra`, `energía` y `amortización` para ver el coste por componente.

El coste por pieza mezcla piezas muy distintas (un eje frente a un soporte). Solo tiene sentido por familia o artículo. A nivel de empresa sirve para ver la tendencia.

### Calidad (carpeta *Calidad*)

```dax
Piezas entregadas = CALCULATE ( SUM ( fact_ventas[cantidad] ), fact_ventas[tipo_doc] = "FACTURA" )
Piezas defectuosas cliente = SUM ( fact_reclamaciones[unidades_defectuosas] )
PPM de cliente =
IF ( NOT ISEMPTY ( ALL ( fact_reclamaciones ) ),
    DIVIDE ( [Piezas defectuosas cliente] + 0, [Piezas entregadas] ) * 1000000 )

Coste de chatarra = SUM ( fact_no_conformidades[coste_chatarra] )
Coste de retrabajo = SUM ( fact_no_conformidades[coste_retrabajo] )
Coste de reclamaciones = SUM ( fact_reclamaciones[coste_reclamacion] )
Coste de no calidad = [Coste de chatarra] + [Coste de retrabajo] + [Coste de reclamaciones]
Coste de no calidad % = DIVIDE ( [Coste de no calidad], [Ventas netas] )
```

Además, `Reclamaciones`, `Reclamaciones abiertas` y `No conformidades`, y la comparación con el año anterior del PPM, las reclamaciones y el coste de no calidad.

- Un mes con entregas y sin reclamaciones da **0** PPM, no vacío. Pero si el rol del usuario no ve ninguna reclamación, el PPM sale **vacío**: un 0 parecería un buen dato.
- El coste de la chatarra ya está dentro del coste real de producción. No se resta otra vez del margen. Ver [fabric/README](../../fabric/README.md#ppm-y-coste-de-no-calidad).

### Previsión de demanda (carpeta *Previsión*)

`fact_prevision_demanda` trae 6 meses futuros (`es_futura = 1`) y 12 pasados (`es_futura = 0`), previstos con 3 meses de antelación. El método está en [fabric/README](../../fabric/README.md#previsión-de-demanda).

```dax
Demanda prevista = SUM ( fact_prevision_demanda[unidades_prevision] )

Demanda real = SUM ( fact_prevision_demanda[unidades_real] )

Importe previsto 6 meses =
CALCULATE ( SUM ( fact_prevision_demanda[importe_prevision] ),
    KEEPFILTERS ( fact_prevision_demanda[es_futura] = 1 ) )

Error de previsión % =
DIVIDE (
    SUMX (
        SUMMARIZE (
            CALCULATETABLE ( fact_prevision_demanda, KEEPFILTERS ( fact_prevision_demanda[es_futura] = 0 ) ),
            dim_articulo[familia], fact_prevision_demanda[periodo] ),
        ABS ( CALCULATE ( SUM ( fact_prevision_demanda[unidades_prevision] ) ) - [Demanda real] ) ),
    [Demanda real] )
```

- El error se mide **por familia y mes**, aunque se filtre por cliente o planta. Cuanto más fino es el filtro, mayor sale.
- `Error repitiendo el año anterior %` aplica la misma cuenta a la demanda del mismo mes del año anterior. Es la vara de medir: la previsión aporta si queda por debajo.
- `Sesgo de previsión %` positivo significa que se previó de más; `Real frente a lo previsto %` positivo, que el cliente pidió más de lo previsto.
- La página no lleva filtro de año, porque cruza de un año a otro. Su eje usa `dim_fecha[mes_anio]`.

### Compras (carpeta *Compras*)

La materia prima puede costar más que el estándar por dos motivos, y cada uno tiene un responsable distinto.

```dax
Sobrecoste por precio = [Compras] - [Compras a precio estándar]

Sobrecoste por consumo = [Compras a precio estándar] - [Coste estándar materia prima]
```

- Los dos suman `Sobrecoste de materia prima`. **Precio**: pagar más por kilo (compras). **Consumo**: gastar más kilos de los que llevan las piezas buenas (planta).
- `Sobrecoste por consumo` queda vacío al filtrar por proveedor, material o planta. El estándar de producción no se conoce por material, y el coste real se reparte entre las dos plantas.
- No hay existencias en el modelo: lo que se compra en el mes se consume en el mes.
- También están `Entregas a tiempo %`, `Plazo de entrega`, `Peso de los 3 mayores proveedores` y los precios medios por kilo.

### Conclusiones (carpeta *Conclusiones*)

Explican la desviación del EBITDA y cuánto vale cada decisión. Las mismas cuentas, en Python, escriben las [conclusiones de cada trimestre](../../informes/conclusiones/README.md).

| Medida | Cálculo |
|---|---|
| `Efecto en EBITDA` | Reparte la desviación entre los grupos de cuentas con el presupuesto ajustado a las ventas reales. *Ingresos*: lo que se pierde por vender menos. Gastos: lo gastado de más para esas ventas |
| `Ahorro en materia prima` | Lo que se ahorraría si la materia prima se desviara del estándar lo mismo que en los mismos meses del año anterior |
| `Ahorro en rechazo` | Chatarra que se evitaría si todas las plantas tuvieran la tasa de rechazo de la mejor |
| `Mejora en precios` | Subida que necesitan los clientes que no llegan al 24 % de margen bruto |
| `Mejora posible` | Suma de las tres |

- La suma de `Efecto en EBITDA` es siempre `Desviación EBITDA`.
- La cascada de *Finanzas* compara cada partida con su presupuesto original. La de *Conclusiones*, con el presupuesto ajustado, y por eso sus cifras son otras.
- El margen mínimo se cambia en `MARGEN_MINIMO`, en `generar_proyecto.py`. Es una propuesta.
- Los importes son estimaciones: suponen que el objetivo se cumple entero y que los clientes compran lo mismo.

### Calidad del dato (carpeta *Calidad del dato*)

```dax
Reglas evaluadas = COUNTROWS ( fact_calidad_dato )
Reglas con incidencias = COUNTROWS ( FILTER ( fact_calidad_dato, fact_calidad_dato[filas_afectadas] > 0 ) )
Filas afectadas = SUM ( fact_calidad_dato[filas_afectadas] )
Filas en cuarentena = CALCULATE ( [Filas afectadas], CONTAINSSTRING ( fact_calidad_dato[accion], "cuarentena" ) )
```

`fact_calidad_dato` guarda solo la última ejecución de cada regla por lote y tabla.

### Control (carpeta *Control*, visible solo para finanzas)

```dax
Diferencia contabilidad - ventas = [Ingresos real] - [Ventas netas]
```

Debe valer **0** en cada mes. Es la conciliación entre el ERP de ventas y la contabilidad. Si no es cero, algo falló en la carga.

```dax
Coste producción contabilidad =
-CALCULATE ( SUM ( fact_contabilidad[importe_resultado] ),
    dim_cuenta[cuenta] IN { "600", "640", "642", "628", "681" },
    LEN ( fact_contabilidad[planta_id] ) > 0 )

Diferencia coste producción - contabilidad = [Coste real producción] - [Coste producción contabilidad]
```

También debe valer 0 cada mes: el coste real repartido entre artículos suma lo mismo que la contabilidad.

`Diferencia chatarra - rechazo` compara las piezas de chatarra del QMS con las rechazadas en producción. También debe valer 0.

## 5. Seguridad

Sigue la [matriz de accesos](../03-gobierno/seguridad-y-accesos.md). Hay cuatro roles en el modelo (`powerbi/IAC.SemanticModel/definition/roles/`).

| Rol | Grupo Entra | Filtro de filas |
|---|---|---|
| `Comercial` | `GD_Comercial` | `dim_cliente` filtrada por `seguridad_cliente`. Sin contabilidad, presupuesto, producción, calidad ni compras (`FALSE()`). Tampoco ve costes, márgenes ni descuentos (ver abajo). Solo ve sus filas de `seguridad_cliente` |
| `Planta` | `GD_Plantas` | `dim_planta` filtrada por `seguridad_planta`. Ve la producción, las no conformidades y las reclamaciones de su planta, con el cliente de cada una. Sin ventas, pedidos, previsión de demanda, contabilidad, presupuesto ni compras. Las columnas `descuento_pct` y `condiciones_pago_dias` de `dim_cliente` y `coste_estandar` de `dim_articulo` están vetadas (seguridad a nivel de objeto). Sí ve el coste de producción de su planta, en `fact_produccion`. El PPM y el % sobre ventas le salen vacíos, porque necesitan `fact_ventas` |
| `Finanzas` | `GD_Finanzas` | Sin filtro |
| `Direccion` | `GD_Direccion` | Sin filtro |

Los grupos de Entra se asignan a cada rol en el servicio de Power BI, no en los ficheros del proyecto.

Filtro del rol `Planta` en `dim_planta`:

```dax
dim_planta[planta_id]
    IN CALCULATETABLE (
        VALUES ( seguridad_planta[planta_id] ),
        seguridad_planta[usuario] = USERPRINCIPALNAME ()
    )
```

Filtro del rol `Comercial` en `dim_cliente`:

```dax
dim_cliente[cliente_id]
    IN CALCULATETABLE (
        VALUES ( seguridad_cliente[cliente_id] ),
        seguridad_cliente[usuario] = USERPRINCIPALNAME ()
    )
```

**Costes, márgenes y descuentos.** El rol `Comercial` no los ve, de dos formas:

- **Tabla vacía.** `fact_ventas_costes` lleva el filtro `FALSE()`. Los márgenes le salen vacíos y las páginas no dan error.
- **Columnas vetadas** (seguridad a nivel de objeto): `descuento_pct` en `dim_cliente`, `fact_ventas` y `fact_pedidos`, y `coste_estandar` en `dim_articulo`. Ninguna medida ni visual las usa. Si una las usara, daría error a este rol.

Dos límites:

- El comercial ve el precio de tarifa y el importe final de sus clientes, así que puede deducir el descuento con una resta.
- Un usuario no debe estar a la vez en `Comercial` y en `Planta`: Power BI da error al combinar seguridad por filas y por objetos de roles distintos ([restricciones](https://learn.microsoft.com/en-us/analysis-services/tabular-models/object-level-security#restrictions)).

**Cómo se ha probado.** En Desktop, con el motor local:

- Con el rol `Comercial` y un usuario sin asignación: no ve clientes, ventas, EBITDA ni producción.
- Con el rol `Planta` y un usuario sin asignación: no ve plantas ni datos.
- El filtro, simulado para `comercial01@iac.example`, deja sus 10 clientes (57,0 M€ en los tres años), y para `jefe.logrono@iac.example` solo la producción de Logroño.

Para probarlo a mano: *Modelado → Ver como*, marcar *Otro usuario* con `comercial01@iac.example` y el rol `Comercial`.

Las tablas de seguridad vienen de `asignacion_clientes` y `asignacion_plantas` (datos sintéticos). En un proyecto real las mantiene el custodio a partir de la cartera de cada comercial y de los grupos de Entra.

**Lo que falta.**

- Probar en Desktop el rol `Planta` con la parte de calidad: debe ver solo las filas de su planta y no las columnas vetadas.
- Probar en Desktop que el rol `Comercial` ve vacíos los márgenes y no ve las columnas vetadas.
- Probar los roles con usuarios reales de Entra en el servicio.
- Probar cada rol con **Ver como** en Desktop y, después, con un usuario real en el servicio.

## 6. Pruebas previstas

Cuando el modelo se abra en Desktop, se comprueba:

Salvo las marcadas, las cifras de esta tabla se han comprobado en Desktop. Coinciden con el cálculo independiente en pandas.

| Prueba | Resultado esperado |
|---|---|
| `Ventas netas` por año | 53,6 / 58,2 / 61,0 M€ (2024 a 2026) |
| `Margen bruto %` por año | 26,1 / 26,2 / 26,3 % |
| `Margen de contribución %` por año | 29,7 / 29,8 / 29,9 % |
| `EBITDA % real` por año | 9,6 / 9,8 / 9,6 % |
| `Book-to-bill` por año | 1,04 / 1,02 / 1,02 |
| `Diferencia contabilidad - ventas` por mes | 0 en los 36 meses |
| `Diferencia coste producción - contabilidad` por mes | 0 en los 36 meses (menos de 0,01 € por redondeo) |
| `Desviación EBITDA %` por año | −4,4 / −8,6 / −9,5 % (total −7,7 %) |
| `Importe real`, `Importe presupuesto` y `Desviación favorable`, 2025 | Ingresos 58,15 / 60,12 / −1,97 M€; aprovisionamientos 30,21 / 30,98 / +0,77 M€; total de la desviación −0,43 M€ |
| Variación frente al año anterior, 2025 | Ventas +8,6 %, EBITDA +11,2 %, pedidos +6,2 %, margen bruto +0,1 pp |
| Variación de 2024 | «Sin año anterior» |
| `Tasa de rechazo %` por planta | Logroño 1,19 %, Calahorra 1,99 % |
| `Desviación coste %` por año | 1,3 / 1,4 / 2,1 % |
| Calidad del dato | 89 reglas evaluadas, 33 con incidencias, 316 filas afectadas, 82 en cuarentena, en la última carga. Cada carga revisa todos los datos, así que las cargas no se suman. **Sin comprobar en Desktop** |
| `PPM de cliente` por año | 184 / 138 / 156 (total 159). En Desktop solo se ha comprobado el total |
| `PPM de cliente` por planta | Logroño 148, Calahorra 167. **Sin comprobar en Desktop** |
| `Reclamaciones` por año | 87 / 95 / 80, con 9 abiertas. En Desktop solo se han comprobado el total (262) y las abiertas |
| `Coste de no calidad` por año | 825.154 / 880.152 / 887.568 €, el 1,54 / 1,51 / 1,46 % de las ventas. En Desktop solo se ha comprobado el total (2.592.874 €, 1,50 %) |
| `Diferencia chatarra - rechazo` por año | 0. **Sin comprobar en Desktop** |
| `Demanda prevista` y `Importe previsto 6 meses` | De enero a junio de 2027: 2.540.089 piezas y 31.420.742 €. **Sin comprobar en Desktop** |
| `Importe en cartera 6 meses` | 4.076.704 €. **Sin comprobar en Desktop** |
| `Error de previsión %` y `Error repitiendo el año anterior %` | 16,7 % y 25,2 %. **Sin comprobar en Desktop** |
| `Sobrecoste por precio` por año | 23.643 / −180.819 / 196.385 €. **Sin comprobar en Desktop** |
| `Sobrecoste por consumo` por año | 466.319 / 484.545 / 475.415 €. **Sin comprobar en Desktop** |
| `Ventas netas` al filtrar por una planta | Suma de las dos plantas = total |
| Cliente con cambio de segmento (por ejemplo `CLI-0003`) | Aparece con las dos versiones en el detalle y una vez en el agregado actual |
| Filtro por planta sobre `EBITDA real` | Falta el coste de los centros generales (esperado) |

Los valores salen de las pruebas de Spark en local. Si Desktop da otra cifra, el fallo está en el modelo o en la medida, no en los datos.

## 7. Cómo se despliega

1. Desarrollo en `IAC_DEV`: el modelo se publica desde Desktop o se crea como Direct Lake sobre `wh_gold`.
2. Los ficheros del modelo van en `powerbi/` como proyecto de Power BI (formato TMDL), generados por `fabric/semantic-model/generar_proyecto.py`, para que los cambios pasen por pull request. Hoy el modelo lee los CSV de `powerbi/datos/` de la rama `main` desde GitHub, no el Warehouse.
3. Despliegue a `IAC_PROD` con el pipeline de despliegue. Las reglas del pipeline cambian el origen de dev a prod.
4. Etiqueta de sensibilidad **Restringido** en el modelo, porque contiene márgenes y costes.

## 8. Decisiones pendientes

1. ¿Los comerciales ven el margen de sus clientes? Hoy la matriz dice que no.
2. ¿Se presupuesta también por planta? Permitiría cortar la desviación por planta.
3. ¿Quién mantiene las tablas de seguridad y con qué frecuencia?
4. ¿El EBITDA de dirección incluye los costes de los centros generales repartidos por planta? Hoy no se reparten.
5. ¿Hace falta un rol para el equipo de calidad, y deben ver el PPM los jefes de planta? El PPM necesita las piezas entregadas, que están en `fact_ventas` junto a los importes.
6. ¿Deben ver la previsión los jefes de planta? Les sirve para planificar, pero lleva importes y pedidos por cliente, que hoy no ven.
