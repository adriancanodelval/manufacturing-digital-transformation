# Modelo semántico `sm_iac_ventas_finanzas`

Empresa: Industrial Automotive Components, S.A. (IAC). Parte de las tablas gold descritas en [fabric/README](../../fabric/README.md). Las definiciones de los KPIs vienen del [glosario](../03-gobierno/glosario-kpis.md) y los permisos de [seguridad y accesos](../03-gobierno/seguridad-y-accesos.md).

> **Estado.** El modelo está generado como proyecto de Power BI en [`powerbi/`](../../powerbi/LEEME.md) y se ha abierto en Desktop. Verificadas con datos: ventas, margen bruto %, EBITDA %, book-to-bill, desviación del EBITDA y la conciliación contabilidad-ventas. **Sin probar con datos:** las medidas `Importe real`, `Importe presupuesto` y las de calidad del dato. **No implementados:** los roles de seguridad. El informe está descrito en [dashboard](dashboard.md).

## 1. Qué es y para qué sirve

Un modelo semántico es la capa entre las tablas de gold y los informes. Guarda tres cosas: **qué tablas se relacionan y cómo**, **cómo se calcula cada KPI** (medidas DAX) y **quién ve qué** (seguridad). Si el KPI se define aquí una sola vez, todos los informes dan la misma cifra.

Este modelo cubre dos dominios que se cruzan en una sola vista:

| Dominio | Pregunta que responde |
|---|---|
| Comercial | ¿Cuánto vendemos, a quién, con qué margen y cómo evolucionan los pedidos? |
| Finanzas | ¿Cuál es el EBITDA, y cómo se desvía de lo presupuestado? |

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
    dim_fecha ||--o{ fact_pedidos : fecha_pedido
    dim_fecha ||--o{ fact_contabilidad : periodo
    dim_fecha ||--o{ fact_presupuesto : periodo
    dim_cliente ||--o{ fact_ventas : cliente_sk
    dim_cliente ||--o{ fact_pedidos : cliente_sk
    dim_articulo ||--o{ fact_ventas : articulo_sk
    dim_articulo ||--o{ fact_pedidos : articulo_sk
    dim_planta ||--o{ fact_ventas : planta_id
    dim_planta ||--o{ fact_pedidos : planta_id
    dim_planta ||--o{ fact_contabilidad : planta_id
    dim_cuenta ||--o{ fact_contabilidad : cuenta
    dim_cuenta ||--o{ fact_presupuesto : cuenta
    dim_centro_coste ||--o{ fact_contabilidad : centro_coste_id
    dim_centro_coste ||--o{ fact_presupuesto : centro_coste_id
```

| Desde (muchos) | Hacia (uno) | Columna | Estado |
|---|---|---|---|
| `fact_ventas` | `dim_fecha` | `fecha_factura` → `fecha` | Activa |
| `fact_ventas` | `dim_cliente` | `cliente_sk` | Activa |
| `fact_ventas` | `dim_articulo` | `articulo_sk` | Activa |
| `fact_ventas` | `dim_planta` | `planta_id` | Activa |
| `fact_pedidos` | `dim_fecha` | `fecha_pedido` → `fecha` | Activa |
| `fact_pedidos` | `dim_fecha` | `fecha_entrega_solicitada` → `fecha` | Inactiva |
| `fact_pedidos` | `dim_cliente` | `cliente_sk` | Activa |
| `fact_pedidos` | `dim_articulo` | `articulo_sk` | Activa |
| `fact_pedidos` | `dim_planta` | `planta_id` | Activa |
| `fact_contabilidad` | `dim_fecha` | `periodo` → `fecha` | Activa |
| `fact_contabilidad` | `dim_cuenta` | `cuenta` | Activa |
| `fact_contabilidad` | `dim_centro_coste` | `centro_coste_id` | Activa |
| `fact_contabilidad` | `dim_planta` | `planta_id` | Activa. Los centros generales no tienen planta |
| `fact_presupuesto` | `dim_fecha` | `periodo` → `fecha` | Activa |
| `fact_presupuesto` | `dim_cuenta` | `cuenta` | Activa |
| `fact_presupuesto` | `dim_centro_coste` | `centro_coste_id` | Activa |

Reglas: todas las relaciones son de **uno a muchos** con filtro en **un solo sentido** (de la dimensión al hecho). `dim_fecha` se marca como **tabla de fechas** por la columna `fecha`.

`fact_calidad_dato` (resultado de las reglas de calidad de silver: lote, tabla, regla, acción, filas revisadas y afectadas) **no tiene relaciones**. Es una tabla independiente para la página *Calidad del dato*. El modelo tiene **12 tablas** más la de medidas.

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

Coste estándar = SUM ( fact_ventas[coste_estandar] )

Margen bruto = [Ventas netas] - [Coste estándar]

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
```

### Tiempo (carpeta *Tiempo*)

```dax
Ventas netas YTD = TOTALYTD ( [Ventas netas], dim_fecha[fecha] )

Ventas netas año anterior =
CALCULATE ( [Ventas netas], SAMEPERIODLASTYEAR ( dim_fecha[fecha] ) )

Variación ventas % =
DIVIDE ( [Ventas netas] - [Ventas netas año anterior], [Ventas netas año anterior] )
```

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

Desviación EBITDA % = DIVIDE ( [Desviación EBITDA], [EBITDA presupuesto] )

Desviación favorable =
SUMX (
    VALUES ( dim_cuenta[cuenta] ),
    VAR signo = MAX ( dim_cuenta[signo] )
    VAR real  = signo * CALCULATE ( SUM ( fact_contabilidad[importe_resultado] ) )
    VAR ppto  = CALCULATE ( SUM ( fact_presupuesto[importe_presupuesto] ) )
    RETURN signo * ( real - ppto )
)
```

`Desviación favorable` es positiva si el resultado es mejor que lo previsto: más ingreso o menos gasto. Es la misma convención que `agg_real_vs_presupuesto` en gold.

### Importes por cuenta (carpeta *Finanzas*)

Para la cuenta de resultados en matriz, con una fila por grupo y cuenta:

```dax
Importe real = IF ( ISINSCOPE ( dim_cuenta[grupo] ),
    SUMX ( VALUES ( dim_cuenta[cuenta] ),
        MAX ( dim_cuenta[signo] ) * CALCULATE ( SUM ( fact_contabilidad[importe_resultado] ) ) ) )
Importe presupuesto = IF ( ISINSCOPE ( dim_cuenta[grupo] ), SUM ( fact_presupuesto[importe_presupuesto] ) )
```

Devuelven vacío en los totales para no mezclar ingresos y gastos en una sola suma.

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

## 5. Seguridad

Sigue la [matriz de accesos](../03-gobierno/seguridad-y-accesos.md). Se definen tres roles en el modelo, además del acceso total de dirección y finanzas.

| Rol | Grupo Entra | Filtro de filas |
|---|---|---|
| `Comercial` | `GD_Comercial` | `dim_cliente` filtrada por la tabla `seguridad_cliente`. `fact_contabilidad` y `fact_presupuesto` con `FALSE()` |
| `Planta` | `GD_Plantas` | `dim_planta` filtrada por la tabla `seguridad_planta`. `fact_contabilidad` y `fact_presupuesto` con `FALSE()` |
| `Finanzas` y `Direccion` | `GD_Finanzas`, `GD_Direccion` | Sin filtro |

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

**Lo que falta.**

- Las tablas `seguridad_planta` y `seguridad_cliente` **no existen todavía** en gold. Las mantiene el custodio a partir de los grupos de Entra. Hasta entonces, los roles no se pueden probar con datos reales.
- La seguridad por columnas (ocultar `coste_estandar` y los márgenes a quien no es de dirección o finanzas) se llama **seguridad a nivel de objeto** en un modelo semántico. No se configura desde Power BI Desktop: se hace con Tabular Editor. Las medidas que usan la columna oculta devuelven error a esos usuarios, así que se ofrece una perspectiva o un informe aparte sin ellas.
- Probar cada rol con **Ver como** en Desktop y, después, con un usuario real en el servicio.

## 6. Pruebas previstas

Cuando el modelo se abra en Desktop, se comprueba:

| Prueba | Resultado esperado |
|---|---|
| `Ventas netas` por año | 53,6 / 58,2 / 61,0 M€ (2024 a 2026) |
| `Margen bruto %` por año | 26,1 / 26,2 / 26,3 % |
| `EBITDA % real` por año | 9,6 / 9,8 / 9,6 % |
| `Book-to-bill` por año | 1,04 / 1,02 / 1,02 |
| `Diferencia contabilidad - ventas` por mes | 0 en los 36 meses |
| `Desviación EBITDA %` por año | −4,4 / −8,6 / −9,5 % (total −7,7 %) |
| `Ventas netas` al filtrar por una planta | Suma de las dos plantas = total |
| Cliente con cambio de segmento (por ejemplo `CLI-0003`) | Aparece con las dos versiones en el detalle y una vez en el agregado actual |
| Filtro por planta sobre `EBITDA real` | Falta el coste de los centros generales (esperado) |

Los valores salen de las pruebas de Spark en local. Si Desktop da otra cifra, el fallo está en el modelo o en la medida, no en los datos.

## 7. Cómo se despliega

1. Desarrollo en `IAC_DEV`: el modelo se publica desde Desktop o se crea como Direct Lake sobre `wh_gold`.
2. Los ficheros del modelo van en `powerbi/` como proyecto de Power BI (formato TMDL), generados por `fabric/semantic-model/generar_proyecto.py`, para que los cambios pasen por pull request. Hoy el modelo lee los CSV de `powerbi/datos/` desde GitHub, no el Warehouse.
3. Despliegue a `IAC_PROD` con el pipeline de despliegue. Las reglas del pipeline cambian el origen de dev a prod.
4. Etiqueta de sensibilidad **Restringido** en el modelo, porque contiene márgenes y costes.

## 8. Decisiones pendientes

1. ¿Los comerciales ven el margen de sus clientes? Hoy la matriz dice que no.
2. ¿Se presupuesta también por planta? Permitiría cortar la desviación por planta.
3. ¿Quién mantiene las tablas de seguridad y con qué frecuencia?
4. ¿El EBITDA de dirección incluye los costes de los centros generales repartidos por planta? Hoy no se reparten.
