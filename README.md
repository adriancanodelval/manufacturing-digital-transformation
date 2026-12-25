# Transformación digital de una empresa industrial

Del dato disperso al cuadro de mando de dirección: diagnóstico, plataforma de datos, gobierno e informe de Power BI para un fabricante de componentes de automoción con dos plantas y unos 60 M€ de ventas.

![Resumen ejecutivo del informe](docs/imagenes/resumen-ejecutivo.png)

> La empresa (Industrial Automotive Components, IAC), los datos y las cifras son **ficticios**. El proyecto recorre, de principio a fin, lo que haría uno real.

## El problema

IAC tiene los datos repartidos entre el ERP, el CRM, la producción, la calidad y hojas de Excel. Cada área maneja sus propias cifras, y nadie responde de que el dato sea correcto.

## La solución

```mermaid
flowchart LR
    A[ERP, CRM, producción,<br/>calidad y presupuesto] --> B[Bronze<br/>dato original]
    B --> C[Silver<br/>dato limpio y validado]
    C --> D[Gold<br/>modelo en estrella]
    D --> E[Modelo semántico<br/>indicadores y permisos]
    E --> F[Informe de Power BI<br/>10 páginas]
    C -.-> G[Cuarentena<br/>filas con error y motivo]
```

| Pieza | Qué hace |
|---|---|
| **Estrategia** | Diagnóstico de madurez, casos de uso, hoja de ruta y retorno esperado |
| **Plataforma de datos** | Tres capas en PySpark y SQL, diseñadas para Microsoft Fabric, con historial de clientes y artículos |
| **Calidad del dato** | 89 reglas en cada carga. Lo que no se puede usar se aparta con su motivo |
| **Modelo semántico** | Una sola definición por indicador, la misma en todas las páginas |
| **Permisos** | Cada comercial ve sus clientes, sin costes ni márgenes. Cada jefe de planta, su planta |
| **Previsión de demanda** | Piezas e importe de los próximos seis meses, con los pedidos ya recibidos y el error medido |
| **Automatización** | El día 1 de cada mes añade los datos nuevos, comprueba que cuadran, escribe el resumen y avisa si un indicador pasa su límite. Cada trimestre escribe las conclusiones |
| **Compras** | Precio pagado frente al estándar, por material y proveedor, y entregas a tiempo |
| **Informe** | Dirección, conclusiones, comercial, previsión, finanzas, costes, compras, calidad y control |

## Qué cuenta el informe

- **Se vende más, pero menos de lo previsto.** Las ventas de 2026 crecen un 4,9 %, hasta 61,0 M€, y quedan 1,9 M€ por debajo del presupuesto.
- **El EBITDA se queda corto, sobre todo por la materia prima.** Son 5,9 M€, 615.000 € menos de lo presupuestado. De ellos, 396.000 € son materia prima gastada de más para esas ventas, y 191.000 €, ventas que no llegaron.
- **Lo que ha cambiado es el precio.** La materia prima costó 672.000 € más que el estándar. De ellos, 475.000 € son kilos gastados de más, como todos los años. Los otros 196.000 € son precio: en 2025 se compró por debajo del estándar y en 2026, por encima, sobre todo la chapa laminada en frío.
- **Tres decisiones valen unos 704.000 € al año.** Frenar el sobrecoste de la materia prima, bajar el rechazo de Calahorra al nivel de Logroño y revisar los precios de 12 clientes con poco margen. Cada trimestre se guardan las [conclusiones con sus pruebas](informes/conclusiones/README.md).
- **La demanda se mantiene.** Para el primer semestre de 2027 se prevén 31,4 M€, un 1,3 % más. Medido sobre 2026, el error por familia y mes es del 16,7 %, frente al 25,2 % de repetir el año anterior.
- **Las cifras cuadran.** Las ventas coinciden con la contabilidad en los 36 meses, y el coste de producción también.

| Finanzas | Costes y producción |
|---|---|
| ![Finanzas](docs/imagenes/finanzas.png) | ![Costes y producción](docs/imagenes/costes-y-produccion.png) |
| **Comercial** | **Calidad y reclamaciones** |
| ![Comercial](docs/imagenes/comercial.png) | ![Calidad y reclamaciones](docs/imagenes/calidad-y-reclamaciones.png) |
| **Calidad del dato** | **Control del modelo** |
| ![Calidad del dato](docs/imagenes/calidad-del-dato.png) | ![Control del modelo](docs/imagenes/control-del-modelo.png) |

## Tecnología

Power BI (PBIP, TMDL y DAX) · PySpark · SQL · Python · Microsoft Fabric (diseño) · Git y GitHub Actions

## Cómo verlo

- **El informe:** descarga el repositorio y abre `powerbi/IAC.pbip` con Power BI Desktop. Los pasos están en [powerbi/LEEME.md](powerbi/LEEME.md).
- **La plataforma de datos:** se ejecuta en local con Spark, con 118 comprobaciones. Los pasos están en [fabric/README.md](fabric/README.md).

## Documentación

| Tema | Documentos |
|---|---|
| Empresa | [Ficha de IAC](docs/00-empresa/ficha-empresa.md) |
| Estrategia | [Diagnóstico de madurez](docs/01-estrategia/diagnostico-madurez.md) · [Hoja de ruta y retorno](docs/01-estrategia/hoja-de-ruta.md) |
| Arquitectura | [Arquitectura en Fabric](docs/02-arquitectura/arquitectura-fabric.md) |
| Gobierno | [Gobierno del dato](docs/03-gobierno/gobierno-del-dato.md) · [Glosario de KPIs](docs/03-gobierno/glosario-kpis.md) · [Seguridad y accesos](docs/03-gobierno/seguridad-y-accesos.md) |
| Informe | [Modelo semántico](docs/04-modelo-semantico/modelo-semantico.md) · [Diseño del dashboard](docs/04-modelo-semantico/dashboard.md) |
| Automatización | [Cómo funciona](docs/05-automatizacion/automatizacion.md) · [Resúmenes, conclusiones e incidencias](informes/README.md) |
| Datos | [Generador de datos sintéticos](data/synthetic/README.md) |

## Estado

- **Hecho:** estrategia, plataforma de datos, modelo, informe, calidad, previsión de demanda y compras, todo con datos sintéticos y probado en local.
- **Pendiente:** eficiencia de máquinas (OEE), recursos humanos y despliegue en Microsoft Fabric, que está diseñado pero no puesto en marcha.
