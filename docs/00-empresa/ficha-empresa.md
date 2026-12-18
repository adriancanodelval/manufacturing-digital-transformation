# Ficha de la empresa

> Empresa ficticia. Cualquier parecido con una empresa real es casual.

## Perfil

| Concepto | Valor |
|---|---|
| Nombre | Industrial Automotive Components, S.A. (IAC) |
| Sector | Fabricación de componentes metálicos para automoción |
| Facturación | 60 M€ anuales |
| Empleados | Unos 380 |
| Plantas | 2 en España: Logroño (mecanizado) y Calahorra (estampación y soldadura) |
| Exportación | Cerca del 65 % de las ventas |
| Clientes | Fabricantes de vehículos (OEM) y proveedores de primer nivel (Tier-1) |
| Producto | Piezas de chasis, soportes y componentes de transmisión, en series largas |
| Certificaciones | IATF 16949, ISO 14001 |

## Líneas de negocio

- **Mecanizado de precisión** (Logroño): ejes, carcasas y piezas torneadas o fresadas.
- **Estampación y soldadura** (Calahorra): soportes, refuerzos y subconjuntos soldados.
- **Postventa y recambios**: volumen menor y margen superior.

## Sistemas actuales

| Área | Sistema | Nota |
|---|---|---|
| ERP (finanzas, compras, ventas, stock) | Dynamics 365 Finance & Supply Chain | Suposición a confirmar |
| CRM | Dynamics 365 Sales | Uso desigual entre comerciales |
| Producción | MES por planta | Dos sistemas distintos, no integrados |
| Calidad | QMS y hojas de cálculo | Reclamaciones de cliente y no conformidades |
| RRHH y fichajes | Endalia y control de accesos | Datos de plantilla y absentismo |
| Mantenimiento | GMAO básico | Poco explotado |
| Planificación y presupuesto | Excel | Mucha dependencia de personas clave |

## Dolores típicos que justifican el proyecto

1. Cada área tiene sus propias cifras: no hay una única versión de la verdad.
2. El cierre mensual y el reporting a dirección tardan días y dependen de Excel.
3. No hay visibilidad del coste real por pieza ni del margen por cliente.
4. Calidad y producción no se cruzan: el coste de no calidad se conoce tarde.
5. Paradas de máquina y mantenimiento se gestionan de forma reactiva.
6. Previsión de demanda y planificación de compras poco fiables.

## Decisiones tomadas

- Sector: componentes metálicos para automoción.
- Alcance inicial: plataforma de datos completa en Fabric.
- Datos: sintéticos, generados con Python.
- ERP moderno basado en Dynamics 365.
- Dos plantas en España y exportación.

## Preguntas abiertas

- ¿Se confirma Dynamics 365 como ERP o se prefiere SAP S/4?
- ¿Qué áreas se priorizan en la primera fase (finanzas, operaciones, comercial, calidad)?
