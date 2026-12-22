# Manufacturing Digital Transformation

Proyecto de transformación digital y plataforma de datos para una empresa industrial ficticia de unos 60 M€ de facturación, fabricante de componentes metálicos para automoción.

> Todo el contenido es ficticio. La empresa, los datos y las cifras son sintéticos y sirven para practicar un proyecto real de principio a fin.

## Objetivo

Construir, paso a paso y con criterio de consultoría, lo que haría un proyecto real:

1. Entender la empresa y diagnosticar su madurez digital y de datos.
2. Definir estrategia, casos de uso y hoja de ruta con retorno esperado.
3. Diseñar una plataforma de datos en Microsoft Fabric con arquitectura medallion (bronze, silver, gold).
4. Construir modelos semánticos y cuadros de mando en Power BI para dirección, operaciones, comercial, finanzas y RRHH.
5. Establecer gobierno del dato: calidad, catálogo, seguridad y responsables.

## Estructura

| Carpeta | Contenido |
|---|---|
| `docs/00-empresa/` | Ficha de la empresa, procesos y sistemas actuales |
| `docs/01-estrategia/` | Diagnóstico, casos de uso, hoja de ruta y business case |
| `docs/02-arquitectura/` | Arquitectura Fabric, medallion, gobierno y seguridad |
| `docs/03-gobierno/` | Gobierno del dato, glosario de KPIs y seguridad y accesos |
| `docs/04-modelo-semantico/` | Modelo semántico y dashboard de Power BI |
| `data/synthetic/` | Generador Python de datos sintéticos |
| `fabric/bronze` `silver` `gold` | Código PySpark y SQL por capa |
| `fabric/semantic-model/` | Generador del proyecto de Power BI (modelo e informe) |
| `powerbi/` | Proyecto de Power BI (PBIP) y CSV de la capa gold |

## Estado

Rama `develop` con:

- Estrategia: diagnóstico de madurez, hoja de ruta y business case.
- Arquitectura en Fabric y gobierno del dato (modelo operativo, glosario de KPIs, seguridad).
- Datos sintéticos de IAC con errores realistas, incluidos escandallos, producción, no conformidades, reclamaciones y tablas de seguridad.
- Capas bronze, silver y gold de ventas, clientes, pedidos, contabilidad, presupuesto, producción, costes y calidad, con historial SCD2 y pruebas locales en Spark.
- Modelo semántico `sm_iac_ventas_finanzas` con medidas de ventas, finanzas, coste por pieza, margen de contribución, PPM de cliente, coste de no calidad y comparación con el año anterior, y seguridad por filas y por columnas (roles Comercial y Planta).
- Dashboard de Power BI de siete páginas: resumen ejecutivo, comercial, finanzas, costes y producción, calidad y reclamaciones, calidad del dato y control del modelo. El diseño actual está pendiente de revisar en Power BI Desktop en cinco de las siete.
- Las fases 1 y 2 de la hoja de ruta quedan cubiertas con datos sintéticos. De la fase 3 está hecha la parte de calidad; falta la previsión de demanda.

Fabric real queda en pausa: el proyecto se prueba en local.

## Forma de trabajo

- Una rama por tarea y pull request hacia `develop`.
- Commits pequeños con mensaje claro.
- Cada decisión importante queda documentada en `docs/`.
