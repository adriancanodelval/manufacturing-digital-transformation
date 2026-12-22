# Arquitectura de la plataforma de datos en Microsoft Fabric

Empresa: Industrial Automotive Components, S.A. (IAC). Parte de la [hoja de ruta](../01-estrategia/hoja-de-ruta.md), fase 1.

## 1. Decisiones de diseño

| Decisión | Elección | Motivo |
|---|---|---|
| Plataforma | Microsoft Fabric | Un solo producto para ingesta, almacenamiento, modelo y Power BI. Encaja con Dynamics 365 y Microsoft 365. |
| Patrón de capas | Medallion: bronze, silver, gold | Separa el dato crudo, el limpio y el listo para negocio. |
| Bronze y silver | Lakehouse | Spark y Delta son adecuados para ingesta, limpieza y volúmenes grandes. |
| Gold | Warehouse | SQL clásico, modelo en estrella y control fino de permisos. Cómodo para el equipo de BI. |
| Modelo semántico | Direct Lake sobre el Warehouse | Rendimiento de importación sin duplicar datos ni programar refrescos. |
| Entornos | 2: desarrollo (dev) y producción (prod) | Equipo pequeño. Suficiente control con coste contenido. |
| Despliegue | Git y pipelines de despliegue de Fabric | Cambios trazables, revisados con PR y promovidos de dev a prod. |

## 2. Vista general

```mermaid
flowchart LR
    subgraph Fuentes
        ERP[Dynamics 365 ERP]
        CRM[Dynamics 365 Sales]
        MES[MES Logroño y Calahorra]
        QMS[QMS calidad]
        RRHH[Endalia RRHH]
        XLS[Excel presupuesto]
    end

    subgraph Fabric
        ING[Pipelines de ingesta]
        BRZ[(Lakehouse bronze)]
        SLV[(Lakehouse silver)]
        GLD[(Warehouse gold)]
        SEM[Modelos semánticos Direct Lake]
    end

    subgraph Consumo
        PBI[Informes Power BI]
        AGT[Agentes y consultas en lenguaje natural]
    end

    ERP --> ING
    CRM --> ING
    MES --> ING
    QMS --> ING
    RRHH --> ING
    XLS --> ING
    ING --> BRZ --> SLV --> GLD --> SEM --> PBI
    SEM --> AGT
```

## 3. Fuentes e ingesta

| Fuente | Método de ingesta previsto | Frecuencia |
|---|---|---|
| ERP Dynamics 365 | Replicación nativa a Fabric o carga con pipelines, a confirmar según licencias | Diaria, con cierre mensual reforzado |
| CRM Dynamics 365 Sales | Enlace nativo desde Dataverse | Diaria |
| MES de cada planta | Pipelines sobre base de datos o exportación de ficheros | Cada hora en la fase 4 |
| QMS | Exportación de ficheros o base de datos | Diaria |
| Endalia | API o exportación | Diaria |
| Excel de presupuesto | Carpeta de SharePoint con acceso por acceso directo | Bajo demanda |

En este proyecto, al ser ficticio, las fuentes se sustituyen por **datos sintéticos** generados con Python (`data/synthetic/`) y cargados como ficheros. El resto de la arquitectura es idéntica a la de un proyecto real.

## 4. Capas

### Bronze

- **Qué guarda**: copia fiel del origen, sin transformar.
- **Formato**: tablas Delta en Lakehouse, una por tabla de origen.
- **Columnas técnicas añadidas**: `_source_system`, `_ingestion_ts`, `_batch_id`.
- **Reglas**: solo se añade. No se corrige nada. Retención completa.

### Silver

- **Qué guarda**: datos limpios, tipados y con claves comunes entre sistemas.
- **Trabajo típico**: tipos de dato, nulos, duplicados, códigos homogéneos, moneda y fechas.
- **Dimensiones con historia (SCD tipo 2)** para clientes y artículos, para ver los atributos tal como eran en cada momento.
- **Calidad**: reglas medidas y registradas, por ejemplo cliente sin país, artículo sin unidad, importes negativos fuera de abonos.

### Gold

- **Qué guarda**: modelo en estrella listo para negocio.
- **Formato**: tablas en Warehouse con nombres de negocio.
- **Dimensiones**: fecha, cliente, artículo, planta, centro de coste, cuenta contable.
- **Hechos**: ventas, pedidos, asientos contables, coste por pieza, presupuesto.
- **Regla**: ningún informe lee de silver ni de bronze. Todo sale de gold.

## 5. Organización en Fabric

Un **workspace por entorno**. Los elementos se nombran con prefijo por tipo y sufijo de capa o área.

| Workspace | Uso |
|---|---|
| `IAC_DEV` | Desarrollo y pruebas del equipo. Conectado a la rama `develop`. |
| `IAC_PROD` | Producción. Recibe los cambios mediante el pipeline de despliegue. |

| Prefijo | Tipo | Ejemplo |
|---|---|---|
| `lh_` | Lakehouse | `lh_bronze`, `lh_silver` |
| `wh_` | Warehouse | `wh_gold` |
| `nb_` | Notebook | `nb_silver_clientes` |
| `pl_` | Pipeline | `pl_ingesta_erp` |
| `sm_` | Modelo semántico | `sm_finanzas`, `sm_comercial` |
| `rp_` | Informe | `rp_cierre_mensual` |

## 6. Modelos semánticos

| Modelo | Contenido | Fase |
|---|---|---|
| `sm_finanzas` | Cuenta de resultados, balance, centros de coste, presupuesto | 1 y 2 |
| `sm_comercial` | Ventas, pedidos, margen por cliente y pieza, previsión | 2 y 3 |
| `sm_calidad` | No conformidades, reclamaciones, coste de no calidad | 3 |
| `sm_operaciones` | Producción, OEE, paradas, mantenimiento | 4 |
| `sm_rrhh` | Plantilla, absentismo, coste de personal | 4 |

Mientras el proyecto se prueba en local, calidad vive dentro de `sm_iac_ventas_finanzas`: el PPM y el coste de no calidad sobre ventas necesitan `fact_ventas`.

Reglas comunes: medidas en un único lugar, tabla de fechas compartida, carpetas de visualización por área y documentación de cada medida.

## 7. Seguridad

- **Acceso por grupos de Microsoft Entra ID**, nunca a personas sueltas.
- **Roles de workspace**: administradores y desarrolladores en `IAC_DEV`; en `IAC_PROD` solo el equipo técnico y despliegues automáticos.
- **Seguridad por filas (RLS)** en los modelos: por ejemplo, un responsable de planta ve solo su planta, un comercial solo sus clientes.
- **Seguridad por columnas** en datos sensibles de RRHH y costes.
- **Etiquetas de sensibilidad** de Microsoft Purview en modelos e informes.
- Los datos de personas siguen el RGPD: acceso mínimo, retención definida y registro de accesos.

## 8. Gobierno del dato

| Elemento | Cómo |
|---|---|
| Responsables del dato | Un responsable por dominio: clientes, artículos, finanzas, calidad |
| Glosario de KPIs | Definido en la fase 0 y reflejado en las medidas del modelo |
| Calidad de datos | Reglas en silver, resultados en una tabla de calidad y alertas |
| Catálogo y linaje | Microsoft Purview y vista de linaje de Fabric |
| Cambios | Todo cambio pasa por rama, PR y revisión |

## 9. Ciclo de desarrollo y despliegue

1. Rama `feat/...` desde `develop`.
2. Cambios y PR hacia `develop`.
3. `IAC_DEV` está conectado a `develop` con la integración de Git de Fabric.
4. Cuando una fase está validada, el pipeline de despliegue promueve `IAC_DEV` a `IAC_PROD`.
5. Se actualiza `main` con un PR de `develop` para marcar la versión estable.

## 10. Capacidad y coste

- **Dev**: capacidad pequeña, pausada fuera de horario.
- **Prod**: capacidad dimensionada al volumen real y a los usuarios.
- Para el volumen de una empresa de 60 M€ suele bastar una capacidad pequeña a media. La elección final se hace con la calculadora de Microsoft tras medir cargas reales. Esta es una de las [decisiones pendientes](../01-estrategia/hoja-de-ruta.md).

## 11. Observabilidad

- Registro de cada ejecución de pipeline: inicio, fin, filas cargadas y errores.
- Alertas por fallo de carga o de reglas de calidad.
- Informe de uso para ver qué se consulta y qué no.

## 12. Riesgos de arquitectura

| Riesgo | Mitigación |
|---|---|
| Coste de capacidad mayor del previsto | Pausar dev, monitorizar consumo y ajustar tamaño |
| Cambios del ERP rompen cargas | Contratos de datos y pruebas automáticas en silver |
| Mezclar lógica de negocio en informes | Regla: la lógica vive en gold y en el modelo semántico |
| Seguridad mal configurada | Revisión de roles en cada fase y grupos de Entra |

## 13. Siguientes pasos

1. Generar los datos sintéticos (`data/synthetic/`).
2. Crear el esquema de bronze, silver y gold para finanzas y ventas.
3. Construir el primer modelo semántico y el informe de cierre.
