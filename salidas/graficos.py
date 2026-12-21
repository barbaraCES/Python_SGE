"""Gráficos del bloque C con Seaborn.

GeneradorGraficos no sabe nada de Tkinter ni de la base de datos: cada método recibe
un Axes de matplotlib (ax) y un DataFrame ya consultado, y dibuja en ese ax.
Así se puede probar desde un script suelto y la interfaz (bloque B) solo tiene que
crear la Figure, pedirle el ax y meterla en la ventana con FigureCanvasTkAgg.
"""
from pathlib import Path

import seaborn as sb
from matplotlib.ticker import MaxNLocator

from salidas import estilo

# Tema del CES (Fira Sans, títulos a la izquierda, rejilla ligera). Se aplica al
# IMPORTAR este módulo y no al crear GeneradorGraficos: matplotlib fija la letra de
# los ejes al crear la figura, y la interfaz puede crear la Figure antes que el
# generador. Los import van siempre al principio, antes de crear cualquier figura.
FUENTE = estilo.aplicar_tema_graficos()


class GeneradorGraficos:
    """Dibuja cada consulta del bloque C en el Axes que se le pasa."""

    # Colores fijos (de estilo.py) para que "Demanda" y "Disponibles" se vean igual en
    # todos los gráficos: la demanda en el azul fuerte, lo disponible en el pizarra.
    COLORES_DEMANDA = {"Demanda pico": estilo.AZUL_CES, "Disponibles": estilo.AZUL_PIZARRA}
    # Los mismos colores de estado que la ficha PDF. Las canceladas no llegan (las
    # quita la consulta). El orden del diccionario es el orden de la leyenda.
    COLORES_ESTADO = {e: estilo.COLOR_ESTADO[e] for e in ("confirmada", "pendiente", "borrador")}
    FIN_DE_SEMANA = ("Sábado", "Domingo")

    # Tipos de gráfico que puede elegir el usuario para ver la distribución.
    # Diccionario nombre -> función de Seaborn: añadir un tipo es añadir una línea,
    # sin cadenas de if/elif. Las tres funciones aceptan los mismos argumentos básicos.
    TIPOS_DISTRIBUCION = {
        "boxplot": sb.boxplot,
        "violinplot": sb.violinplot,
        "stripplot": sb.stripplot,
    }
    # Opciones propias de cada tipo:
    #   violinplot cut=0: no alarga el violín más allá del mínimo y el máximo reales
    #                     (si no, saldrían "unidades" negativas).
    #   stripplot jitter: separa un poco los puntos en horizontal para que no se tapen.
    #   saturation=1: colores exactos de estilo.py (stripplot no la admite ni la necesita).
    OPCIONES_DISTRIBUCION = {
        "boxplot": {"saturation": 1},
        "violinplot": {"cut": 0, "saturation": 1},
        "stripplot": {"jitter": 0.25, "size": 6},
    }

    @staticmethod
    def _colores(paleta, n):
        """Lista de n colores: la paleta del CES o una paleta de Seaborn por su nombre."""
        if paleta == estilo.PALETA_CES:
            return estilo.paleta_ces(n)
        return sb.color_palette(paleta, n)

    def _sin_datos(self, ax, titulo):
        """Deja el ax con un aviso en vez de un gráfico vacío (o un error de Seaborn)."""
        ax.set_title(titulo)
        ax.text(0.5, 0.5, "No hay sesiones en este rango de fechas", color=estilo.GRIS,
                ha="center", va="center", transform=ax.transAxes)
        ax.set_axis_off()

    @staticmethod
    def guardar_png(figura, ruta):
        """Guarda la figura como imagen PNG y devuelve la ruta final (Path).

        Método estático: no usa nada del objeto (self), solo la figura que recibe.
        - Si la ruta no acaba en .png, se le añade (sin quitar lo que ya tenga:
          'informe.v2' pasa a 'informe.v2.png', no a 'informe.png').
        - Crea la carpeta de destino si no existe.
        - dpi=150: más resolución que la pantalla (100), para imprimir o meter en un documento.
        - bbox_inches="tight": recorta el borde blanco sin cortar títulos ni etiquetas.
        """
        ruta = Path(ruta)
        if ruta.suffix.lower() != ".png":
            ruta = ruta.with_name(ruta.name + ".png")
        ruta.parent.mkdir(parents=True, exist_ok=True)
        figura.savefig(ruta, dpi=150, bbox_inches="tight")
        return ruta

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
            saturation=1,   # colores exactos de estilo.py (por defecto Seaborn los apaga un 25 %)
            errorbar=None,  # cada barra es un solo valor: no hay intervalo que pintar
            ax=ax,
        )

        # Número encima de cada barra. ax.containers tiene un grupo de barras por serie.
        for barras in ax.containers:
            ax.bar_label(barras, fontsize=8)

        ax.set_title(titulo)
        ax.set_xlabel("Categoría")
        ax.set_ylabel("Unidades")
        ax.grid(axis="y")  # rejilla solo en el eje de los valores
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
            saturation=1,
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
        ax.grid(axis="y")
        ax.legend(title="Estado")

    def material_mas_usado(self, ax, df, titulo="Material más usado", paleta=estilo.PALETA_CES):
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
            palette=self._colores(paleta, df["categoria"].nunique()),
            saturation=1,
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
        ax.grid(axis="x")  # barras horizontales: los valores van en el eje x
        ax.legend(title="Categoría", loc="lower right")

    def unidades_por_sesion(self, ax, df, tipo="boxplot",
                            titulo="Unidades pedidas por sesión y categoría",
                            paleta=estilo.PALETA_CES):
        """Distribución de las unidades que pide cada sesión, por categoría.

        df: el DataFrame de consultas.unidades_por_sesion()
            (una fila por sesión y categoría: id_sesion, fecha_sesion, categoria, unidades).
        tipo: 'boxplot', 'violinplot' o 'stripplot' (lo elige el usuario).
        paleta: "CES" o el nombre de una paleta de Seaborn (lo elige el usuario).
        """
        if tipo not in self.TIPOS_DISTRIBUCION:
            raise ValueError(
                f"Tipo de gráfico no válido: {tipo!r}. "
                f"Usa uno de: {', '.join(self.TIPOS_DISTRIBUCION)}"
            )
        if df.empty:
            self._sin_datos(ax, titulo)
            return

        dibujar = self.TIPOS_DISTRIBUCION[tipo]
        # hue igual que x y legend=False: es la forma de Seaborn 0.13 de dar un color
        # por categoría. palette sin hue da un aviso (FutureWarning).
        dibujar(
            data=df,
            x="categoria",
            y="unidades",
            hue="categoria",
            legend=False,
            palette=self._colores(paleta, df["categoria"].nunique()),
            ax=ax,
            **self.OPCIONES_DISTRIBUCION[tipo],
        )

        ax.set_title(f"{titulo} ({tipo})")
        ax.set_xlabel("Categoría")
        ax.set_ylabel("Unidades por sesión")
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        ax.grid(axis="y")
        ax.tick_params(axis="x", labelrotation=20)


if __name__ == "__main__":
    # Ventana de prueba. Ejecutar desde la raíz del proyecto:
    #   python -m salidas.graficos
    # Muestra el gráfico de unidades por sesión con un desplegable para elegir el tipo.
    import tkinter as tk
    from contextlib import closing
    from tkinter import filedialog, messagebox, ttk

    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure

    from salidas.config import conectar
    from salidas.consultas import unidades_por_sesion
    from salidas.preferencias import Preferencias

    # Se consulta una sola vez: al cambiar de tipo solo se vuelve a dibujar.
    with closing(conectar()) as con:
        datos = unidades_por_sesion(con, "2027-01-11", "2027-01-22")

    generador = GeneradorGraficos()
    ventana = tk.Tk()
    ventana.title("Prueba de gráficos - bloque C")

    # Preferencias guardadas: la ventana arranca con el último tipo y la última paleta.
    preferencias = Preferencias()

    # Barra superior con los selectores de tipo y de colores.
    barra = ttk.Frame(ventana, padding=8)
    barra.pack(fill="x")
    ttk.Label(barra, text="Tipo de gráfico:").pack(side="left")
    tipo_elegido = tk.StringVar(value=preferencias.obtener("tipo_grafico"))
    selector = ttk.Combobox(
        barra,
        textvariable=tipo_elegido,
        values=list(GeneradorGraficos.TIPOS_DISTRIBUCION),
        state="readonly",  # solo se puede elegir de la lista, no escribir
        width=12,
    )
    selector.pack(side="left", padx=6)

    ttk.Label(barra, text="Colores:").pack(side="left", padx=(12, 0))
    paleta_elegida = tk.StringVar(value=preferencias.obtener("paleta"))
    selector_paleta = ttk.Combobox(
        barra,
        textvariable=paleta_elegida,
        values=list(Preferencias.VALIDOS["paleta"]),
        state="readonly",
        width=12,
    )
    selector_paleta.pack(side="left", padx=6)

    # Figure de matplotlib, no plt.figure(): pyplot guarda las figuras en un estado
    # global y puede abrir sus propias ventanas. Aquí la ventana es la de Tkinter.
    figura = Figure(figsize=(8, 5), dpi=100)
    ax = figura.add_subplot()

    # FigureCanvasTkAgg convierte la Figure en un widget de Tkinter.
    lienzo = FigureCanvasTkAgg(figura, master=ventana)
    lienzo.get_tk_widget().pack(fill="both", expand=True)

    def redibujar(evento=None):
        """Borra el ax, dibuja con el tipo y los colores elegidos y refresca el lienzo."""
        ax.clear()
        generador.unidades_por_sesion(
            ax, datos, tipo=tipo_elegido.get(), paleta=paleta_elegida.get()
        )
        figura.tight_layout()
        lienzo.draw()

    def al_cambiar(evento=None):
        """El usuario ha cambiado un selector: guarda la preferencia y redibuja."""
        preferencias.cambiar("tipo_grafico", tipo_elegido.get())
        preferencias.cambiar("paleta", paleta_elegida.get())
        try:
            preferencias.guardar()
        except OSError as error:  # si no se puede guardar, el gráfico sigue funcionando
            messagebox.showwarning("Preferencias", f"No se pudieron guardar:\n{error}", parent=ventana)
        redibujar()

    # <<ComboboxSelected>> salta cuando el usuario elige un valor de la lista.
    selector.bind("<<ComboboxSelected>>", al_cambiar)
    selector_paleta.bind("<<ComboboxSelected>>", al_cambiar)

    def guardar():
        """Pregunta dónde guardar y guarda el gráfico que se ve ahora."""
        ruta = filedialog.asksaveasfilename(
            parent=ventana,
            title="Guardar gráfico como PNG",
            defaultextension=".png",
            filetypes=[("Imagen PNG", "*.png")],
            initialfile=f"unidades_por_sesion_{tipo_elegido.get()}.png",
        )
        if not ruta:  # el usuario ha pulsado Cancelar: cadena vacía
            return
        try:
            guardada = generador.guardar_png(figura, ruta)
        except OSError as error:  # sin permiso, disco lleno, ruta no válida...
            messagebox.showerror("No se pudo guardar", str(error), parent=ventana)
        else:
            messagebox.showinfo("Gráfico guardado", f"Guardado en:\n{guardada}", parent=ventana)

    ttk.Button(barra, text="Guardar PNG", command=guardar).pack(side="right")
    redibujar()

    ventana.mainloop()
