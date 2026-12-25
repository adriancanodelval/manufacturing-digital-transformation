# Automatización

Dos tareas se ejecutan solas con GitHub Actions. Están en `.github/workflows/`.

| Tarea | Cuándo | Qué hace |
|---|---|---|
| [Pruebas](../../.github/workflows/pruebas.yml) | En cada pull request que toca datos, código o informe | Lanza las 118 comprobaciones de la plataforma de datos |
| [Cierre mensual](../../.github/workflows/cierre-mensual.yml) | El día 1 de cada mes, sobre las 6:17 (7:17 en verano) | Añade el mes terminado y publica el resumen y los avisos. Cada trimestre, también las conclusiones |

## Cierre mensual

```mermaid
flowchart LR
    A[Día 1 del mes] --> B[Genera el mes<br/>terminado]
    B --> C[Bronze, silver<br/>y gold]
    C --> D{¿Cuadra?}
    D -- No --> E[Se para.<br/>No publica nada]
    D -- Sí --> F[Actualiza los datos<br/>en main y develop]
    F --> G[Resumen del mes.<br/>Cada trimestre, conclusiones]
    G --> H{¿Algún límite<br/>superado?}
    H -- Sí --> I[Guarda la incidencia<br/>y avisa en GitHub]
```

El código está en [`fabric/cierre/`](../../fabric/cierre/). Los resultados, en [`informes/`](../../informes/).

### Qué datos se conservan

- Los **tres últimos años completos** y el que está en curso.
- El año más antiguo sale **entero**, con el cierre de diciembre. Si saliera mes a mes, la comparación con el año anterior enfrentaría un año completo con uno a medias.
- Los meses ya publicados **no cambian**. Solo se actualizan los casos de calidad que se cierran después.
- Con el año a medias, el informe compara con los mismos meses del año anterior.
- El informe se abre en el año nuevo a partir de marzo. Antes, en el anterior.

### Conclusiones de cada trimestre

Al cerrar marzo, junio, septiembre y diciembre se crea una carpeta con el nombre del mes, por ejemplo [`2026-12-diciembre`](../../informes/conclusiones/2026-12-diciembre/conclusiones.md):

- `conclusiones.md`: por qué el EBITDA se separa del presupuesto y tres decisiones con su efecto en euros. Las cifras son del año hasta ese mes.
- `pruebas/`: las tablas y los gráficos de donde sale cada cifra, con los datos que había entonces.

Antes de escribirlas se comprueba que las causas suman la desviación, que las ventas y las compras coinciden con la contabilidad, que precio y consumo suman el sobrecoste de materia prima y que la chatarra coincide con el rechazo. El [índice](../../informes/conclusiones/README.md) enseña la evolución entre trimestres. Se conservan los mismos años que los datos. La página *Conclusiones* del informe sí se actualiza cada mes.

### Qué se comprueba antes de publicar

1. Hay ventas en todos los meses, sin saltos.
2. Las ventas coinciden con las de los datos sin errores.
3. Ventas y contabilidad cuadran cada mes.
4. Las compras de materia prima y la contabilidad cuadran cada mes.
5. La chatarra de calidad coincide con el rechazo de producción.
6. La previsión cubre los seis meses siguientes.
7. Las ventas de los meses ya publicados no han cambiado.

### Límites de los avisos

| Aviso | Límite | Responsable |
|---|---|---|
| Filas en cuarentena del mes, por tabla | Más del 1 % y al menos 5 filas | Gestor del dato del dominio |
| EBITDA del mes frente al presupuesto | Más de un 15 % por debajo | Dirección financiera |
| Piezas defectuosas por millón entregadas | Más de 300 | Dirección de calidad |

El primero viene de [gobierno del dato](../03-gobierno/gobierno-del-dato.md). Los otros dos son una propuesta. Se cambian al principio de [`informe_mensual.py`](../../fabric/cierre/informe_mensual.py).

Los datos son sintéticos: uno de cada cuatro meses nuevos, aproximadamente, trae a propósito un lote de pedidos con un cliente que no existe, para que los avisos se puedan ver en marcha.

## Cómo lanzarlo a mano

En GitHub: pestaña **Actions → Cierre mensual → Run workflow**.

- **Con un mes**, por ejemplo `2027-01`: es un ensayo. Enseña el resumen, las conclusiones (si cierra un trimestre) y las incidencias, y no guarda nada.
- **Sin mes**: hace el cierre real del último mes terminado.

En local:

```bash
pip install -r fabric/requirements.txt
python3 -m fabric.cierre.cierre_mensual --mes 2027-01
```

## Si algo falla

- El cierre no publica nada y la ejecución sale en rojo en la pestaña Actions, con el motivo.
- Si `develop` tiene cambios que chocan con los datos nuevos, el cierre se publica en `main` y avisa. Entonces hay que abrir una pull request de `main` a `develop`.
