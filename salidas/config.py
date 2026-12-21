"""Configuración del bloque C: el único sitio donde se dice qué base de datos se usa."""
import sqlite3
from pathlib import Path

# Carpeta raíz del proyecto (Python_SGE), calculada desde este archivo.
RAIZ = Path(__file__).resolve().parent.parent

# --- Base de datos -------------------------------------------------------------
# Provisional: base local de pruebas, fuera del repo (../local_sge).
RUTA_BD = RAIZ.parent / "local_sge" / "datos" / "stock_local.db"
# Definitiva: cuando Bárbara suba la suya, comentar la línea de arriba y usar esta.
# RUTA_BD = RAIZ / "base de datos" / "datos" / "stock.db"

# --- Preferencias del usuario --------------------------------------------------
# Último tipo de gráfico y paleta de colores. Es de cada usuario: está en .gitignore.
RUTA_PREFERENCIAS = RAIZ / "salidas" / "preferencias.json"


def conectar(ruta=RUTA_BD):
    """Abre la base con las claves foráneas activadas y devuelve la conexión.

    sqlite3.connect() crea un archivo vacío si la ruta no existe, sin avisar.
    Por eso se comprueba antes y se lanza un error claro.
    """
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(f"No existe la base de datos: {ruta}")

    con = sqlite3.connect(ruta)
    # SQLite trae las claves foráneas desactivadas y hay que activarlas en cada
    # conexión: sin esto, ON DELETE CASCADE no borra nada en el cierre de curso.
    con.execute("PRAGMA foreign_keys = ON")
    return con
