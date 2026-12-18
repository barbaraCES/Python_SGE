"""Gráficos del bloque C con Seaborn.

GeneradorGraficos no sabe nada de Tkinter ni de la base de datos: cada método recibe
un Axes de matplotlib (ax) y un DataFrame ya consultado, y dibuja en ese ax.
Así se puede probar desde un script suelto y la interfaz (bloque B) solo tiene que
crear la Figure, pedirle el ax y meterla en la ventana con FigureCanvasTkAgg.
"""
import seaborn as sb
from matplotlib.ticker import MaxNLocator


class GeneradorGraficos:
    """Dibuja cada consulta del bloque C en el Axes que se le pasa."""

    # Colores fijos para que "Demanda" y "Disponibles" se vean igual en todos los gráficos.
    COLORES_DEMANDA = {"Demanda pico": "#d1495b", "Disponibles": "#2e86ab"}
    # Colores del semáforo del mockup. Las canceladas no llegan (las quita la consulta).
    COLORES_ESTADO = {"confirmada": "#2a9d4b", "pendiente": "#f2a516", "borrador": "#9e9e9e"}
    FIN_DE_SEMANA = ("Sábado", "Domingo")

    def _sin_datos(self, ax, titulo):
        """Deja el ax con un aviso en vez de un gráfico vacío (o un error de Seaborn)."""
        ax.set_title(titulo)
        ax.text(0.5, 0.5, "No hay sesiones en este rango de fechas",
                ha="center", va="center", transform=ax.transAxes)
        ax.set_axis_off()

    def demanda_frente_stock(self, ax, df, titulo="Demanda pico frente a unidades disponibles"):
        """Barras agrupadas por categoría: demanda pico al lado de las unidades disponibles.

        df: el DataFrame de consultas.demanda_por_categoria()
            (columnas categoria, demanda, disponibles).
        """
        # barplot con hue necesita formato "largo": una fila por cada barra, con una
        # columna que diga a qué serie pertenece. melt() pasa de
        #   categoria | demanda | disponibles
        # a
        #   categoria | serie | unidades   (dos filas por categoría)
        largo = df.melt(
            id_vars="categoria",
            value_vars=["demanda", "disponibles"],
            var_name="serie",
            value_name="unidades",
        )
        largo["serie"] = largo["serie"].map({"demanda": "Demanda pico", "disponibles": "Disponibles"})

        sb.barplot(
            data=largo,
            x="categoria",
            y="unidades",
            hue="serie",
            palette=self.COLORES_DEMANDA,
            errorbar=None,  # cada barra es un solo valor: no hay intervalo que pintar
            ax=ax,
        )

        # Número encima de cada barra. ax.containers tiene un grupo de barras por serie.
        for barras in ax.containers:
            ax.bar_label(barras, fontsize=8)

        ax.set_title(titulo)
        ax.set_xlabel("Categoría")
        ax.set_ylabel("Unidades")
        ax.legend(title=None)
        ax.tick_params(axis="x", labelrotation=20)

    def sesiones_por_dia(self, ax, df, titulo="Sesiones por día de la semana"):
        """Countplot: cuántas sesiones hay cada día, separadas por estado.

        df: el DataFrame de consultas.sesiones_por_dia() (una fila por sesión,
            con 'dia' categórica ordenada de lunes a domingo y 'estado').
        """
        if df.empty:
            self._sin_datos(ax, titulo)
            return

        # Eje x: lunes a viernes siempre (aunque un día tenga 0 sesiones, se ve el hueco)
        # y sábado o domingo solo si hay alguna sesión ese día. El orden sale de las
        # categorías de la columna, que ya vienen de lunes a domingo.
        dias = [d for d in df["dia"].cat.categories
                if d not in self.FIN_DE_SEMANA or (df["dia"] == d).any()]
        # Solo los estados que aparecen, en el orden del semáforo.
        estados = [e for e in self.COLORES_ESTADO if (df["estado"] == e).any()]

        # countplot cuenta las filas: no hay que pasarle totales.
        sb.countplot(
            data=df,
            x="dia",
            hue="estado",
            order=dias,
            hue_order=estados,
            palette=self.COLORES_ESTADO,
            ax=ax,
        )

        # Número encima de cada barra, sin poner "0" en las combinaciones que no existen.
        for barras in ax.containers:
            etiquetas = [str(int(b.get_height())) if b.get_height() > 0 else "" for b in barras]
            ax.bar_label(barras, labels=etiquetas, fontsize=8)

        ax.set_title(titulo)
        ax.set_xlabel("Día")
        ax.set_ylabel("Número de sesiones")
        # Se cuentan sesiones: el eje y solo con números enteros (sin 0.5, 1.5...).
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        ax.legend(title="Estado")

    def material_mas_usado(self, ax, df, titulo="Material más usado"):
        """Barras horizontales: unidades pedidas de cada material, de más a menos.

        df: el DataFrame de consultas.material_mas_usado()
            (columnas material, categoria, unidades, sesiones), ya ordenado.
        Horizontal porque los nombres de material son largos y así se leen enteros.
        """
        if df.empty:
            self._sin_datos(ax, titulo)
            return

        sb.barplot(
            data=df,
            x="unidades",
            y="material",                  # con y categórica, las barras salen horizontales
            hue="categoria",               # color según la categoría del material
            order=df["material"],          # el orden de la consulta: el más usado arriba
            hue_order=df["categoria"].unique(),
            palette="Set2",
            dodge=False,                   # cada material tiene una sola categoría: sin esto
                                           # seaborn podría estrechar y desplazar las barras
            errorbar=None,
            ax=ax,
        )

        # Unidades al final de cada barra (padding = separación en puntos).
        for barras in ax.containers:
            ax.bar_label(barras, padding=3, fontsize=8)
        ax.margins(x=0.1)  # un poco de hueco a la derecha para que quepan los números

        ax.set_title(titulo)
        ax.set_xlabel("Unidades pedidas")
        ax.set_ylabel(None)  # los nombres de material ya se explican solos
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))  # unidades: sin 2.5, 7.5...
        ax.legend(title="Categoría", loc="lower right")


if __name__ == "__main__":
    # Ventana de prueba. Ejecutar desde la raíz del proyecto:
    #   python -m salidas.graficos
    import tkinter as tk
    from contextlib import closing

    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure

    from salidas.config import conectar
    from salidas.consultas import demanda_por_categoria

    with closing(conectar()) as con:
        datos = demanda_por_categoria(con, "2027-01-11", "2027-01-22")

    ventana = tk.Tk()
    ventana.title("Prueba de gráficos - bloque C")

    # Figure de matplotlib, no plt.figure(): pyplot guarda las figuras en un estado
    # global y puede abrir sus propias ventanas. Aquí la ventana es la de Tkinter.
    figura = Figure(figsize=(8, 5), dpi=100)
    ax = figura.add_subplot()
    GeneradorGraficos().demanda_frente_stock(ax, datos)
    figura.tight_layout()

    # FigureCanvasTkAgg convierte la Figure en un widget de Tkinter.
    lienzo = FigureCanvasTkAgg(figura, master=ventana)
    lienzo.draw()
    lienzo.get_tk_widget().pack(fill="both", expand=True)

    ventana.mainloop()
