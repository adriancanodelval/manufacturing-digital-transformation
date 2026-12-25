# Dashboard Power BI de IAC

Proyecto de Power BI (formato PBIP) con el modelo semántico y el informe de diez páginas
(Resumen ejecutivo, Conclusiones, Comercial, Previsión de demanda, Finanzas, Costes y producción, Compras, Calidad y reclamaciones, Calidad del dato y Control del modelo).
Los datos son sintéticos.

## Cómo abrirlo

1. Clona el repositorio, o descárgalo en una carpeta nueva. Si lo copias encima de una versión anterior, Power BI
   sigue mostrando los elementos antiguos que ya no existen en el proyecto.
2. Abre `powerbi/IAC.pbip` con Power BI Desktop. Hace falta una versión reciente con la
   función de proyectos de Power BI (PBIP) activada en *Archivo → Opciones → Características en versión preliminar*.
3. Si Power BI pide credenciales para la fuente web, elige **Anónimo**. Los datos son públicos.
4. Pulsa **Actualizar** para cargar los datos.

## De dónde salen los datos

Las tablas se leen de los CSV de `powerbi/datos/` de la rama `main`, directamente desde GitHub (parámetro `RutaDatos`).
Un cambio en los datos llega al informe cuando se fusiona en `main`.
El día 1 de cada mes se añade solo el mes terminado ([automatización](../docs/05-automatizacion/automatizacion.md)): pulsa **Actualizar** para verlo.
Los CSV son la exportación de la capa gold de `fabric/`.
Para usar tus propios CSV cambia el parámetro `RutaDatos` en *Transformar datos → Administrar parámetros*.

## Cómo se genera

El proyecto lo genera `fabric/semantic-model/generar_proyecto.py`. No lo edites a mano:
cambia el generador y vuelve a ejecutarlo. El diseño está en `docs/04-modelo-semantico/`.
