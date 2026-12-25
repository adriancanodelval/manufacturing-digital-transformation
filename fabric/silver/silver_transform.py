"""Capa silver: datos limpios, tipados y con claves comunes.

Qué hace con cada tabla:
- dim_cliente: normaliza nombres, rellena país nulo y quita duplicados lógicos.
- dim_articulo: normaliza códigos, pone unidad por defecto y marca costes a cero.
- ventas: tipa, normaliza códigos, quita duplicados y aparta a cuarentena las
  filas que no se pueden usar (con su motivo).
- pedidos: igual que ventas, y además acepta fechas en dd/mm/aaaa.
- asientos contables y presupuesto: comprueban fechas, importes y que la cuenta
  y el centro de coste existan. Lo que falla va a su cuarentena.
- escandallos y producción: comprueban componentes, unidades y que el artículo y
  la planta existan. Lo que falla va a su cuarentena.
- no conformidades y reclamaciones (QMS): normalizan fechas y códigos y comprueban
  que el pedido, el cliente, el artículo y el defecto existan. Lo que falla va a
  su cuarentena.
- compras de materia prima: normalizan fechas y códigos y comprueban que el importe
  sea cantidad por precio y que el proveedor, el material y su precio estándar
  existan. Lo que falla va a su cuarentena.
- asignaciones de clientes y plantas (seguridad por filas): normalizan el usuario
  y comprueban que el cliente o la planta existan.
- Cada regla deja un registro en la tabla dq_resultados.

Clientes y artículos son dimensiones SCD tipo 2: cada cambio de un atributo
crea una versión nueva con effective_from, effective_to e is_current. La clave
sustituta (cliente_sk, articulo_sk) es "código_effective_from", única por
versión y estable entre cargas.

Las dimensiones leen TODOS los lotes de bronze para reconstruir la historia.
Los hechos (ventas) se reconstruyen desde el último lote.
"""
from __future__ import annotations

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import LongType, StringType, StructField, StructType, TimestampType

from fabric.common.config import Config

TIPOS_DOC = ["FACTURA", "ABONO"]
PAIS_DESCONOCIDO = "Desconocido"
UNIDAD_POR_DEFECTO = "UD"

# SCD2: la primera versión de cada código vale desde esta fecha, y la versión
# vigente hasta la fecha final. Así cualquier fecha de hecho encuentra versión.
FECHA_INICIO = "1900-01-01"
FECHA_FIN = "9999-12-31"

# Atributos cuyo cambio crea una versión nueva.
ATRIBUTOS_CLIENTE = ["nombre", "pais", "segmento", "condiciones_pago_dias", "descuento_pct"]
ATRIBUTOS_ARTICULO = ["descripcion", "familia", "planta_id", "unidad_medida",
                      "precio_lista", "coste_estandar", "es_postventa"]

ESQUEMA_DQ = StructType([
    StructField("tabla", StringType()),
    StructField("regla", StringType()),
    StructField("filas_revisadas", LongType()),
    StructField("filas_afectadas", LongType()),
    StructField("accion", StringType()),
    StructField("lote", StringType()),
])


def ultimo_lote(spark: SparkSession, cfg: Config, tabla: str) -> DataFrame:
    """Lee de bronze solo el lote más reciente de la tabla."""
    df = spark.table(f"{cfg.bronze}.{tabla}")
    ultimo = df.agg(F.max("_batch_id")).first()[0]
    return df.filter(F.col("_batch_id") == ultimo)


def aplicar_scd2(df: DataFrame, clave: str, atributos: list[str], nombre_sk: str) -> DataFrame:
    """Convierte las fotos de varios lotes en un historial de versiones.

    `df` trae una fila por código y lote, con la columna `_batch_id`.
    Devuelve una fila por versión, con effective_from, effective_to,
    is_current y la clave sustituta `nombre_sk`.

    Reglas:
    - Solo se crea versión nueva si cambia algún atributo.
    - La primera versión vale desde FECHA_INICIO. Las siguientes, desde el día
      del lote que trajo el cambio.
    - Si un código cambia varias veces el mismo día, vale el último lote del día.
    - effective_to es el día anterior al inicio de la versión siguiente.
    """
    dia = F.substring("_batch_id", 1, 8)

    # 1. Un solo estado por código y día: el del último lote de ese día.
    ult_dia = Window.partitionBy(clave, dia).orderBy(F.desc("_batch_id"))
    df = (df.withColumn("_rn_dia", F.row_number().over(ult_dia))
            .filter(F.col("_rn_dia") == 1).drop("_rn_dia"))

    # 2. Se queda solo con los lotes donde cambia algún atributo.
    huella = F.sha2(F.concat_ws("||", *[
        F.coalesce(F.col(c).cast("string"), F.lit("<NULL>")) for c in atributos]), 256)
    orden = Window.partitionBy(clave).orderBy("_batch_id")
    df = (df.withColumn("_h", huella)
            .withColumn("_h_ant", F.lag("_h").over(orden))
            .filter(F.col("_h_ant").isNull() | (F.col("_h") != F.col("_h_ant")))
            .drop("_h", "_h_ant"))

    # 3. Fechas de vigencia.
    desde = F.when(F.row_number().over(orden) == 1, F.to_date(F.lit(FECHA_INICIO))) \
             .otherwise(F.to_date(dia, "yyyyMMdd"))
    df = df.withColumn("effective_from", desde)
    hasta = F.coalesce(F.date_sub(F.lead("effective_from").over(orden), 1),
                       F.to_date(F.lit(FECHA_FIN)))
    df = df.withColumn("effective_to", hasta)
    df = df.withColumn("is_current",
                       (F.col("effective_to") == F.to_date(F.lit(FECHA_FIN))).cast("int"))

    # 4. Clave sustituta estable: código + inicio de vigencia.
    df = df.withColumn(nombre_sk, F.concat_ws(
        "_", F.col(clave), F.date_format("effective_from", "yyyy-MM-dd")))
    return df.select(nombre_sk, clave, *atributos, "effective_from", "effective_to", "is_current")


def _vacio_a_nulo(columna: str) -> F.Column:
    limpio = F.trim(F.col(columna))
    return F.when(limpio == "", None).otherwise(limpio)


class RegistroCalidad:
    """Acumula el resultado de cada regla de calidad."""

    def __init__(self, lote: str):
        self.lote = lote
        self.filas: list[tuple] = []

    def anota(self, tabla: str, regla: str, revisadas: int, afectadas: int, accion: str):
        self.filas.append((tabla, regla, int(revisadas), int(afectadas), accion, self.lote))

    def a_dataframe(self, spark: SparkSession) -> DataFrame:
        return spark.createDataFrame(self.filas, ESQUEMA_DQ).withColumn(
            "_ts", F.current_timestamp())


def _guardar(df: DataFrame, cfg: Config, nombre: str, modo: str = "overwrite") -> None:
    df.write.format(cfg.formato).mode(modo).saveAsTable(f"{cfg.silver}.{nombre}")


# --------------------------------------------------------------------------- #
# Clientes
# --------------------------------------------------------------------------- #
def transformar_clientes(spark, cfg: Config, dq: RegistroCalidad):
    """Devuelve (historial de clientes SCD2, correspondencia código→cliente)."""
    todos = spark.table(f"{cfg.bronze}.dim_cliente")
    ultimo = todos.agg(F.max("_batch_id")).first()[0]

    df = todos.select(
        "_batch_id",
        F.upper(F.trim("cliente_id")).alias("cliente_id_origen"),
        F.initcap(F.lower(F.trim("nombre"))).alias("nombre"),
        _vacio_a_nulo("pais").alias("pais"),
        F.trim("segmento").alias("segmento"),
        F.col("condiciones_pago_dias").cast("int").alias("condiciones_pago_dias"),
        F.col("descuento_pct").cast("double").alias("descuento_pct"),
    )

    # Las reglas se miden sobre el lote nuevo; el historial usa todos los lotes.
    actual = df.filter(F.col("_batch_id") == ultimo)
    n = actual.count()
    nulos = actual.filter(F.col("pais").isNull()).count()
    dq.anota("dim_cliente", "pais_nulo", n, nulos, f"sustituido por '{PAIS_DESCONOCIDO}'")
    df = df.withColumn("pais", F.coalesce("pais", F.lit(PAIS_DESCONOCIDO)))

    # Duplicado lógico: mismo nombre normalizado con distinto código, dentro de
    # cada lote. Se queda el código más bajo y se guarda la correspondencia.
    clave = Window.partitionBy("_batch_id", F.lower("nombre")).orderBy("cliente_id_origen")
    df = (df.withColumn("cliente_id", F.first("cliente_id_origen").over(clave))
            .withColumn("_rn", F.row_number().over(clave)))
    actual = df.filter(F.col("_batch_id") == ultimo)
    mapa = actual.select("cliente_id_origen", "cliente_id")
    duplicados = actual.filter(F.col("_rn") > 1).count()
    dq.anota("dim_cliente", "duplicado_logico", n, duplicados,
             "descartado; sus códigos apuntan al cliente que se conserva")

    fotos = df.filter(F.col("_rn") == 1).select("_batch_id", "cliente_id", *ATRIBUTOS_CLIENTE)
    return aplicar_scd2(fotos, "cliente_id", ATRIBUTOS_CLIENTE, "cliente_sk"), mapa


# --------------------------------------------------------------------------- #
# Artículos
# --------------------------------------------------------------------------- #
def transformar_articulos(spark, cfg: Config, dq: RegistroCalidad) -> DataFrame:
    """Devuelve el historial de artículos SCD2."""
    todos = spark.table(f"{cfg.bronze}.dim_articulo")
    ultimo = todos.agg(F.max("_batch_id")).first()[0]

    df = todos.select(
        "_batch_id",
        F.upper(F.trim("articulo_id")).alias("articulo_id"),
        F.trim("descripcion").alias("descripcion"),
        F.trim("familia").alias("familia"),
        F.trim("planta_id").alias("planta_id"),
        _vacio_a_nulo("unidad_medida").alias("unidad_medida"),
        F.col("precio_lista").cast("double").alias("precio_lista"),
        F.col("coste_estandar").cast("double").alias("coste_estandar"),
        F.col("es_postventa").cast("int").alias("es_postventa"),
    )

    actual = df.filter(F.col("_batch_id") == ultimo)
    n = actual.count()
    sin_unidad = actual.filter(F.col("unidad_medida").isNull()).count()
    dq.anota("dim_articulo", "unidad_nula", n, sin_unidad,
             f"sustituida por '{UNIDAD_POR_DEFECTO}'")
    df = df.withColumn("unidad_medida",
                       F.coalesce("unidad_medida", F.lit(UNIDAD_POR_DEFECTO)))

    coste_cero = actual.filter(F.col("coste_estandar") == 0).count()
    dq.anota("dim_articulo", "coste_cero", n, coste_cero,
             "coste puesto a nulo: se desconoce, no vale cero")
    df = df.withColumn(
        "coste_estandar",
        F.when(F.col("coste_estandar") == 0, None).otherwise(F.col("coste_estandar")))

    return aplicar_scd2(df, "articulo_id", ATRIBUTOS_ARTICULO, "articulo_sk")


# --------------------------------------------------------------------------- #
# Ventas
# --------------------------------------------------------------------------- #
def transformar_ventas(spark, cfg: Config, dq: RegistroCalidad,
                       mapa_clientes: DataFrame, articulos: DataFrame):
    b = ultimo_lote(spark, cfg, "ventas")
    n = b.count()

    df = b.select(
        F.trim("factura_id").alias("factura_id"),
        F.col("linea").cast("int").alias("linea"),
        F.to_date("fecha_factura", "yyyy-MM-dd").alias("fecha_factura"),
        F.trim("pedido_id").alias("pedido_id"),
        F.upper(F.trim("cliente_id")).alias("cliente_id_origen"),
        F.upper(F.trim("articulo_id")).alias("articulo_id"),
        F.trim("planta_id").alias("planta_id"),
        F.col("cantidad").cast("int").alias("cantidad"),
        F.col("precio_unitario").cast("double").alias("precio_unitario"),
        F.col("descuento_pct").cast("double").alias("descuento_pct"),
        F.col("importe_neto").cast("double").alias("importe_neto"),
        F.col("coste_estandar").cast("double").alias("coste_estandar"),
        F.upper(F.trim("tipo_doc")).alias("tipo_doc"),
    )

    # Códigos de artículo que llegaban en minúsculas (solo para el registro).
    minusc = b.filter(F.col("articulo_id") != F.upper(F.col("articulo_id"))).count()
    dq.anota("ventas", "codigo_minusculas", n, minusc, "pasado a mayúsculas")

    # Duplicados: misma factura y línea.
    clave = Window.partitionBy("factura_id", "linea").orderBy("fecha_factura")
    df = df.withColumn("_rn", F.row_number().over(clave))
    dup = df.filter(F.col("_rn") > 1).count()
    dq.anota("ventas", "fila_duplicada", n, dup, "descartada")
    df = df.filter(F.col("_rn") == 1).drop("_rn")

    # Cliente definitivo y comprobación de claves.
    df = (df.join(mapa_clientes, "cliente_id_origen", "left")
            .join(articulos.select("articulo_id").distinct().withColumn("_art_ok", F.lit(1)),
                  "articulo_id", "left"))

    signo_ok = (
        ((F.col("tipo_doc") == "FACTURA") & (F.col("importe_neto") >= 0) & (F.col("cantidad") > 0))
        | ((F.col("tipo_doc") == "ABONO") & (F.col("importe_neto") <= 0) & (F.col("cantidad") < 0)))
    motivo = (F.when(F.col("fecha_factura").isNull(), "fecha_invalida")
               .when(F.col("importe_neto").isNull() | F.col("cantidad").isNull(), "importe_o_cantidad_nulo")
               .when(~F.col("tipo_doc").isin(TIPOS_DOC), "tipo_doc_desconocido")
               .when(F.col("cliente_id").isNull(), "cliente_huerfano")
               .when(F.col("_art_ok").isNull(), "articulo_huerfano")
               .when(~signo_ok, "signo_incoherente"))
    df = df.withColumn("_motivo", motivo)

    revisadas = df.count()
    for regla in ["fecha_invalida", "importe_o_cantidad_nulo", "tipo_doc_desconocido",
                  "cliente_huerfano", "articulo_huerfano", "signo_incoherente"]:
        dq.anota("ventas", regla, revisadas, df.filter(F.col("_motivo") == regla).count(),
                 "enviada a cuarentena")

    cuarentena = (df.filter(F.col("_motivo").isNotNull())
                    .withColumn("lote", F.lit(cfg.lote)))
    ventas = (df.filter(F.col("_motivo").isNull())
                .select("factura_id", "linea", "fecha_factura", "pedido_id",
                        "cliente_id", "articulo_id", "planta_id", "cantidad",
                        "precio_unitario", "descuento_pct", "importe_neto",
                        "coste_estandar", "tipo_doc"))
    return ventas, cuarentena


# --------------------------------------------------------------------------- #
# Pedidos
# --------------------------------------------------------------------------- #
def _fecha_multiformato(columna: str) -> F.Column:
    """Acepta aaaa-mm-dd y dd/mm/aaaa. Si no encaja en ninguno, devuelve nulo."""
    return F.coalesce(F.to_date(F.trim(columna), "yyyy-MM-dd"),
                      F.to_date(F.trim(columna), "dd/MM/yyyy"))


def transformar_pedidos(spark, cfg: Config, dq: RegistroCalidad,
                        mapa_clientes: DataFrame, articulos: DataFrame):
    b = ultimo_lote(spark, cfg, "pedidos")
    n = b.count()

    df = b.select(
        F.trim("pedido_id").alias("pedido_id"),
        F.col("linea").cast("int").alias("linea"),
        _fecha_multiformato("fecha_pedido").alias("fecha_pedido"),
        F.upper(F.trim("cliente_id")).alias("cliente_id_origen"),
        F.upper(F.trim("articulo_id")).alias("articulo_id"),
        F.col("cantidad").cast("int").alias("cantidad"),
        F.col("precio_unitario").cast("double").alias("precio_unitario"),
        _fecha_multiformato("fecha_entrega_solicitada").alias("fecha_entrega_solicitada"),
        # Solo para el registro de calidad: la fecha venía en formato español.
        F.when(F.trim("fecha_pedido").contains("/"), 1).otherwise(0).alias("_fecha_es"),
    )
    dq.anota("pedidos", "formato_fecha", n, df.filter("_fecha_es = 1").count(),
             "convertida a aaaa-mm-dd")
    df = df.drop("_fecha_es")

    clave = Window.partitionBy("pedido_id", "linea").orderBy("fecha_pedido")
    df = df.withColumn("_rn", F.row_number().over(clave))
    dq.anota("pedidos", "fila_duplicada", n, df.filter(F.col("_rn") > 1).count(), "descartada")
    df = df.filter(F.col("_rn") == 1).drop("_rn")

    df = (df.join(mapa_clientes, "cliente_id_origen", "left")
            .join(articulos.select("articulo_id").distinct().withColumn("_art_ok", F.lit(1)),
                  "articulo_id", "left"))
    motivo = (F.when(F.col("fecha_pedido").isNull(), "fecha_invalida")
               .when(F.col("cantidad").isNull() | (F.col("cantidad") <= 0), "cantidad_invalida")
               .when(F.col("precio_unitario").isNull() | (F.col("precio_unitario") <= 0),
                     "precio_invalido")
               .when(F.col("cliente_id").isNull(), "cliente_huerfano")
               .when(F.col("_art_ok").isNull(), "articulo_huerfano"))
    df = df.withColumn("_motivo", motivo)
    revisadas = df.count()
    for regla in ["fecha_invalida", "cantidad_invalida", "precio_invalido",
                  "cliente_huerfano", "articulo_huerfano"]:
        dq.anota("pedidos", regla, revisadas, df.filter(F.col("_motivo") == regla).count(),
                 "enviada a cuarentena")

    cuarentena = df.filter(F.col("_motivo").isNotNull()).withColumn("lote", F.lit(cfg.lote))
    pedidos = (df.filter(F.col("_motivo").isNull())
                 .select("pedido_id", "linea", "fecha_pedido", "cliente_id", "articulo_id",
                         "cantidad", "precio_unitario", "fecha_entrega_solicitada"))
    return pedidos, cuarentena


# --------------------------------------------------------------------------- #
# Contabilidad y presupuesto
# --------------------------------------------------------------------------- #
def transformar_cuentas(spark, cfg: Config) -> DataFrame:
    b = ultimo_lote(spark, cfg, "dim_cuenta")
    return b.select(*[F.trim(c).alias(c) for c in ["cuenta", "descripcion", "grupo"]])


def transformar_centros(spark, cfg: Config) -> DataFrame:
    b = ultimo_lote(spark, cfg, "dim_centro_coste")
    return b.select(*[F.trim(c).alias(c) for c in
                      ["centro_coste_id", "descripcion", "planta_id"]])


def _claves_validas(df: DataFrame, cuentas: DataFrame, centros: DataFrame) -> DataFrame:
    """Marca con 1 las filas cuya cuenta y centro de coste existen en el maestro."""
    return (df.join(cuentas.select("cuenta").withColumn("_cta_ok", F.lit(1)), "cuenta", "left")
              .join(centros.select("centro_coste_id").withColumn("_cc_ok", F.lit(1)),
                    "centro_coste_id", "left"))


def _anota_motivos(dq: RegistroCalidad, tabla: str, df: DataFrame, reglas: list[str]) -> None:
    revisadas = df.count()
    for regla in reglas:
        dq.anota(tabla, regla, revisadas, df.filter(F.col("_motivo") == regla).count(),
                 "enviada a cuarentena")


def transformar_asientos(spark, cfg: Config, dq: RegistroCalidad,
                         cuentas: DataFrame, centros: DataFrame):
    b = ultimo_lote(spark, cfg, "asientos_contables")
    df = b.select(
        F.to_date(F.trim("fecha"), "yyyy-MM-dd").alias("fecha"),
        F.trim("cuenta").alias("cuenta"),
        F.trim("centro_coste_id").alias("centro_coste_id"),
        _vacio_a_nulo("planta_id").alias("planta_id"),
        F.col("importe_debe").cast("double").alias("importe_debe"),
        F.col("importe_haber").cast("double").alias("importe_haber"),
        F.trim("descripcion").alias("descripcion"),
    )
    df = _claves_validas(df, cuentas, centros)
    motivo = (F.when(F.col("fecha").isNull(), "fecha_invalida")
               .when(F.col("importe_debe").isNull() | F.col("importe_haber").isNull(),
                     "importe_nulo")
               .when((F.col("importe_debe") < 0) | (F.col("importe_haber") < 0),
                     "importe_negativo")
               .when(F.col("_cta_ok").isNull(), "cuenta_huerfana")
               .when(F.col("_cc_ok").isNull(), "centro_coste_huerfano"))
    df = df.withColumn("_motivo", motivo)
    _anota_motivos(dq, "asientos_contables", df,
                   ["fecha_invalida", "importe_nulo", "importe_negativo",
                    "cuenta_huerfana", "centro_coste_huerfano"])
    cuarentena = df.filter(F.col("_motivo").isNotNull()).withColumn("lote", F.lit(cfg.lote))
    asientos = df.filter(F.col("_motivo").isNull()).select(
        "fecha", "cuenta", "centro_coste_id", "planta_id",
        "importe_debe", "importe_haber", "descripcion")
    return asientos, cuarentena


def transformar_presupuesto(spark, cfg: Config, dq: RegistroCalidad,
                            cuentas: DataFrame, centros: DataFrame):
    b = ultimo_lote(spark, cfg, "presupuesto")
    n = b.count()
    df = b.select(
        F.col("anio").cast("int").alias("anio"),
        F.col("mes").cast("int").alias("mes"),
        F.trim("cuenta").alias("cuenta"),
        F.trim("centro_coste_id").alias("centro_coste_id"),
        F.col("importe_presupuesto").cast("double").alias("importe_presupuesto"),
    )
    df = _claves_validas(df, cuentas, centros)
    motivo = (F.when(F.col("anio").isNull() | F.col("mes").isNull()
                     | ~F.col("mes").between(1, 12), "periodo_invalido")
               .when(F.col("importe_presupuesto").isNull(), "importe_nulo")
               .when(F.col("_cta_ok").isNull(), "cuenta_huerfana")
               .when(F.col("_cc_ok").isNull(), "centro_coste_huerfano"))
    df = df.withColumn("_motivo", motivo)
    _anota_motivos(dq, "presupuesto", df,
                   ["periodo_invalido", "importe_nulo", "cuenta_huerfana",
                    "centro_coste_huerfano"])
    cuarentena = df.filter(F.col("_motivo").isNotNull()).withColumn("lote", F.lit(cfg.lote))

    # Duplicados de clave: se miran solo entre filas válidas, para que una fila
    # mala nunca desplace a la buena. Si dos filas válidas chocan, se conserva
    # la de menor importe (criterio fijo, para que el resultado se repita).
    validas = df.filter(F.col("_motivo").isNull())
    clave = Window.partitionBy("anio", "mes", "cuenta", "centro_coste_id").orderBy(
        "importe_presupuesto")
    validas = validas.withColumn("_rn", F.row_number().over(clave))
    dq.anota("presupuesto", "clave_duplicada", n, validas.filter(F.col("_rn") > 1).count(),
             "descartada")
    presupuesto = validas.filter(F.col("_rn") == 1).select(
        "anio", "mes", "cuenta", "centro_coste_id", "importe_presupuesto")
    return presupuesto, cuarentena


# --------------------------------------------------------------------------- #
# Costes: escandallos y producción
# --------------------------------------------------------------------------- #
COMPONENTES = ["materia_prima", "mano_obra", "energia", "amortizacion"]


def _descarta_repetidas(dq: RegistroCalidad, tabla: str, validas: DataFrame,
                        clave: list[str], n: int, orden: str) -> DataFrame:
    """Quita filas con la misma clave entre las válidas y lo anota."""
    ventana = Window.partitionBy(*clave).orderBy(orden)
    validas = validas.withColumn("_rn", F.row_number().over(ventana))
    dq.anota(tabla, "fila_duplicada", n, validas.filter(F.col("_rn") > 1).count(), "descartada")
    return validas.filter(F.col("_rn") == 1).drop("_rn")


def transformar_escandallos(spark, cfg: Config, dq: RegistroCalidad, articulos: DataFrame):
    """Coste estándar por artículo, año y componente."""
    b = ultimo_lote(spark, cfg, "escandallos")
    n = b.count()
    df = b.select(
        F.col("anio").cast("int").alias("anio"),
        F.upper(F.trim("articulo_id")).alias("articulo_id"),
        *[F.col(c).cast("double").alias(c) for c in COMPONENTES],
    )
    df = df.join(articulos.select("articulo_id").distinct().withColumn("_art_ok", F.lit(1)),
                 "articulo_id", "left")
    algun_nulo = F.lit(False)
    algun_negativo = F.lit(False)
    for c in COMPONENTES:
        algun_nulo = algun_nulo | F.col(c).isNull()
        algun_negativo = algun_negativo | (F.col(c) < 0)
    motivo = (F.when(F.col("anio").isNull(), "anio_invalido")
               .when(algun_nulo, "componente_nulo")
               .when(algun_negativo, "componente_negativo")
               .when(F.col("_art_ok").isNull(), "articulo_huerfano"))
    df = df.withColumn("_motivo", motivo)
    _anota_motivos(dq, "escandallos", df,
                   ["anio_invalido", "componente_nulo", "componente_negativo", "articulo_huerfano"])
    cuarentena = df.filter(F.col("_motivo").isNotNull()).withColumn("lote", F.lit(cfg.lote))
    validas = _descarta_repetidas(dq, "escandallos", df.filter(F.col("_motivo").isNull()),
                                  ["anio", "articulo_id"], n, "materia_prima")
    return validas.select("anio", "articulo_id", *COMPONENTES), cuarentena


def transformar_produccion(spark, cfg: Config, dq: RegistroCalidad, articulos: DataFrame,
                           plantas: DataFrame):
    """Unidades fabricadas y rechazadas por mes, planta y artículo."""
    b = ultimo_lote(spark, cfg, "produccion")
    n = b.count()
    df = b.select(
        F.to_date(F.concat(F.trim("periodo"), F.lit("-01")), "yyyy-MM-dd").alias("periodo"),
        F.trim("planta_id").alias("planta_id"),
        F.upper(F.trim("articulo_id")).alias("articulo_id"),
        F.col("unidades_producidas").cast("int").alias("unidades_producidas"),
        F.col("unidades_rechazadas").cast("int").alias("unidades_rechazadas"),
    )
    df = (df.join(articulos.select("articulo_id").distinct().withColumn("_art_ok", F.lit(1)),
                  "articulo_id", "left")
            .join(plantas.select("planta_id").withColumn("_pl_ok", F.lit(1)), "planta_id", "left"))
    motivo = (F.when(F.col("periodo").isNull(), "periodo_invalido")
               .when(F.col("unidades_producidas").isNull() | F.col("unidades_rechazadas").isNull(),
                     "unidades_nulas")
               .when((F.col("unidades_producidas") < 0) | (F.col("unidades_rechazadas") < 0),
                     "unidades_negativas")
               .when(F.col("unidades_rechazadas") > F.col("unidades_producidas"),
                     "rechazo_mayor_que_produccion")
               .when(F.col("_art_ok").isNull(), "articulo_huerfano")
               .when(F.col("_pl_ok").isNull(), "planta_huerfana"))
    df = df.withColumn("_motivo", motivo)
    _anota_motivos(dq, "produccion", df,
                   ["periodo_invalido", "unidades_nulas", "unidades_negativas",
                    "rechazo_mayor_que_produccion", "articulo_huerfano", "planta_huerfana"])
    cuarentena = df.filter(F.col("_motivo").isNotNull()).withColumn("lote", F.lit(cfg.lote))
    validas = _descarta_repetidas(dq, "produccion", df.filter(F.col("_motivo").isNull()),
                                  ["periodo", "articulo_id"], n, "unidades_producidas")
    return validas.select("periodo", "planta_id", "articulo_id", "unidades_producidas",
                          "unidades_rechazadas"), cuarentena


# --------------------------------------------------------------------------- #
# Calidad (QMS): no conformidades y reclamaciones
# --------------------------------------------------------------------------- #
DISPOSICIONES = ["CHATARRA", "RETRABAJO"]
ESTADOS_RECLAMACION = ["ABIERTA", "ACEPTADA", "RECHAZADA"]


def transformar_defectos(spark, cfg: Config) -> DataFrame:
    b = ultimo_lote(spark, cfg, "dim_defecto")
    return b.select(F.upper(F.trim("defecto_id")).alias("defecto_id"),
                    F.trim("descripcion").alias("descripcion"),
                    F.trim("categoria").alias("categoria"))


def lineas_conocidas(pedidos: DataFrame, cuarentena_pedidos: DataFrame) -> DataFrame:
    """Líneas de pedido que existen en el ERP, con su cliente.

    Incluye las que están en cuarentena: una cantidad mal grabada en el pedido
    no invalida la reclamación que lo cita. Si el cliente del pedido no se
    conoce, queda nulo y no se compara.
    """
    columnas = ["pedido_id", F.col("linea").alias("linea_pedido"),
                F.col("cliente_id").alias("_cliente_pedido")]
    return (pedidos.select(*columnas).unionByName(cuarentena_pedidos.select(*columnas))
            .withColumn("_ped_ok", F.lit(1)))


def _claves_calidad(df: DataFrame, mapa_clientes: DataFrame, articulos: DataFrame,
                    plantas: DataFrame, defectos: DataFrame, lineas: DataFrame) -> DataFrame:
    """Cliente definitivo y marcas de existencia de cada clave."""
    return (df.join(mapa_clientes, "cliente_id_origen", "left")
              .join(articulos.select("articulo_id").distinct().withColumn("_art_ok", F.lit(1)),
                    "articulo_id", "left")
              .join(plantas.select("planta_id").withColumn("_pl_ok", F.lit(1)), "planta_id", "left")
              .join(defectos.select("defecto_id").withColumn("_def_ok", F.lit(1)),
                    "defecto_id", "left")
              .join(lineas, ["pedido_id", "linea_pedido"], "left"))


def _motivo_claves(motivo: F.Column) -> F.Column:
    """Añade a los motivos propios de la tabla los de claves que no existen."""
    return (motivo.when(F.col("_ped_ok").isNull(), "pedido_huerfano")
                  .when(F.col("cliente_id").isNull(), "cliente_huerfano")
                  .when(F.col("cliente_id") != F.col("_cliente_pedido"),
                        "cliente_distinto_del_pedido")
                  .when(F.col("_art_ok").isNull(), "articulo_huerfano")
                  .when(F.col("_pl_ok").isNull(), "planta_huerfana")
                  .when(F.col("_def_ok").isNull(), "defecto_huerfano"))


REGLAS_CLAVES = ["pedido_huerfano", "cliente_huerfano", "cliente_distinto_del_pedido",
                 "articulo_huerfano", "planta_huerfana", "defecto_huerfano"]


def _formatos_calidad(dq: RegistroCalidad, tabla: str, b: DataFrame, n: int, fecha: str) -> None:
    """Anota las correcciones de formato comunes a las dos tablas."""
    dq.anota(tabla, "formato_fecha", n, b.filter(F.col(fecha).contains("/")).count(),
             "convertida a aaaa-mm-dd")
    dq.anota(tabla, "formato_defecto", n,
             b.filter(F.col("defecto_id") != F.upper(F.trim("defecto_id"))).count(),
             "pasado a mayúsculas sin espacios")


def transformar_no_conformidades(spark, cfg: Config, dq: RegistroCalidad, mapa_clientes: DataFrame,
                                 articulos: DataFrame, plantas: DataFrame, defectos: DataFrame,
                                 lineas: DataFrame):
    """No conformidades internas: chatarra y retrabajo, ligadas a pedido y cliente."""
    b = ultimo_lote(spark, cfg, "no_conformidades")
    n = b.count()
    _formatos_calidad(dq, "no_conformidades", b, n, "fecha_deteccion")
    df = b.select(
        F.trim("nc_id").alias("nc_id"),
        _fecha_multiformato("fecha_deteccion").alias("fecha_deteccion"),
        F.trim("planta_id").alias("planta_id"),
        F.upper(F.trim("articulo_id")).alias("articulo_id"),
        F.trim("pedido_id").alias("pedido_id"),
        F.col("linea_pedido").cast("int").alias("linea_pedido"),
        F.upper(F.trim("cliente_id")).alias("cliente_id_origen"),
        F.upper(F.trim("defecto_id")).alias("defecto_id"),
        F.upper(F.trim("disposicion")).alias("disposicion"),
        F.col("unidades_afectadas").cast("int").alias("unidades_afectadas"),
        F.col("coste_retrabajo").cast("double").alias("coste_retrabajo"),
        _fecha_multiformato("fecha_cierre").alias("fecha_cierre"),
    )
    df = _claves_calidad(df, mapa_clientes, articulos, plantas, defectos, lineas)
    motivo = (F.when(F.col("fecha_deteccion").isNull(), "fecha_invalida")
               .when(F.col("unidades_afectadas").isNull() | (F.col("unidades_afectadas") <= 0),
                     "unidades_invalidas")
               .when(F.col("coste_retrabajo").isNull() | (F.col("coste_retrabajo") < 0),
                     "coste_invalido")
               .when(F.col("disposicion").isNull() | ~F.col("disposicion").isin(DISPOSICIONES),
                     "disposicion_desconocida")
               .when(F.col("fecha_cierre") < F.col("fecha_deteccion"), "cierre_anterior"))
    df = df.withColumn("_motivo", _motivo_claves(motivo))
    _anota_motivos(dq, "no_conformidades", df,
                   ["fecha_invalida", "unidades_invalidas", "coste_invalido",
                    "disposicion_desconocida", "cierre_anterior", *REGLAS_CLAVES])
    cuarentena = df.filter(F.col("_motivo").isNotNull()).withColumn("lote", F.lit(cfg.lote))
    validas = _descarta_repetidas(dq, "no_conformidades", df.filter(F.col("_motivo").isNull()),
                                  ["nc_id"], n, "fecha_deteccion")
    return validas.select("nc_id", "fecha_deteccion", "fecha_cierre", "planta_id", "articulo_id",
                          "pedido_id", "linea_pedido", "cliente_id", "defecto_id", "disposicion",
                          "unidades_afectadas", "coste_retrabajo"), cuarentena


def transformar_reclamaciones(spark, cfg: Config, dq: RegistroCalidad, mapa_clientes: DataFrame,
                              articulos: DataFrame, plantas: DataFrame, defectos: DataFrame,
                              lineas: DataFrame):
    """Reclamaciones de cliente sobre líneas de pedido entregadas."""
    b = ultimo_lote(spark, cfg, "reclamaciones")
    n = b.count()
    _formatos_calidad(dq, "reclamaciones", b, n, "fecha_reclamacion")
    df = b.select(
        F.trim("reclamacion_id").alias("reclamacion_id"),
        _fecha_multiformato("fecha_reclamacion").alias("fecha_reclamacion"),
        F.upper(F.trim("cliente_id")).alias("cliente_id_origen"),
        F.trim("pedido_id").alias("pedido_id"),
        F.col("linea_pedido").cast("int").alias("linea_pedido"),
        F.trim("factura_id").alias("factura_id"),
        F.upper(F.trim("articulo_id")).alias("articulo_id"),
        F.trim("planta_id").alias("planta_id"),
        F.upper(F.trim("defecto_id")).alias("defecto_id"),
        F.col("unidades_reclamadas").cast("int").alias("unidades_reclamadas"),
        F.col("unidades_defectuosas").cast("int").alias("unidades_defectuosas"),
        F.upper(F.trim("estado")).alias("estado"),
        _fecha_multiformato("fecha_cierre").alias("fecha_cierre"),
        F.col("coste_logistica").cast("double").alias("coste_logistica"),
        F.col("cargo_cliente").cast("double").alias("cargo_cliente"),
    )
    df = _claves_calidad(df, mapa_clientes, articulos, plantas, defectos, lineas)
    motivo = (F.when(F.col("fecha_reclamacion").isNull(), "fecha_invalida")
               .when(F.col("unidades_reclamadas").isNull() | F.col("unidades_defectuosas").isNull()
                     | (F.col("unidades_reclamadas") <= 0) | (F.col("unidades_defectuosas") < 0),
                     "unidades_invalidas")
               .when(F.col("unidades_defectuosas") > F.col("unidades_reclamadas"),
                     "defectuosas_mayor_que_reclamadas")
               .when(F.col("coste_logistica").isNull() | F.col("cargo_cliente").isNull()
                     | (F.col("coste_logistica") < 0) | (F.col("cargo_cliente") < 0),
                     "coste_invalido")
               .when(F.col("estado").isNull() | ~F.col("estado").isin(ESTADOS_RECLAMACION),
                     "estado_desconocido")
               .when(F.col("fecha_cierre") < F.col("fecha_reclamacion"), "cierre_anterior"))
    df = df.withColumn("_motivo", _motivo_claves(motivo))
    _anota_motivos(dq, "reclamaciones", df,
                   ["fecha_invalida", "unidades_invalidas", "defectuosas_mayor_que_reclamadas",
                    "coste_invalido", "estado_desconocido", "cierre_anterior", *REGLAS_CLAVES])
    cuarentena = df.filter(F.col("_motivo").isNotNull()).withColumn("lote", F.lit(cfg.lote))
    validas = _descarta_repetidas(dq, "reclamaciones", df.filter(F.col("_motivo").isNull()),
                                  ["reclamacion_id"], n, "fecha_reclamacion")
    return validas.select("reclamacion_id", "fecha_reclamacion", "fecha_cierre", "estado",
                          "planta_id", "articulo_id", "pedido_id", "linea_pedido", "factura_id",
                          "cliente_id", "defecto_id", "unidades_reclamadas",
                          "unidades_defectuosas", "coste_logistica", "cargo_cliente"), cuarentena


# --------------------------------------------------------------------------- #
# Compras de materia prima
# --------------------------------------------------------------------------- #
MARGEN_IMPORTE_COMPRA = 1.0  # euros de diferencia admitidos por el redondeo


def transformar_proveedores(spark, cfg: Config) -> DataFrame:
    b = ultimo_lote(spark, cfg, "dim_proveedor")
    return b.select(F.upper(F.trim("proveedor_id")).alias("proveedor_id"),
                    F.trim("nombre").alias("nombre"), F.trim("pais").alias("pais"))


def transformar_materiales(spark, cfg: Config) -> DataFrame:
    b = ultimo_lote(spark, cfg, "dim_material")
    return b.select(F.upper(F.trim("material_id")).alias("material_id"),
                    F.trim("descripcion").alias("descripcion"), F.trim("grupo").alias("grupo"))


def transformar_precios_estandar(spark, cfg: Config) -> DataFrame:
    b = ultimo_lote(spark, cfg, "precios_estandar")
    return b.select(F.col("anio").cast("int").alias("anio"),
                    F.upper(F.trim("material_id")).alias("material_id"),
                    F.col("precio_estandar").cast("double").alias("precio_estandar"))


def transformar_compras(spark, cfg: Config, dq: RegistroCalidad, proveedores: DataFrame,
                        materiales: DataFrame, precios: DataFrame, plantas: DataFrame):
    """Entregas de materia prima recibidas."""
    b = ultimo_lote(spark, cfg, "compras")
    n = b.count()
    dq.anota("compras", "formato_fecha", n, b.filter(F.col("fecha_recepcion").contains("/")).count(),
             "convertida a aaaa-mm-dd")
    dq.anota("compras", "formato_material", n,
             b.filter(F.col("material_id") != F.upper(F.trim("material_id"))).count(),
             "pasado a mayúsculas sin espacios")
    df = b.select(
        F.trim("compra_id").alias("compra_id"),
        *[_fecha_multiformato(c).alias(c) for c in ("fecha_pedido", "fecha_prevista", "fecha_recepcion")],
        F.upper(F.trim("proveedor_id")).alias("proveedor_id"),
        F.upper(F.trim("material_id")).alias("material_id"),
        F.trim("planta_id").alias("planta_id"),
        *[F.col(c).cast("double").alias(c) for c in ("cantidad_kg", "precio_kg", "importe")],
    ).withColumn("anio", F.year("fecha_recepcion"))
    df = (df.join(proveedores.select("proveedor_id").withColumn("_prv_ok", F.lit(1)), "proveedor_id", "left")
            .join(materiales.select("material_id").withColumn("_mat_ok", F.lit(1)), "material_id", "left")
            .join(plantas.select("planta_id").withColumn("_pl_ok", F.lit(1)), "planta_id", "left")
            .join(precios.filter("precio_estandar > 0").select("anio", "material_id")
                  .withColumn("_pre_ok", F.lit(1)), ["anio", "material_id"], "left"))
    motivo = (F.when(F.col("fecha_recepcion").isNull() | F.col("fecha_pedido").isNull()
                     | F.col("fecha_prevista").isNull(), "fecha_invalida")
               .when(F.col("fecha_pedido") > F.col("fecha_recepcion"), "recepcion_anterior_al_pedido")
               .when(F.col("cantidad_kg").isNull() | (F.col("cantidad_kg") <= 0), "cantidad_invalida")
               .when(F.col("precio_kg").isNull() | (F.col("precio_kg") <= 0), "precio_invalido")
               .when(F.col("importe").isNull()
                     | (F.abs(F.col("importe") - F.col("cantidad_kg") * F.col("precio_kg"))
                        > MARGEN_IMPORTE_COMPRA), "importe_incoherente")
               .when(F.col("_prv_ok").isNull(), "proveedor_huerfano")
               .when(F.col("_mat_ok").isNull(), "material_huerfano")
               .when(F.col("_pl_ok").isNull(), "planta_huerfana")
               .when(F.col("_pre_ok").isNull(), "sin_precio_estandar"))
    df = df.withColumn("_motivo", motivo)
    _anota_motivos(dq, "compras", df,
                   ["fecha_invalida", "recepcion_anterior_al_pedido", "cantidad_invalida", "precio_invalido",
                    "importe_incoherente", "proveedor_huerfano", "material_huerfano", "planta_huerfana",
                    "sin_precio_estandar"])
    cuarentena = df.filter(F.col("_motivo").isNotNull()).withColumn("lote", F.lit(cfg.lote))
    validas = _descarta_repetidas(dq, "compras", df.filter(F.col("_motivo").isNull()),
                                  ["compra_id"], n, "fecha_recepcion")
    return validas.select("compra_id", "fecha_pedido", "fecha_prevista", "fecha_recepcion", "proveedor_id",
                          "material_id", "planta_id", "cantidad_kg", "precio_kg", "importe"), cuarentena


# --------------------------------------------------------------------------- #
# Seguridad por filas: qué clientes y qué plantas ve cada usuario
# --------------------------------------------------------------------------- #
def _usuario(columna: str) -> F.Column:
    return F.lower(F.trim(columna))


def transformar_asignacion_clientes(spark, cfg: Config, dq: RegistroCalidad,
                                    mapa_clientes: DataFrame):
    b = ultimo_lote(spark, cfg, "asignacion_clientes")
    n = b.count()
    formato = b.filter(F.col("usuario") != _usuario("usuario")).count()
    dq.anota("asignacion_clientes", "formato_usuario", n, formato, "pasado a minúsculas sin espacios")
    df = b.select(_usuario("usuario").alias("usuario"),
                  F.upper(F.trim("cliente_id")).alias("cliente_id_origen"))
    # El código de un cliente duplicado apunta al cliente que se conserva.
    df = df.join(mapa_clientes, "cliente_id_origen", "left")
    motivo = (F.when(F.col("usuario").isNull() | (F.col("usuario") == ""), "usuario_nulo")
               .when(F.col("cliente_id").isNull(), "cliente_huerfano"))
    df = df.withColumn("_motivo", motivo)
    _anota_motivos(dq, "asignacion_clientes", df, ["usuario_nulo", "cliente_huerfano"])
    cuarentena = df.filter(F.col("_motivo").isNotNull()).withColumn("lote", F.lit(cfg.lote))
    validas = _descarta_repetidas(dq, "asignacion_clientes", df.filter(F.col("_motivo").isNull()),
                                  ["usuario", "cliente_id"], n, "cliente_id_origen")
    return validas.select("usuario", "cliente_id"), cuarentena


def transformar_asignacion_plantas(spark, cfg: Config, dq: RegistroCalidad, plantas: DataFrame):
    b = ultimo_lote(spark, cfg, "asignacion_plantas")
    n = b.count()
    df = (b.select(_usuario("usuario").alias("usuario"), F.trim("planta_id").alias("planta_id"))
           .join(plantas.select("planta_id").withColumn("_pl_ok", F.lit(1)), "planta_id", "left"))
    motivo = (F.when(F.col("usuario").isNull() | (F.col("usuario") == ""), "usuario_nulo")
               .when(F.col("_pl_ok").isNull(), "planta_huerfana"))
    df = df.withColumn("_motivo", motivo)
    _anota_motivos(dq, "asignacion_plantas", df, ["usuario_nulo", "planta_huerfana"])
    cuarentena = df.filter(F.col("_motivo").isNotNull()).withColumn("lote", F.lit(cfg.lote))
    validas = _descarta_repetidas(dq, "asignacion_plantas", df.filter(F.col("_motivo").isNull()),
                                  ["usuario", "planta_id"], n, "planta_id")
    return validas.select("usuario", "planta_id"), cuarentena


# --------------------------------------------------------------------------- #
# Dimensiones sin transformación relevante
# --------------------------------------------------------------------------- #
def transformar_fecha(spark, cfg: Config) -> DataFrame:
    b = ultimo_lote(spark, cfg, "dim_fecha")
    return b.select(
        F.to_date("fecha", "yyyy-MM-dd").alias("fecha"),
        F.col("anio").cast("int").alias("anio"),
        F.col("trimestre").cast("int").alias("trimestre"),
        F.col("mes").cast("int").alias("mes"),
        F.trim("nombre_mes").alias("nombre_mes"),
        F.col("semana_iso").cast("int").alias("semana_iso"),
        F.col("dia_semana").cast("int").alias("dia_semana"),
        F.col("es_laborable").cast("int").alias("es_laborable"),
    )


def transformar_planta(spark, cfg: Config) -> DataFrame:
    b = ultimo_lote(spark, cfg, "dim_planta")
    return b.select(*[F.trim(c).alias(c) for c in
                      ["planta_id", "ciudad", "proceso", "region"]])


# --------------------------------------------------------------------------- #
def ejecutar(spark: SparkSession, cfg: Config) -> dict[str, int]:
    spark.sql(f"CREATE DATABASE IF NOT EXISTS {cfg.silver}")
    dq = RegistroCalidad(cfg.lote)

    clientes, mapa = transformar_clientes(spark, cfg, dq)
    articulos = transformar_articulos(spark, cfg, dq)
    ventas, cuarentena = transformar_ventas(spark, cfg, dq, mapa, articulos)
    pedidos, cuarentena_ped = transformar_pedidos(spark, cfg, dq, mapa, articulos)
    cuentas = transformar_cuentas(spark, cfg)
    centros = transformar_centros(spark, cfg)
    asientos, cuarentena_asi = transformar_asientos(spark, cfg, dq, cuentas, centros)
    presupuesto, cuarentena_pre = transformar_presupuesto(spark, cfg, dq, cuentas, centros)
    plantas = transformar_planta(spark, cfg)
    escandallos, cuarentena_esc = transformar_escandallos(spark, cfg, dq, articulos)
    produccion, cuarentena_prod = transformar_produccion(spark, cfg, dq, articulos, plantas)
    asig_cli, cuarentena_asig_cli = transformar_asignacion_clientes(spark, cfg, dq, mapa)
    asig_pla, cuarentena_asig_pla = transformar_asignacion_plantas(spark, cfg, dq, plantas)
    defectos = transformar_defectos(spark, cfg)
    lineas = lineas_conocidas(pedidos, cuarentena_ped)
    no_conf, cuarentena_nc = transformar_no_conformidades(
        spark, cfg, dq, mapa, articulos, plantas, defectos, lineas)
    reclam, cuarentena_rec = transformar_reclamaciones(
        spark, cfg, dq, mapa, articulos, plantas, defectos, lineas)

    proveedores = transformar_proveedores(spark, cfg)
    materiales = transformar_materiales(spark, cfg)
    precios = transformar_precios_estandar(spark, cfg)
    compras, cuarentena_com = transformar_compras(spark, cfg, dq, proveedores, materiales, precios, plantas)

    tablas = {
        "clientes": clientes,
        "articulos": articulos,
        "ventas": ventas,
        "pedidos": pedidos,
        "cuentas": cuentas,
        "centros_coste": centros,
        "asientos": asientos,
        "presupuesto": presupuesto,
        "fecha": transformar_fecha(spark, cfg),
        "plantas": plantas,
        "escandallos": escandallos,
        "produccion": produccion,
        "asignacion_clientes": asig_cli,
        "asignacion_plantas": asig_pla,
        "defectos": defectos,
        "no_conformidades": no_conf,
        "reclamaciones": reclam,
        "proveedores": proveedores,
        "materiales": materiales,
        "precios_estandar": precios,
        "compras": compras,
    }
    for nombre, df in tablas.items():
        _guardar(df, cfg, nombre)
    cuarentenas = {"cuarentena_ventas": cuarentena, "cuarentena_pedidos": cuarentena_ped,
                   "cuarentena_asientos": cuarentena_asi,
                   "cuarentena_presupuesto": cuarentena_pre,
                   "cuarentena_escandallos": cuarentena_esc,
                   "cuarentena_produccion": cuarentena_prod,
                   "cuarentena_asignacion_clientes": cuarentena_asig_cli,
                   "cuarentena_asignacion_plantas": cuarentena_asig_pla,
                   "cuarentena_no_conformidades": cuarentena_nc,
                   "cuarentena_reclamaciones": cuarentena_rec,
                   "cuarentena_compras": cuarentena_com}
    for nombre, df in cuarentenas.items():
        _guardar(df, cfg, nombre)
    # El registro de calidad conserva el histórico de todos los lotes.
    _guardar(dq.a_dataframe(spark), cfg, "dq_resultados", modo="append")

    return {n: spark.table(f"{cfg.silver}.{n}").count()
            for n in [*tablas, *cuarentenas]}
