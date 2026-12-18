# Dashboard de dirección y finanzas

Informe de Power BI sobre el [modelo semántico](modelo-semantico.md). Está en [`powerbi/`](../../powerbi/LEEME.md) y se abre con `powerbi/IAC.pbip`.

> **Estado.** Se ha abierto en Power BI Desktop y se ha comprobado el resumen ejecutivo. Los filtros y visuales añadidos después, y las páginas Comercial, Finanzas y Calidad del dato, siguen **sin revisión completa**.

## Para quién es

Dirección y finanzas. Responde a tres preguntas: cómo van las ventas y el margen, cómo va el EBITDA frente al presupuesto y si se puede fiar de los datos.

## Páginas

| Página | Filtros | Qué muestra |
|---|---|---|
| Resumen ejecutivo | Año, planta, segmento | Ventas netas, margen bruto, EBITDA, EBITDA %, entrada de pedidos y desviación del EBITDA. Ventas por mes frente al año anterior, por país y por planta. EBITDA real y presupuesto. Margen por familia |
| Comercial | Año, segmento, planta | Ventas, peso de exportación, concentración en los 10 mayores clientes y book-to-bill. Ventas por país y familia, pedidos frente a ventas y tabla de clientes |
| Finanzas | Año, centro de coste | Ingresos, EBITDA real y presupuesto, desviación en euros y en porcentaje. Evolución mensual y cuenta de resultados con real, presupuesto y desviación favorable |
| Calidad del dato | Día de carga, tabla | Reglas evaluadas, reglas con incidencias, filas afectadas y filas en cuarentena. Detalle por tabla y por regla |
| Control del modelo | — | Indicadores anuales y conciliación mensual entre contabilidad y ventas. Las diferencias deben ser cero |

## Diseño

- Solo **visuales nativos** de Power BI: tarjetas, líneas, columnas, barras, tablas, matriz y segmentadores. Sin visuales de terceros.
- Tema corporativo propio de IAC en `IAC.Report/StaticResources/RegisteredResources/IAC_theme.json`.
- Lienzo de 1280 × 720. Lateral con la marca, menú de páginas bajo el título, filtros arriba a la derecha, tarjetas y gráficos en rejilla.

| Color | Uso |
|---|---|
| Azul noche `#0F2A43` | Lateral y texto principal |
| Azul IAC `#1F6FB2` | Serie principal |
| Naranja `#E8731A` | Presupuesto y acento |
| Gris acero `#8D99AE` | Series secundarias |
| Verde `#2E9E6B` / rojo `#C8453B` | Favorable / desfavorable |
| Fondo `#F3F5F7`, borde `#DDE3EA` | Página y bordes |

## Cómo se genera

`fabric/semantic-model/informe_iac.py` define las páginas y los visuales, y `generar_proyecto.py` escribe el proyecto en `powerbi/`. Para cambiar el informe se cambia el generador y se vuelve a ejecutar, no se edita a mano. Si se guarda el informe desde Desktop, el formato de los ficheros cambia y la siguiente generación los sobrescribe.

## Pendiente

- Variación frente al año anterior en las tarjetas (faltan medidas).
- Seguridad por filas. Las tablas `seguridad_cliente` y `seguridad_planta` no existen todavía.
- Revisar visualmente todas las páginas en Desktop con distintos filtros.
