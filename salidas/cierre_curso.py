"""Cierre de curso: archivar las sesiones en una tabla histórica y vaciar las activas.

CierreCurso recibe una conexión abierta (salidas.config.conectar) y no pregunta nada:
la confirmación ("esto no se puede deshacer") es cosa de la interfaz. Así se puede
probar desde un script sobre una copia de la base.

Cada curso tiene su tabla: historico_2026_27, historico_2027_28...
"""
import re
from datetime import date, datetime

# Tabla histórica DESNORMALIZADA: una fila por sesión y material, con los NOMBRES
# (no los ids). Así se sigue entendiendo aunque luego se borre un material, una
# plantilla o un espacio. {tabla} se rellena con un nombre ya validado por nombre_tabla().
SQL_CREAR_HISTORICO = """
CREATE TABLE "{tabla}" (
    id_historico       INTEGER PRIMARY KEY,
    id_sesion          INTEGER NOT NULL,
    fecha_sesion       DATE NOT NULL,
    hora_inicio_sesion TIME NOT NULL,
    hora_fin_sesion    TIME NOT NULL,
    profesor           VARCHAR(150) NOT NULL,
    estado             VARCHAR(20) NOT NULL,
    grupo              VARCHAR(20) NOT NULL,
    turno              VARCHAR(20) NOT NULL,
    num_equipos        INTEGER NOT NULL,
    titulacion         VARCHAR(100),   -- del módulo, o del grupo si no hay módulo
    modulo             VARCHAR(100),   -- NULL si la plantilla no tiene módulo
    codigo             VARCHAR(20) NOT NULL,
    practica           VARCHAR(45),
    espacio            VARCHAR(45) NOT NULL,
    categoria          VARCHAR(45),
    material           VARCHAR(45),
    cantidad           INTEGER,
    archivado_el       TEXT NOT NULL
)
"""

# LEFT JOIN con el material: una sesión sin material también se archiva (con material NULL).
# Se copian TODAS las sesiones, canceladas incluidas, con su estado.
SQL_COPIAR_SESIONES = """
INSERT INTO "{tabla}" (
    id_sesion, fecha_sesion, hora_inicio_sesion, hora_fin_sesion, profesor, estado,
    grupo, turno, num_equipos, titulacion, modulo, codigo, practica, espacio,
    categoria, material, cantidad,
    archivado_el
)
SELECT s.id_sesion, s.fecha_sesion, s.hora_inicio_sesion, s.hora_fin_sesion,
       s.profesor, s.estado,
       g.codigo_grupo, g.turno, s.num_equipos,
       COALESCE(t.nombre_titulacion, tg.nombre_titulacion), mo.nombre_modulo,
       p.codigo_plantilla_P, p.nombre_plantilla_P,
       e.nombre_espacio,
       c.nombre_categoria, m.nombre_material, sm.cantidad,
       ?
FROM sesion s
JOIN espacio e            ON e.id_espacio     = s.id_espacio
JOIN plantilla_practica p ON p.id_plantilla_P = s.id_plantilla_P
-- LEFT JOIN: una plantilla puede no tener módulo; la sesión se archiva igual.
LEFT JOIN modulo mo       ON mo.id_modulo     = p.id_modulo
LEFT JOIN titulacion t    ON t.id_titulacion  = mo.id_titulacion
JOIN grupo g              ON g.id_grupo       = s.id_grupo
JOIN titulacion tg        ON tg.id_titulacion = g.id_titulacion
LEFT JOIN sesion_material sm ON sm.id_sesion   = s.id_sesion
LEFT JOIN material m         ON m.id_material  = sm.id_material
LEFT JOIN categoria c        ON c.id_categoria = m.id_categoria
ORDER BY s.fecha_sesion, s.hora_inicio_sesion, s.id_sesion, c.id_categoria, m.id_material
"""

# Filas que debería tener el histórico: una por sesión y material, o una sola si no tiene.
SQL_FILAS_ESPERADAS = """
SELECT COUNT(*)
FROM sesion s
LEFT JOIN sesion_material sm ON sm.id_sesion = s.id_sesion
"""


class CierreCurso:
    """Crea, lista y borra las tablas históricas de cada curso."""

    PREFIJO = "historico_"
    # Curso: cuatro cifras, guion bajo, dos cifras. Los paréntesis "capturan" cada año
    # para poder comprobar después que son seguidos.
    PATRON_CURSO = re.compile(r"(\d{4})_(\d{2})")

    def __init__(self, con):
        self.con = con

    # --- Nombre de la tabla ---------------------------------------------------------------

    @classmethod
    def nombre_tabla(cls, curso):
        """'2026_27' -> 'historico_2026_27'. Lanza ValueError si el curso no es válido.

        El nombre de una tabla NO se puede pasar con "?" (los "?" solo sirven para
        valores), así que hay que meterlo en el texto del SQL. Para que eso sea seguro,
        el curso se valida antes con una expresión regular: solo cifras y un "_".
        Con eso, algo como "2026_27; DROP TABLE sesion" nunca llega al SQL.
        """
        if not isinstance(curso, str):
            raise ValueError(f"El curso debe ser un texto como '2026_27', no {curso!r}")
        # fullmatch: el texto ENTERO tiene que cumplir el patrón. Con match() bastaría
        # con que empezara bien, y con "^...$" se colaría un salto de línea al final.
        coincidencia = cls.PATRON_CURSO.fullmatch(curso)
        if not coincidencia:
            raise ValueError(f"Curso no válido: {curso!r}. Formato: AAAA_AA, por ejemplo 2026_27")
        inicio, fin = int(coincidencia.group(1)), int(coincidencia.group(2))
        # El segundo año es el siguiente al primero, con dos cifras: 2026 -> 27, 2099 -> 00.
        if (inicio + 1) % 100 != fin:
            raise ValueError(f"Curso no válido: {curso!r}. Los años deben ser seguidos (2026_27)")
        return cls.PREFIJO + curso

    @staticmethod
    def curso_actual(hoy=None):
        """Curso escolar de una fecha (hoy si no se da): de septiembre a agosto.

        18/12/2026 -> '2026_27'; 01/03/2027 -> '2026_27'; 01/09/2027 -> '2027_28'.
        """
        hoy = hoy or date.today()
        inicio = hoy.year if hoy.month >= 9 else hoy.year - 1
        return f"{inicio}_{(inicio + 1) % 100:02d}"  # :02d -> 2099_00, no 2099_0

    # --- Consultar los históricos ---------------------------------------------------------

    def listar_historicos(self):
        """Cursos que ya tienen tabla histórica, de más antiguo a más nuevo: ['2025_26', ...].

        sqlite_master es la tabla interna de SQLite con todas las tablas de la base.
        En LIKE, "_" significa "cualquier carácter", así que hay que escaparlo
        (ESCAPE '\\') para buscar un guion bajo de verdad. Aun así se vuelve a comprobar
        cada nombre con nombre_tabla(), por si hay alguna tabla con otro formato.
        """
        filas = self.con.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name LIKE 'historico\\_%' ESCAPE '\\' "
            "ORDER BY name"
        ).fetchall()
        cursos = []
        for (nombre,) in filas:
            curso = nombre[len(self.PREFIJO):]
            try:
                self.nombre_tabla(curso)
            except ValueError:
                continue  # p. ej. 'historico_prueba': no es de este programa
            cursos.append(curso)
        return cursos

    def existe_historico(self, curso):
        """True si el curso ya tiene tabla histórica."""
        self.nombre_tabla(curso)  # valida el formato (ValueError si no vale)
        return curso in self.listar_historicos()

    # --- Cerrar un curso -----------------------------------------------------------------

    def _contar(self, sql):
        return self.con.execute(sql).fetchone()[0]

    def cerrar(self, curso):
        """Archiva todas las sesiones en historico_<curso> y vacía la tabla sesion.

        IRREVERSIBLE: la interfaz debe pedir confirmación antes de llamar a este método.
        Todo va en UNA transacción: o se hace entero, o no se hace nada.
        Devuelve {"tabla": ..., "sesiones": n, "filas": n}.
        Lanza ValueError si el curso no es válido, ya está cerrado o no hay sesiones,
        y RuntimeError si la conexión no está preparada o la copia no cuadra.
        """
        tabla = self.nombre_tabla(curso)

        # --- Comprobaciones ANTES de empezar: si algo falla aquí, no se ha tocado nada ---
        if self.existe_historico(curso):
            raise ValueError(f"El curso {curso} ya está cerrado: existe la tabla {tabla}")
        # Sin claves foráneas, DELETE FROM sesion dejaría huérfanas las filas de
        # sesion_material (el CASCADE no actuaría). Y este PRAGMA no se puede cambiar
        # dentro de una transacción, así que se mira antes.
        if self._contar("PRAGMA foreign_keys") != 1:
            raise RuntimeError("La conexión no tiene activadas las claves foráneas "
                               "(usa salidas.config.conectar)")
        # Cambiar isolation_level con una transacción abierta la confirma (COMMIT) sin
        # avisar: se mezclarían cambios ajenos con el cierre.
        if self.con.in_transaction:
            raise RuntimeError("La conexión tiene una transacción a medias: confírmala o "
                               "deshazla antes de cerrar el curso")
        sesiones = self._contar("SELECT COUNT(*) FROM sesion")
        if sesiones == 0:
            raise ValueError("No hay sesiones que archivar")

        archivado_el = datetime.now().isoformat(sep=" ", timespec="seconds")

        # sqlite3 abre las transacciones solo antes de INSERT/UPDATE/DELETE, NO antes de
        # un CREATE TABLE. Con isolation_level = None no abre ninguna por su cuenta y
        # las controlamos nosotros con BEGIN / COMMIT / ROLLBACK.
        anterior = self.con.isolation_level
        self.con.isolation_level = None
        try:
            self.con.execute("BEGIN")
            filas_esperadas = self._contar(SQL_FILAS_ESPERADAS)

            # 1. Crear la tabla. Sin "IF NOT EXISTS": si ya existiera, error y ROLLBACK.
            self.con.execute(SQL_CREAR_HISTORICO.format(tabla=tabla))
            # 2. Copiar. La fecha de archivado sí es un valor: va con "?".
            self.con.execute(SQL_COPIAR_SESIONES.format(tabla=tabla), (archivado_el,))
            # 3. Comprobar la copia ANTES de borrar nada.
            copiadas = self._contar(f'SELECT COUNT(*) FROM "{tabla}"')
            if copiadas != filas_esperadas:
                raise RuntimeError(f"La copia no cuadra: {copiadas} filas de {filas_esperadas}")
            # 4. Vaciar. sesion_material se vacía sola por ON DELETE CASCADE.
            self.con.execute("DELETE FROM sesion")
            if self._contar("SELECT COUNT(*) FROM sesion_material") != 0:
                raise RuntimeError("sesion_material no se ha vaciado (¿falta el CASCADE?)")

            self.con.execute("COMMIT")
        except Exception:
            # En SQLite el CREATE TABLE también se deshace con el ROLLBACK.
            if self.con.in_transaction:
                self.con.execute("ROLLBACK")
            raise  # se vuelve a lanzar el error para que la interfaz avise
        finally:
            self.con.isolation_level = anterior  # la conexión vuelve a como estaba

        return {"tabla": tabla, "sesiones": sesiones, "filas": copiadas}

    # --- Borrar un histórico antiguo -----------------------------------------------------

    def borrar_historico(self, curso, hoy=None):
        """Borra la tabla historico_<curso> (DROP TABLE). IRREVERSIBLE: pedir confirmación.

        No deja borrar el histórico del curso actual: el reparto habla de borrar los
        ANTIGUOS, y el del curso en marcha suele ser el que se acaba de cerrar.
        hoy: fecha para calcular el curso actual (por defecto, hoy; sirve para probar).
        Devuelve el número de filas que tenía la tabla borrada.
        """
        tabla = self.nombre_tabla(curso)  # valida el formato: el nombre va en el SQL
        if not self.existe_historico(curso):
            raise ValueError(f"No existe el histórico del curso {curso}")
        if curso == self.curso_actual(hoy):
            raise ValueError(f"No se puede borrar el histórico del curso actual ({curso})")
        # Con una transacción a medias, el DROP quedaría dentro de ella y no se
        # confirmaría hasta el commit de otra cosa (o se perdería con su rollback).
        if self.con.in_transaction:
            raise RuntimeError("La conexión tiene una transacción a medias: confírmala o "
                               "deshazla antes de borrar el histórico")

        filas = self._contar(f'SELECT COUNT(*) FROM "{tabla}"')
        # DROP TABLE es una sola instrucción y en SQLite cada instrucción es atómica:
        # o se borra la tabla entera o no se borra nada. sqlite3 no abre transacción
        # antes de un DROP, así que se confirma en el momento (no hace falta commit).
        self.con.execute(f'DROP TABLE "{tabla}"')
        return filas
