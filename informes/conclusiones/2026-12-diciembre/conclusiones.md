# Conclusiones de diciembre de 2026

Datos de enero a diciembre de 2026. El EBITDA es de 5,86 M€, **615.189 € por debajo del presupuesto** (−9,5 %). Las tres decisiones de abajo valen 703.945 € en ese mismo periodo.

## Por qué

Lo que más resta: se ha gastado en materia prima más de lo que tocaba para esas ventas (−395.921 €).

![Causas de la desviación](pruebas/causas.svg)

En *Ingresos* está lo que se pierde o se gana por la diferencia de ventas. En cada gasto, la diferencia con lo que tocaba gastar para las ventas reales.

## Tres decisiones

| Decisión | Efecto | Responsable |
|---|---|---|
| 1. Frenar el sobrecoste de la materia prima | 356.147 € | Compras |
| 2. Bajar el rechazo de Calahorra al nivel de Logroño | 161.808 € | Dirección de calidad |
| 3. Revisar los precios de los clientes con poco margen | 185.990 € | Dirección comercial |
| **Total** | **703.945 €** | |

![Efecto de cada decisión](pruebas/decisiones.svg)

### 1. Frenar el sobrecoste de la materia prima

La materia prima ha costado 671.800 € más que el estándar (+2,2 %). En los mismos meses del año anterior la diferencia fue del +1,0 %.

- **Precio:** +196.385 €. Lo que se paga de más o de menos por kilo.
- **Consumo:** +475.415 €. Los kilos que se gastan de más. Incluye el material de las piezas rechazadas.

Lo que empeora frente al año anterior es el precio: el precio pasa del −0,6 % al +0,6 % y el consumo, del +1,6 % al +1,5 %.

El material que más encarece la compra: chapa de acero laminada en frío (+131.837 €). El proveedor: Laminados Ternia (+134.409 €).

![Precio y consumo](pruebas/materia-prima.svg)

**Qué hacer:** Renegociar la compra de chapa de acero laminada en frío, empezando por Laminados Ternia, o repartirla entre más proveedores.

### 2. Bajar el rechazo de Calahorra al nivel de Logroño

Calahorra rechaza el 1,99 % de lo que fabrica y Logroño, el 1,21 %. Los defectos que más cuestan en Calahorra: soldadura defectuosa y deformación de estampación.

**Qué hacer:** Empezar por esos dos defectos y llevar a la planta los controles de la otra.

### 3. Revisar los precios de los clientes con poco margen

12 clientes no llegan al 24 % de margen bruto y compran 11,44 M€. Haría falta subirles el precio un 1,6 % de media. Los de mayor efecto: Euro Chassis, Baltic Systems y Danub Automotive.

**Qué hacer:** Subir tarifas o recortar descuentos en la próxima negociación.

## A vigilar

- Las ventas han quedado por debajo del presupuesto en 12 de 12 meses (−2,9 % en total). El presupuesto de ventas es optimista: conviene revisarlo cada trimestre.
- Tatra Mobility supone el 21,1 % de las ventas.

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
