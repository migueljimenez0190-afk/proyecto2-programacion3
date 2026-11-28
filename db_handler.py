"""Gestiona la persistencia SQLite y las consultas del grafo."""

import math
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import List, Tuple, Union

import pandas as pd

from grafo import Grafo


DatabaseError = sqlite3.DatabaseError
DatabaseIntegrityError = sqlite3.IntegrityError
DatabaseOperationalError = sqlite3.OperationalError

RutaDB = Union[str, Path]
Conexion = Tuple[str, str, float]


ESQUEMA = """
CREATE TABLE IF NOT EXISTS nodos (
    id_nodo INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE CHECK (length(trim(nombre)) > 0)
);
CREATE TABLE IF NOT EXISTS conexiones (
    id_origen INTEGER NOT NULL,
    id_destino INTEGER NOT NULL,
    peso REAL NOT NULL CHECK (peso > 0),
    PRIMARY KEY (id_origen, id_destino),
    FOREIGN KEY (id_origen) REFERENCES nodos(id_nodo),
    FOREIGN KEY (id_destino) REFERENCES nodos(id_nodo)
);
"""

CONSULTA_CONEXIONES = """
SELECT origen.nombre AS Origen,
       destino.nombre AS Destino,
       conexiones.peso AS Peso
FROM conexiones
JOIN nodos AS origen ON origen.id_nodo = conexiones.id_origen
JOIN nodos AS destino ON destino.id_nodo = conexiones.id_destino
ORDER BY conexiones.rowid
"""


def _conectar(ruta: RutaDB) -> sqlite3.Connection:
    """Abre SQLite habilitando la comprobación de claves foráneas."""
    conexion = sqlite3.connect(str(ruta), timeout=10)
    try:
        conexion.execute("PRAGMA foreign_keys = ON")
    except sqlite3.OperationalError:
        conexion.close()
        raise
    except sqlite3.DatabaseError:
        conexion.close()
        raise
    return conexion


def inicializar_base(ruta: RutaDB) -> None:
    """Crea las tablas normalizadas si todavía no existen."""
    try:
        with closing(_conectar(ruta)) as conexion, conexion:
            conexion.executescript(ESQUEMA)
    except sqlite3.DatabaseError:
        raise
    except OSError:
        raise


def validar_conexion(origen: str, destino: str, peso: float) -> Conexion:
    """Limpia nombres y exige un costo real, finito y positivo."""
    origen = origen.strip()
    destino = destino.strip()
    if not origen or not destino:
        raise ValueError("Los nombres de origen y destino son obligatorios.")
    if not math.isfinite(peso) or peso <= 0:
        raise ValueError("El peso debe ser finito y mayor que cero.")
    return origen, destino, peso


def guardar_conexion(
    ruta: RutaDB, origen: str, destino: str, peso: float
) -> None:
    """Registra o actualiza una arista en una transacción atómica."""
    origen, destino, peso = validar_conexion(origen, destino, peso)
    try:
        with closing(_conectar(ruta)) as conexion, conexion:
            conexion.execute(
                "INSERT OR IGNORE INTO nodos(nombre) VALUES (?)", (origen,)
            )
            conexion.execute(
                "INSERT OR IGNORE INTO nodos(nombre) VALUES (?)", (destino,)
            )
            conexion.execute(
                """
                INSERT INTO conexiones(id_origen, id_destino, peso)
                VALUES (
                    (SELECT id_nodo FROM nodos WHERE nombre = ?),
                    (SELECT id_nodo FROM nodos WHERE nombre = ?),
                    ?
                )
                ON CONFLICT(id_origen, id_destino)
                DO UPDATE SET peso = excluded.peso
                """,
                (origen, destino, peso),
            )
    except sqlite3.IntegrityError:
        raise
    except sqlite3.OperationalError:
        raise


def obtener_conexiones(ruta: RutaDB) -> List[Conexion]:
    """Recupera los tramos usando JOIN entre nodos y conexiones."""
    try:
        with closing(_conectar(ruta)) as conexion, conexion:
            registros = conexion.execute(CONSULTA_CONEXIONES).fetchall()
        return [(str(a), str(b), float(p)) for a, b, p in registros]
    except sqlite3.OperationalError:
        raise
    except sqlite3.DatabaseError:
        raise


def cargar_grafo_desde_db(ruta: RutaDB) -> Grafo:
    """Reconstruye en memoria los objetos del grafo desde SQLite."""
    grafo = Grafo()
    for origen, destino, peso in obtener_conexiones(ruta):
        grafo.agregar_arista(origen, destino, peso)
    return grafo


def obtener_tabla_conexiones(ruta: RutaDB) -> pd.DataFrame:
    """Construye la tabla visual desde el resultado del JOIN."""
    conexiones = obtener_conexiones(ruta)
    return pd.DataFrame(conexiones, columns=["Origen", "Destino", "Peso"])
