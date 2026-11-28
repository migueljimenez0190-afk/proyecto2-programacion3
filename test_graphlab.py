"""Comprueba la persistencia relacional y la integración de GraphLab."""

import sqlite3
from pathlib import Path

import pytest

from db_handler import (
    cargar_grafo_desde_db,
    guardar_conexion,
    inicializar_base,
    obtener_conexiones,
    obtener_tabla_conexiones,
)
from grafo import Grafo


@pytest.fixture
def base(tmp_path: Path) -> Path:
    """Crea una base de datos independiente para cada caso de prueba."""
    ruta = tmp_path / "nodos.db"
    inicializar_base(ruta)
    for origen, destino, peso in (
        ("A", "B", 4.0), ("A", "C", 2.0),
        ("B", "C", 1.0), ("C", "D", 2.0),
        ("B", "D", 5.0), ("D", "E", 3.0),
    ):
        guardar_conexion(ruta, origen, destino, peso)
    return ruta


def test_dijkstra_original() -> None:
    """Confirma el funcionamiento del motor de rutas conservado."""
    grafo = Grafo()
    grafo.agregar_arista("A", "B", 4.0)
    grafo.agregar_arista("A", "C", 2.0)
    grafo.agregar_arista("C", "D", 2.0)
    assert grafo.dijkstra("A", "D") == (4.0, ["A", "C", "D"])
    assert grafo.dijkstra("D", "A") == (float("inf"), [])
    assert grafo.dijkstra("A", "A") == (0.0, ["A"])


def test_tablas_normalizadas_y_join(base: Path) -> None:
    """Comprueba el esquema y la obtención de nombres mediante JOIN."""
    with sqlite3.connect(base) as conexion:
        conexion.execute("PRAGMA foreign_keys = ON")
        tablas = {
            fila[0] for fila in conexion.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert {"nodos", "conexiones"}.issubset(tablas)
        claves = conexion.execute("PRAGMA foreign_key_list(conexiones)")
        assert len(claves.fetchall()) == 2
        assert conexion.execute("PRAGMA foreign_key_check").fetchall() == []
        cantidad_nodos = conexion.execute(
            "SELECT COUNT(*) FROM nodos"
        ).fetchone()[0]
        assert cantidad_nodos == 5
        assert conexion.execute(
            "SELECT COUNT(*) FROM conexiones"
        ).fetchone()[0] == 6
    assert obtener_conexiones(base)[0] == ("A", "B", 4.0)
    tabla = obtener_tabla_conexiones(base)
    assert list(tabla.columns) == ["Origen", "Destino", "Peso"]
    assert len(tabla) == 6


def test_ruta_desde_sqlite(base: Path) -> None:
    """Comprueba el cálculo desde conexiones recuperadas de la BD."""
    grafo = cargar_grafo_desde_db(base)
    assert grafo.dijkstra("A", "E") == (
        7.0, ["A", "C", "D", "E"]
    )
    assert grafo.dijkstra("E", "A") == (float("inf"), [])


def test_actualizacion_sin_duplicados(base: Path) -> None:
    """Actualiza una arista sin duplicar nodos ni conexiones."""
    guardar_conexion(base, " A ", " B ", 1.5)
    registros = obtener_conexiones(base)
    assert len(registros) == 6
    assert ("A", "B", 1.5) in registros
    assert cargar_grafo_desde_db(base).dijkstra("A", "B") == (
        1.5, ["A", "B"]
    )


@pytest.mark.parametrize("peso", [-1, 0, float("nan"), float("inf")])
def test_pesos_invalidos_no_cambian_db(base: Path, peso: float) -> None:
    """Rechaza pesos incompatibles con CHECK(peso > 0)."""
    anterior = obtener_conexiones(base)
    with pytest.raises(ValueError):
        guardar_conexion(base, "E", "F", peso)
    assert obtener_conexiones(base) == anterior
    assert "F" not in cargar_grafo_desde_db(base).nodos


@pytest.mark.parametrize("origen,destino", [
    ("", "F"), ("E", " "), ("   ", "E")
])
def test_nombres_invalidos(base: Path, origen: str, destino: str) -> None:
    """Evita crear registros con ubicaciones sin nombre."""
    with pytest.raises(ValueError):
        guardar_conexion(base, origen, destino, 3.0)
    assert len(obtener_conexiones(base)) == 6


def test_restricciones_sql(base: Path) -> None:
    """Comprueba integridad aunque alguien evite el formulario."""
    with sqlite3.connect(base) as conexion:
        conexion.execute("PRAGMA foreign_keys = ON")
        with pytest.raises(sqlite3.IntegrityError):
            conexion.execute(
                "INSERT INTO conexiones VALUES (?, ?, ?)", (9999, 1, 2)
            )
        with pytest.raises(sqlite3.IntegrityError):
            conexion.execute(
                "INSERT INTO conexiones VALUES (?, ?, ?)", (1, 2, 0)
            )
        with pytest.raises(sqlite3.IntegrityError):
            conexion.execute(
                "INSERT INTO nodos(nombre) VALUES (?)", ("A",)
            )


def test_bd_invalida(tmp_path: Path) -> None:
    """Informa de archivos que no contienen una base SQLite válida."""
    ruta = tmp_path / "invalido.db"
    ruta.write_text("No es SQLite", encoding="utf-8")
    with pytest.raises(sqlite3.DatabaseError):
        inicializar_base(ruta)


def test_reapertura_persistencia(base: Path) -> None:
    """Confirma que un nuevo acceso recupera las conexiones guardadas."""
    guardar_conexion(base, "E", "F", 2.0)
    otra_instancia = cargar_grafo_desde_db(base)
    assert otra_instancia.dijkstra("A", "F") == (
        9.0, ["A", "C", "D", "E", "F"]
    )


def test_tabla_vacia(tmp_path: Path) -> None:
    """La BD recién creada devuelve un grafo sin conexiones."""
    ruta = tmp_path / "vacia.db"
    inicializar_base(ruta)
    assert obtener_conexiones(ruta) == []
    assert cargar_grafo_desde_db(ruta).nodos == {}
    assert obtener_tabla_conexiones(ruta).empty


def test_ui_integracion(tmp_path: Path) -> None:
    """Ejecuta la interfaz sobre una BD temporal usando AppTest."""
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    ruta = tmp_path / "nodos.db"
    inicializar_base(ruta)
    guardar_conexion(ruta, "A", "B", 4.0)
    guardar_conexion(ruta, "B", "C", 2.0)
    origen = Path(__file__).with_name("app.py")
    vista = tmp_path / "app.py"
    vista.write_text(origen.read_text(encoding="utf-8"), encoding="utf-8")
    prueba = AppTest.from_file(str(vista)).run()
    assert not prueba.exception
    assert len(prueba.dataframe[0].value) == 2
    prueba.text_input(key="registro_origen").set_value("C")
    prueba.text_input(key="registro_destino").set_value("D")
    prueba.number_input(key="registro_peso").set_value(3.0)
    prueba.button(key="FormSubmitter:registro-Guardar conexión").click().run()
    assert not prueba.exception
    assert ("C", "D", 3.0) in obtener_conexiones(ruta)
    assert prueba.session_state.grafo.dijkstra("A", "D") == (
        9.0, ["A", "B", "C", "D"]
    )


@pytest.mark.parametrize("modo", [
    "Estela degradada", "Pulso luminoso", "Recorrido por tramos"
])
def test_modos_animacion(base: Path, modo: str) -> None:
    """Comprueba que cada modo colorea el camino de menor costo."""
    pytest.importorskip("streamlit")
    from app import _crear_diagrama

    grafo = cargar_grafo_desde_db(base)
    tabla = obtener_tabla_conexiones(base)
    ruta = grafo.dijkstra("A", "E")[1]
    parcial = _crear_diagrama(grafo, tabla, ruta, 2, modo)
    completo = _crear_diagrama(grafo, tabla, ruta, modo=modo)
    assert "penwidth=4.6" in parcial.source
    assert '#22d3ee' in completo.source
    assert '#facc15' in completo.source


def test_animacion_red_grande(monkeypatch: pytest.MonkeyPatch) -> None:
    """Comprueba que la animación limita fotogramas en rutas largas."""
    pytest.importorskip("streamlit")
    from app import _animar_ruta

    class Captura:
        """Registra los diagramas emitidos durante una animación."""

        def __init__(self) -> None:
            """Inicializa el contador de diagramas."""
            self.cantidad = 0

        def graphviz_chart(self, diagrama: object, **kwargs: object) -> None:
            """Cuenta un fotograma del gráfico."""
            self.cantidad += 1

    class Estado:
        """Representa el mensaje de progreso del gráfico."""

        def markdown(self, contenido: str, **kwargs: object) -> None:
            """Acepta actualizaciones del indicador de progreso."""

        def empty(self) -> None:
            """Acepta la limpieza del indicador de progreso."""

    grafo = Grafo()
    for indice in range(99):
        grafo.agregar_arista(str(indice), str(indice + 1), 1.0)
    ruta = grafo.dijkstra("0", "99")[1]
    datos = [
        (str(indice), str(indice + 1), 1.0)
        for indice in range(99)
    ]
    import pandas as pd

    tabla = pd.DataFrame(datos, columns=["Origen", "Destino", "Peso"])
    monkeypatch.setattr("app.time.sleep", lambda segundos: None)
    captura = Captura()
    _animar_ruta(
        grafo, tabla, ruta, "Estela degradada", 0.1, captura, Estado()
    )
    assert captura.cantidad == 18
