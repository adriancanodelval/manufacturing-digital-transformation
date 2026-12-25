# Dashboard de dirección, finanzas, costes y calidad

Informe de Power BI sobre el [modelo semántico](modelo-semantico.md). Está en [`powerbi/`](../../powerbi/LEEME.md) y se abre con `powerbi/IAC.pbip`.

> **Estado.** *Resumen ejecutivo* y *Comercial* se han abierto en Power BI Desktop con el diseño actual. Faltan las demás. Las cifras no cambian con el rediseño (ver las pruebas del [modelo semántico](modelo-semantico.md#6-pruebas-previstas)).

## Para quién es

Dirección, finanzas, operaciones y calidad. Responde a cinco preguntas: cómo van las ventas y el margen, cómo va el EBITDA frente al presupuesto, cuánto cuesta cada pieza, cuánto cuesta la no calidad y si los datos son fiables.

## Páginas

| Página | Filtros | Qué muestra |
|---|---|---|
| Resumen ejecutivo | Año, planta, segmento | Ventas netas, margen bruto, EBITDA, EBITDA %, entrada de pedidos y desviación del EBITDA. Ventas por mes frente al año anterior, por país y por planta. EBITDA real y presupuesto por mes. Margen por familia |
| Conclusiones | Año | Desviación del EBITDA y valor en euros de tres decisiones: materia prima, rechazo y precios. Cascada con las causas, materia prima gastada de más por precio y por consumo en cada año (no le afecta el filtro), rechazo por planta y familia, y clientes con margen bajo |
| Comercial | Año, segmento, planta | Ventas, peso de exportación, concentración en los 10 mayores clientes y book-to-bill. Pedidos y ventas por mes, ventas por segmento, país y familia, y tabla de clientes con su variación |
| Previsión de demanda | Planta, segmento, familia | Importe y piezas previstos a 6 meses, cartera ya pedida, error de la previsión y error de repetir el año anterior. Demanda real y prevista por mes, importe en cartera y por pedir, y tablas de clientes y de familias con su variación y su desvío |
| Finanzas | Año, centro de coste | Ingresos, EBITDA real y presupuesto, desviación en euros y en porcentaje. EBITDA por mes, cascada con la desviación por grupo de cuentas, cuenta de resultados y desviación del EBITDA por mes |
| Costes y producción | Año, planta, familia | Unidades producidas, tasa de rechazo, coste por pieza real, desviación del coste y margen de contribución. Coste real y estándar por mes, coste por componente y planta, coste por pieza y margen por familia |
| Compras | Año, planta, material | Importe comprado, sobrecoste por precio en euros y en porcentaje, entregas a tiempo y peso de los tres mayores proveedores. Compras y sobrecoste por precio de cada mes, y tablas de materiales y de proveedores |
| Calidad y reclamaciones | Año, planta, familia | PPM de cliente, reclamaciones, reclamaciones abiertas y coste de no calidad en euros y sobre ventas. PPM por mes, coste por mes separado en chatarra, retrabajo y reclamaciones, coste por defecto y tabla de clientes |
| Calidad del dato | Día de carga, tabla | Reglas evaluadas, reglas con incidencias, filas afectadas y filas en cuarentena. Detalle por tabla y por regla |
| Control del modelo | — | Tres conciliaciones con su estado («Cuadra» o «Revisar»): contabilidad frente a ventas, coste de producción frente a contabilidad y chatarra frente a rechazo. Indicadores anuales y detalle mensual de las dos primeras |

El filtro de año viene con 2026 elegido. El calendario llega hasta 2027 por la previsión: con 2027 elegido, las demás páginas salen vacías. Año, planta, segmento y familia se mantienen al cambiar de página.

### Comparación con el año anterior

Los indicadores principales llevan debajo una línea con la variación, por ejemplo «▲ 8,6% vs año anterior» o «▲ 0,1 pp vs año anterior» en los que ya son un porcentaje. Va en verde si mejora, en rojo si empeora y en gris si no cambia. En la tasa de rechazo, los PPM, las reclamaciones y el coste de no calidad, bajar es mejorar. Solo compara cuando hay **un año elegido**. Sin filtro de año dice «Elige un año». En 2024 dice «Sin año anterior».

## Diseño

- Solo **visuales nativos** de Power BI: tarjetas, áreas, columnas, barras, anillos, cascada, tablas, matriz, segmentadores, navegador de páginas e imágenes.
- **Barra superior** azul noche en todas las páginas, con el logo y el menú de páginas en pestañas.
- **Título, subtítulo y filtros** en la línea siguiente, con los filtros a la derecha.
- **Banda de indicadores** con degradado oscuro: icono, nombre, valor en blanco y línea de comparación en color.
- **Contenido** en tarjetas blancas con esquinas redondeadas y sombra, en rejilla con márgenes de 24 px y huecos de 16 px.
- **Tablas** con cabecera oscura, barras de datos y color en las desviaciones.
- **Imágenes** (logo, barra, bandas e iconos) en SVG, generadas por `informe_iac.py` en `IAC.Report/StaticResources/RegisteredResources/`. El logo es inventado: una tuerca hexagonal en azul con un trazo naranja de movimiento.
- Los colores que dependen del dato salen de medidas ocultas en la carpeta `Formato` del modelo.
- Tema corporativo propio de IAC en `IAC.Report/StaticResources/RegisteredResources/IAC_theme.json`.
- Lienzo de 1280 × 720.

| Color | Uso |
|---|---|
| Azul noche `#13293D` | Texto principal |
| Degradado `#0B1D33` → `#123F6E` → `#1B5E9B` | Banda de indicadores |
| Azul IAC `#1F6FB2` | Serie principal y marca |
| Cian `#4FB3E3` | Serie secundaria y degradado del logo |
| Naranja `#F28C28` | Presupuesto y acento |
| Gris `#94A3B8` / `#64748B` | Series secundarias y subtítulos |
| Verde `#22A06B` / rojo `#D64545` | Favorable / desfavorable |
| Verde `#6EE7B7` / rojo `#FDA4AF` | Mejora / empeora, sobre la banda oscura |
| Fondo `#F4F6FA`, borde `#E3E8EF` | Página y bordes |

## Cómo se genera

`fabric/semantic-model/informe_iac.py` define el tema, las imágenes, las páginas y los visuales, y `generar_proyecto.py` escribe el proyecto en `powerbi/`. Para cambiar el informe se cambia el generador y se vuelve a ejecutar, no se edita a mano. Si se guarda el informe desde Desktop, el formato de los ficheros cambia y la siguiente generación los sobrescribe.

```bash
python3 fabric/semantic-model/generar_proyecto.py --salida powerbi \
    --ruta-datos "https://raw.githubusercontent.com/adriancanodelval/manufacturing-digital-transformation/main/powerbi/datos"
```

Para probar cambios de datos antes de fusionarlos en `main`, se puede generar una copia en otra carpeta con `--ruta-datos http://127.0.0.1:8765` y servir `powerbi/datos` con `python3 -m http.server 8765`.

## Pendiente

- Abrir en Power BI Desktop las demás páginas con el diseño nuevo, incluidas *Previsión de demanda*, *Conclusiones* y *Compras*.
- Probar los roles de seguridad con usuarios reales en el servicio de Power BI.
