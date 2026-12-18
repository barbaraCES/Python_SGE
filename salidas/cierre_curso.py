"""Cierre de curso: archivar las sesiones en una tabla histórica y vaciar las activas.

CierreCurso recibe una conexión abierta (salidas.config.conectar) y no pregunta nada:
la confirmación ("esto no se puede deshacer") es cosa de la interfaz. Así se puede
probar desde un script sobre una copia de la base.

Cada curso tiene su tabla: historico_2026_27, historico_2027_28...
"""
import re
from datetime import date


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
