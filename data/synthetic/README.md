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
| `--sin-errores` | Genera datos limpios, sin errores de calidad inyectados. |

## Tablas generadas

| Fichero | Contenido | Filas aprox. |
|---|---|---|
| `dim_fecha` | Calendario de diciembre de 2023 a diciembre de 2026 | 1.100 |
| `dim_planta` | Logroño y Calahorra | 2 |
| `dim_centro_coste` | Diez centros de coste | 10 |
| `dim_cuenta` | Cuentas contables simplificadas | 11 |
| `dim_cliente` | Clientes OEM y Tier-1 | 60 |
| `dim_articulo` | Referencias por familia y planta | 400 |
| `pedidos` | Líneas de pedido | 10.000 |
| `ventas` | Líneas de factura y abonos | 10.000 |
| `asientos_contables` | Mayor mensual por cuenta y centro de coste | 1.500 |
| `presupuesto` | Presupuesto mensual por cuenta y centro de coste | 1.500 |
| `errores_inyectados` | Registro de los errores de calidad introducidos | 235 |

## Cifras de referencia (semilla 42, sin errores)

| Indicador | Valor |
|---|---|
| Ventas netas 2024, 2025, 2026 | 53,6 M€, 58,2 M€ y 61,0 M€ |
| Ventas a clientes fuera de España | 65 % |
| Peso de los diez mayores clientes | 48 % |
| EBITDA | Cerca del 9,7 % de las ventas |
| Ingresos contables frente a ventas | Cuadran exactamente |

## Reglas de negocio simuladas

- **Estacionalidad**: agosto y diciembre bajos por paradas de planta.
- **Concentración**: pocos clientes concentran gran parte de las ventas.
- **Precios**: cada cliente tiene un factor de precio propio y los precios suben un 1 % al año.
- **Descuentos**: los clientes más grandes tienen descuento del 1 al 3 %.
- **Abonos**: un 1 % de las líneas son abonos con signo negativo.
- **Energía**: el coste sube en invierno.
- **Presupuesto**: los ingresos se presupuestan un 3 % por encima de lo real. Los gastos siguen al presupuesto de ingresos (si se prevé vender más, se prevé gastar más) con un ruido del 3 % por línea. Resultado: el EBITDA real queda entre un 4 % y un 10 % por debajo del presupuestado cada año, con meses mejores y peores.

## Errores de calidad inyectados

Si no se usa `--sin-errores`, se introducen errores realistas para practicar las reglas de calidad de la capa silver. Cada uno queda anotado en `errores_inyectados.csv` con su tabla, clave y tipo.

| Tabla | Errores |
|---|---|
| `dim_cliente` | País nulo, nombre en mayúsculas y con espacios, cliente duplicado con otro código |
| `dim_articulo` | Unidad de medida nula, coste estándar igual a cero |
| `pedidos` | Cantidad cero o negativa, fecha en formato `dd/mm/aaaa`, cliente inexistente, líneas duplicadas |
| `ventas` | Código de artículo en minúsculas, facturas duplicadas |

Con errores, los ingresos contables ya no cuadran con las ventas por los duplicados. Es intencionado: la capa silver debe detectarlo.

## Límites

Es un modelo simplificado. No incluye IVA, multimoneda, escandallos, inventario ni calendario de festivos. Se ampliará en las fases siguientes (calidad, producción y RRHH).
