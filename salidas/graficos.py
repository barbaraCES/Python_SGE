"""Gráficos del bloque C con Seaborn.

GeneradorGraficos no sabe nada de Tkinter ni de la base de datos: cada método recibe
un Axes de matplotlib (ax) y un DataFrame ya consultado, y dibuja en ese ax.
Así se puede probar desde un script suelto y la interfaz (bloque B) solo tiene que
crear la Figure, pedirle el ax y meterla en la ventana con FigureCanvasTkAgg.
"""
import seaborn as sb


class GeneradorGraficos:
    """Dibuja cada consulta del bloque C en el Axes que se le pasa."""

    # Colores fijos para que "Demanda" y "Disponibles" se vean igual en todos los gráficos.
    COLORES_DEMANDA = {"Demanda pico": "#d1495b", "Disponibles": "#2e86ab"}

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
