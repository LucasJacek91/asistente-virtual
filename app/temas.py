"""Temas de colores. Cada tema define TODOS los colores de la aplicación (como en Windows 98:
Panel de control → Pantalla → Apariencia), y cualquiera se puede personalizar en Ajustes → Apariencia.

Uso:  temas.color("globo_fondo") → QColor     temas.hex_("acento") → "#2a9d9a"
      temas.notificador.cambiado  → señal que se emite al cambiar de tema
"""
import copy

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

# (clave, nombre que ve el usuario)
ELEMENTOS = [
    ("ventana_fondo", "Ventanas: fondo"),
    ("ventana_texto", "Ventanas: texto"),
    ("texto_suave", "Ventanas: texto secundario"),
    ("campo_fondo", "Campos y listas: fondo"),
    ("campo_texto", "Campos y listas: texto"),
    ("borde", "Bordes"),
    ("acento", "Color principal (títulos, botones)"),
    ("acento_texto", "Texto sobre el color principal"),
    ("seleccion", "Selección: fondo"),
    ("seleccion_texto", "Selección: texto"),
    ("globo_fondo", "Globo de diálogo: fondo"),
    ("globo_borde", "Globo de diálogo: borde"),
    ("globo_texto", "Globo de diálogo: texto"),
    ("globo_titulo", "Globo de diálogo: título y botones"),
    ("pizarra_marco", "Pizarra: marco"),
    ("pizarra_corcho", "Pizarra: corcho"),
    ("pizarra_titulo", "Pizarra: título"),
    ("chinche", "Pizarra: chinches"),
    ("nota_texto", "Notas: texto"),
    ("nota_1", "Notas: color 1"),
    ("nota_2", "Notas: color 2"),
    ("nota_3", "Notas: color 3"),
    ("nota_4", "Notas: color 4"),
    ("nota_5", "Notas: color 5"),
    ("nota_6", "Notas: color 6"),
    ("barra_ok", "Barras: normal"),
    ("barra_alto", "Barras: alto"),
    ("barra_critico", "Barras: crítico"),
]
NOMBRES_NOTAS = ["amarillo", "rosa", "verde", "celeste", "naranja", "lila"]   # nombres guardados en notas.json

_BASE = {
    "fuente": "Segoe UI", "fuente_tamano": 10, "globo_fuente_tamano": 10, "radio": 7,
    "pizarra_marco": "#8f5e36", "pizarra_corcho": "#c49662", "pizarra_titulo": "#462d14", "chinche": "#d02a36",
    "nota_texto": "#3a3420", "nota_1": "#fff27a", "nota_2": "#ffb3c7", "nota_3": "#c5f0a4",
    "nota_4": "#a8dcff", "nota_5": "#ffcc80", "nota_6": "#d9c2ff",
    "barra_ok": "#2a9d9a", "barra_alto": "#e0a030", "barra_critico": "#d9534f",
}

TEMAS = {
    "Menta (claro)": {**_BASE,
        "ventana_fondo": "#f6fbfa", "ventana_texto": "#1e2a2e", "texto_suave": "#5b6b70",
        "campo_fondo": "#ffffff", "campo_texto": "#1e2a2e", "borde": "#cfe3e1",
        "acento": "#2a9d9a", "acento_texto": "#ffffff", "seleccion": "#d6efed", "seleccion_texto": "#1e2a2e",
        "globo_fondo": "#fffffa", "globo_borde": "#183c46", "globo_texto": "#1e2328", "globo_titulo": "#146e78"},
    "Noche (oscuro)": {**_BASE,
        "ventana_fondo": "#1d2226", "ventana_texto": "#e6edf0", "texto_suave": "#9aa8ae",
        "campo_fondo": "#262d32", "campo_texto": "#e6edf0", "borde": "#3b474e",
        "acento": "#3cc4c0", "acento_texto": "#0d1a1c", "seleccion": "#2f5654", "seleccion_texto": "#ffffff",
        "globo_fondo": "#2a3237", "globo_borde": "#5fd0cc", "globo_texto": "#edf4f6", "globo_titulo": "#6fe0dc",
        "pizarra_marco": "#4b3524", "pizarra_corcho": "#8c6a45", "pizarra_titulo": "#f3e3cc",
        "nota_texto": "#2a2618", "nota_1": "#e8d96a", "nota_2": "#e8a0b4", "nota_3": "#add88e",
        "nota_4": "#8fc4e8", "nota_5": "#e8b46c", "nota_6": "#c0aae8",
        "barra_ok": "#3cc4c0"},
    "Windows 98": {**_BASE, "fuente": "Tahoma", "radio": 0,
        "ventana_fondo": "#c0c0c0", "ventana_texto": "#000000", "texto_suave": "#404040",
        "campo_fondo": "#ffffff", "campo_texto": "#000000", "borde": "#808080",
        "acento": "#000080", "acento_texto": "#ffffff", "seleccion": "#000080", "seleccion_texto": "#ffffff",
        "globo_fondo": "#ffffe1", "globo_borde": "#000000", "globo_texto": "#000000", "globo_titulo": "#000080",
        "pizarra_marco": "#808080", "pizarra_corcho": "#b8925c", "pizarra_titulo": "#ffffff",
        "barra_ok": "#000080", "barra_alto": "#808000", "barra_critico": "#800000"},
    "Atardecer": {**_BASE,
        "ventana_fondo": "#fff6ee", "ventana_texto": "#3b2418", "texto_suave": "#8a6a58",
        "campo_fondo": "#ffffff", "campo_texto": "#3b2418", "borde": "#f1d2bd",
        "acento": "#e0663a", "acento_texto": "#ffffff", "seleccion": "#fbdcc8", "seleccion_texto": "#3b2418",
        "globo_fondo": "#fffaf4", "globo_borde": "#7a3a1e", "globo_texto": "#3b2418", "globo_titulo": "#c4502a",
        "barra_ok": "#e0663a"},
    "Lavanda": {**_BASE,
        "ventana_fondo": "#f8f5fe", "ventana_texto": "#2a2140", "texto_suave": "#6e6488",
        "campo_fondo": "#ffffff", "campo_texto": "#2a2140", "borde": "#ddd2f3",
        "acento": "#7b5cc4", "acento_texto": "#ffffff", "seleccion": "#e6dcfa", "seleccion_texto": "#2a2140",
        "globo_fondo": "#fdfbff", "globo_borde": "#3e2a70", "globo_texto": "#2a2140", "globo_titulo": "#6a48b8",
        "barra_ok": "#7b5cc4"},
    "Bosque": {**_BASE,
        "ventana_fondo": "#f2f7ef", "ventana_texto": "#1f2d1c", "texto_suave": "#5d6f58",
        "campo_fondo": "#ffffff", "campo_texto": "#1f2d1c", "borde": "#cfe0c7",
        "acento": "#3f7d3a", "acento_texto": "#ffffff", "seleccion": "#d7ebd0", "seleccion_texto": "#1f2d1c",
        "globo_fondo": "#fbfdf8", "globo_borde": "#24421f", "globo_texto": "#1f2d1c", "globo_titulo": "#3f7d3a",
        "pizarra_marco": "#5b4226", "barra_ok": "#3f7d3a"},
    "Alto contraste": {**_BASE, "radio": 2,
        "ventana_fondo": "#000000", "ventana_texto": "#ffffff", "texto_suave": "#ffff00",
        "campo_fondo": "#000000", "campo_texto": "#ffffff", "borde": "#ffffff",
        "acento": "#ffff00", "acento_texto": "#000000", "seleccion": "#00ffff", "seleccion_texto": "#000000",
        "globo_fondo": "#000000", "globo_borde": "#ffff00", "globo_texto": "#ffffff", "globo_titulo": "#00ffff",
        "pizarra_marco": "#ffffff", "pizarra_corcho": "#5a4020", "pizarra_titulo": "#000000",
        "nota_texto": "#000000", "barra_ok": "#00ff00", "barra_alto": "#ffff00", "barra_critico": "#ff3030"},
}
TEMA_POR_DEFECTO = "Menta (claro)"

_actual: dict = copy.deepcopy(TEMAS[TEMA_POR_DEFECTO])


class _Notificador(QObject):
    cambiado = Signal()


notificador = _Notificador()


def actual() -> dict:
    return _actual


def color(clave: str) -> QColor:
    return QColor(_actual.get(clave, "#ff00ff"))


def hex_(clave: str) -> str:
    return _actual.get(clave, "#ff00ff")


def color_nota(nombre: str) -> QColor:
    i = NOMBRES_NOTAS.index(nombre) + 1 if nombre in NOMBRES_NOTAS else 1
    return color(f"nota_{i}")


def es_oscuro(t: dict | None = None) -> bool:
    return QColor((t or _actual)["ventana_fondo"]).lightness() < 110


def todos(config) -> dict:
    """Temas incluidos + los que guardó el usuario."""
    return {**TEMAS, **(config["temas_guardados"] or {})}


def desde_config(config) -> dict:
    """El tema elegido, con los retoques del usuario encima."""
    base = todos(config).get(config["tema"]) or TEMAS[TEMA_POR_DEFECTO]
    tema = {**copy.deepcopy(_BASE), **copy.deepcopy(base)}
    tema.update(config["tema_retoques"] or {})
    return tema


def aplicar(tema: dict):
    """Aplica el tema a toda la aplicación: paleta, hoja de estilo y fuente."""
    global _actual
    _actual = copy.deepcopy(tema)
    app = QApplication.instance()
    if app is None:
        return
    app.setStyle("Fusion")   # el estilo "Fusion" respeta la paleta en todos los controles (calendario incluido)
    c = color
    p = QPalette()
    for grupo in (QPalette.Active, QPalette.Inactive):
        p.setColor(grupo, QPalette.Window, c("ventana_fondo"))
        p.setColor(grupo, QPalette.WindowText, c("ventana_texto"))
        p.setColor(grupo, QPalette.Base, c("campo_fondo"))
        p.setColor(grupo, QPalette.AlternateBase, c("ventana_fondo"))
        p.setColor(grupo, QPalette.Text, c("campo_texto"))
        p.setColor(grupo, QPalette.Button, c("ventana_fondo"))
        p.setColor(grupo, QPalette.ButtonText, c("ventana_texto"))
        p.setColor(grupo, QPalette.Highlight, c("seleccion"))
        p.setColor(grupo, QPalette.HighlightedText, c("seleccion_texto"))
        p.setColor(grupo, QPalette.ToolTipBase, c("globo_fondo"))
        p.setColor(grupo, QPalette.ToolTipText, c("globo_texto"))
        p.setColor(grupo, QPalette.PlaceholderText, c("texto_suave"))
        p.setColor(grupo, QPalette.Link, c("acento"))
        p.setColor(grupo, QPalette.BrightText, c("acento"))
    for rol in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, rol, c("texto_suave"))
    p.setColor(QPalette.Disabled, QPalette.Base, c("ventana_fondo"))
    app.setPalette(p)
    app.setFont(QFont(tema.get("fuente", "Segoe UI"), int(tema.get("fuente_tamano", 10))))
    from .estilo import generar_hoja
    app.setStyleSheet(generar_hoja(tema))
    notificador.cambiado.emit()
