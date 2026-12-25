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

- **Precio:** +123.316 €. Lo que se paga de más o de menos por kilo.
- **Consumo:** +300.050 €. Los kilos que se gastan de más. Incluye el material de las piezas rechazadas.

Lo que empeora frente al año anterior es el precio: el precio pasa del −0,7 % al +0,8 % y el consumo, del +2,2 % al +1,9 %.

El material que más encarece la compra: chapa de acero laminada en frío (+82.046 €). El proveedor: Laminados Ternia (+81.814 €).

![Precio y consumo](pruebas/materia-prima.svg)

**Qué hacer:** Renegociar la compra de chapa de acero laminada en frío, empezando por Laminados Ternia, o repartirla entre más proveedores.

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
| Las compras coinciden con la contabilidad | 0,00 € | Cuadra |
| Precio y consumo suman el sobrecoste de materia prima | 0,00 € | Cuadra |
| La chatarra coincide con las piezas rechazadas | 0 piezas | Cuadra |

Las tablas de donde sale cada cifra están en [`pruebas/`](pruebas/): [causas](pruebas/causas.csv), [materia prima](pruebas/materia-prima.csv), [compras por material](pruebas/compras-material.csv), [compras por proveedor](pruebas/compras-proveedor.csv), [rechazo](pruebas/rechazo.csv) y [precios](pruebas/precios.csv).

Los efectos son estimaciones: suponen que cada objetivo se cumple entero y que los clientes compran lo mismo.

---

Datos sintéticos de una empresa ficticia. Generado por `fabric/cierre/`.
