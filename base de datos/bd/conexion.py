"""
Bloque A · Conexión a la base de datos SQLite.

Abre (o crea) datos/stock.db con una ruta relativa a la carpeta del proyecto,
crea las tablas si no existen y carga los datos de ejemplo la primera vez.

Uso:
    from bd.conexion import Conexion

    conexion = Conexion()          # abre la base y la prepara
    con = conexion.con             # objeto sqlite3.Connection para los repositorios
    ...
    conexion.cerrar()
"""

import sqlite3
import unicodedata
from contextlib import contextmanager
from pathlib import Path

# Carpeta raíz del proyecto: este archivo está en <raíz>/bd/conexion.py
RAIZ = Path(__file__).resolve().parent.parent

RUTA_BD = RAIZ / "datos" / "stock.db"
RUTA_ESQUEMA = RAIZ / "bd" / "esquema.sql"
RUTA_DATOS_EJEMPLO = RAIZ / "bd" / "datos_ejemplo.sql"


def normalizar(texto):
    """
    Pasa un texto a minúsculas y le quita las tildes: 'TRÍPODE' → 'tripode'.
    LIKE de SQLite solo ignora mayúsculas en letras sin tilde, así que los
    filtros de texto usan esta función para que Dorleta pueda escribir
    'tripode', 'Trípode' o 'TRIPODE' y encontrar lo mismo.
    """
    if texto is None:
        return None
    descompuesto = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


class Conexion:
    """Gestiona la única conexión de la aplicación con la base de datos."""

    def __init__(self, ruta_bd=RUTA_BD, cargar_ejemplo=True):
        self.ruta_bd = Path(ruta_bd)
        self.cargar_ejemplo = cargar_ejemplo
        self.con = None
        self.abrir()

    # ------------------------------------------------------------------
    # Apertura y preparación
    # ------------------------------------------------------------------

    def abrir(self):
        """Abre la base, activa las claves ajenas y crea lo que falte."""
        # Si al descomprimir el ZIP no existe la carpeta datos/, se crea
        self.ruta_bd.parent.mkdir(parents=True, exist_ok=True)

        self.con = sqlite3.connect(self.ruta_bd)
        # Las filas se pueden leer por nombre de columna: fila["nombre_material"]
        self.con.row_factory = sqlite3.Row
        # SQLite trae las claves ajenas desactivadas: hay que activarlas en cada conexión
        self.con.execute("PRAGMA foreign_keys = ON")
        # Función SQL propia para buscar sin distinguir mayúsculas ni tildes
        self.con.create_function("normalizar", 1, normalizar, deterministic=True)

        self._crear_tablas()
        if self.cargar_ejemplo and self._esta_vacia():
            self._cargar_datos_ejemplo()

    def _crear_tablas(self):
        """Ejecuta esquema.sql. Gracias a IF NOT EXISTS, no borra nada si ya existen."""
        self.con.executescript(RUTA_ESQUEMA.read_text(encoding="utf-8"))

    def _esta_vacia(self):
        """La base se considera nueva si todavía no tiene ningún material."""
        fila = self.con.execute("SELECT COUNT(*) FROM material").fetchone()
        return fila[0] == 0

    def _cargar_datos_ejemplo(self):
        """Carga datos_ejemplo.sql. Solo se llama cuando la base está vacía."""
        self.con.executescript(RUTA_DATOS_EJEMPLO.read_text(encoding="utf-8"))

    # ------------------------------------------------------------------
    # Transacciones
    # ------------------------------------------------------------------

    @contextmanager
    def transaccion(self):
        """
        Agrupa varias operaciones: o se guardan todas o no se guarda ninguna.

            with conexion.transaccion() as con:
                con.execute("INSERT INTO sesion ...")
                con.execute("INSERT INTO sesion_material ...")

        Si algo falla dentro del bloque, se deshace todo (rollback) y el error sigue
        hacia arriba para que la interfaz pueda avisar al usuario.
        """
        try:
            yield self.con
            self.con.commit()
        except Exception:
            self.con.rollback()
            raise

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------

    def regenerar(self):
        """
        Borra la base y la vuelve a crear con los datos de ejemplo.
        Pensado para pruebas y para la demo: deja todo como al principio.
        """
        self.cerrar()
        self.ruta_bd.unlink(missing_ok=True)
        self.abrir()

    def cerrar(self):
        """Cierra la conexión. Llamarlo al salir de la aplicación."""
        if self.con is not None:
            self.con.close()
            self.con = None
