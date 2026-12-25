# Glosario de KPIs

Empresa: Industrial Automotive Components, S.A. (IAC). Es el producto principal de la fase 0 de la [hoja de ruta](../01-estrategia/hoja-de-ruta.md). Gestión descrita en [gobierno del dato](gobierno-del-dato.md).

> Los valores de ejemplo salen de los datos sintéticos de este proyecto. No son datos reales.

## 1. Cómo usar este glosario

- Cada KPI tiene **una** definición. Si un informe calcula otra cosa, se corrige el informe.
- Cada KPI tiene un **propietario**, que decide su definición.
- Un cambio de definición lo aprueba el comité de datos y deja una nueva versión de este documento.
- **Estado**: *Implementado* si ya se calcula en gold. *Pendiente* si falta un dato o una fase.

## 2. Reglas comunes

| Regla | Detalle |
|---|---|
| Moneda | Euros, sin IVA |
| Fecha de las ventas | Fecha de factura |
| Abonos | Se restan: llevan cantidad e importe negativos |
| Coste | Coste estándar del artículo, no coste real |
| Año | Año natural |
| Cliente | Un cliente es un código único tras eliminar duplicados. Se informa con sus datos vigentes |
| Historia | Cada venta se asocia al cliente y al artículo tal como eran en la fecha de la factura |

## 3. KPIs

### Ventas y comercial

| KPI | Definición | Fórmula | Fuente | Propietario | Estado |
|---|---|---|---|---|---|
| Ventas netas | Importe facturado después de descuentos y abonos | Suma de `importe_neto` | `fact_ventas` | Dirección comercial | Implementado |
| Margen bruto | Ventas netas menos el coste estándar de lo vendido | Suma de `importe_neto` − suma de `coste_estandar` | `fact_ventas` | Dirección financiera | Implementado |
| Margen bruto % | Margen bruto sobre ventas netas | Margen bruto ÷ ventas netas | `fact_ventas` | Dirección financiera | Implementado |
| Peso de exportación | Parte de las ventas netas a clientes fuera de España | Ventas netas con `es_exportacion = 1` ÷ ventas netas | `fact_ventas`, `dim_cliente` | Dirección comercial | Implementado |
| Concentración de clientes | Parte de las ventas netas de los diez mayores clientes | Ventas netas de los 10 mayores ÷ ventas netas | `agg_margen_cliente_anio` | Dirección comercial | Implementado |
| Ventas por cliente | Ventas netas agrupadas por cliente y año | Suma de `importe_neto` por cliente y año | `agg_margen_cliente_anio` | Dirección comercial | Implementado |
| Entrada de pedidos | Importe de los pedidos recibidos en el año, con el descuento pactado | Suma de `importe_neto_estimado` por fecha de pedido | `fact_pedidos` | Dirección comercial | Implementado |
| Book-to-bill | Pedidos recibidos entre ventas facturadas. Más de 1 indica cartera creciente | Entrada de pedidos ÷ ventas netas, mismo año | `fact_pedidos`, `fact_ventas` | Dirección comercial | Implementado |
| Demanda prevista | Piezas e importe que se espera entregar en los próximos 6 meses, por mes de entrega solicitado | Cartera + media mensual de 12 meses × índice estacional × parte aún sin pedir | `fact_prevision_demanda` | Dirección comercial | Implementado |
| Error de previsión | Cuánto se equivoca la previsión hecha con 3 meses de antelación | Suma de \|previsto − real\| por familia y mes ÷ demanda real, en piezas, 12 meses cerrados | `fact_prevision_demanda` | Dirección comercial | Implementado |

### Finanzas y control de gestión

| KPI | Definición | Fórmula | Fuente | Propietario | Estado |
|---|---|---|---|---|---|
| Margen de contribución | Ventas netas menos costes variables (materia prima, mano de obra directa y energía del escandallo) | Ventas netas − coste variable | `fact_ventas` (`coste_variable`) | Dirección financiera | Implementado |
| Coste por pieza | Coste total de producir una pieza buena | (Materia prima + mano de obra + energía + amortización) ÷ piezas buenas | `fact_produccion` | Dirección financiera | Implementado |
| Desviación de coste | Coste real de producción frente al estándar | (Coste real − coste estándar) ÷ coste estándar | `fact_produccion` | Dirección financiera | Implementado |
| Desviación de presupuesto | Diferencia entre lo real y lo presupuestado. Positiva = mejor de lo previsto (más ingreso o menos gasto) | `signo` × (real − presupuesto), y su % sobre presupuesto | `agg_real_vs_presupuesto` | Dirección financiera | Implementado |
| EBITDA % | Resultado antes de intereses, impuestos y amortización sobre ventas | (Ventas − aprovisionamientos − personal − otros gastos) ÷ ventas | `agg_pyg_mes` | Dirección financiera | Implementado |
| Días de cierre | Días laborables entre fin de mes y cierre contable | Fecha de cierre − último día del mes | Calendario de cierre | Dirección financiera | Pendiente (fase 1) |

### Compras

| KPI | Definición | Fórmula | Fuente | Propietario | Estado |
|---|---|---|---|---|---|
| Sobrecoste por precio | Lo que se paga de más o de menos por los kilos comprados | Importe − kilos × precio estándar del año | `fact_compras` | Dirección de compras | Implementado |
| Sobrecoste por consumo | Kilos gastados de más frente a los que llevan las piezas buenas, a precio estándar | Compras a precio estándar − estándar de materia prima de la producción | `fact_compras`, `fact_produccion` | Dirección de operaciones | Implementado |
| Entregas a tiempo | Entregas recibidas en la fecha prevista o antes | Entregas a tiempo ÷ entregas | `fact_compras` | Dirección de compras | Implementado |

Los dos primeros suman el sobrecoste de la materia prima. El consumo incluye el material de las piezas rechazadas y solo se mide para toda la empresa.

### Calidad y operaciones

| KPI | Definición | Fórmula | Fuente | Propietario | Estado |
|---|---|---|---|---|---|
| Tasa de rechazo interna | Piezas rechazadas en fábrica sobre las fabricadas | Piezas rechazadas ÷ piezas fabricadas | `fact_produccion` | Dirección de operaciones | Implementado |
| PPM de cliente | Piezas defectuosas por millón entregadas | Piezas defectuosas confirmadas ÷ piezas entregadas × 1.000.000 | `fact_reclamaciones`, `fact_ventas` | Dirección de calidad | Implementado |
| Coste de no calidad | Coste de reclamaciones, rechazos y repeticiones | Chatarra a coste estándar + retrabajo + reclamaciones (reposición, logística y cargo del cliente) | `fact_no_conformidades`, `fact_reclamaciones` | Dirección de calidad | Implementado |
| Coste de no calidad % | Coste de no calidad sobre ventas netas | Coste de no calidad ÷ ventas netas | Los anteriores y `fact_ventas` | Dirección de calidad | Implementado |
| OEE | Eficiencia global de los equipos | Disponibilidad × rendimiento × calidad | MES | Dirección de operaciones | Pendiente (fase 4) |

## 4. Ejemplo con datos sintéticos

Resultado del cálculo de los KPIs implementados sobre los datos generados:

| Año | Ventas netas | Margen bruto % | Margen de contribución % | EBITDA % | Book-to-bill | Tasa de rechazo | Desviación de coste |
|---|---|---|---|---|---|---|---|
| 2024 | 53,6 M€ | 26,1 % | 29,7 % | 9,6 % | 1,04 | 1,66 % | +1,3 % |
| 2025 | 58,2 M€ | 26,2 % | 29,8 % | 9,8 % | 1,02 | 1,63 % | +1,4 % |
| 2026 | 61,0 M€ | 26,3 % | 29,9 % | 9,6 % | 1,02 | 1,63 % | +2,1 % |

| Año | PPM de cliente | Reclamaciones | Coste de no calidad | Coste de no calidad % |
|---|---|---|---|---|
| 2024 | 184 | 87 | 825.154 € | 1,54 % |
| 2025 | 138 | 95 | 880.152 € | 1,51 % |
| 2026 | 156 | 80 | 887.568 € | 1,46 % |

El EBITDA no incluye amortización ni gastos financieros, que se muestran aparte en `agg_pyg_mes`.

## 5. Casos que causan discrepancias

| Situación | Criterio acordado |
|---|---|
| Una factura de diciembre se emite en enero | Cuenta en el año de la fecha de factura |
| Un abono corrige una venta de otro año | Resta en el año del abono |
| Un abono corrige un pedido ya facturado | La entrada de pedidos no se toca: solo mide pedidos recibidos |
| Una reclamación llega un mes después de la entrega | Cuenta en el PPM del mes en que se reclama |
| Una reclamación sigue abierta | Cuenta todas las piezas reclamadas. Se corrige al cerrarla |
| Una reclamación se rechaza | No cuenta en el PPM ni en el coste |
| El coste de la chatarra ya está en el coste real de producción | El coste de no calidad informa, no se resta otra vez del margen ni del EBITDA |
| Un cliente cambia de segmento | Las ventas anteriores conservan el segmento antiguo en el detalle. En el agregado por cliente se muestran los datos vigentes |

## 6. Control de versiones

| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 2026-12-18 | Borrador inicial. Pendiente de aprobación por el comité de datos |
| 0.2 | 2026-12-19 | Margen de contribución, coste por pieza, desviación de coste y tasa de rechazo implementados. La mano de obra directa se trata como coste variable, a validar con finanzas |
| 0.3 | 2026-12-22 | PPM de cliente y coste de no calidad implementados. Criterios de reclamaciones abiertas y rechazadas, a validar con calidad |
| 0.4 | 2026-12-22 | Demanda prevista y error de previsión implementados. Propietario y horizonte, a validar con comercial y operaciones |
| 0.5 | 2026-12-25 | Sobrecoste de materia prima por precio y por consumo, y entregas a tiempo. Propietarios, a validar |
