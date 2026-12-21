"""Preferencias del usuario para los gráficos, guardadas en un archivo JSON.

Ejemplo de archivo (salidas/preferencias.json):
    {
        "paleta": "CES",
        "tipo_grafico": "violinplot"
    }
"""
import json
from pathlib import Path

from salidas.config import RUTA_PREFERENCIAS
from salidas.estilo import PALETA_CES
from salidas.graficos import GeneradorGraficos


class Preferencias:
    """Lee y guarda las preferencias. Si el archivo falta o está mal, usa las de por defecto."""

    POR_DEFECTO = {"tipo_grafico": "boxplot", "paleta": PALETA_CES}

    # Valores permitidos para cada clave. Los tipos salen de GeneradorGraficos para no
    # repetir la lista en dos sitios. Paletas: la del CES (por defecto) y varias de
    # Seaborn, que distinguen mejor muchas categorías.
    VALIDOS = {
        "tipo_grafico": tuple(GeneradorGraficos.TIPOS_DISTRIBUCION),
        "paleta": (PALETA_CES, "Set2", "pastel", "deep", "muted", "colorblind"),
    }

    def __init__(self, ruta=RUTA_PREFERENCIAS):
        self.ruta = Path(ruta)
        # dict(...) hace una copia: si no, cambiar self.datos cambiaría POR_DEFECTO,
        # que es compartido por todos los objetos de la clase.
        self.datos = dict(self.POR_DEFECTO)
        self.cargar()

    def cargar(self):
        """Lee el JSON. Solo acepta las claves conocidas con valores permitidos."""
        try:
            with open(self.ruta, "r", encoding="utf-8") as archivo:
                leidas = json.load(archivo)
        except FileNotFoundError:
            return  # primera vez: aún no hay archivo, se quedan las de por defecto
        except (json.JSONDecodeError, UnicodeDecodeError):
            return  # archivo corrupto o editado a mano mal: se ignora y se sobrescribirá

        if not isinstance(leidas, dict):  # p. ej. alguien dejó una lista en el archivo
            return
        for clave, validos in self.VALIDOS.items():
            if leidas.get(clave) in validos:
                self.datos[clave] = leidas[clave]

    def guardar(self):
        """Escribe el JSON (modo "w": crea el archivo o lo sobrescribe)."""
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        with open(self.ruta, "w", encoding="utf-8") as archivo:
            # indent=4: legible a mano. sort_keys=True: claves siempre en el mismo orden.
            # ensure_ascii=False: las tildes se guardan tal cual, no como á.
            json.dump(self.datos, archivo, indent=4, sort_keys=True, ensure_ascii=False)

    def obtener(self, clave):
        return self.datos[clave]

    def cambiar(self, clave, valor):
        """Cambia una preferencia (sin guardar). Lanza ValueError si el valor no se permite."""
        if clave not in self.VALIDOS:
            raise ValueError(f"Preferencia desconocida: {clave!r}")
        if valor not in self.VALIDOS[clave]:
            raise ValueError(
                f"Valor no válido para {clave}: {valor!r}. "
                f"Usa uno de: {', '.join(self.VALIDOS[clave])}"
            )
        self.datos[clave] = valor
