# Título: GraphLab - Proyecto 4
# Nombre del autor: Miguel Jimenez
# Descripción: Visualización de rutas y persistencia relacional en SQLite.
"""Interfaz Streamlit del cálculo de rutas y registro de conexiones."""

import html
import math
import time
from pathlib import Path
from numbers import Real
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import graphviz
import streamlit as st

from db_handler import (
    DatabaseError,
    DatabaseIntegrityError,
    DatabaseOperationalError,
    cargar_grafo_desde_db,
    guardar_conexion,
    inicializar_base,
    obtener_tabla_conexiones,
)
from grafo import Grafo


ARCHIVO_DB = Path(__file__).with_name("nodos.db")
Arista = Tuple[str, str]
COLOR_INICIO = (34, 211, 238)
COLOR_FINAL = (250, 204, 21)


def inicializar_sesion() -> None:
    """Carga los datos SQLite al iniciar la sesión de GraphLab."""
    if "grafo" not in st.session_state:
        st.session_state.grafo = Grafo()
        st.session_state.avisos = []
        st.session_state.bloqueo_escritura = False
        st.session_state.tabla = None
        st.session_state.mensaje_exito = False
        st.session_state.ultima_ruta = []
        st.session_state.ultimo_costo = None
        st.session_state.animacion_pendiente = False
        st.session_state.ultima_seleccion = None
        try:
            inicializar_base(ARCHIVO_DB)
            st.session_state.grafo = cargar_grafo_desde_db(ARCHIVO_DB)
            st.session_state.tabla = obtener_tabla_conexiones(ARCHIVO_DB)
        except DatabaseOperationalError as error:
            st.session_state.avisos.append(f"Error SQLite: {error}")
            st.session_state.bloqueo_escritura = True
        except DatabaseError as error:
            st.session_state.avisos.append(f"Base de datos inválida: {error}")
            st.session_state.bloqueo_escritura = True
        except OSError as error:
            st.session_state.avisos.append(f"No se pudo abrir la BD: {error}")
            st.session_state.bloqueo_escritura = True
        except ValueError as error:
            st.session_state.avisos.append(f"Datos inválidos: {error}")
            st.session_state.bloqueo_escritura = True


def _color_interpolado(proporcion: float) -> str:
    """Calcula un color intermedio en el degradado de una ruta."""
    posicion = max(0.0, min(1.0, proporcion))
    canales = (
        round(inicio + (fin - inicio) * posicion)
        for inicio, fin in zip(COLOR_INICIO, COLOR_FINAL)
    )
    return "#{:02x}{:02x}{:02x}".format(*canales)


def _aristas_de_ruta(ruta: Sequence[str]) -> List[Arista]:
    """Devuelve las conexiones consecutivas del camino calculado."""
    return list(zip(ruta, ruta[1:]))


def _crear_diagrama(
    grafo: Grafo,
    tabla: Any,
    ruta: Sequence[str] = (),
    completadas: Optional[int] = None,
    modo: str = "Estela degradada",
) -> graphviz.Digraph:
    """Construye el grafo dirigido y resalta la ruta con estela degradada."""
    aristas = _aristas_de_ruta(ruta)
    total = len(aristas)
    progreso = total
    if completadas is not None:
        progreso = max(0, min(completadas, total))
    posiciones: Dict[Arista, int] = {
        arista: indice for indice, arista in enumerate(aristas)
    }
    nodos_recorridos: Set[str] = set(ruta[:progreso + 1]) if ruta else set()
    identificadores = {
        nombre: str(indice) for indice, nombre in enumerate(grafo.nodos)
    }
    red = graphviz.Digraph()
    red.attr(bgcolor="transparent", rankdir="LR", pad="0.28")
    red.attr("graph", nodesep="0.85", ranksep="1.05", splines="spline")
    red.attr(
        "node", shape="circle", style="filled", fontname="Arial",
        fontcolor="#e2e8f0", color="#5f7e96", fillcolor="#203449",
        penwidth="2", width="0.85", height="0.85",
    )
    red.attr(
        "edge", color="#59758a", fontcolor="#a9bdcd",
        fontname="Arial", fontsize="12", penwidth="1.8",
        arrowsize="0.8",
    )
    for nombre, identificador in identificadores.items():
        if nombre in nodos_recorridos:
            red.node(
                identificador,
                label=graphviz.escape(nombre),
                color="#a7f3d0", fillcolor="#135c65",
                fontcolor="#ffffff", penwidth="3",
            )
        else:
            red.node(identificador, label=graphviz.escape(nombre))

    for fila in tabla.to_dict("records"):
        origen = fila["Origen"]
        destino = fila["Destino"]
        atributo = {"label": f'{fila["Peso"]:g}'}
        posicion = posiciones.get((origen, destino))
        if posicion is not None and posicion < progreso:
            fraccion = posicion / max(1, total - 1)
            color = _color_interpolado(fraccion)
            atributo.update({
                "color": color, "fontcolor": color, "penwidth": "4.6",
                "arrowsize": "1.1",
            })
        red.edge(
            identificadores[origen], identificadores[destino], **atributo
        )
    return red


def _mostrar_progreso(
    estado: Any, paso: int, total: int, texto: str
) -> None:
    """Muestra el avance sobre una barra con degradado luminoso."""
    proporcion = 100 * paso / total
    rotulo = html.escape(texto)
    estado.markdown(
        f"""
        <div class="gl-progress">
          <div class="gl-progress-header">
            <span>{rotulo}</span><span>{paso} / {total}</span>
          </div>
          <div class="gl-progress-track">
            <div class="gl-progress-fill"
                 style="width:{proporcion:.2f}%"></div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _animar_ruta(
    grafo: Grafo,
    tabla: Any,
    ruta: Sequence[str],
    modo: str,
    velocidad: float,
    contenedor: Any,
    estado: Any,
) -> None:
    """Reproduce una sola vez el avance progresivo por la ruta óptima."""
    total = len(ruta) - 1
    if total <= 0:
        return
    cantidad = min(total, 18)
    pasos = sorted({
        math.ceil(indice * total / cantidad)
        for indice in range(1, cantidad + 1)
    })
    pausa = min(velocidad, 3.0 / len(pasos))
    for paso in pasos:
        contenedor.graphviz_chart(
            _crear_diagrama(grafo, tabla, ruta, paso, modo),
            width="stretch",
        )
        texto = "Trazando la ruta óptima"
        _mostrar_progreso(estado, paso, total, texto)
        if paso != total:
            time.sleep(pausa)
    estado.empty()


def calcular_ruta(grafo: Grafo) -> None:
    """Consulta la ruta óptima mediante selectores asociados al grafo."""
    st.subheader("Ruta óptima")
    st.caption("Elige origen y destino para calcular el camino más corto.")
    opciones = list(grafo.nodos)
    if not opciones:
        st.warning("La red está vacía. Registra la primera conexión.")
        return
    izquierda, derecha = st.columns(2)
    origen = izquierda.selectbox("Nodo origen", opciones, key="ruta_origen")
    destino = derecha.selectbox("Nodo destino", opciones, key="ruta_destino")
    seleccion = (origen, destino)
    if st.session_state.get("ultima_seleccion") != seleccion:
        st.session_state.ultima_seleccion = seleccion
        st.session_state.ultima_ruta = []
        st.session_state.ultimo_costo = None
        st.session_state.animacion_pendiente = False
    if st.button("Calcular ruta", type="primary", key="calcular"):
        try:
            if origen is None or destino is None:
                raise ValueError("Selecciona origen y destino.")
            if origen not in grafo.nodos or destino not in grafo.nodos:
                raise KeyError("Origen y destino deben existir en la red.")
            costo, ruta = grafo.dijkstra(origen, destino)
        except ValueError as error:
            st.error(str(error))
            st.session_state.ultima_ruta = []
            st.session_state.ultimo_costo = None
            st.session_state.animacion_pendiente = False
        except KeyError as error:
            st.warning(error.args[0])
            st.session_state.ultima_ruta = []
            st.session_state.ultimo_costo = None
            st.session_state.animacion_pendiente = False
        else:
            st.session_state.ultima_ruta = ruta
            st.session_state.ultimo_costo = costo
            st.session_state.animacion_pendiente = len(ruta) > 1

    ruta = st.session_state.get("ultima_ruta", [])
    costo = st.session_state.get("ultimo_costo")
    if costo is None:
        return
    if not ruta or math.isinf(costo):
        st.warning("No existe una ruta dirigida entre estos nodos.")
        return
    st.metric("Costo mínimo", f"{costo:g}")
    st.markdown(f"**Camino óptimo:** {' → '.join(ruta)}")
    if len(ruta) == 1:
        st.caption("El origen y el destino son el mismo nodo.")


def registrar_conexion() -> None:
    """Registra una conexión SQLite y sincroniza el grafo en memoria."""
    st.subheader("Nueva conexión")
    st.caption("Registra un tramo dirigido con peso positivo.")
    if st.session_state.pop("mensaje_exito", False):
        st.success("Conexión guardada. La red ya está actualizada.")
    with st.form("registro", clear_on_submit=False):
        origen = st.text_input("Origen", key="registro_origen")
        destino = st.text_input("Destino", key="registro_destino")
        peso = st.number_input(
            "Peso", min_value=0.000001, value=1.0,
            step=1.0, format="%.6f", key="registro_peso",
        )
        enviar = st.form_submit_button("Guardar conexión")
    if enviar:
        try:
            if st.session_state.bloqueo_escritura:
                raise ValueError("No se puede escribir en la base de datos.")
            guardar_conexion(ARCHIVO_DB, origen, destino, peso)
            st.session_state.grafo = cargar_grafo_desde_db(ARCHIVO_DB)
            st.session_state.tabla = obtener_tabla_conexiones(ARCHIVO_DB)
            st.session_state.ultima_ruta = []
            st.session_state.ultimo_costo = None
            st.session_state.animacion_pendiente = False
        except ValueError as error:
            st.error(f"Datos inválidos: {error}")
        except OSError as error:
            st.error(f"Error de acceso al archivo: {error}")
        except DatabaseIntegrityError as error:
            st.error(f"Integridad de los datos: {error}")
        except DatabaseOperationalError as error:
            st.error(f"Error de SQLite: {error}")
        except DatabaseError as error:
            st.error(f"Error de base de datos: {error}")
        else:
            st.session_state.mensaje_exito = True
            st.rerun()


def mostrar_red(grafo: Grafo) -> None:
    """Presenta el grafo, la animación y los registros de SQLite."""
    st.subheader("Mapa de la red")
    tabla = st.session_state.tabla
    if tabla is None or not hasattr(tabla, "to_dict"):
        st.warning("No se dispone de una tabla válida de conexiones.")
        return
    columnas = {"Origen", "Destino", "Peso"}
    if not hasattr(tabla, "columns") or not columnas.issubset(
        tabla.columns
    ):
        st.warning("La tabla no contiene las columnas requeridas.")
        return
    try:
        filas = tabla.to_dict("records")
        for fila in filas:
            origen = fila["Origen"]
            destino = fila["Destino"]
            peso = fila["Peso"]
            if not isinstance(origen, str) or not isinstance(destino, str):
                raise ValueError("La identificación de nodos es inválida.")
            if origen not in grafo.nodos or destino not in grafo.nodos:
                raise ValueError("Las conexiones no coinciden con los nodos.")
            if not isinstance(peso, Real) or isinstance(peso, bool):
                raise ValueError("El peso de una conexión es inválido.")
            if not math.isfinite(float(peso)) or peso <= 0:
                raise ValueError("El peso debe ser positivo y finito.")
    except (AttributeError, TypeError) as error:
        st.error(f"No se pudo interpretar la tabla: {error}")
        return
    except (ValueError, KeyError) as error:
        st.warning(f"Datos de red inconsistentes: {error}")
        return

    if not filas:
        st.info("No hay conexiones registradas.")
        st.dataframe(tabla, hide_index=True, width="stretch")
        return
    ruta = st.session_state.get("ultima_ruta", [])
    modo = "Estela degradada"
    velocidad = 0.30
    if len(ruta) > 1:
        controles = st.columns([1, 1])
        st.caption("Animación: Estela degradada")
        velocidad = controles[0].slider(
            "Intervalo (s)", 0.10, 0.60, 0.30, 0.05,
            key="velocidad_animacion",
        )
        if controles[1].button("Repetir animación", key="repetir"):
            st.session_state.animacion_pendiente = True
    contenedor = st.empty()
    estado = st.empty()
    if len(ruta) > 1 and st.session_state.get("animacion_pendiente"):
        st.session_state.animacion_pendiente = False
        _animar_ruta(grafo, tabla, ruta, modo, velocidad, contenedor, estado)
    contenedor.graphviz_chart(
        _crear_diagrama(grafo, tabla, ruta, modo=modo), width="stretch"
    )
    st.caption("Turquesa → dorado: avance de la ruta óptima calculada.")
    st.subheader("Conexiones registradas")
    st.dataframe(tabla, hide_index=True, width="stretch")


def main() -> None:
    """Organiza consulta y registro de GraphLab en dos pestañas."""
    st.set_page_config(
        page_title="GraphLab · Proyecto 4", page_icon="◈", layout="wide"
    )
    st.markdown(
        """
    <style>
    .stApp {
        background: radial-gradient(at 2% 0%, #164e63, transparent 48%),
          radial-gradient(at 94% 95%, #312e81, transparent 52%), #0b1120;
        color: #f1f5f9;
    }
    [data-testid="stHeader"] {background: transparent;}
    .block-container {max-width: 1200px; padding-top: 2.8rem;}
    [data-testid="stForm"], [data-testid="stMetric"] {
        background: rgba(255,255,255,.045);
        border: 1px solid rgba(148,163,184,.25);
        border-radius: 18px; padding: 1.15rem;
    }
    h1 {letter-spacing: -.045em; font-weight: 800;}
    [data-testid="stCaptionContainer"] {color: #a6b7c9;}
    [data-testid="stMetricValue"] {color: #a7f3d0;}
    .gl-progress {margin: 8px 0 18px;}
    .gl-progress-header {display:flex; justify-content:space-between;
        color:#d5e4ef; font-size:.86rem; margin-bottom:8px;}
    .gl-progress-track {height:8px; border-radius:8px;
        background:rgba(148,163,184,.18); overflow:hidden;}
    .gl-progress-fill {height:100%; border-radius:8px;
        background:linear-gradient(90deg,#22d3ee,#34d399,#facc15);
        box-shadow:0 0 20px rgba(45,212,191,.65);
        transition:width .25s ease-out;}
    div[data-testid="stTabs"] button[aria-selected="true"] {
        color: #99f6e4;
    }
    </style>
    """,
        unsafe_allow_html=True,
    )
    st.title("GraphLab")
    st.caption("PROYECTO 4 · PROGRAMACIÓN III · RED DE TRANSPORTE")
    inicializar_sesion()
    for aviso in st.session_state.avisos:
        st.warning(aviso)
    panel_rutas, panel_registro = st.tabs(
        ["Dijkstra · Red actual", "Registro"]
    )
    grafo = st.session_state.grafo
    with panel_rutas:
        calcular_ruta(grafo)
        st.divider()
        mostrar_red(grafo)
    with panel_registro:
        registrar_conexion()


if __name__ == "__main__":
    main()
