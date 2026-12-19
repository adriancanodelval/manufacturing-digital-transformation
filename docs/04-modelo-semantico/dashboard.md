# Dashboard de dirección, finanzas y costes

Informe de Power BI sobre el [modelo semántico](modelo-semantico.md). Está en [`powerbi/`](../../powerbi/LEEME.md) y se abre con `powerbi/IAC.pbip`.

> **Estado.** Revisado en Power BI Desktop: las seis páginas cargan sin errores y responden a los filtros de año, planta, segmento, centro de coste y familia. Las cifras coinciden con un cálculo independiente (ver las pruebas del [modelo semántico](modelo-semantico.md#6-pruebas-previstas)).

## Para quién es

Dirección, finanzas y operaciones. Responde a cuatro preguntas: cómo van las ventas y el margen, cómo va el EBITDA frente al presupuesto, cuánto cuesta cada pieza y si los datos son fiables.

## Páginas

| Página | Filtros | Qué muestra |
|---|---|---|
| Resumen ejecutivo | Año, planta, segmento | Ventas netas, margen bruto, EBITDA, EBITDA %, entrada de pedidos y desviación del EBITDA, con la variación frente al año anterior. Ventas por mes frente al año anterior, por país y por planta. EBITDA real y presupuesto. Margen por familia |
| Comercial | Año, segmento, planta | Ventas, peso de exportación, concentración en los 10 mayores clientes y book-to-bill. Ventas por país y familia, pedidos frente a ventas y tabla de clientes con su variación |
| Finanzas | Año, centro de coste | Ingresos, EBITDA real y presupuesto, desviación en euros y en porcentaje. Evolución mensual y cuenta de resultados con real, presupuesto y desviación favorable, en el orden de una cuenta de resultados |
| Costes y producción | Año, planta, familia | Unidades producidas, tasa de rechazo, coste por pieza real, desviación del coste y margen de contribución. Coste real y estándar por mes, coste por componente y planta, coste por pieza y margen por familia |
| Calidad del dato | Día de carga, tabla | Reglas evaluadas, reglas con incidencias, filas afectadas y filas en cuarentena. Detalle por tabla y por regla |
| Control del modelo | — | Indicadores anuales y dos conciliaciones mensuales: contabilidad frente a ventas y coste de producción frente a contabilidad. Las diferencias deben ser cero |

### Comparación con el año anterior

Las tarjetas principales llevan debajo una línea con la variación, por ejemplo «+8,6% frente al año anterior» o «+0,1 pp frente al año anterior» en las que ya son un porcentaje. Solo compara cuando hay **un año elegido**. Sin filtro de año dice «Elige un año para comparar». En 2024 dice «Sin datos del año anterior».

## Diseño

- Solo **visuales nativos** de Power BI: tarjetas, líneas, columnas, barras, tablas, matriz, segmentadores, navegador de páginas e imagen.
- **Cabecera blanca horizontal** en todas las páginas: logo de IAC, título y subtítulo de la página y filtros a la derecha. Debajo, el menú de páginas.
- **Logo** inventado: una tuerca hexagonal en azul con un trazo naranja de movimiento y el nombre de la empresa. Es un SVG en `IAC.Report/StaticResources/RegisteredResources/logo_iac.svg`, generado por `informe_iac.py`.
- Contenido en rejilla con márgenes de 24 px y huecos de 16 px. Recuadros blancos con esquinas redondeadas y borde suave sobre fondo gris claro.
- Tema corporativo propio de IAC en `IAC.Report/StaticResources/RegisteredResources/IAC_theme.json`.
- Lienzo de 1280 × 720.

| Color | Uso |
|---|---|
| Azul noche `#13293D` | Texto principal |
| Azul IAC `#1F6FB2` | Serie principal y marca |
| Cian `#4FB3E3` | Serie secundaria y degradado del logo |
| Naranja `#F28C28` | Presupuesto y acento |
| Gris `#94A3B8` / `#64748B` | Series secundarias y subtítulos |
| Verde `#22A06B` / rojo `#D64545` | Favorable / desfavorable |
| Fondo `#F4F6FA`, borde `#E3E8EF` | Página y bordes |

## Cómo se genera

`fabric/semantic-model/informe_iac.py` define el tema, el logo, las páginas y los visuales, y `generar_proyecto.py` escribe el proyecto en `powerbi/`. Para cambiar el informe se cambia el generador y se vuelve a ejecutar, no se edita a mano. Si se guarda el informe desde Desktop, el formato de los ficheros cambia y la siguiente generación los sobrescribe.

```bash
python3 fabric/semantic-model/generar_proyecto.py --salida powerbi \
    --ruta-datos "https://raw.githubusercontent.com/adriancanodelval/manufacturing-digital-transformation/main/powerbi/datos"
```

Para probar cambios de datos antes de fusionarlos en `main`, se puede generar una copia en otra carpeta con `--ruta-datos http://127.0.0.1:8765` y servir `powerbi/datos` con `python3 -m http.server 8765`.

## Pendiente

- Probar los roles de seguridad con usuarios reales en el servicio de Power BI.
- Seguridad a nivel de objeto para ocultar márgenes y costes a los comerciales, cuando se decida si pueden verlos.
- Formato condicional verde y rojo en la línea de comparación de las tarjetas.
