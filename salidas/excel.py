"""Exportación e importación de Excel del bloque C (pandas + openpyxl).

ExportadorExcel e ImportadorExcel no saben nada de Tkinter ni de la base: trabajan con
DataFrames y rutas. La interfaz (bloque B) solo tiene que pedir la ruta con un diálogo.
"""
import numbers
from pathlib import Path

import pandas as pd
from openpyxl.styles import Border, Font, Side
from openpyxl.utils import get_column_letter

from salidas import estilo


class ExportadorExcel:
    """Convierte DataFrames en archivos .xlsx."""

    # --- Informe semanal --------------------------------------------------------------
    # Nombres legibles para las cabeceras (columna del DataFrame -> texto en el Excel).
    CABECERAS_SESIONES = {
        "id_sesion": "Sesión", "fecha_sesion": "Fecha", "hora_inicio_sesion": "Inicio",
        "hora_fin_sesion": "Fin", "espacio": "Espacio", "profesor": "Profesor",
        "grupo": "Grupo", "turno": "Turno", "num_equipos": "Equipos",
        "titulacion": "Titulación", "modulo": "Módulo", "codigo": "Código",
        "practica": "Práctica", "estado": "Estado",
    }
    CABECERAS_CONFLICTOS = {
        "fecha_sesion": "Fecha", "id_sesion": "Sesión", "hora_inicio_sesion": "Inicio",
        "hora_fin_sesion": "Fin", "tipo": "Tipo", "recurso": "Recurso",
        "gravedad": "Gravedad", "pedidas": "Pedidas", "disponibles": "Disponibles",
        "falta": "Falta", "con_sesiones": "Choca con",
    }
    # Estilo del CES (colores de estilo.py; openpyxl los quiere sin "#": hex_excel).
    # Sin rellenos: la jerarquía la marcan la negrita y las líneas, y el color de la
    # letra solo da información (qué falla y cuánto).
    LETRA_CABECERA = Font(bold=True, color=estilo.hex_excel(estilo.AZUL_CES))
    BORDE_CABECERA = Border(bottom=Side(style="medium", color=estilo.hex_excel(estilo.AZUL_CES)))
    BORDE_FILA = Border(bottom=Side(style="thin", color=estilo.hex_excel(estilo.LINEA)))
    # Rojo = el de "cancelada" (falta material o espacio ocupado); ámbar = el de
    # "pendiente" (al límite): los mismos tonos que la ficha y los gráficos.
    COLOR_LETRA = {
        "rojo": estilo.hex_excel(estilo.COLOR_ESTADO["cancelada"]),
        "ambar": estilo.hex_excel(estilo.COLOR_ESTADO["pendiente"]),
    }
    # Sesión cancelada: gris y cursiva, se ve pero no llama la atención.
    LETRA_CANCELADA = Font(italic=True, color=estilo.hex_excel(estilo.GRIS))
    # Gravedad del conflicto -> color. Rojo: falta material o el espacio está ocupado.
    COLOR_GRAVEDAD = {"falta": "rojo", "ocupado": "rojo", "al límite": "ambar"}

    # Excel no admite estos caracteres en el nombre de una hoja, ni más de 31 caracteres.
    CARACTERES_PROHIBIDOS_HOJA = set('[]:*?/\\')
    LARGO_MAXIMO_HOJA = 31

    @staticmethod
    def _ruta_xlsx(ruta):
        """Añade .xlsx si falta (sin quitar lo que ya tenga) y crea la carpeta de destino."""
        ruta = Path(ruta)
        if ruta.suffix.lower() != ".xlsx":
            ruta = ruta.with_name(ruta.name + ".xlsx")
        ruta.parent.mkdir(parents=True, exist_ok=True)
        return ruta

    def _comprobar_nombre_hoja(self, hoja):
        """Lanza ValueError si Excel no aceptaría ese nombre de hoja."""
        if not hoja or len(hoja) > self.LARGO_MAXIMO_HOJA:
            raise ValueError(f"El nombre de hoja debe tener entre 1 y 31 caracteres: {hoja!r}")
        prohibidos = self.CARACTERES_PROHIBIDOS_HOJA & set(hoja)
        if prohibidos:
            raise ValueError(f"El nombre de hoja no puede llevar {''.join(sorted(prohibidos))}: {hoja!r}")

    @staticmethod
    def _ajustar_anchos(hoja, minimo=8, maximo=60):
        """Ancho de cada columna según su texto más largo (to_excel las deja todas estrechas).

        hoja: una hoja de openpyxl (Worksheet). El ancho de Excel se mide más o menos en
        caracteres; se suma 2 de margen y se limita entre minimo y maximo.
        """
        for numero, columna in enumerate(hoja.iter_cols(), start=1):
            largo = max((len(str(celda.value)) for celda in columna if celda.value is not None),
                        default=0)
            letra = get_column_letter(numero)  # 1 -> "A", 2 -> "B"...
            hoja.column_dimensions[letra].width = max(minimo, min(largo + 2, maximo))

    def exportar_consulta(self, df, ruta, hoja="Datos"):
        """Guarda un DataFrame en un .xlsx con una sola hoja y devuelve la ruta final (Path).

        Sirve para cualquier consulta, tal y como venga filtrada.
        Si el archivo está abierto en Excel, Windows no deja sobrescribirlo y se lanza
        PermissionError (subclase de OSError): quien llame debe avisar al usuario.
        """
        self._comprobar_nombre_hoja(hoja)
        ruta = self._ruta_xlsx(ruta)

        # ExcelWriter con openpyxl: deja tocar la hoja (anchos, fijar fila) antes de cerrar.
        # El "with" cierra y guarda el archivo al salir, aunque haya un error.
        with pd.ExcelWriter(ruta, engine="openpyxl") as escritor:
            df.to_excel(escritor, sheet_name=hoja, index=False)  # index=False: sin columna 0,1,2...
            # Mismo aspecto que el informe semanal: cabecera, líneas, anchos y cabecera fija.
            self._formatear_hoja(escritor.sheets[hoja])
        return ruta

    # --- Informe semanal --------------------------------------------------------------

    def _colorear_fila(self, hoja, fila, color):
        """Pone en color la letra de toda una fila de la hoja (fila 1 = cabecera)."""
        letra = Font(color=self.COLOR_LETRA[color])
        for celda in hoja[fila]:
            celda.font = letra

    def _formatear_hoja(self, hoja, columnas_fecha=()):
        """Estilo del CES: cabecera en negrita azul con línea debajo, una línea fina
        bajo cada fila, fechas dd/mm/aaaa, anchos y cabecera fija."""
        for celda in hoja[1]:
            celda.font = self.LETRA_CABECERA
            celda.border = self.BORDE_CABECERA
        # Bordes en todas las filas de datos (max_row: la última fila con algo escrito).
        for fila in hoja.iter_rows(min_row=2, max_row=hoja.max_row):
            for celda in fila:
                celda.border = self.BORDE_FILA
        for numero in columnas_fecha:  # número de columna (1 = A)
            for (celda,) in hoja.iter_rows(min_row=2, min_col=numero, max_col=numero):
                celda.number_format = "DD/MM/YYYY"
        self._ajustar_anchos(hoja)
        hoja.freeze_panes = "A2"
        # Sin la cuadrícula gris de Excel: solo se ven las líneas propias, como en la ficha.
        hoja.sheet_view.showGridLines = False

    @staticmethod
    def _columna(cabeceras, nombre):
        """Número de columna de Excel (1 = A) de 'nombre', según el orden del diccionario.

        Mejor que escribir el número a mano: si cambia el orden de las columnas, sigue bien.
        """
        return list(cabeceras).index(nombre) + 1

    @staticmethod
    def _con_fechas(df):
        """Copia del DataFrame con fecha_sesion como fecha de verdad (no texto).

        Así Excel la reconoce como fecha: se puede ordenar y filtrar por fecha.
        """
        df = df.copy()
        df["fecha_sesion"] = pd.to_datetime(df["fecha_sesion"]).dt.date
        return df

    def informe_semanal(self, sesiones, conflictos, ruta):
        """Informe para la reunión semanal: hoja "Sesiones" y hoja "Conflictos".

        sesiones:   DataFrame de consultas.sesiones_semana()
        conflictos: DataFrame de consultas.conflictos() de esa misma semana
        Color de la letra: rojo si falta material o el espacio está ocupado dos
        veces; ámbar si el material va al límite. En la hoja de sesiones, cada sesión
        lleva el color de su conflicto más grave. Las canceladas, en gris y cursiva.
        Devuelve la ruta final (Path).
        """
        ruta = self._ruta_xlsx(ruta)

        # Color de cada sesión: si tiene algún conflicto rojo, rojo; si no, ámbar.
        color_sesion = {}
        for id_sesion, gravedad in zip(conflictos["id_sesion"], conflictos["gravedad"]):
            color = self.COLOR_GRAVEDAD[gravedad]
            if color_sesion.get(id_sesion) != "rojo":  # el rojo no se rebaja a ámbar
                color_sesion[id_sesion] = color

        hoja_sesiones = self._con_fechas(sesiones)[list(self.CABECERAS_SESIONES)]
        hoja_conflictos = self._con_fechas(conflictos)[list(self.CABECERAS_CONFLICTOS)]

        with pd.ExcelWriter(ruta, engine="openpyxl") as escritor:
            # rename cambia los nombres de columna por los legibles solo para el Excel.
            hoja_sesiones.rename(columns=self.CABECERAS_SESIONES).to_excel(
                escritor, sheet_name="Sesiones", index=False)
            hoja_conflictos.rename(columns=self.CABECERAS_CONFLICTOS).to_excel(
                escritor, sheet_name="Conflictos", index=False)

            # --- Hoja Sesiones ---
            hoja = escritor.sheets["Sesiones"]
            if hoja_sesiones.empty:
                hoja["A2"] = "Sin sesiones esta semana"
            # enumerate(..., start=2): la fila 1 de Excel es la cabecera, los datos empiezan en la 2.
            for fila, (id_sesion, estado) in enumerate(
                    zip(hoja_sesiones["id_sesion"], hoja_sesiones["estado"]), start=2):
                if estado == "cancelada":
                    for celda in hoja[fila]:
                        celda.font = self.LETRA_CANCELADA
                elif id_sesion in color_sesion:
                    self._colorear_fila(hoja, fila, color_sesion[id_sesion])
            self._formatear_hoja(hoja, columnas_fecha=[self._columna(self.CABECERAS_SESIONES, "fecha_sesion")])

            # --- Hoja Conflictos ---
            hoja = escritor.sheets["Conflictos"]
            if hoja_conflictos.empty:
                hoja["A2"] = "Sin conflictos esta semana"
            col_falta = self._columna(self.CABECERAS_CONFLICTOS, "falta")
            for fila, gravedad in enumerate(hoja_conflictos["gravedad"], start=2):
                self._colorear_fila(hoja, fila, self.COLOR_GRAVEDAD[gravedad])
                # El número que falta, además, en negrita: es lo que hay que resolver.
                if gravedad == "falta":
                    hoja.cell(row=fila, column=col_falta).font = Font(
                        bold=True, color=self.COLOR_LETRA["rojo"])
            self._formatear_hoja(hoja, columnas_fecha=[self._columna(self.CABECERAS_CONFLICTOS, "fecha_sesion")])

        return ruta


class ImportadorExcel:
    """Lee el inventario desde un Excel y avisa de las filas que no cuadran.

    Solo lee y valida: no toca la base. Guardar las filas buenas es otro paso.
    Es una clase aparte de ExportadorExcel porque hace lo contrario (leer, no escribir).
    """

    # Cabeceras aceptadas (en minúsculas y sin espacios a los lados) -> nombre interno.
    # Se aceptan con y sin tilde porque así es como la gente las escribe.
    ALIAS_COLUMNAS = {
        "nombre": "nombre_material", "material": "nombre_material",
        "categoria": "categoria", "categoría": "categoria",
        "stock": "stock_total",
        "en reparacion": "en_reparacion", "en reparación": "en_reparacion",
        "consumible": "es_consumible",
    }
    # Columnas obligatorias: nombre interno -> cómo se llama en el Excel (para el aviso).
    OBLIGATORIAS = {"nombre_material": "Nombre", "categoria": "Categoría", "stock_total": "Stock"}
    LARGO_MAXIMO_NOMBRE = 45  # VARCHAR(45) en la tabla material

    @staticmethod
    def _a_entero(valor):
        """Convierte una celda a entero o lanza ValueError.

        Excel guarda los números como decimales (5 llega como 5.0): se aceptan si no
        tienen parte decimal. Un texto "5" también vale; "cinco" o 2.5, no.
        """
        if isinstance(valor, bool):  # True es un int en Python: no se acepta como número
            raise ValueError
        if isinstance(valor, numbers.Integral):
            return int(valor)
        if isinstance(valor, float) and valor.is_integer():
            return int(valor)
        if isinstance(valor, str):
            return int(valor.strip())  # int("2.5") o int("cinco") lanzan ValueError
        raise ValueError

    def _a_consumible(self, valor):
        """Celda de es_consumible -> 1 o 0. Lanza ValueError si no es 0 o 1.

        Solo se aceptan 0 y 1, como en la columna de la base (CHECK IN (0, 1)) y como
        pide el formato del profesor: "sí", "x" o "true" son error, no se adivinan.
        Vacía vale 0, el valor por defecto de la columna.
        """
        if pd.isna(valor):
            return 0
        numero = self._a_entero(valor)  # 1.0 de Excel -> 1; "sí" -> ValueError
        if numero not in (0, 1):
            raise ValueError
        return numero

    def leer_inventario(self, ruta, categorias_validas, hoja=0):
        """Lee la hoja de inventario y separa las filas buenas de las erróneas.

        ruta: el .xlsx. Columnas obligatorias: Nombre, Categoría, Stock.
              Opcionales: En reparación (0 si falta), Consumible (sí/no, 'no' si falta).
        categorias_validas: nombres de las categorías que existen en la base.
        hoja: nombre o número de la hoja (0 = la primera).

        Devuelve (validas, errores):
          validas: DataFrame con nombre_material, categoria, stock_total, en_reparacion,
                   es_consumible y fila (el número de fila en Excel, para avisar).
          errores: lista de textos "Fila N: ..." con TODO lo que falla en cada fila.
        Lanza ValueError si falta una columna obligatoria (el archivo entero está mal).
        """
        # dtype=object: cada celda llega tal cual. Si no, pandas convierte una columna
        # de enteros con un hueco a decimales y no se distinguiría 5 de 5.5.
        df = pd.read_excel(ruta, sheet_name=hoja, dtype=object)
        df = df.rename(columns=lambda c: self.ALIAS_COLUMNAS.get(str(c).strip().lower(), c))

        faltan = [visible for interno, visible in self.OBLIGATORIAS.items()
                  if interno not in df.columns]
        if faltan:
            raise ValueError(f"Faltan columnas obligatorias en el Excel: {', '.join(faltan)}")

        # Categorías sin distinguir mayúsculas: "cámaras" -> "Cámaras" (el nombre de la base).
        categorias = {c.lower(): c for c in categorias_validas}

        validas, errores = [], []
        primera_fila = {}  # nombre en minúsculas -> fila donde apareció, para los repetidos

        # enumerate(start=2): la fila 1 del Excel es la cabecera.
        for fila, registro in enumerate(df.to_dict("records"), start=2):
            if all(pd.isna(v) for v in registro.values()):
                continue  # fila totalmente vacía: se salta sin avisar

            fallos = []

            nombre = registro.get("nombre_material")
            nombre = "" if pd.isna(nombre) else str(nombre).strip()
            if not nombre:
                fallos.append("falta el nombre")
            elif len(nombre) > self.LARGO_MAXIMO_NOMBRE:
                fallos.append(f"el nombre tiene más de {self.LARGO_MAXIMO_NOMBRE} caracteres")
            elif nombre.lower() in primera_fila:
                fallos.append(f"'{nombre}' está repetido (ya aparece en la fila {primera_fila[nombre.lower()]})")
            else:
                primera_fila[nombre.lower()] = fila

            categoria = registro.get("categoria")
            categoria = "" if pd.isna(categoria) else str(categoria).strip()
            if not categoria:
                fallos.append("falta la categoría")
            elif categoria.lower() not in categorias:
                fallos.append(f"la categoría '{categoria}' no existe")
            else:
                categoria = categorias[categoria.lower()]

            stock = registro.get("stock_total")
            if pd.isna(stock):
                fallos.append("falta el stock")
                stock = None
            else:
                try:
                    stock = self._a_entero(stock)
                    if stock < 0:
                        fallos.append(f"el stock no puede ser negativo ({stock})")
                except ValueError:
                    fallos.append(f"el stock '{stock}' no es un número entero")
                    stock = None

            reparacion = registro.get("en_reparacion", 0)
            try:
                reparacion = 0 if pd.isna(reparacion) else self._a_entero(reparacion)
                if reparacion < 0:
                    fallos.append("las unidades en reparación no pueden ser negativas")
                # Solo se compara con un stock correcto: si el stock ya está mal, ese es el aviso.
                elif isinstance(stock, int) and stock >= 0 and reparacion > stock:
                    fallos.append(f"hay más en reparación ({reparacion}) que stock ({stock})")
            except ValueError:
                fallos.append(f"'en reparación' no es un número entero ({reparacion})")

            try:
                consumible = self._a_consumible(registro.get("es_consumible"))
            except ValueError:
                fallos.append(f"'es_consumible' debe ser 0 o 1 ({registro.get('es_consumible')})")

            if fallos:
                errores.append(f"Fila {fila}: " + "; ".join(fallos))
            else:
                validas.append({
                    "nombre_material": nombre, "categoria": categoria,
                    "stock_total": stock, "en_reparacion": reparacion,
                    "es_consumible": consumible, "fila": fila,
                })

        columnas = ["nombre_material", "categoria", "stock_total", "en_reparacion",
                    "es_consumible", "fila"]
        return pd.DataFrame(validas, columns=columnas), errores


if __name__ == "__main__":
    # Prueba rápida. Ejecutar desde la raíz del proyecto:
    #   python -m salidas.excel
    from contextlib import closing

    from datetime import timedelta

    from salidas.config import RAIZ, conectar
    from salidas.consultas import conflictos, lunes_de, material_mas_usado, sesiones_semana

    exportador = ExportadorExcel()
    with closing(conectar()) as con:
        datos = material_mas_usado(con, "2027-01-11", "2027-01-22", top=None)
        lunes = lunes_de("2027-01-11")
        sesiones = sesiones_semana(con, lunes)
        choques = conflictos(con, lunes, lunes + timedelta(days=6))

    destino = exportador.exportar_consulta(
        datos, RAIZ / "exportaciones" / "material_mas_usado", hoja="Material más usado"
    )
    print(f"Exportado en {destino}")
    destino = exportador.informe_semanal(
        sesiones, choques, RAIZ / "exportaciones" / f"informe_semana_{lunes}"
    )
    print(f"Informe semanal en {destino}")
