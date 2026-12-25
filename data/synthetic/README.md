# Datos sintéticos de IAC

Generador de datos ficticios para Industrial Automotive Components, S.A. (IAC), una empresa de componentes metálicos para automoción de unos 60 M€.

## Uso

```bash
pip install -r requirements.txt
python3 generate.py --out output --seed 42
```

| Opción | Efecto |
|---|---|
| `--out` | Carpeta de salida. Por defecto `output`, que está ignorada por Git. |
| `--seed` | Semilla. Con la misma semilla el resultado es idéntico. |
| `--hasta` | Último mes con datos, por ejemplo `2027-01`. Por defecto, diciembre de 2026. Los meses anteriores no cambian. |
| `--sin-errores` | Genera datos limpios, sin errores de calidad inyectados. |

## Tablas generadas

| Fichero | Contenido | Filas aprox. |
|---|---|---|
| `dim_fecha` | Calendario de diciembre de 2023 a diciembre de 2027: llega más allá de los datos, para la previsión | 1.492 |
| `dim_planta` | Logroño y Calahorra | 2 |
| `dim_centro_coste` | Diez centros de coste | 10 |
| `dim_cuenta` | Cuentas contables simplificadas | 11 |
| `dim_cliente` | Clientes OEM y Tier-1 | 60 |
| `dim_articulo` | Referencias por familia y planta | 400 |
| `pedidos` | Líneas de pedido | 10.000 |
| `ventas` | Líneas de factura y abonos | 10.000 |
| `asientos_contables` | Mayor mensual por cuenta y centro de coste | 1.500 |
| `presupuesto` | Presupuesto mensual por cuenta y centro de coste | 1.500 |
| `escandallos` | Coste estándar por artículo, año y componente (materia prima, mano de obra, energía, amortización) | 1.200 |
| `produccion` | Piezas fabricadas y rechazadas por mes y artículo | 6.000 |
| `asignacion_clientes` | Clientes que ve cada comercial (seguridad por filas) | 120 |
| `asignacion_plantas` | Plantas que ve cada jefe de planta (seguridad por filas) | 4 |
| `dim_defecto` | Catálogo de defectos del QMS | 8 |
| `no_conformidades` | No conformidades internas (chatarra y retrabajo), ligadas a línea de pedido y cliente | 6.600 |
| `reclamaciones` | Reclamaciones de cliente, ligadas a línea de pedido, factura y cliente | 260 |
| `dim_proveedor`, `dim_material` | Proveedores y materias primas | 9 y 8 |
| `precios_estandar` | Precio estándar por kilo de cada material y año | 24 |
| `compras` | Entregas de materia prima | 2.000 |
| `errores_inyectados` | Registro de los errores de calidad introducidos | 320 |

## Cifras de referencia (semilla 42, sin errores)

| Indicador | Valor |
|---|---|
| Ventas netas 2024, 2025, 2026 | 53,6 M€, 58,2 M€ y 61,0 M€ |
| Ventas a clientes fuera de España | 65 % |
| Peso de los diez mayores clientes | 48 % |
| EBITDA | Cerca del 9,7 % de las ventas |
| Ingresos contables frente a ventas | Cuadran exactamente |
| PPM de cliente 2024, 2025, 2026 | 184, 138 y 156 |
| Coste de no calidad | Cerca del 1,5 % de las ventas (825.000 a 888.000 € al año) |
| Chatarra del QMS frente a rechazo de producción | Cuadran exactamente, por mes y artículo |

## Reglas de negocio simuladas

- **Estacionalidad**: agosto y diciembre bajos por paradas de planta.
- **Concentración**: pocos clientes concentran gran parte de las ventas.
- **Precios**: cada cliente tiene un factor de precio propio y los precios suben un 1 % al año.
- **Descuentos**: los clientes más grandes tienen descuento del 1 al 3 %.
- **Abonos**: un 1 % de las líneas son abonos con signo negativo.
- **Energía**: el coste sube en invierno.
- **Escandallo**: la suma de los componentes es el coste estándar del artículo, con la misma subida anual del 1 % que la facturación. El mecanizado (Logroño) lleva más mano de obra y máquina; la estampación (Calahorra), más materia prima.
- **Producción**: cada mes se fabrica lo vendido más el rechazo, con un rechazo medio del 1,2 % en Logroño y del 2,0 % en Calahorra.
- **No conformidades**: por cada artículo y mes con rechazo hay una de chatarra, con las mismas piezas que rechaza producción. Además, un 10 % de los lotes en Logroño y un 16 % en Calahorra tienen piezas que se recuperan con retrabajo. Cada una se asigna a una línea de pedido servida ese mes.
- **Reclamaciones**: acaba en reclamación cerca del 2 % de las líneas facturadas de Logroño y del 3,2 % de las de Calahorra, entre 3 y 45 días después de la factura, con una mejora del 10 % anual en la frecuencia. Las aceptadas llevan logística y cargo del cliente. Las rechazadas no suman piezas ni coste. Las que no se han cerrado al final de 2026 quedan abiertas.
- **Usuarios ficticios**: seis comerciales con cartera por mercado, un director comercial que ve todo y dos jefes de planta, con el dominio reservado `iac.example`.
- **Compras**: cada mes y planta suman la cuenta 600 de contabilidad. No hay existencias. El precio de cada material se separa del estándar lo que fija `DESVIO_PRECIO`: en 2025 se compra por debajo y en 2026 por encima, sobre todo la chapa. El consumo sale por diferencia y queda cerca del 1,6 %, como el rechazo. Cada proveedor tiene su plazo y su parte de entregas tarde.
- **Presupuesto**: los ingresos se presupuestan un 3 % por encima de lo real. Los gastos siguen al presupuesto de ingresos (si se prevé vender más, se prevé gastar más) con un ruido del 3 % por línea. Resultado: el EBITDA real queda entre un 4 % y un 10 % por debajo del presupuestado cada año, con meses mejores y peores.

## Errores de calidad inyectados

Si no se usa `--sin-errores`, se introducen errores realistas para practicar las reglas de calidad de la capa silver. Cada uno queda anotado en `errores_inyectados.csv` con su tabla, clave y tipo.

| Tabla | Errores |
|---|---|
| `dim_cliente` | País nulo, nombre en mayúsculas y con espacios, cliente duplicado con otro código |
| `dim_articulo` | Unidad de medida nula, coste estándar igual a cero |
| `pedidos` | Cantidad cero o negativa, fecha en formato `dd/mm/aaaa`, cliente inexistente, líneas duplicadas |
| `ventas` | Código de artículo en minúsculas, facturas duplicadas |
| `escandallos` | Componente negativo, filas repetidas |
| `produccion` | Más piezas rechazadas que fabricadas, artículo inexistente, filas repetidas |
| `asignacion_clientes` | Usuario en mayúsculas y con espacios, cliente inexistente, filas repetidas |
| `no_conformidades` | Unidades a cero, pedido inexistente, código de defecto en minúsculas y con espacios, filas repetidas |
| `reclamaciones` | Más piezas confirmadas que reclamadas, pedido inexistente, cliente distinto del pedido, fecha en formato `dd/mm/aaaa`, filas repetidas |
| `compras` | Cantidad a cero, importe que no es cantidad por precio, proveedor inexistente, fecha en formato `dd/mm/aaaa`, código de material en minúsculas, filas repetidas |

Los errores de escandallos, producción, compras, asignaciones, no conformidades y reclamaciones (salvo los de formato) se **añaden** como filas nuevas: no sustituyen a ninguna buena. Así silver debe dar lo mismo que los datos sin errores.

Escandallos, producción y asignaciones usan su propio generador aleatorio (semilla + 1000), no conformidades y reclamaciones el suyo (semilla + 2000), y compras otro (semilla + 3000). Las tablas anteriores salen idénticas a las de versiones previas del generador.

Con errores, los ingresos contables ya no cuadran con las ventas por los duplicados. Es intencionado: la capa silver debe detectarlo.

## Límites

Es un modelo simplificado. No incluye IVA, multimoneda, inventario ni calendario de festivos. Los abonos se generan al azar y no están ligados a las reclamaciones. No hay reclamaciones de entregas anteriores a 2024, así que las primeras semanas de 2024 salen bajas. Se ampliará en las fases siguientes (OEE y RRHH).
