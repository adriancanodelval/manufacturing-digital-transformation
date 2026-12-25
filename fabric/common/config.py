"""Configuración común de las capas bronze, silver y gold.

El mismo código se ejecuta en local (para probarlo) y en Fabric. Solo cambian
los nombres de las tablas y el formato de almacenamiento.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


def nuevo_lote() -> str:
    """Identificador de lote ordenable por fecha: aaaammddhhmmss."""
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")


@dataclass
class Config:
    # Carpeta con los CSV de origen.
    raw_path: str
    # Espacios de nombres (esquemas) donde viven las tablas de cada capa.
    bronze: str
    silver: str
    gold: str
    # Formato de las tablas: "delta" en Fabric, "parquet" en local.
    formato: str = "delta"
    sistema_origen: str = "synthetic_iac"
    lote: str = field(default_factory=nuevo_lote)

    @classmethod
    def local(cls, raw_path: str, lote: str | None = None) -> "Config":
        cfg = cls(raw_path=raw_path, bronze="bronze", silver="silver",
                  gold="gold", formato="parquet")
        if lote:
            cfg.lote = lote
        return cfg

    @classmethod
    def fabric(cls) -> "Config":
        # Nombres de Lakehouse con esquemas habilitados. A confirmar en el
        # espacio de trabajo real (ver docs/02-arquitectura).
        return cls(raw_path="Files/raw", bronze="lh_bronze.dbo",
                   silver="lh_silver.dbo", gold="wh_gold.dbo", formato="delta")


# Tablas de la fase 1: ventas y clientes de punta a punta.
TABLAS_FASE1 = ["dim_cliente", "dim_articulo", "dim_planta", "dim_fecha", "ventas"]
# Tablas de la fase 2: pedidos, contabilidad y presupuesto.
TABLAS_FASE2 = ["pedidos", "dim_cuenta", "dim_centro_coste",
                "asientos_contables", "presupuesto"]
# Costes y seguridad: escandallos, producción y tablas de acceso por filas.
TABLAS_COSTES = ["escandallos", "produccion", "asignacion_clientes", "asignacion_plantas"]
# Fase 3, calidad (QMS): catálogo de defectos, no conformidades y reclamaciones.
TABLAS_CALIDAD = ["dim_defecto", "no_conformidades", "reclamaciones"]
# Compras de materia prima: maestros, precio estándar y entregas recibidas.
TABLAS_COMPRAS = ["dim_proveedor", "dim_material", "precios_estandar", "compras"]
TABLAS_BRONZE = TABLAS_FASE1 + TABLAS_FASE2 + TABLAS_COSTES + TABLAS_CALIDAD + TABLAS_COMPRAS
