"""
Bloque A · Repositorios: una clase por tabla.

B (interfaz) y C (salidas) solo llaman a estos métodos; nunca escriben SQL.

    from bd.conexion import Conexion
    from bd.repositorios import MaterialRepo

    conexion = Conexion()
    materiales = MaterialRepo(conexion)
    materiales.listar(filtro={"id_categoria": 2}, orden="nombre_material")
"""


class RepoBase:
    """
    Operaciones comunes a todas las tablas: listar, obtener, crear,
    actualizar y borrar.

    Cada repositorio hijo indica:
      tabla     nombre de la tabla
      clave     columna de la clave primaria
      columnas  columnas que se pueden escribir (crear y actualizar)
      consulta  SELECT que usa listar() y obtener(); puede llevar JOIN
                para devolver también nombres (por ejemplo, la categoría)
      alias     columna de la consulta → expresión SQL real, para filtrar
                y ordenar por columnas que vienen de un JOIN
    """

    tabla = ""
    clave = ""
    columnas = ()
    consulta = ""
    alias = {}

    def __init__(self, conexion):
        self.conexion = conexion

    @property
    def con(self):
        return self.conexion.con

    # ------------------------------------------------------------------
    # Lectura
    # ------------------------------------------------------------------

    def _columna_sql(self, nombre):
        """
        Traduce un nombre de columna a SQL, solo si está permitido.
        Los nombres de columna no pueden ir como parámetro ?, así que se
        validan contra una lista cerrada para evitar inyección SQL.
        """
        if nombre in self.alias:
            return self.alias[nombre]
        if nombre == self.clave or nombre in self.columnas:
            return f"{self.tabla}.{nombre}"
        raise ValueError(f"Columna no permitida en {self.tabla}: {nombre}")

    def listar(self, filtro=None, orden=None, descendente=False):
        """
        Devuelve una lista de diccionarios.

        filtro  diccionario {columna: valor}. Un texto busca coincidencias
                parciales sin distinguir mayúsculas ni tildes; un número o
                un id busca el valor exacto.
                Ejemplo: {"nombre_material": "trípode", "id_categoria": 2}
        orden   nombre de una columna. Ejemplo: "stock_total"
        """
        sql = self.consulta
        condiciones, valores = [], []

        for columna, valor in (filtro or {}).items():
            if valor is None or valor == "":
                continue
            col = self._columna_sql(columna)
            if isinstance(valor, str):
                # normalizar() la registra Conexion: ignora mayúsculas y tildes
                condiciones.append(f"normalizar({col}) LIKE normalizar(?)")
                valores.append(f"%{valor}%")
            else:
                condiciones.append(f"{col} = ?")
                valores.append(valor)

        if condiciones:
            sql += " WHERE " + " AND ".join(condiciones)

        col_orden = self._columna_sql(orden) if orden else f"{self.tabla}.{self.clave}"
        sql += f" ORDER BY {col_orden} {'DESC' if descendente else 'ASC'}"

        return [dict(fila) for fila in self.con.execute(sql, valores)]

    def obtener(self, id_):
        """Devuelve un registro como diccionario, o None si no existe."""
        sql = f"{self.consulta} WHERE {self.tabla}.{self.clave} = ?"
        fila = self.con.execute(sql, (id_,)).fetchone()
        return dict(fila) if fila else None

    # ------------------------------------------------------------------
    # Escritura
    # ------------------------------------------------------------------

    def _solo_columnas_validas(self, datos):
        desconocidas = set(datos) - set(self.columnas)
        if desconocidas:
            raise ValueError(f"Columnas no válidas en {self.tabla}: {', '.join(sorted(desconocidas))}")
        return datos

    def crear(self, datos):
        """Inserta un registro (diccionario) y devuelve su id nuevo."""
        datos = self._solo_columnas_validas(datos)
        cols = ", ".join(datos)
        huecos = ", ".join("?" for _ in datos)
        with self.conexion.transaccion() as con:
            cursor = con.execute(
                f"INSERT INTO {self.tabla} ({cols}) VALUES ({huecos})",
                tuple(datos.values()),
            )
        return cursor.lastrowid

    def actualizar(self, id_, datos):
        """Cambia solo las columnas que vienen en datos. Devuelve True si existía."""
        datos = self._solo_columnas_validas(datos)
        if not datos:
            return False
        asignaciones = ", ".join(f"{col} = ?" for col in datos)
        with self.conexion.transaccion() as con:
            cursor = con.execute(
                f"UPDATE {self.tabla} SET {asignaciones} WHERE {self.clave} = ?",
                (*datos.values(), id_),
            )
        return cursor.rowcount == 1

    def borrar(self, id_):
        """
        Borra un registro. Devuelve True si existía.
        Si otro registro lo está usando (RESTRICT), SQLite lanza
        sqlite3.IntegrityError y la interfaz debe avisar al usuario.
        """
        with self.conexion.transaccion() as con:
            cursor = con.execute(
                f"DELETE FROM {self.tabla} WHERE {self.clave} = ?", (id_,)
            )
        return cursor.rowcount == 1


# ======================================================================
# Repositorios concretos
# ======================================================================

class MaterialRepo(RepoBase):
    tabla = "material"
    clave = "id_material"
    columnas = (
        "nombre_material",
        "stock_total",
        "en_reparacion",
        "es_consumible",
        "id_categoria",
    )
    # Devuelve también el nombre de la categoría y las unidades utilizables
    consulta = """
        SELECT material.*,
               categoria.nombre_categoria,
               material.stock_total - material.en_reparacion AS disponibles
        FROM material
        JOIN categoria ON categoria.id_categoria = material.id_categoria
    """
    alias = {
        "nombre_categoria": "categoria.nombre_categoria",
        "disponibles": "(material.stock_total - material.en_reparacion)",
    }
