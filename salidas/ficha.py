"""Ficha PDF de una sesión con fpdf2, con el diseño de las hojas actuales.

GeneradorFicha no sabe nada de Tkinter ni de la base: recibe los datos ya consultados
(consultas.ficha_sesion) y una ruta. La vista semanal (bloque B) lo llama con un botón.

Diseño de la hoja (A4 vertical):
    Horario / Espacio / Profesor ................................ Fecha
                                                                  Día
    ------------------------------------------------------------------
    Titulación / Módulo
    CÓDIGO · Nombre de la práctica                (Estado, si no es confirmada)
    Material
    | Material | Cantidad | Nota |   agrupado por categoría
"""
from datetime import date
from pathlib import Path

import pandas as pd
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from fpdf.fonts import FontFace


class GeneradorFicha:
    """Genera la ficha PDF de una sesión."""

    # Helvetica es una de las fuentes que trae fpdf2 de serie: solo admite latin-1
    # (español sí: á, ñ, ü, ¿, ·). Lo que no cabe se cambia por algo equivalente;
    # lo que no tiene equivalente sale como "?". Así nunca falla al generar.
    # Para admitir cualquier carácter habría que añadir una fuente TTF y meterla en el ZIP.
    SUSTITUCIONES = {
        "–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"',
        "…": "...", "€": "EUR", "•": "-",
    }
    DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]

    # Colores en RGB (0-255).
    AZUL_CABECERA = (48, 84, 150)
    GRIS_CATEGORIA = (225, 225, 225)
    GRIS_TEXTO = (110, 110, 110)
    COLOR_ESTADO = {"pendiente": (156, 87, 0), "borrador": (110, 110, 110),
                    "cancelada": (156, 0, 6)}

    MARGEN = 15  # mm

    def _texto(self, valor):
        """Convierte un valor en texto que Helvetica puede escribir (latin-1)."""
        if valor is None or pd.isna(valor):  # nota vacía (NaN) -> ""
            return ""
        texto = str(valor)
        for malo, bueno in self.SUSTITUCIONES.items():
            texto = texto.replace(malo, bueno)
        # errors="replace": lo que no existe en latin-1 pasa a "?" en vez de dar error.
        return texto.encode("latin-1", errors="replace").decode("latin-1")

    def _dato(self, pdf, etiqueta, valor, ancho_etiqueta=25, ancho_valor=95):
        """Una línea "Etiqueta: valor" con la etiqueta en negrita y salto de línea."""
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(ancho_etiqueta, 7, f"{etiqueta}:")
        pdf.set_font("Helvetica", "", 11)
        # new_x/new_y: después de esta celda, volver al margen izquierdo en la línea siguiente.
        pdf.cell(ancho_valor, 7, self._texto(valor), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def generar(self, cabecera, material, ruta):
        """Crea el PDF y devuelve la ruta final (Path).

        cabecera, material: lo que devuelve consultas.ficha_sesion().
        Añade .pdf a la ruta si falta y crea la carpeta de destino.
        """
        ruta = Path(ruta)
        if ruta.suffix.lower() != ".pdf":
            ruta = ruta.with_name(ruta.name + ".pdf")
        ruta.parent.mkdir(parents=True, exist_ok=True)

        pdf = FPDF(orientation="P", unit="mm", format="A4")
        pdf.set_margins(self.MARGEN, self.MARGEN, self.MARGEN)
        pdf.set_auto_page_break(auto=True, margin=self.MARGEN)  # si no cabe, página nueva
        pdf.set_title(self._texto(f"Ficha sesión {cabecera['id_sesion']}"))
        pdf.add_page()
        izquierda = pdf.l_margin
        ancho = pdf.epw  # ancho útil: 210 mm - márgenes = 180 mm

        # --- Arriba a la izquierda: horario, espacio, profesor y grupo -----------------
        y_inicio = pdf.get_y()
        self._dato(pdf, "Horario",
                   f"{cabecera['hora_inicio_sesion']} - {cabecera['hora_fin_sesion']}")
        self._dato(pdf, "Espacio", cabecera["espacio"])
        self._dato(pdf, "Profesor", cabecera["profesor"])
        # Grupo y turno; los equipos solo si son más de uno (las cantidades de la
        # tabla ya vienen multiplicadas por num_equipos).
        grupo = f"{cabecera['grupo']} ({cabecera['turno']})"
        equipos = int(cabecera["num_equipos"])
        if equipos > 1:
            grupo += f" · {equipos} equipos"
        self._dato(pdf, "Grupo", grupo)
        y_fin_izquierda = pdf.get_y()

        # --- Arriba a la derecha: fecha y día --------------------------------------------
        # set_xy vuelve arriba, a la columna de la derecha, sin tocar lo ya escrito.
        fecha = date.fromisoformat(cabecera["fecha_sesion"])
        pdf.set_xy(izquierda + 120, y_inicio)
        pdf.set_font("Helvetica", "B", 16)
        pdf.cell(60, 9, fecha.strftime("%d/%m/%Y"), align="R")
        pdf.set_xy(izquierda + 120, y_inicio + 9)
        pdf.set_font("Helvetica", "", 11)
        pdf.cell(60, 6, self._texto(self.DIAS[fecha.weekday()]), align="R")

        # Línea separadora por debajo de la columna más alta.
        pdf.set_y(y_fin_izquierda + 3)
        pdf.line(izquierda, pdf.get_y(), izquierda + ancho, pdf.get_y())
        pdf.ln(4)

        # --- Titulación, módulo y práctica ---------------------------------------------
        # Una plantilla puede no tener módulo (y entonces tampoco titulación): en vez de
        # dejar el hueco vacío se dice explícitamente.
        self._dato(pdf, "Titulación", self._texto(cabecera["titulacion"]) or "Sin titulación",
                   ancho_valor=ancho - 25)
        self._dato(pdf, "Módulo", self._texto(cabecera["modulo"]) or "Sin módulo",
                   ancho_valor=ancho - 25)
        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 15)
        # El nombre de la plantilla admite NULL: entonces el título es solo el código
        # (con un f-string directo saldría "SON 02 · None").
        practica = self._texto(cabecera["practica"])
        titulo = f"{cabecera['codigo']} · {practica}" if practica else cabecera["codigo"]
        pdf.cell(0, 9, self._texto(titulo), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        # El estado solo se muestra si no está confirmada: es lo que hay que vigilar.
        estado = cabecera["estado"]
        if estado != "confirmada":
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(*self.COLOR_ESTADO.get(estado, self.GRIS_TEXTO))
            pdf.cell(0, 6, self._texto(f"Estado: {estado}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_text_color(0, 0, 0)
        pdf.ln(4)

        # --- Material agrupado por categoría -------------------------------------------
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 8, "Material", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 11)

        if material.empty:
            pdf.cell(0, 7, "Esta sesión no tiene material asignado.",
                     new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        else:
            estilo_cabecera = FontFace(emphasis="BOLD", color=(255, 255, 255),
                                       fill_color=self.AZUL_CABECERA)
            estilo_categoria = FontFace(emphasis="BOLD", fill_color=self.GRIS_CATEGORIA)
            # pdf.table(): tabla de fpdf2. col_widths son proporciones (100:25:55 de 180 mm).
            # La primera fila es la cabecera; repeat_headings la repite si salta de página.
            with pdf.table(col_widths=(100, 25, 55), text_align=("LEFT", "CENTER", "LEFT"),
                           line_height=7, headings_style=estilo_cabecera,
                           repeat_headings=1) as tabla:
                fila = tabla.row()
                for titulo in ("Material", "Cantidad", "Nota"):
                    fila.cell(titulo)
                # groupby(sort=False): respeta el orden de la consulta (por id de categoría);
                # con sort=True ordenaría por nombre y "Ópticas" acabaría la última.
                for categoria, grupo in material.groupby("categoria", sort=False):
                    fila = tabla.row()
                    # colspan=3: la fila de la categoría ocupa las tres columnas.
                    fila.cell(self._texto(categoria), colspan=3, style=estilo_categoria)
                    for item in grupo.itertuples(index=False):
                        fila = tabla.row()
                        fila.cell(self._texto(item.material))
                        fila.cell(str(int(item.cantidad)))
                        fila.cell(self._texto(item.nota))

        # --- Pie: de dónde sale la hoja ------------------------------------------------
        pdf.ln(6)
        pdf.set_font("Helvetica", "I", 9)
        pdf.set_text_color(*self.GRIS_TEXTO)
        pdf.cell(0, 5, f"Sesión nº {cabecera['id_sesion']} · Generada el "
                       f"{date.today().strftime('%d/%m/%Y')}")
        pdf.set_text_color(0, 0, 0)

        pdf.output(str(ruta))
        return ruta


if __name__ == "__main__":
    # Prueba rápida. Ejecutar desde la raíz del proyecto:
    #   python -m salidas.ficha
    from contextlib import closing

    from salidas.config import RAIZ, conectar
    from salidas.consultas import ficha_sesion

    with closing(conectar()) as con:
        cabecera, material = ficha_sesion(con, 2)
    destino = GeneradorFicha().generar(cabecera, material, RAIZ / "exportaciones" / "ficha_sesion_2")
    print(f"Ficha en {destino}")
