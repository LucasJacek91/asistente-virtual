"""Hoja de estilo de las ventanas, generada a partir del tema actual (ver temas.py)."""
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap, QPolygonF

from .rutas import carpeta_datos


def _flechas(color_hex: str, sentidos=("arriba", "abajo")) -> list[str]:
    """Dibuja (una vez) flechitas en el color del tema para los controles."""
    formas = {"arriba": [(1, 12), (19, 12), (10, 2)], "abajo": [(1, 2), (19, 2), (10, 12)],
              "izquierda": [(14, 1), (14, 19), (4, 10)], "derecha": [(6, 1), (6, 19), (16, 10)]}
    carpeta = carpeta_datos() / "ui"
    carpeta.mkdir(exist_ok=True)
    nombre = color_hex.lstrip("#")
    rutas = []
    for sentido in sentidos:
        puntos = formas[sentido]
        ruta = carpeta / f"flecha_{sentido}_{nombre}.png"
        if not ruta.exists():
            ancho, alto = (20, 14) if sentido in ("arriba", "abajo") else (20, 20)
            pix = QPixmap(ancho, alto)
            pix.fill(Qt.transparent)
            p = QPainter(pix)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(color_hex))
            p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in puntos]))
            p.end()
            pix.save(str(ruta))
        rutas.append(ruta.as_posix())
    return rutas


def generar_hoja(t: dict) -> str:
    r = int(t.get("radio", 7))
    r2 = max(0, r - 1)
    arriba, abajo = _flechas(t["acento"])
    izq, der = _flechas(t["acento_texto"], ("izquierda", "derecha"))
    return f"""
QWidget {{ color: {t['ventana_texto']}; }}
QWidget#ventana {{ background: {t['ventana_fondo']}; }}
QLabel#titulo {{ font-size: {int(t['fuente_tamano']) + 5}pt; font-weight: 600; color: {t['acento']}; }}
QLabel#subtitulo, QLabel#ayuda {{ color: {t['texto_suave']}; }}
QLabel#ayuda {{ font-size: {max(7, int(t['fuente_tamano']) - 1)}pt; }}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTimeEdit, QDateTimeEdit, QFontComboBox {{
    background: {t['campo_fondo']}; color: {t['campo_texto']}; border: 1px solid {t['borde']};
    border-radius: {r2}px; padding: 5px 7px; selection-background-color: {t['seleccion']};
    selection-color: {t['seleccion_texto']};
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QTimeEdit:focus {{ border: 1px solid {t['acento']}; }}
QLineEdit#grande {{ font-size: {int(t['fuente_tamano']) + 4}pt; padding: 9px 12px; border-radius: {r + 3}px; }}
QSpinBox, QDoubleSpinBox, QTimeEdit, QDateTimeEdit {{ padding-right: 22px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button, QTimeEdit::up-button, QDateTimeEdit::up-button {{
    subcontrol-origin: border; subcontrol-position: top right; width: 20px; border: none;
    border-left: 1px solid {t['borde']}; border-top-right-radius: {r2}px; background: {t['ventana_fondo']};
}}
QSpinBox::down-button, QDoubleSpinBox::down-button, QTimeEdit::down-button, QDateTimeEdit::down-button {{
    subcontrol-origin: border; subcontrol-position: bottom right; width: 20px; border: none;
    border-left: 1px solid {t['borde']}; border-bottom-right-radius: {r2}px; background: {t['ventana_fondo']};
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow, QTimeEdit::up-arrow, QDateTimeEdit::up-arrow {{
    image: url({arriba}); width: 10px; height: 7px;
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow, QTimeEdit::down-arrow, QDateTimeEdit::down-arrow,
QComboBox::down-arrow {{ image: url({abajo}); width: 10px; height: 7px; }}
QComboBox {{ padding-right: 24px; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 22px; border: none; }}
QComboBox QAbstractItemView {{ background: {t['campo_fondo']}; color: {t['campo_texto']}; border: 1px solid {t['borde']};
    selection-background-color: {t['seleccion']}; selection-color: {t['seleccion_texto']}; }}
QPushButton {{
    background: {t['campo_fondo']}; color: {t['ventana_texto']}; border: 1px solid {t['borde']};
    border-radius: {r}px; padding: 6px 12px;
}}
QPushButton:hover {{ border-color: {t['acento']}; background: {t['seleccion']}; color: {t['seleccion_texto']}; }}
QPushButton:pressed {{ background: {t['seleccion']}; }}
QPushButton:disabled {{ color: {t['texto_suave']}; }}
QPushButton#primario {{ background: {t['acento']}; color: {t['acento_texto']}; border: none; font-weight: 600; }}
QPushButton#primario:hover {{ background: {t['acento']}; border: 1px solid {t['ventana_texto']}; }}
QPushButton#chip {{ border-radius: {r + 5}px; padding: 3px 10px; color: {t['acento']}; }}
QPushButton#peligro:hover {{ border-color: {t['barra_critico']}; color: {t['barra_critico']}; }}
QListWidget, QTreeWidget, QTableWidget, QTextBrowser {{
    background: {t['campo_fondo']}; color: {t['campo_texto']}; border: 1px solid {t['borde']}; border-radius: {r}px;
}}
QListWidget::item, QTreeWidget::item {{ padding: 4px; }}
QListWidget::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected {{
    background: {t['seleccion']}; color: {t['seleccion_texto']};
}}
QHeaderView::section {{ background: {t['ventana_fondo']}; color: {t['ventana_texto']}; border: none;
    border-bottom: 1px solid {t['borde']}; padding: 5px; }}
QTabWidget::pane {{ border: 1px solid {t['borde']}; border-radius: {r}px; background: {t['campo_fondo']}; top: -1px; }}
QTabBar::tab {{ padding: 7px 14px; border: 1px solid transparent; border-top-left-radius: {r}px;
               border-top-right-radius: {r}px; color: {t['texto_suave']}; }}
QTabBar::tab:selected {{ background: {t['campo_fondo']}; border-color: {t['borde']};
    border-bottom-color: {t['campo_fondo']}; color: {t['ventana_texto']}; }}
QListWidget#secciones {{ border: 1px solid {t['borde']}; border-radius: {r}px; padding: 4px;
    background: {t['campo_fondo']}; }}
QListWidget#secciones::item {{ padding: 7px 8px; border-radius: {min(r, 6)}px; }}
QListWidget#secciones::item:selected {{ background: {t['acento']}; color: {t['acento_texto']}; }}
QScrollArea {{ background: transparent; }}
QProgressBar {{ border: none; border-radius: {min(r, 6)}px; background: {t['borde']}; height: 12px;
    color: transparent; }}
QProgressBar::chunk {{ border-radius: {min(r, 6)}px; background: {t['barra_ok']}; }}
QProgressBar[nivel="alto"]::chunk {{ background: {t['barra_alto']}; }}
QProgressBar[nivel="critico"]::chunk {{ background: {t['barra_critico']}; }}
QCalendarWidget QWidget#qt_calendar_navigationbar {{ background: {t['acento']}; }}
QCalendarWidget QToolButton {{ color: {t['acento_texto']}; font-weight: 600; background: transparent; border: none;
    padding: 4px; }}
QCalendarWidget QToolButton::menu-indicator {{ image: none; }}
QCalendarWidget QToolButton#qt_calendar_prevmonth {{ qproperty-icon: url({izq}); qproperty-iconSize: 12px; }}
QCalendarWidget QToolButton#qt_calendar_nextmonth {{ qproperty-icon: url({der}); qproperty-iconSize: 12px; }}
QCalendarWidget QAbstractItemView {{ background: {t['campo_fondo']}; color: {t['campo_texto']};
    selection-background-color: {t['acento']}; selection-color: {t['acento_texto']};
    alternate-background-color: {t['ventana_fondo']}; }}
QCalendarWidget QAbstractItemView:disabled {{ color: {t['texto_suave']}; }}
QCheckBox, QRadioButton {{ spacing: 7px; }}
QGroupBox {{ border: 1px solid {t['borde']}; border-radius: {r}px; margin-top: 12px; padding-top: 8px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {t['acento']}; font-weight: 600; }}
QMenu {{ background: {t['campo_fondo']}; color: {t['campo_texto']}; border: 1px solid {t['borde']}; padding: 4px; }}
QMenu::item {{ padding: 6px 22px 6px 12px; border-radius: {r2}px; }}
QMenu::item:selected {{ background: {t['seleccion']}; color: {t['seleccion_texto']}; }}
QMenu::item:disabled {{ color: {t['texto_suave']}; }}
QMenu::separator {{ height: 1px; background: {t['borde']}; margin: 4px 8px; }}
QToolTip {{ background: {t['globo_fondo']}; color: {t['globo_texto']}; border: 1px solid {t['globo_borde']}; padding: 4px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t['borde']}; border-radius: 4px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t['borde']}; border-radius: 4px; min-width: 24px; }}
QFrame#tarjeta {{ background: {t['campo_fondo']}; border: 1px solid {t['borde']}; border-radius: {r + 3}px; }}
QFrame#tarjeta QLabel {{ border: none; background: transparent; }}
"""
