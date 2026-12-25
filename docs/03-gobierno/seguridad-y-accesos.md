# Seguridad y accesos

Empresa: Industrial Automotive Components, S.A. (IAC). Complementa [gobierno del dato](gobierno-del-dato.md) y la sección de seguridad de la [arquitectura de Fabric](../02-arquitectura/arquitectura-fabric.md).

## 1. Principios

1. **Mínimo privilegio.** Cada persona accede solo a lo que necesita para su trabajo.
2. **Grupos, no personas.** Los permisos se dan a grupos de Microsoft Entra ID. Cuando alguien cambia de puesto, cambia de grupo.
3. **El propietario decide.** El propietario del dominio aprueba quién accede a sus datos.
4. **Todo se puede auditar.** Cada solicitud y cada cambio de acceso queda registrado.
5. **El dato sensible se protege en origen.** Se restringe en el modelo, no se confía en que el informe lo oculte.

## 2. Clasificación de los datos

| Nivel | Qué es | Ejemplos en IAC | Quién accede |
|---|---|---|---|
| Interno | Información que cualquier empleado puede ver | Calendario, plantas, catálogo de artículos sin costes | Toda la plantilla con acceso a la plataforma |
| Confidencial | Información comercial o financiera de negocio | Ventas por cliente, volúmenes, precios de lista | Comercial, finanzas y dirección |
| Restringido | Información cuya difusión daña a la empresa o a personas | Márgenes por cliente y pieza, costes estándar, descuentos pactados, datos de plantilla | Dirección y los perfiles que el propietario autorice uno a uno |

Cada modelo semántico e informe lleva una **etiqueta de sensibilidad** de Microsoft Purview según este nivel.

## 3. Grupos de acceso

| Grupo | Quién | Para qué |
|---|---|---|
| `GD_Direccion` | Dirección general y directores | Lectura de todo salvo datos personales |
| `GD_Finanzas` | Control de gestión y administración | Lectura de finanzas, ventas y márgenes |
| `GD_Comercial` | Dirección comercial y comerciales | Lectura de ventas y clientes |
| `GD_Plantas` | Jefes de planta | Lectura de producción y calidad de su planta |
| `GD_Calidad` | Responsables de calidad | Lectura de calidad y reclamaciones |
| `GD_RRHH` | RRHH | Lectura de datos de personas |
| `GD_Datos_Dev` | Equipo de datos | Desarrollo en `IAC_DEV` |
| `GD_Datos_Admin` | Responsable de datos y custodio | Administración de la plataforma y despliegues a `IAC_PROD` |

## 4. Matriz de acceso por dominio

L = lectura. LR = lectura con filtro por filas. — = sin acceso.

| Dominio | Dirección | Finanzas | Comercial | Plantas | Calidad | RRHH |
|---|---|---|---|---|---|---|
| Clientes | L | L | L | L (sin condiciones comerciales) | L | — |
| Artículos | L | L | L | L | L | — |
| Ventas (importes) | L | L | LR (sus clientes) | — | — | — |
| Márgenes y costes | L | L | — | — | — | — |
| Finanzas y presupuesto | L | L | — | — | — | — |
| Calidad | L | L | — | LR (su planta) | L | — |
| Producción | L | L | — | LR (su planta) | L | — |
| Compras y precios de proveedor | L | L | — | — | — | — |
| Personas | L (agregado) | — | — | — | — | L |

## 5. Seguridad por filas y por columnas

### Por filas (RLS)

| Rol | Regla | Ejemplo |
|---|---|---|
| Comercial | Ve solo los clientes de su cartera | Un comercial de Alemania no ve los clientes de México |
| Jefe de planta | Ve solo su planta, incluidas sus no conformidades y reclamaciones con el nombre del cliente | Logroño no ve Calahorra |

Se implementa con una tabla de seguridad que relaciona cada usuario con sus clientes o plantas, y un rol en el modelo semántico que filtra por el usuario conectado.

Implementado en el modelo semántico con los roles `Comercial` y `Planta` y las tablas `seguridad_cliente` y `seguridad_planta` de gold. Detalle y pruebas en el [modelo semántico](../04-modelo-semantico/modelo-semantico.md#5-seguridad). Filtro del rol de planta sobre la tabla `dim_planta`:

```dax
dim_planta[planta_id]
    IN CALCULATETABLE (
        VALUES ( seguridad_planta[planta_id] ),
        seguridad_planta[usuario] = USERPRINCIPALNAME ()
    )
```

### Por columnas (CLS)

Las columnas `coste_estandar`, `margen_bruto` y `descuento_pct` solo las ve `GD_Direccion` y `GD_Finanzas`. Para los demás grupos se ocultan en el modelo.

Implementado para el rol `Comercial`: costes y márgenes le salen vacíos y las columnas de descuento no existen para él. En el rol `Planta` están vetadas las condiciones comerciales de los clientes y el coste estándar del catálogo de artículos, y no ve las ventas. Sí ve el coste de producción de su planta, porque lo necesita para gestionarla.

## 6. Datos de personas

Los datos de plantilla, fichajes y absentismo siguen el RGPD:

| Requisito | Medida |
|---|---|
| Minimización | Solo se cargan las columnas necesarias |
| Acceso | Solo `GD_RRHH`. Dirección ve datos agregados |
| Retención | Se define con RRHH y el delegado de protección de datos antes de cargar nada |
| Anonimización | En informes de uso general se muestran grupos, no personas |
| Registro | Se anota quién accede y cuándo |

## 7. Proceso de solicitud y revisión

### Alta de acceso

1. La persona o su responsable pide el acceso indicando grupo y motivo.
2. El propietario del dominio aprueba o rechaza.
3. El custodio añade a la persona al grupo.
4. Se registra la solicitud con la fecha y quién la aprobó.

### Baja

1. RRHH avisa de cualquier baja o cambio de puesto.
2. El custodio retira a la persona de los grupos en un máximo de 2 días laborables.

### Revisión

| Frecuencia | Qué se revisa | Quién |
|---|---|---|
| Trimestral | Miembros de cada grupo y accesos al nivel restringido | Propietarios de dominio |
| Anual | Clasificación de los datos y matriz de acceso | Comité de datos |

## 8. Entornos

| Entorno | Acceso |
|---|---|
| `IAC_DEV` | `GD_Datos_Dev` y `GD_Datos_Admin`. Datos de prueba o muestras anonimizadas |
| `IAC_PROD` | Solo despliegues automáticos y `GD_Datos_Admin`. Los usuarios entran por los informes, no por el espacio de trabajo |

## 9. Riesgos

| Riesgo | Mitigación |
|---|---|
| Permisos que se acumulan con los años | Revisión trimestral y baja en 2 días |
| Un informe expone márgenes a quien no debe | Etiqueta de sensibilidad y seguridad por columnas en el modelo |
| Copia del dato en Excel fuera de control | Etiquetas de sensibilidad que viajan con el archivo y formación |
| Datos reales en desarrollo | Solo datos de prueba o muestras anonimizadas en `IAC_DEV` |

## 10. Decisiones pendientes

1. ¿Los comerciales ven el margen de sus clientes o solo las ventas?
2. ¿Quién es el delegado de protección de datos de IAC?
3. ¿Se crea un rol para `GD_Calidad`, y deben ver el PPM los jefes de planta? El PPM necesita las piezas entregadas, que están en `fact_ventas` junto a los importes.
4. ¿Se aplica seguridad por filas desde la fase 1 o desde la fase 2?
