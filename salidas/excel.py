"""Exportación a Excel del bloque C (pandas + openpyxl).

ExportadorExcel no sabe nada de Tkinter ni de la base: recibe DataFrames ya consultados
y una ruta. La interfaz (bloque B) solo tiene que pedir la ruta con un diálogo.
"""
from pathlib import Path

import pandas as pd
from openpyxl.utils import get_column_letter


class ExportadorExcel:
    """Convierte DataFrames en archivos .xlsx."""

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


if __name__ == "__main__":
    # Prueba rápida. Ejecutar desde la raíz del proyecto:
    #   python -m salidas.excel
    from contextlib import closing

    from salidas.config import RAIZ, conectar
    from salidas.consultas import material_mas_usado

    with closing(conectar()) as con:
        datos = material_mas_usado(con, "2027-01-11", "2027-01-22", top=None)

    destino = ExportadorExcel().exportar_consulta(
        datos, RAIZ / "exportaciones" / "material_mas_usado", hoja="Material más usado"
    )
    print(f"Exportado en {destino}")
