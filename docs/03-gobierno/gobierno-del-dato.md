# Gobierno del dato

Empresa: Industrial Automotive Components, S.A. (IAC). Parte de la [arquitectura de Fabric](../02-arquitectura/arquitectura-fabric.md) y de la fase 0 de la [hoja de ruta](../01-estrategia/hoja-de-ruta.md).

## 1. Qué es y para qué sirve

El gobierno del dato es el conjunto de **responsables, reglas y procesos** que hacen que el dato de IAC sea fiable, seguro y útil. No es una herramienta: es decidir quién manda sobre cada dato y qué ocurre cuando el dato está mal.

El [diagnóstico](../01-estrategia/diagnostico-madurez.md) situó el gobierno en el **nivel 1 de 5**: sin catálogo, sin responsables de la calidad y con permisos gestionados caso a caso. El objetivo a 18 meses es el nivel 3.

## 2. Principios

1. **Cada dato tiene un responsable con nombre.** Si nadie responde de un dato, nadie lo arregla.
2. **Una definición por KPI.** Se acuerda una vez y se usa en todos los informes.
3. **La calidad se mide.** Una regla sin medición no es una regla.
4. **Mínimo privilegio.** Cada persona ve lo que necesita para su trabajo.
5. **El cambio pasa por revisión.** Toda modificación del modelo va por rama y PR, y la revisa el responsable del dominio.
6. **Primero personas y reglas, después herramientas.**

## 3. Modelo operativo

### Roles

| Rol | Qué hace | Quién en IAC |
|---|---|---|
| Patrocinador | Respalda el programa, desbloquea decisiones y presupuesto | Dirección general |
| Responsable de datos | Dirige el programa, preside el comité y vigila los indicadores | Jefe de datos (rol nuevo a cubrir) |
| Propietario del dato (*data owner*) | Decide las definiciones y el acceso de su dominio. Responde de la calidad | Un director por dominio |
| Gestor del dato (*data steward*) | Revisa la calidad, resuelve incidencias y mantiene las definiciones | Un perfil de área por dominio |
| Custodio (*data custodian*) | Mantiene la plataforma, las cargas y la seguridad técnica | Sistemas de información y equipo de datos |
| Usuario clave | Valida diseños y consume los informes | Control de gestión, comercial, plantas |

### Comité de datos

| Aspecto | Definición |
|---|---|
| Frecuencia | Mensual, 60 minutos |
| Participantes | Responsable de datos, propietarios de dominio y custodio. El patrocinador, cada trimestre |
| Agenda | Indicadores de calidad, incidencias abiertas, cambios de definición pendientes, solicitudes de acceso y prioridades |
| Salida | Acta con decisiones y responsables. Se guarda en el repositorio |

## 4. Dominios y responsables

Un dominio es un conjunto de datos con un responsable común. Los nombres de persona se asignan en la fase 0.

| Dominio | Tablas en gold | Propietario | Gestor | Estado |
|---|---|---|---|---|
| Clientes | `dim_cliente` | Dirección comercial | Administración de ventas | Implementado |
| Artículos | `dim_articulo` | Dirección de operaciones | Ingeniería de producto | Implementado |
| Ventas y pedidos | `fact_ventas`, `fact_pedidos`, `fact_prevision_demanda`, `agg_margen_cliente_anio` | Dirección comercial | Administración de ventas | Implementado |
| Calendario y plantas | `dim_fecha`, `dim_planta` | Dirección financiera | Control de gestión | Implementado |
| Finanzas | `dim_cuenta`, `dim_centro_coste`, `fact_contabilidad`, `fact_presupuesto`, `agg_real_vs_presupuesto`, `agg_pyg_mes` | Dirección financiera | Control de gestión | Implementado |
| Calidad | `dim_defecto`, `fact_no_conformidades`, `fact_reclamaciones` | Dirección de calidad | Responsable de calidad de planta | Implementado |
| Compras | `dim_proveedor`, `dim_material`, `fact_compras` | Dirección de compras | Administración de compras | Implementado |
| Operaciones | Producción, OEE y mantenimiento | Dirección de operaciones | Jefes de planta | Pendiente (fase 4) |
| Personas | Plantilla y absentismo | Dirección de RRHH | Administración de personal | Pendiente (fase 4) |

## 5. Calidad del dato

### Dimensiones que se miden

| Dimensión | Pregunta | Ejemplo en IAC |
|---|---|---|
| Completitud | ¿Está todo lo que debe estar? | Cliente sin país |
| Unicidad | ¿Hay duplicados? | Mismo cliente con dos códigos |
| Validez | ¿El valor tiene sentido? | Coste estándar igual a cero |
| Consistencia | ¿Cuadra entre tablas? | Factura con un cliente que no existe |
| Puntualidad | ¿Llega a tiempo? | Carga diaria terminada antes de las 7:00 |

### Reglas implementadas

Están en la capa silver ([`silver_transform.py`](../../fabric/silver/silver_transform.py)). Cada ejecución guarda los resultados en `silver.dq_resultados`.

| Dominio | Regla | Dimensión | Qué ocurre si falla |
|---|---|---|---|
| Clientes | País nulo | Completitud | Se pone `Desconocido` y se avisa al gestor |
| Clientes | Duplicado lógico | Unicidad | Se conserva un código y se descarta el otro |
| Artículos | Unidad de medida nula | Completitud | Se pone `UD` |
| Artículos | Coste estándar a cero | Validez | Pasa a nulo: se desconoce, no vale cero |
| Ventas | Línea de factura repetida | Unicidad | Se descarta la copia |
| Ventas | Cliente o artículo inexistente | Consistencia | A cuarentena con motivo |
| Ventas | Fecha inválida, importe nulo, signo incoherente | Validez | A cuarentena con motivo |
| Pedidos | Fecha en formato dd/mm/aaaa | Validez | Se convierte a aaaa-mm-dd |
| Pedidos | Línea de pedido repetida | Unicidad | Se descarta la copia |
| Pedidos | Cantidad o precio no positivos, fecha inválida | Validez | A cuarentena con motivo |
| Pedidos | Cliente o artículo inexistente | Consistencia | A cuarentena con motivo |
| Contabilidad | Fecha inválida, importe nulo o negativo | Validez | A cuarentena con motivo |
| Contabilidad | Cuenta o centro de coste inexistente | Consistencia | A cuarentena con motivo |
| Presupuesto | Periodo inválido, importe nulo | Validez | A cuarentena con motivo |
| Presupuesto | Cuenta o centro de coste inexistente | Consistencia | A cuarentena con motivo |
| Presupuesto | Misma clave (mes, cuenta, centro) repetida | Unicidad | Se conserva una y se descarta la copia |
| Compras | Fecha en dd/mm/aaaa, código de material en minúsculas | Validez | Se convierte |
| Compras | Fecha, cantidad o precio inválidos, recepción anterior al pedido | Validez | A cuarentena con motivo |
| Compras | El importe no es cantidad por precio | Consistencia | A cuarentena con motivo |
| Compras | Proveedor, material, planta o precio estándar inexistente | Consistencia | A cuarentena con motivo |
| Compras | Entrega repetida | Unicidad | Se descarta la copia |

### Qué se hace con un error

1. La carga detecta el error y lo registra en `dq_resultados`. Si no se puede usar la fila, va a cuarentena.
2. El gestor del dominio revisa los registros cada semana.
3. El error **se corrige en el origen** (ERP o CRM), no en el informe. Si solo se arregla en el informe, vuelve a aparecer.
4. Si el error se repite, el comité decide si se endurece la regla o se cambia el proceso de alta.

### Umbrales propuestos

| Indicador | Objetivo | Alerta |
|---|---|---|
| Filas en cuarentena sobre el total de ventas | Menos del 0,5 % | Más del 1 % (el aviso mensual pide además 5 filas o más) |
| Clientes con país informado | 100 % | Menos del 98 % |
| Artículos con coste estándar válido | Más del 99 % | Menos del 97 % |
| Duplicados detectados por carga | 0 | Más de 5 |

## 6. Cambios en el modelo

| Tipo de cambio | Quién aprueba | Cómo |
|---|---|---|
| Nueva columna o tabla | Propietario del dominio | PR a `develop` con descripción y revisión |
| Cambio de definición de un KPI | Comité de datos | Se actualiza el [glosario](glosario-kpis.md) y se avisa a los usuarios |
| Regla de calidad nueva | Gestor del dominio | PR con la regla y su prueba |
| Cambio de acceso | Propietario del dominio | Solicitud registrada (ver [seguridad y accesos](seguridad-y-accesos.md)) |

Los cambios en atributos de clientes y artículos no pisan el dato anterior: se guardan como versiones (SCD tipo 2) con `effective_from` y `effective_to`.

## 7. Cómo se mide el gobierno

| Indicador | Hoy | Meta a 12 meses |
|---|---|---|
| Dominios con propietario y gestor nombrados | 0 de 8 | 8 de 8 |
| KPIs con definición aprobada | 0 | Todos los del glosario |
| Reglas de calidad automatizadas | 89 | Más de 30 |
| Columnas de gold con descripción | Parcial | 100 % |
| Tiempo medio de resolución de una incidencia | Sin medir | Menos de 5 días laborables |
| Revisiones de acceso hechas | 0 | 4 al año |

## 8. Plan de implantación a 90 días

| Semanas | Acción | Resultado |
|---|---|---|
| 1 a 2 | Nombrar patrocinador y responsable de datos. Asignar propietarios y gestores de los cuatro dominios implementados | Tabla de responsables firmada |
| 3 a 4 | Acordar el glosario de KPIs con dirección y control de gestión | Glosario v1 aprobado |
| 5 a 6 | Revisar las reglas de calidad con los gestores. Fijar umbrales | Reglas y umbrales validados |
| 7 a 8 | Definir roles de acceso y clasificar los datos | Matriz de acceso aprobada |
| 9 a 10 | Primer comité de datos. Primer informe de calidad | Acta y plan de incidencias |
| 11 a 12 | Documentar columnas de gold y revisar los indicadores de gobierno | Diccionario de datos v1 |

## 9. Herramientas

| Necesidad | Herramienta prevista |
|---|---|
| Catálogo, linaje y etiquetas de sensibilidad | Microsoft Purview |
| Linaje dentro de la plataforma | Vista de linaje de Fabric |
| Acceso | Grupos de Microsoft Entra ID |
| Definiciones y actas | Este repositorio |

Las herramientas se activan cuando ya hay responsables y reglas que registrar.

## 10. Decisiones pendientes

1. ¿Quién asume el rol de responsable de datos en IAC?
2. ¿Quién es propietario de los datos de ventas: dirección comercial o dirección financiera?
3. ¿Se acepta el umbral de cuarentena del 0,5 %?
4. ¿Qué cadencia tiene el comité mientras el programa está en construcción?
