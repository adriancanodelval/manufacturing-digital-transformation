# Hoja de ruta y business case

Empresa: Industrial Automotive Components, S.A. (IAC). Parte del [diagnóstico de madurez](diagnostico-madurez.md).

> Todas las cifras de esta página son **hipótesis de trabajo** razonadas a partir de la ficha de la empresa. En un proyecto real se validarían con datos de IAC antes de comprometer presupuesto.

## 1. Objetivo

Pasar de una madurez media de **1,8 a 3,6** en 18 meses, con una plataforma de datos única en Microsoft Fabric. Se empieza por **finanzas y control de gestión** y **comercial**, y se amplía a calidad, operaciones y RRHH.

## 2. Principios

1. **Valor pronto**: cada fase termina con algo que usa el negocio, no solo con infraestructura.
2. **Una versión de la verdad**: los KPIs se definen una vez y se reutilizan.
3. **Gobierno desde el primer día**: responsables del dato y calidad medida desde la capa silver.
4. **Fases cortas**: entregas cada 4 a 6 semanas, con revisión de dirección.
5. **Convivencia temporal con Excel**: se retira un informe antiguo solo cuando el nuevo ha demostrado cuadrar.

## 3. Vista general

| Fase | Meses | Foco | Resultado visible |
|---|---|---|---|
| 0. Mobilización | 0 a 1 | Gobierno, glosario de KPIs, responsables del dato | KPIs financieros y comerciales acordados |
| 1. Fundaciones y finanzas | 1 a 4 | Fabric, ingesta del ERP, modelo financiero | Cuadro de mando de cierre y resultados |
| 2. Margen y presupuesto | 4 a 8 | CRM, pedidos, coste por pieza, presupuesto | Margen por cliente y pieza, presupuesto vs real |
| 3. Demanda y calidad | 8 a 12 | Previsión de demanda, reclamaciones y coste de no calidad | Previsión por cliente y referencia, coste de no calidad |
| 4. Operaciones y escala | 12 a 18 | MES, OEE, mantenimiento, RRHH, IA | Cuadro de mando de planta y primeros agentes |

## 4. Detalle por fase

### Fase 0. Mobilización (mes 0 a 1)

- Nombrar patrocinador de dirección y responsable de datos (rol tipo CDO o jefe de datos).
- Acordar el **glosario de KPIs**: ventas netas, margen bruto, margen de contribución, coste por pieza, desviación de presupuesto.
- Asignar responsables del dato de clientes, artículos y centros de coste.
- Preparar el entorno de Fabric y el modelo de seguridad.

**Hito**: glosario aprobado y equipo nombrado.

### Fase 1. Fundaciones y finanzas (mes 1 a 4)

- Capa **bronze**: carga desde el ERP de ventas, compras, contabilidad y maestros.
- Capa **silver**: limpieza, claves comunes y reglas de calidad sobre clientes y artículos.
- Capa **gold** de finanzas: cuenta de resultados, balance de sumas y saldos, análisis por centro de coste.
- Modelo semántico financiero y primer informe de **cierre mensual**.

**Hito**: el cierre de un mes se explica con el nuevo informe y cuadra con la contabilidad.

### Fase 2. Margen y presupuesto (mes 4 a 8)

- Carga del CRM y de pedidos. Cruce con ventas facturadas.
- Modelo de **coste por pieza**: materia prima, mano de obra, energía y amortización con un único criterio entre plantas.
- Informe de **margen por cliente y por pieza**.
- Presupuesto en el modelo y análisis de **desviaciones**.

**Hito**: dirección ve el margen real de los diez mayores clientes OEM.

### Fase 3. Demanda y calidad (mes 8 a 12)

- **Previsión de demanda** por cliente y referencia, con histórico y pedidos abiertos.
- Integración de QMS: no conformidades y reclamaciones ligadas a pedido y cliente.
- **Coste de no calidad** en euros dentro del informe de margen.

  > Avance (2026-12-22): no conformidades, reclamaciones, PPM y coste de no calidad hechos con datos sintéticos. Previsión de demanda a 6 meses por cliente y referencia, con su error medido.
  >
  > Avance (2026-12-25): indicadores de compras de materia prima con datos sintéticos: precio frente al estándar, consumo, entregas a tiempo y concentración de proveedores. Falta la planificación: qué comprar y cuándo.

- Primeros indicadores de planificación de compras.

**Hito**: la previsión de demanda se usa en la reunión mensual de planificación.

### Fase 4. Operaciones y escala (mes 12 a 18)

- Integración de los dos MES. Cálculo de **OEE**, paradas y mermas por planta.
- Mantenimiento: base para mantenimiento predictivo.
- RRHH: plantilla, absentismo y coste de personal.
- Capa de **agentes** y consultas en lenguaje natural sobre el modelo semántico.

**Hito**: cuadro de mando único de empresa con finanzas, comercial, calidad y operaciones.

## 5. Equipo propuesto

| Rol | Dedicación | Fase |
|---|---|---|
| Patrocinador de dirección | 5 % | Todas |
| Responsable de datos de IAC | 50 % | Todas |
| Control de gestión (usuario clave) | 30 % | 1 a 3 |
| Comercial (usuario clave) | 20 % | 2 a 3 |
| Consultor sénior de datos y BI | 100 % | Todas |
| Ingeniero de datos | 100 % | 1 a 4 |
| Analista BI | 100 % | 1 a 4 |

## 6. Business case (hipótesis)

### Inversión estimada, fases 0 a 3

| Concepto | Importe |
|---|---|
| Implantación y consultoría | 250.000 € |
| Licencias de Fabric y Power BI, primer año | 40.000 € |
| Formación y gestión del cambio | 20.000 € |
| **Total primer año** | **310.000 €** |

Coste de licencias a confirmar con la calculadora de precios de Microsoft según la capacidad de Fabric elegida.

### Beneficios anuales estimados

| Palanca | Hipótesis | Beneficio anual |
|---|---|---|
| Cierre y reporting automatizados | 1,5 personas equivalentes liberadas a análisis | 75.000 € |
| Mejor margen por cliente y pieza | +0,3 puntos de margen sobre 60 M€ | 180.000 € |
| Presupuesto y control de desviaciones | Menos horas y mejores decisiones | 40.000 € |
| Menor stock por mejor previsión | 5 % de un inventario de 9 M€ liberado una vez, con coste financiero del 10 % | 45.000 € |
| **Total recurrente** | | **340.000 €** |

Además, una **liberación de caja única** de unos 450.000 € por reducción de inventario.

### Retorno

- Beneficio recurrente a plena madurez: 340.000 € al año.
- Con un periodo de aprendizaje, el retorno de la inversión se sitúa en torno a **12 a 18 meses** desde el inicio.
- El beneficio de caja por inventario mejora la posición financiera sin contar como ahorro recurrente.

## 7. Indicadores de éxito del programa

| Indicador | Hoy | Meta |
|---|---|---|
| Días hasta el cierre mensual | Varios días | Un día |
| Informes críticos automatizados | Pocos | Más del 80 % |
| Clientes con margen real calculado | Ninguno | Los 20 principales |
| Madurez media del diagnóstico | 1,8 | 3,6 |
| Usuarios activos mensuales en Power BI | Pocos | Más de 60 |

## 8. Riesgos principales

| Riesgo | Mitigación |
|---|---|
| Datos del ERP con mala calidad | Reglas en silver y responsables del dato desde la fase 0 |
| El negocio no adopta los informes | Usuarios clave en el diseño y convivencia con Excel hasta que cuadren |
| El criterio de coste por pieza genera conflicto entre plantas | Decisión de dirección en la fase 0 y documento de criterios |
| Retrasos por dependencia de personas clave | Documentar y repartir conocimiento |
| Alcance que crece | Cada fase con alcance cerrado y backlog priorizado |

## 9. Decisiones pendientes

1. Confirmar el ERP (Dynamics 365 en este diseño).
2. Elegir la capacidad de Fabric y calcular el coste real.
3. Decidir quién asume el rol de responsable de datos de IAC.
4. Validar las hipótesis de beneficio con control de gestión.

## 10. Siguientes pasos

1. Diseñar la arquitectura en Fabric (`docs/02-arquitectura/`).
2. Generar los datos sintéticos de ventas, pedidos y finanzas (`data/synthetic/`).
3. Construir las capas bronze, silver y gold de la fase 1.
