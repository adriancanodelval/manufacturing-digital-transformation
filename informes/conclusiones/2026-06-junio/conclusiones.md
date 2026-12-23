# Conclusiones de junio de 2026

Datos de enero a junio de 2026. El EBITDA es de 2,93 M€, **493.813 € por debajo del presupuesto** (−14,4 %). Las tres decisiones de abajo valen 385.811 € en ese mismo periodo.

## Por qué

Lo que más resta: se ha gastado en materia prima más de lo que tocaba para esas ventas (−365.146 €).

![Causas de la desviación](pruebas/causas.svg)

En *Ingresos* está lo que se pierde o se gana por la diferencia de ventas. En cada gasto, la diferencia con lo que tocaba gastar para las ventas reales.

## Tres decisiones

| Decisión | Efecto | Responsable |
|---|---|---|
| 1. Frenar el sobrecoste de la materia prima | 194.661 € | Compras |
| 2. Bajar el rechazo de Calahorra al nivel de Logroño | 77.062 € | Dirección de calidad |
| 3. Revisar los precios de los clientes con poco margen | 114.088 € | Dirección comercial |
| **Total** | **385.811 €** | |

![Efecto de cada decisión](pruebas/decisiones.svg)

### 1. Frenar el sobrecoste de la materia prima

La materia prima ha costado 423.366 € más que el estándar (+2,7 %). En los mismos meses del año anterior la diferencia fue del +1,5 %.

**Qué hacer:** Renegociar los contratos de materia prima y volver al nivel del año anterior.

### 2. Bajar el rechazo de Calahorra al nivel de Logroño

Calahorra rechaza el 1,95 % de lo que fabrica y Logroño, el 1,20 %. Los defectos que más cuestan en Calahorra: soldadura defectuosa y deformación de estampación.

**Qué hacer:** Empezar por esos dos defectos y llevar a la planta los controles de la otra.

### 3. Revisar los precios de los clientes con poco margen

12 clientes no llegan al 24 % de margen bruto y compran 5,22 M€. Haría falta subirles el precio un 2,2 % de media. Los de mayor efecto: Euro Chassis, Alpen Automotive y Baltic Systems.

**Qué hacer:** Subir tarifas o recortar descuentos en la próxima negociación.

## A vigilar

- Las ventas han quedado por debajo del presupuesto en 6 de 6 meses (−2,9 % en total). El presupuesto de ventas es optimista: conviene revisarlo cada trimestre.
- Tatra Mobility supone el 21,7 % de las ventas.

## Pruebas

| Comprobación | Diferencia | Resultado |
|---|---|---|
| La suma de las causas es la desviación del EBITDA | 0,00 € | Cuadra |
| Las ventas coinciden con la contabilidad | 0,00 € | Cuadra |
| La chatarra coincide con las piezas rechazadas | 0 piezas | Cuadra |

Las tablas de donde sale cada cifra están en [`pruebas/`](pruebas/): [causas](pruebas/causas.csv), [materia prima](pruebas/materia-prima.csv), [rechazo](pruebas/rechazo.csv) y [precios](pruebas/precios.csv).

Los efectos son estimaciones: suponen que cada objetivo se cumple entero y que los clientes compran lo mismo.

---

Datos sintéticos de una empresa ficticia. Generado por `fabric/cierre/`.
