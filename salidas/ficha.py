"""Ficha PDF de una sesión con fpdf2 y la identidad visual del CES.

Es una ficha informativa para Dorleta, no un justificante: sin firmas, sin casillas
y sin líneas entre secciones (solo las de la tabla de material). La jerarquía se marca
con el tamaño y el peso del texto; el color solo da información (estado, avisos).

GeneradorFicha no sabe nada de Tkinter. Separa dos trabajos:
    datos()   lee la base (consultas.ficha_sesion y consultas.solapes_espacio)
    dibujar() hace el PDF con esos datos
generar() hace los dos seguidos y devuelve la ruta del PDF.

Disposición de la hoja (A4 vertical), la misma que las hojas en papel:
    [logo]                                   FICHA DE PRÁCTICA
                       ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    HORARIO / ESPACIO / PROFESOR / GRUPO               04/12/2026
                                                          Viernes
    TITULACIÓN / MÓDULO
    CÓDIGO
    Nombre de la práctica
    ● Estado
    | Aviso de espacio ocupado (solo si lo hay)
    MATERIAL                    CANT.  NOTA
    CATEGORÍA
    Material                       4   nota
"""
import logging
from datetime import date
from pathlib import Path

import pandas as pd
from fpdf import FPDF

from salidas import estilo
from salidas.consultas import ficha_sesion, solapes_espacio

# fontTools (la usa fpdf2 para leer las TTF) avisa de un detalle interno de Fira Sans
# ("fsSelection bits 7, 8 and 9..."). No es un error: se silencia para no ensuciar
# la consola.
logging.getLogger("fontTools").setLevel(logging.ERROR)

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


class FichaPDF(FPDF):
    """FPDF con la cabecera y el pie del CES.

    header() y footer() los llama fpdf2 solo en cada página nueva: por eso hay que
    heredar de FPDF (es la forma que tiene fpdf2 de personalizarlos).
    """

    MARGEN = 18  # mm

    # Peso de la fuente -> (familia, estilo) cuando NO hay Fira Sans: Helvetica solo
    # tiene normal y negrita, así que medium se queda en normal y semibold en negrita.
    HELVETICA = {"regular": ("Helvetica", ""), "medium": ("Helvetica", ""),
                 "semibold": ("Helvetica", "B"), "bold": ("Helvetica", "B")}

    # Si no hay Fira, Helvetica solo escribe latin-1: estos se cambian por su equivalente.
    SUSTITUCIONES = {"–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"',
                     "…": "...", "€": "EUR", "•": "-"}

    def __init__(self, id_sesion):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.id_sesion = id_sesion
        self.set_margins(self.MARGEN, self.MARGEN, self.MARGEN)
        self.set_auto_page_break(True, margin=22)
        # "~" es el hueco del total de páginas; fpdf2 lo cambia al final por el número.
        # De un carácter para que no descuadre el texto alineado a la derecha.
        self.alias_nb_pages("~")

        # Fira Sans si está en assets/fonts; si no, Helvetica. Nunca falla por la fuente.
        self.unicode = estilo.hay_fuentes()
        if self.unicode:
            # Cada peso se registra como una familia propia: "Fira-regular", "Fira-bold"...
            for peso, ruta in estilo.FUENTES_FIRA.items():
                self.add_font(f"Fira-{peso}", "", ruta)

    # --- Utilidades de texto ------------------------------------------------------
    def fuente(self, peso, tam, color):
        """Pone fuente, tamaño y color de una vez. peso: regular, medium, semibold, bold."""
        if self.unicode:
            self.set_font(f"Fira-{peso}", "", tam)
        else:
            self.set_font(*self.HELVETICA[peso], tam)
        self.set_text_color(*estilo.rgb(color))

    def texto(self, valor, vacio=""):
        """Convierte cualquier valor en texto que la fuente pueda escribir.

        None o NaN (nota vacía en pandas) -> vacio. Con Helvetica, lo que no existe en
        latin-1 se sustituye o sale como "?" en vez de dar error.
        """
        if valor is None or pd.isna(valor) or str(valor).strip() == "":
            texto = vacio
        else:
            texto = str(valor)
        if not self.unicode:
            for malo, bueno in self.SUSTITUCIONES.items():
                texto = texto.replace(malo, bueno)
            texto = texto.encode("latin-1", errors="replace").decode("latin-1")
        return texto

    # --- Cabecera y pie (se repiten en cada página) -----------------------------
    def header(self):
        y = 12
        self._logo(self.MARGEN, y)

        self.set_xy(self.MARGEN, y + 1)
        self.fuente("semibold", 8, estilo.AZUL_CES)
        self.set_char_spacing(1.2)  # versalitas espaciadas: título pequeño pero legible
        self.cell(0, 4, "FICHA DE PRÁCTICA", align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_char_spacing(0)
        self.fuente("regular", 8, estilo.GRIS)
        self.cell(0, 4.5, self.texto("Control de material · Prácticas de clase"), align="R")

        # Barra pizarra: el mismo recurso que la cabecera de los documentos del CES.
        self.set_fill_color(*estilo.rgb(estilo.AZUL_PIZARRA))
        self.rect(self.MARGEN + 42, y + 13.5, self.epw - 42, 1.1, style="F")
        self.set_y(y + 22)

    def _logo(self, x, y):
        """Logo del CES; si no está (o no se puede leer), un hueco marcado."""
        if estilo.hay_logo():
            try:
                self.image(str(estilo.RUTA_LOGO), x=x, y=y, h=11)
                return
            except Exception:  # imagen dañada: mejor el hueco que no generar la ficha
                pass
        self.set_draw_color(*estilo.rgb(estilo.LINEA))
        self.set_line_width(0.2)
        self.set_dash_pattern(dash=1, gap=1)
        self.rect(x, y, 30, 11)
        self.set_dash_pattern()  # sin argumentos: vuelve a línea continua
        self.set_xy(x, y + 3.5)
        self.fuente("regular", 7, estilo.GRIS)
        self.cell(30, 4, "logo CES", align="C")

    def footer(self):
        self.set_y(-14)
        self.fuente("regular", 7.5, estilo.GRIS)
        hoy = date.today().strftime("%d/%m/%Y")
        self.cell(0, 4, self.texto(f"Sesión nº {self.id_sesion} · Generada el {hoy}"))
        self.set_x(self.MARGEN)
        self.cell(0, 4, f"Página {self.page_no()} de ~", align="R")


class GeneradorFicha:
    """Genera la ficha PDF de una sesión."""

    ANCHO_ETIQUETA = 24   # mm de la columna de etiquetas (HORARIO, ESPACIO...)
    ANCHO_FECHA = 62      # mm que se reservan a la derecha para la fecha
    COLUMNAS = {"Material": 78, "Cant.": 16}  # la nota se queda el resto
    HUECO_NOTA = 4        # mm entre la cantidad y la nota

    # --- 1. Datos -------------------------------------------------------------------
    def datos(self, con, id_sesion):
        """Lee de la base todo lo que sale en la ficha.

        Devuelve (cabecera, material, solapes). Lanza ValueError si la sesión no existe.
        """
        cabecera, material = ficha_sesion(con, id_sesion)
        solapes = solapes_espacio(con, id_sesion)
        return cabecera, material, solapes

    # --- 2. Dibujo ------------------------------------------------------------------
    def dibujar(self, cabecera, material, solapes, ruta):
        """Crea el PDF con los datos ya leídos y devuelve la ruta final (Path)."""
        ruta = Path(ruta)
        if ruta.suffix.lower() != ".pdf":
            ruta = ruta.with_name(ruta.name + ".pdf")
        ruta.parent.mkdir(parents=True, exist_ok=True)

        pdf = FichaPDF(int(cabecera["id_sesion"]))
        pdf.set_title(f"Ficha sesión {cabecera['id_sesion']}")
        pdf.add_page()

        self._bloque_sesion(pdf, cabecera)
        self._bloque_practica(pdf, cabecera)
        self._aviso_solapes(pdf, cabecera, solapes)
        self._tabla_material(pdf, material)

        pdf.output(str(ruta))
        return ruta

    def generar(self, con, id_sesion, ruta):
        """Lee los datos de la sesión, dibuja la ficha y devuelve la ruta del PDF."""
        cabecera, material, solapes = self.datos(con, id_sesion)
        return self.dibujar(cabecera, material, solapes, ruta)

    # --- Piezas del dibujo ------------------------------------------------------------
    def _etiqueta_valor(self, pdf, etiqueta, valor, ancho_valor):
        """ETIQUETA en gris pequeño y el valor al lado. El valor puede ocupar varias
        líneas (multi_cell): una titulación larga no se sale de la hoja."""
        pdf.set_x(pdf.l_margin)
        pdf.fuente("medium", 8, estilo.GRIS)
        pdf.cell(self.ANCHO_ETIQUETA, 6, etiqueta.upper())
        pdf.fuente("regular", 10.5, estilo.TINTA)
        pdf.multi_cell(ancho_valor, 6, pdf.texto(valor, "—"),
                       new_x="LMARGIN", new_y="NEXT")

    def _bloque_sesion(self, pdf, cab):
        """Horario, espacio, profesor y grupo a la izquierda; fecha y día a la derecha."""
        # El valor de la izquierda no puede invadir la columna de la fecha.
        ancho_valor = pdf.epw - self.ANCHO_ETIQUETA - self.ANCHO_FECHA
        y_bloque = pdf.get_y()

        self._etiqueta_valor(pdf, "Horario",
                             f"{cab['hora_inicio_sesion']} – {cab['hora_fin_sesion']}", ancho_valor)
        self._etiqueta_valor(pdf, "Espacio", cab["espacio"], ancho_valor)
        self._etiqueta_valor(pdf, "Profesor", cab["profesor"], ancho_valor)
        # Los equipos solo si son más de uno: las cantidades de la tabla ya vienen
        # multiplicadas, y así Dorleta sabe por qué piden tanto.
        grupo = f"{cab['grupo']} · {cab['turno']}"
        if int(cab["num_equipos"]) > 1:
            grupo += f" · {int(cab['num_equipos'])} equipos"
        self._etiqueta_valor(pdf, "Grupo", grupo, ancho_valor)
        y_fin_izquierda = pdf.get_y()

        # set_xy vuelve arriba sin tocar lo ya escrito.
        fecha = date.fromisoformat(cab["fecha_sesion"])
        pdf.set_xy(pdf.l_margin, y_bloque - 1)
        pdf.fuente("bold", 24, estilo.AZUL_CES)
        pdf.cell(pdf.epw, 11, fecha.strftime("%d/%m/%Y"), align="R",
                 new_x="LMARGIN", new_y="NEXT")
        pdf.fuente("regular", 10.5, estilo.GRIS)
        pdf.cell(pdf.epw, 5, pdf.texto(DIAS[fecha.weekday()]), align="R")

        # Se sigue por debajo de la columna más alta (la de la izquierda).
        pdf.set_y(max(y_fin_izquierda, y_bloque + 16) + 8)

    def _bloque_practica(self, pdf, cab):
        """Titulación, módulo, código, nombre de la práctica y estado."""
        # Sin módulo (la hoja solo indica el área) se dice; la titulación sale del grupo.
        self._etiqueta_valor(pdf, "Titulación", pdf.texto(cab["titulacion"], "Sin titulación"),
                             pdf.epw - self.ANCHO_ETIQUETA)
        self._etiqueta_valor(pdf, "Módulo", pdf.texto(cab["modulo"], "Sin módulo"),
                             pdf.epw - self.ANCHO_ETIQUETA)
        pdf.ln(5)

        pdf.fuente("semibold", 9, estilo.AZUL_CES)
        pdf.set_char_spacing(0.8)
        pdf.cell(0, 5, pdf.texto(cab["codigo"]), new_x="LMARGIN", new_y="NEXT")
        pdf.set_char_spacing(0)
        # Jerarquía con tamaño y peso: el nombre es lo más grande después de la fecha.
        pdf.fuente("bold", 17, estilo.TINTA)
        pdf.multi_cell(pdf.epw, 8, pdf.texto(cab["practica"], "Práctica sin nombre"),
                       new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1.5)

        # Estado: un punto de color y el texto, sin "pastilla" rellena.
        estado = cab["estado"]
        color = estilo.COLOR_ESTADO.get(estado, estilo.GRIS)
        y = pdf.get_y()
        pdf.set_fill_color(*estilo.rgb(color))
        pdf.ellipse(pdf.l_margin, y + 1.6, 2.4, 2.4, style="F")
        pdf.set_x(pdf.l_margin + 4)
        pdf.fuente("medium", 9.5, color)
        pdf.cell(0, 5.5, estilo.TEXTO_ESTADO.get(estado, pdf.texto(estado)),
                 new_x="LMARGIN", new_y="NEXT")

    def _aviso_solapes(self, pdf, cab, solapes):
        """Aviso de espacio ocupado, solo si otra sesión coincide en espacio y hora."""
        if solapes.empty:
            pdf.ln(7)
            return
        otras = "; ".join(
            f"{fila.codigo} ({fila.hora_inicio_sesion}–{fila.hora_fin_sesion})"
            for fila in solapes.itertuples(index=False)
        )
        color = estilo.COLOR_ESTADO["pendiente"]  # ámbar: hay que decidir algo
        pdf.ln(3)
        y = pdf.get_y()
        x_texto = pdf.l_margin + 4
        pdf.set_xy(x_texto, y + 0.3)
        pdf.fuente("semibold", 8.5, color)
        pdf.cell(0, 4.5, "ESPACIO OCUPADO EN ESA FRANJA", new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(x_texto)
        pdf.fuente("regular", 9.5, estilo.TINTA)
        pdf.multi_cell(pdf.epw - 4, 5,
                       pdf.texto(f"{cab['espacio']} coincide con {otras}. Se decide en la reunión."),
                       new_x="LMARGIN", new_y="NEXT")
        # La barra se dibuja al final para que mida lo mismo que el texto (1 o más líneas).
        pdf.set_fill_color(*estilo.rgb(color))
        pdf.rect(pdf.l_margin, y, 1, pdf.get_y() - y, style="F")
        pdf.ln(7)

    def _cabecera_tabla(self, pdf):
        """Títulos de la tabla con una línea azul debajo (sin relleno)."""
        pdf.fuente("semibold", 8, estilo.AZUL_CES)
        pdf.set_char_spacing(0.6)
        pdf.cell(self.COLUMNAS["Material"], 6, "MATERIAL")
        pdf.cell(self.COLUMNAS["Cant."], 6, "CANT.", align="R")
        pdf.cell(self.HUECO_NOTA, 6, "")  # mismo hueco que en las filas
        pdf.cell(0, 6, "NOTA", new_x="LMARGIN", new_y="NEXT")
        pdf.set_char_spacing(0)
        pdf.set_draw_color(*estilo.rgb(estilo.AZUL_CES))
        pdf.set_line_width(0.5)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + pdf.epw, pdf.get_y())

    def _titulo_categoria(self, pdf, categoria, sigue=False):
        """Nombre de la categoría en azul pizarra, sin caja. sigue=True en una página
        nueva a mitad de categoría."""
        pdf.ln(3)
        pdf.fuente("semibold", 8, estilo.AZUL_PIZARRA)
        pdf.set_char_spacing(0.8)
        titulo = pdf.texto(categoria).upper() + (" (sigue)" if sigue else "")
        pdf.cell(0, 6, titulo, new_x="LMARGIN", new_y="NEXT")
        pdf.set_char_spacing(0)

    def _tabla_material(self, pdf, material):
        """Material agrupado por categoría. Se dibuja a mano (no con pdf.table) para
        poder poner la categoría como título sin caja y la nota en gris pequeño."""
        self._cabecera_tabla(pdf)
        if material.empty:
            pdf.ln(3)
            pdf.fuente("regular", 10, estilo.GRIS)
            pdf.cell(0, 7, "Esta sesión no tiene material asignado.")
            return

        ancho_nota = pdf.epw - self.COLUMNAS["Material"] - self.COLUMNAS["Cant."] - self.HUECO_NOTA
        x_nota = pdf.l_margin + self.COLUMNAS["Material"] + self.COLUMNAS["Cant."] + self.HUECO_NOTA

        # groupby(sort=False): respeta el orden de la consulta (por id de categoría).
        for categoria, grupo in material.groupby("categoria", sort=False):
            # Si no cabe el título de la categoría y al menos una fila, página nueva:
            # así una categoría nunca se queda sola al final de una hoja.
            if pdf.get_y() + 9 + 7.5 > pdf.page_break_trigger:
                pdf.add_page()
                self._cabecera_tabla(pdf)
            self._titulo_categoria(pdf, categoria)

            for item in grupo.itertuples(index=False):
                nota = pdf.texto(item.nota)
                # La nota puede ocupar varias líneas: se mide antes (dry_run) para saber
                # la altura de la fila y alinear material y cantidad con ella.
                pdf.fuente("regular", 8.5, estilo.GRIS)
                lineas = pdf.multi_cell(ancho_nota, 4.2, nota, dry_run=True, output="LINES")
                alto = max(7.5, 4.2 * len(lineas) + 3.3)
                # La fila no se parte entre dos páginas. En la nueva se repiten los títulos
                # de la tabla y el de la categoría, para que no queden filas sin categoría.
                if pdf.get_y() + alto > pdf.page_break_trigger:
                    pdf.add_page()
                    self._cabecera_tabla(pdf)
                    self._titulo_categoria(pdf, categoria, sigue=True)
                y = pdf.get_y()

                pdf.set_xy(pdf.l_margin, y)
                pdf.fuente("regular", 10, estilo.TINTA)
                pdf.cell(self.COLUMNAS["Material"], alto, pdf.texto(item.material))
                pdf.fuente("medium", 10, estilo.TINTA)
                pdf.cell(self.COLUMNAS["Cant."], alto, str(int(item.cantidad)), align="R")
                pdf.set_xy(x_nota, y + 1.65)
                pdf.fuente("regular", 8.5, estilo.GRIS)
                pdf.multi_cell(ancho_nota, 4.2, nota)

                # Línea fina bajo cada fila: las únicas líneas de la ficha son las de la tabla.
                pdf.set_y(y + alto)
                pdf.set_draw_color(*estilo.rgb(estilo.LINEA))
                pdf.set_line_width(0.2)
                pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + pdf.epw, pdf.get_y())


if __name__ == "__main__":
    # Prueba rápida. Ejecutar desde la raíz del proyecto:
    #   python -m salidas.ficha 7
    import sys
    from contextlib import closing

    from salidas.config import RAIZ, conectar

    id_sesion = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    with closing(conectar()) as con:
        destino = GeneradorFicha().generar(
            con, id_sesion, RAIZ / "exportaciones" / f"ficha_sesion_{id_sesion}")
    print(f"Ficha en {destino}")
