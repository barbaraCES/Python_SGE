"""
Bloque A · Repositorios: una clase por tabla.

B (interfaz) y C (salidas) solo llaman a estos métodos; nunca escriben SQL.

    from bd.conexion import Conexion
    from bd.repositorios import MaterialRepo

    conexion = Conexion()
    materiales = MaterialRepo(conexion)
    materiales.listar(filtro={"id_categoria": 2}, orden="nombre_material")
"""

from datetime import date, timedelta

# Valores permitidos por los CHECK del esquema, para los desplegables de la interfaz.
# Si se cambia una lista aquí, hay que cambiar también su CHECK en esquema.sql.
TIPOS_PLANTILLA = ("clase", "examen", "repaso", "evento")
ESTADOS_SESION = ("borrador", "pendiente", "confirmada", "cancelada")
TURNOS = ("diurno", "vespertino")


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


class CategoriaRepo(RepoBase):
    tabla = "categoria"
    clave = "id_categoria"
    columnas = ("nombre_categoria",)
    consulta = "SELECT categoria.* FROM categoria"


class TitulacionRepo(RepoBase):
    tabla = "titulacion"
    clave = "id_titulacion"
    columnas = ("nombre_titulacion",)
    consulta = "SELECT titulacion.* FROM titulacion"


class ModuloRepo(RepoBase):
    tabla = "modulo"
    clave = "id_modulo"
    columnas = ("nombre_modulo", "id_titulacion")
    consulta = """
        SELECT modulo.*, titulacion.nombre_titulacion
        FROM modulo
        JOIN titulacion ON titulacion.id_titulacion = modulo.id_titulacion
    """
    alias = {"nombre_titulacion": "titulacion.nombre_titulacion"}


class GrupoRepo(RepoBase):
    tabla = "grupo"
    clave = "id_grupo"
    columnas = ("codigo_grupo", "curso", "turno", "id_titulacion")
    consulta = """
        SELECT grupo.*, titulacion.nombre_titulacion
        FROM grupo
        JOIN titulacion ON titulacion.id_titulacion = grupo.id_titulacion
    """
    alias = {"nombre_titulacion": "titulacion.nombre_titulacion"}


class EspacioRepo(RepoBase):
    tabla = "espacio"
    clave = "id_espacio"
    columnas = ("nombre_espacio", "equipamiento_fijo", "comprueba_solape")
    consulta = "SELECT espacio.* FROM espacio"


class PlantillaRepo(RepoBase):
    tabla = "plantilla_practica"
    clave = "id_plantilla_P"
    columnas = ("codigo_plantilla_P", "nombre_plantilla_P", "tipo", "id_modulo")
    # LEFT JOIN: una plantilla puede no tener módulo
    consulta = """
        SELECT plantilla_practica.*, modulo.nombre_modulo,
               titulacion.id_titulacion, titulacion.nombre_titulacion
        FROM plantilla_practica
        LEFT JOIN modulo     ON modulo.id_modulo = plantilla_practica.id_modulo
        LEFT JOIN titulacion ON titulacion.id_titulacion = modulo.id_titulacion
    """
    alias = {
        "nombre_modulo": "modulo.nombre_modulo",
        "nombre_titulacion": "titulacion.nombre_titulacion",
    }

    # --- Material de la plantilla (tabla plantilla_material) ---

    def material(self, id_plantilla):
        """Lista el material de una plantilla, con su nombre y categoría."""
        sql = """
            SELECT pm.id_material, pm.cantidad, pm.nota,
                   m.nombre_material, c.nombre_categoria
            FROM plantilla_material pm
            JOIN material  m ON m.id_material  = pm.id_material
            JOIN categoria c ON c.id_categoria = m.id_categoria
            WHERE pm.id_plantilla_P = ?
            ORDER BY c.nombre_categoria, m.nombre_material
        """
        return [dict(f) for f in self.con.execute(sql, (id_plantilla,))]

    def poner_material(self, id_plantilla, id_material, cantidad, nota=None):
        """Añade un material a la plantilla, o cambia su cantidad y nota si ya estaba."""
        with self.conexion.transaccion() as con:
            con.execute(
                """
                INSERT INTO plantilla_material (id_plantilla_P, id_material, cantidad, nota)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (id_plantilla_P, id_material)
                DO UPDATE SET cantidad = excluded.cantidad, nota = excluded.nota
                """,
                (id_plantilla, id_material, cantidad, nota),
            )

    def quitar_material(self, id_plantilla, id_material):
        with self.conexion.transaccion() as con:
            cursor = con.execute(
                "DELETE FROM plantilla_material WHERE id_plantilla_P = ? AND id_material = ?",
                (id_plantilla, id_material),
            )
        return cursor.rowcount == 1


class SesionRepo(RepoBase):
    tabla = "sesion"
    clave = "id_sesion"
    columnas = (
        "fecha_sesion", "hora_inicio_sesion", "hora_fin_sesion", "profesor",
        "estado", "num_equipos", "id_plantilla_P", "id_espacio", "id_grupo",
    )
    # La titulación sale del grupo (no de la plantilla, que puede no tener módulo)
    consulta = """
        SELECT sesion.*,
               plantilla_practica.codigo_plantilla_P, plantilla_practica.nombre_plantilla_P,
               modulo.id_modulo, modulo.nombre_modulo,
               espacio.nombre_espacio, espacio.comprueba_solape,
               grupo.codigo_grupo, grupo.turno,
               titulacion.id_titulacion, titulacion.nombre_titulacion
        FROM sesion
        JOIN plantilla_practica ON plantilla_practica.id_plantilla_P = sesion.id_plantilla_P
        LEFT JOIN modulo        ON modulo.id_modulo = plantilla_practica.id_modulo
        JOIN espacio            ON espacio.id_espacio = sesion.id_espacio
        JOIN grupo              ON grupo.id_grupo = sesion.id_grupo
        JOIN titulacion         ON titulacion.id_titulacion = grupo.id_titulacion
    """
    alias = {
        "codigo_plantilla_P": "plantilla_practica.codigo_plantilla_P",
        "nombre_modulo": "modulo.nombre_modulo",
        "nombre_espacio": "espacio.nombre_espacio",
        "codigo_grupo": "grupo.codigo_grupo",
        "nombre_titulacion": "titulacion.nombre_titulacion",
        "id_titulacion": "titulacion.id_titulacion",
        "id_modulo": "modulo.id_modulo",
    }

    # --- Crear y actualizar copiando el material de la plantilla ---

    def _copiar_material(self, con, id_sesion):
        """
        Rellena sesion_material desde la plantilla, multiplicando por num_equipos.
        Se llama siempre dentro de una transacción.
        """
        con.execute("DELETE FROM sesion_material WHERE id_sesion = ?", (id_sesion,))
        con.execute(
            """
            INSERT INTO sesion_material (id_sesion, id_material, cantidad)
            SELECT s.id_sesion, pm.id_material, pm.cantidad * s.num_equipos
            FROM sesion s
            JOIN plantilla_material pm ON pm.id_plantilla_P = s.id_plantilla_P
            WHERE s.id_sesion = ?
            """,
            (id_sesion,),
        )

    def crear(self, datos):
        """
        Crea la sesión y copia el material de su plantilla, todo en una
        transacción: si falla algo, no queda una sesión a medias.
        Devuelve el id de la sesión nueva.
        """
        datos = self._solo_columnas_validas(datos)
        cols = ", ".join(datos)
        huecos = ", ".join("?" for _ in datos)
        with self.conexion.transaccion() as con:
            cursor = con.execute(
                f"INSERT INTO sesion ({cols}) VALUES ({huecos})", tuple(datos.values())
            )
            id_sesion = cursor.lastrowid
            self._copiar_material(con, id_sesion)
        return id_sesion

    def actualizar(self, id_, datos):
        """
        Cambia la sesión. Si cambia la plantilla o el número de equipos,
        el material se vuelve a copiar desde la plantilla y se pierden los
        cambios hechos a mano (la interfaz debe avisar antes).
        """
        datos = self._solo_columnas_validas(datos)
        if not datos:
            return False
        asignaciones = ", ".join(f"{col} = ?" for col in datos)
        with self.conexion.transaccion() as con:
            cursor = con.execute(
                f"UPDATE sesion SET {asignaciones} WHERE id_sesion = ?",
                (*datos.values(), id_),
            )
            existia = cursor.rowcount == 1
            if existia and ("id_plantilla_P" in datos or "num_equipos" in datos):
                self._copiar_material(con, id_)
        return existia

    # --- Material de una sesión concreta ---

    def material(self, id_sesion):
        """Lista el material de una sesión, con su nombre y categoría."""
        sql = """
            SELECT sm.id_material, sm.cantidad, m.nombre_material,
                   c.id_categoria, c.nombre_categoria, m.es_consumible
            FROM sesion_material sm
            JOIN material  m ON m.id_material  = sm.id_material
            JOIN categoria c ON c.id_categoria = m.id_categoria
            WHERE sm.id_sesion = ?
            ORDER BY c.nombre_categoria, m.nombre_material
        """
        return [dict(f) for f in self.con.execute(sql, (id_sesion,))]

    def poner_material(self, id_sesion, id_material, cantidad):
        """Cambia a mano la cantidad de un material en una sesión (o lo añade)."""
        with self.conexion.transaccion() as con:
            con.execute(
                """
                INSERT INTO sesion_material (id_sesion, id_material, cantidad)
                VALUES (?, ?, ?)
                ON CONFLICT (id_sesion, id_material)
                DO UPDATE SET cantidad = excluded.cantidad
                """,
                (id_sesion, id_material, cantidad),
            )

    def quitar_material(self, id_sesion, id_material):
        with self.conexion.transaccion() as con:
            cursor = con.execute(
                "DELETE FROM sesion_material WHERE id_sesion = ? AND id_material = ?",
                (id_sesion, id_material),
            )
        return cursor.rowcount == 1

    # --- Vista semanal ---

    def semana(self, fecha_lunes, filtro=None):
        """
        Sesiones de la semana que empieza en fecha_lunes ('AAAA-MM-DD' o date),
        ordenadas por día y hora, cada una con su lista de material.

        filtro (opcional, combinables):
            {"id_titulacion": 1, "id_modulo": 2, "id_categoria": 3}
        id_categoria deja solo las sesiones que usan material de esa categoría.
        """
        lunes = date.fromisoformat(str(fecha_lunes))
        domingo = lunes + timedelta(days=6)

        condiciones = ["sesion.fecha_sesion BETWEEN ? AND ?"]
        valores = [lunes.isoformat(), domingo.isoformat()]
        filtro = filtro or {}

        if filtro.get("id_titulacion"):
            condiciones.append("titulacion.id_titulacion = ?")
            valores.append(filtro["id_titulacion"])
        if filtro.get("id_modulo"):
            condiciones.append("modulo.id_modulo = ?")
            valores.append(filtro["id_modulo"])
        if filtro.get("id_categoria"):
            condiciones.append(
                """EXISTS (SELECT 1 FROM sesion_material sm
                           JOIN material m ON m.id_material = sm.id_material
                           WHERE sm.id_sesion = sesion.id_sesion AND m.id_categoria = ?)"""
            )
            valores.append(filtro["id_categoria"])

        sql = (
            f"{self.consulta} WHERE {' AND '.join(condiciones)} "
            "ORDER BY sesion.fecha_sesion, sesion.hora_inicio_sesion"
        )
        sesiones = [dict(f) for f in self.con.execute(sql, valores)]
        for s in sesiones:
            s["material"] = self.material(s["id_sesion"])
        return sesiones
