"""Exportación a Excel del bloque C (pandas + openpyxl).

ExportadorExcel no sabe nada de Tkinter ni de la base: recibe DataFrames ya consultados
y una ruta. La interfaz (bloque B) solo tiene que pedir la ruta con un diálogo.
"""
from pathlib import Path

import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


class ExportadorExcel:
    """Convierte DataFrames en archivos .xlsx."""

    # --- Informe semanal --------------------------------------------------------------
    # Nombres legibles para las cabeceras (columna del DataFrame -> texto en el Excel).
    CABECERAS_SESIONES = {
        "id_sesion": "Sesión", "fecha_sesion": "Fecha", "hora_inicio_sesion": "Inicio",
        "hora_fin_sesion": "Fin", "espacio": "Espacio", "profesor": "Profesor",
        "titulacion": "Titulación", "modulo": "Módulo", "codigo": "Código",
        "practica": "Práctica", "estado": "Estado",
    }
    CABECERAS_CONFLICTOS = {
        "fecha_sesion": "Fecha", "id_sesion": "Sesión", "hora_inicio_sesion": "Inicio",
        "hora_fin_sesion": "Fin", "tipo": "Tipo", "recurso": "Recurso",
        "gravedad": "Gravedad", "pedidas": "Pedidas", "disponibles": "Disponibles",
        "falta": "Falta", "con_sesiones": "Choca con",
    }
    # Colores en hexadecimal RRGGBB (los mismos tonos que usa Excel en su formato condicional).
    RELLENO_ROJO = PatternFill(fill_type="solid", start_color="FFC7CE")
    LETRA_ROJA = Font(color="9C0006")
    RELLENO_AMBAR = PatternFill(fill_type="solid", start_color="FFEB9C")
    LETRA_AMBAR = Font(color="9C5700")
    RELLENO_CABECERA = PatternFill(fill_type="solid", start_color="305496")
    LETRA_CABECERA = Font(bold=True, color="FFFFFF")
    LETRA_CANCELADA = Font(italic=True, color="808080")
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
            hoja_excel = escritor.sheets[hoja]
            self._ajustar_anchos(hoja_excel)
            hoja_excel.freeze_panes = "A2"  # la cabecera se queda fija al bajar
        return ruta

    # --- Informe semanal --------------------------------------------------------------

    def _pintar_fila(self, hoja, fila, color, fuente=None):
        """Rellena de color todas las celdas de una fila de la hoja (fila 1 = cabecera)."""
        relleno, letra = {
            "rojo": (self.RELLENO_ROJO, self.LETRA_ROJA),
            "ambar": (self.RELLENO_AMBAR, self.LETRA_AMBAR),
        }[color]
        for celda in hoja[fila]:
            celda.fill = relleno
            celda.font = fuente or letra

    def _formatear_hoja(self, hoja, columnas_fecha=()):
        """Cabecera con fondo azul y letra blanca, fechas dd/mm/aaaa, anchos y cabecera fija."""
        for celda in hoja[1]:
            celda.fill = self.RELLENO_CABECERA
            celda.font = self.LETRA_CABECERA
        for numero in columnas_fecha:  # número de columna (1 = A)
            for (celda,) in hoja.iter_rows(min_row=2, min_col=numero, max_col=numero):
                celda.number_format = "DD/MM/YYYY"
        self._ajustar_anchos(hoja)
        hoja.freeze_panes = "A2"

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
        Colores: rojo si falta material o el espacio está ocupado dos veces;
        ámbar si el material va al límite. En la hoja de sesiones, cada sesión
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
                    self._pintar_fila(hoja, fila, color_sesion[id_sesion])
            self._formatear_hoja(hoja, columnas_fecha=[self._columna(self.CABECERAS_SESIONES, "fecha_sesion")])

            # --- Hoja Conflictos ---
            hoja = escritor.sheets["Conflictos"]
            if hoja_conflictos.empty:
                hoja["A2"] = "Sin conflictos esta semana"
            col_falta = self._columna(self.CABECERAS_CONFLICTOS, "falta")
            for fila, gravedad in enumerate(hoja_conflictos["gravedad"], start=2):
                self._pintar_fila(hoja, fila, self.COLOR_GRAVEDAD[gravedad])
                # El número que falta, además, en negrita: es lo que hay que resolver.
                if gravedad == "falta":
                    hoja.cell(row=fila, column=col_falta).font = Font(bold=True, color="9C0006")
            self._formatear_hoja(hoja, columnas_fecha=[self._columna(self.CABECERAS_CONFLICTOS, "fecha_sesion")])

        return ruta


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
