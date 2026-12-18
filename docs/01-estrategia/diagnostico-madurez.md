# Diagnóstico de madurez digital y de datos

Empresa: Industrial Automotive Components, S.A. (IAC). Ver [ficha de la empresa](../00-empresa/ficha-empresa.md).

> Este diagnóstico es una **hipótesis de partida** construida a partir de la ficha de la empresa. En un proyecto real se validaría con entrevistas, revisión de informes existentes y un muestreo de datos. Las puntuaciones son simuladas pero coherentes con el perfil de IAC.

## 1. Alcance y prioridades

Áreas priorizadas para la primera fase:

1. **Finanzas y control de gestión**: cierre mensual, margen por cliente y por pieza, presupuesto y previsión.
2. **Comercial y clientes**: pedidos, previsión de demanda y rentabilidad por cliente OEM y Tier-1.

Producción, calidad, mantenimiento y RRHH se diagnostican, pero se abordan en fases posteriores.

## 2. Marco de madurez

Escala propia de 5 niveles, aplicada a 5 dimensiones.

| Nivel | Nombre | Qué significa |
|---|---|---|
| 1 | Inicial | Cada persona trabaja a su manera. Excel y correos. Sin reglas. |
| 2 | Repetible | Hay informes recurrentes, pero manuales y dependientes de personas clave. |
| 3 | Definido | Procesos y definiciones comunes. Datos centralizados en parte. |
| 4 | Gestionado | Plataforma única, calidad medida, informes automáticos y fiables. |
| 5 | Optimizado | Decisiones basadas en datos, predicción y automatización extendidas. |

Dimensiones evaluadas:

- **Estrategia y liderazgo**: visión, patrocinio de dirección, presupuesto y KPIs de negocio.
- **Datos**: disponibilidad, integración, calidad y una única versión de la verdad.
- **Tecnología y plataforma**: arquitectura, integración entre sistemas y automatización.
- **Personas y cultura**: capacidades analíticas, uso del dato al decidir, gestión del cambio.
- **Gobierno del dato**: responsables, definiciones, seguridad y cumplimiento.

## 3. Resultado por dimensión

| Dimensión | Hoy | Objetivo a 18 meses |
|---|---|---|
| Estrategia y liderazgo | 2 | 4 |
| Datos | 2 | 4 |
| Tecnología y plataforma | 2 | 4 |
| Personas y cultura | 2 | 3 |
| Gobierno del dato | 1 | 3 |
| **Media** | **1,8** | **3,6** |

### Estrategia y liderazgo: nivel 2

- Dirección interesada en digitalizar, pero sin hoja de ruta ni responsable de datos.
- KPIs definidos por área, no por la compañía.
- La inversión en datos se decide proyecto a proyecto.

### Datos: nivel 2

- El ERP guarda la información de ventas, compras y finanzas, pero hay cifras distintas según quién las calcule.
- Producción y calidad viven en sistemas separados, sin cruce con finanzas.
- Costes por pieza calculados en Excel, con criterios que cambian entre plantas.

### Tecnología y plataforma: nivel 2

- ERP moderno, pero sin plataforma de datos central.
- Dos MES por planta sin integración.
- Informes extraídos a mano del ERP y completados en Excel.

### Personas y cultura: nivel 2

- Perfiles de control de gestión con buen nivel en Excel y poco en modelado de datos.
- Dependencia de dos o tres personas clave para el cierre y los informes.
- Los comerciales usan el CRM de forma desigual.

### Gobierno del dato: nivel 1

- Sin catálogo ni diccionario de datos.
- Nadie es responsable de la calidad del maestro de clientes ni del de artículos.
- Permisos de acceso gestionados caso a caso.

## 4. Hallazgos en las áreas priorizadas

### Finanzas y control de gestión

| Hallazgo | Impacto |
|---|---|
| El cierre mensual tarda varios días y se apoya en Excel. | Información tardía para decidir. |
| No hay margen real por cliente ni por pieza. | Se negocia precios sin ver la rentabilidad. |
| Presupuesto y previsión en hojas independientes del ERP. | Desviaciones difíciles de explicar. |
| Costes de planta (mano de obra, energía, amortización) imputados con criterios distintos. | Comparar plantas no es fiable. |

### Comercial y clientes

| Hallazgo | Impacto |
|---|---|
| Previsión de demanda basada en pedidos abiertos y en la opinión del comercial. | Compras y producción reaccionan tarde. |
| El CRM tiene datos incompletos. | Oportunidades y pipeline poco fiables. |
| Rentabilidad por cliente OEM desconocida en detalle. | Riesgo de aceptar condiciones poco rentables. |
| Reclamaciones de cliente no ligadas a pedidos ni a coste. | El coste de no calidad queda oculto. |

## 5. Casos de uso candidatos

Puntuación de 1 a 5. Prioridad = valor × facilidad.

| Caso de uso | Área | Valor | Facilidad | Prioridad |
|---|---|---|---|---|
| Cierre mensual automatizado y cuadro de mando financiero | Finanzas | 5 | 4 | 20 |
| Margen por cliente y por pieza | Finanzas y comercial | 5 | 3 | 15 |
| Presupuesto vs real con desviaciones | Finanzas | 4 | 4 | 16 |
| Previsión de demanda por cliente y referencia | Comercial | 4 | 3 | 12 |
| Pipeline y rentabilidad de ofertas | Comercial | 3 | 3 | 9 |
| Coste de no calidad ligado a cliente | Calidad y finanzas | 4 | 2 | 8 |
| Mantenimiento predictivo | Operaciones | 4 | 1 | 4 |

Selección para la primera fase: los cuatro primeros casos.

## 6. Quick wins (primeros 90 días)

1. Definir un **glosario de KPIs financieros y comerciales** acordado por dirección.
2. Nombrar **responsables del dato** de clientes, artículos y centros de coste.
3. Montar el entorno de **Fabric** y cargar ventas, pedidos y contabilidad del ERP.
4. Publicar un primer **cuadro de mando de ventas y margen** con datos reales.

## 7. Riesgos

| Riesgo | Mitigación |
|---|---|
| Resistencia de usuarios acostumbrados a Excel. | Formar, implicar a control de gestión desde el diseño y mantener ambas versiones durante el cambio. |
| Mala calidad de los maestros del ERP. | Reglas de calidad en la capa silver y responsables del dato. |
| Dependencia de pocas personas clave. | Documentar el proceso y repartir conocimiento. |
| Alcance demasiado grande. | Fases cortas y entregas cada pocas semanas. |

## 8. Siguientes pasos

1. Validar este diagnóstico con dirección, control de gestión y comercial.
2. Preparar el business case y la hoja de ruta (`docs/01-estrategia/`).
3. Diseñar la arquitectura en Fabric (`docs/02-arquitectura/`).
