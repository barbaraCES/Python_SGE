"""Estilo común de las salidas del bloque C: identidad visual del CES.

Una sola fuente de verdad: la ficha PDF, los gráficos y el Excel sacan de aquí los
colores, las fuentes y el logo. Si el CES cambia un color, se cambia en una línea.

Los colores se escriben UNA vez, en hexadecimal, porque así vienen de sus documentos
y así los usan matplotlib ("#1D3D8F") y openpyxl ("1D3D8F"). fpdf2 los quiere en RGB
(29, 61, 143): se calculan con rgb() en vez de copiarlos a mano, para que nunca
puedan quedar distintos.
"""
from salidas.config import RAIZ

# --- Paleta del CES (cabecera de sus documentos) ----------------------------------
AZUL_CES = "#1D3D8F"       # logo y títulos
AZUL_PIZARRA = "#6981B2"   # barra de la cabecera y etiquetas de categoría
TINTA = "#1A1F2B"          # texto principal (casi negro: el negro puro cansa más)
GRIS = "#5B6475"           # etiquetas y texto secundario
LINEA = "#D5DAE5"          # separadores finos

# Estados de la sesión. Tonos apagados para que no compitan con el azul.
# El color da información (en qué punto está la sesión), no adorna.
COLOR_ESTADO = {
    "borrador": "#5B6475",
    "pendiente": "#A86E00",
    "confirmada": "#1F7A4A",
    "cancelada": "#B03030",
}
TEXTO_ESTADO = {
    "borrador": "Borrador",
    "pendiente": "Pendiente de revisar",
    "confirmada": "Confirmada",
    "cancelada": "Cancelada",
}

# --- Recursos (van dentro del ZIP: rutas relativas al proyecto) -------------------
CARPETA_ASSETS = RAIZ / "assets"
RUTA_LOGO = CARPETA_ASSETS / "logo_ces.png"
CARPETA_FUENTES = CARPETA_ASSETS / "fonts"
# Fira Sans tiene licencia OFL: se puede distribuir con el proyecto si va con OFL.txt.
FUENTES_FIRA = {
    "regular": CARPETA_FUENTES / "FiraSans-Regular.ttf",
    "medium": CARPETA_FUENTES / "FiraSans-Medium.ttf",
    "semibold": CARPETA_FUENTES / "FiraSans-SemiBold.ttf",
    "bold": CARPETA_FUENTES / "FiraSans-Bold.ttf",
}


def rgb(color_hex):
    """'#1D3D8F' -> (29, 61, 143), el formato que piden los set_*_color de fpdf2.

    Cada pareja de cifras hexadecimales es un canal (rojo, verde, azul) de 0 a 255;
    int(texto, 16) la lee en base 16.
    """
    h = color_hex.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hex_excel(color_hex):
    """'#1D3D8F' -> '1D3D8F': openpyxl quiere el color sin la almohadilla."""
    return color_hex.lstrip("#").upper()


def hay_fuentes():
    """True si están los cuatro TTF de Fira Sans. Si falta alguno, cada salida usa
    su fuente por defecto en vez de fallar: el programa tiene que funcionar igual."""
    return all(ruta.exists() for ruta in FUENTES_FIRA.values())


def hay_logo():
    """True si está el logo. Si no, la ficha deja el hueco marcado."""
    return RUTA_LOGO.exists()
