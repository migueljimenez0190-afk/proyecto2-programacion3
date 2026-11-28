# GraphLab — Proyecto 4 de Programación III

## Descripción del proyecto

GraphLab es una aplicación desarrollada en Python para trabajar con una red de nodos y conexiones, como si fueran puntos de una red de transporte. Permite registrar conexiones entre nodos, asignarles un peso y consultar cuál es la ruta de menor costo entre un origen y un destino mediante el algoritmo de Dijkstra.

El proyecto retoma el trabajo realizado durante el semestre y lo integra en una interfaz web con Streamlit. Los datos se almacenan en SQLite, por lo que las conexiones permanecen guardadas aunque se cierre la aplicación.

## ¿Cómo funciona?

La aplicación tiene dos pestañas:

- **Dijkstra · Red actual:** permite seleccionar un nodo de origen y otro de destino, calcular la ruta de menor costo y consultar tanto el diagrama como la tabla de conexiones. El camino calculado se destaca con una estela de colores que va del turquesa al dorado y puede reproducirse nuevamente.
- **Registro:** permite agregar conexiones dirigidas indicando el origen, el destino y un peso mayor que cero. Al guardar, la base de datos y la red que muestra la aplicación se actualizan.

La base de datos `nodos.db` contiene dos tablas relacionadas: `nodos`, con los identificadores y nombres, y `conexiones`, con los extremos y pesos de cada tramo. El módulo `db_handler.py` se encarga de consultar y guardar estos datos; `grafo.py` contiene las clases del grafo y el algoritmo de Dijkstra; y `app.py` presenta la interfaz.

## Herramientas utilizadas

- **Python 3.15.2:** lenguaje utilizado para desarrollar y probar la aplicación en Windows.
- **Streamlit 1.67.0:** interfaz web y gestión del estado de la aplicación.
- **SQLite:** base de datos relacional incluida con Python, utilizada para guardar los nodos y sus conexiones.
- **DBeaver 26.2.5:** revisión visual de tablas, relaciones y registros de SQLite.
- **pandas 3.1.1:** construcción de la tabla de conexiones desde el módulo de acceso a datos.
- **Graphviz 0.21:** representación del grafo dirigido y de la ruta calculada.
- **pytest 9.2.0:** pruebas automatizadas.
- **Flake8 7.5.0:** revisión del estilo y la limpieza del código.
- **Visual Studio Code:** edición y ejecución del proyecto.

## Ejecución

1. Abrir la carpeta `proyecto_grafos` en Visual Studio Code.
2. Abrir una terminal dentro de esa carpeta.
3. Instalar las dependencias:

   ```powershell
   py -m pip install -r requirements.txt
   ```

4. Iniciar la aplicación:

   ```powershell
   py -m streamlit run app.py
   ```

   El comando general de arranque de Streamlit también es `streamlit run app.py`.

5. Abrir en el navegador la dirección local que muestre Streamlit.

Para revisar las pruebas y el estilo del código:

```powershell
py -m pytest -v test_graphlab.py
py -m flake8 app.py db_handler.py grafo.py test_graphlab.py
```

## Organización de archivos

```text
proyecto_grafos/
├── app.py
├── db_handler.py
├── grafo.py
├── nodos.db
├── requirements.txt
├── test_graphlab.py
├── README.md
└── .streamlit/
    └── config.toml
```

Se conserva el nombre `grafo.py` empleado en las unidades anteriores para mantener la continuidad de los módulos y sus importaciones. En el esquema de archivos del Proyecto 4 aparece como `grafos.py`; ambos nombres se refieren al módulo que implementa el grafo y Dijkstra.

## Conclusión de Programación III

Durante Programación III aprendí a trabajar mejor con Python y a aplicar lo aprendido en proyectos más completos. Lo que más me gustó fue conocer Streamlit y ver cómo podemos crear aplicaciones web, interfaces y animaciones. Esto me dio una perspectiva más práctica y visual de la programación, más allá de realizar análisis de datos o simplemente escribir scripts.

Lo que menos me gustó fue el poco tiempo dedicado al desarrollo de los proyectos. Considero que vimos algunas herramientas de manera superficial y que habría sido mejor experimentar más con ellas para comprenderlas y aprender a utilizarlas con mayor soltura. Creo que dedicar más tiempo a la práctica nos habría permitido aprovechar mejor las herramientas y desarrollar proyectos más completos.
