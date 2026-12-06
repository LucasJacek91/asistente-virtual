"""Ventana base: recuerda su posición/tamaño, se oculta al cerrarla y con Escape."""
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class VentanaBase(QWidget):
    def __init__(self, asistente, clave: str, titulo: str, ancho: int = 640, alto: int = 480):
        super().__init__(None)
        self.asistente = asistente
        self.clave = clave
        self.setObjectName("ventana")
        self.setWindowTitle(f"{titulo} · Asistente Virtual")
        self.setWindowIcon(asistente.personaje.skin.icono)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.resize(ancho, alto)
        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self.close)
        self._geometria_restaurada = False

    def encabezado(self, titulo: str, subtitulo: str = "") -> QVBoxLayout:
        caja = QVBoxLayout()
        caja.setSpacing(2)
        t = QLabel(titulo)
        t.setObjectName("titulo")
        caja.addWidget(t)
        if subtitulo:
            s = QLabel(subtitulo)
            s.setObjectName("subtitulo")
            s.setWordWrap(True)
            caja.addWidget(s)
        return caja

    def mostrar(self):
        if not self._geometria_restaurada:
            self._geometria_restaurada = True
            guardada = self.asistente.config.datos.get(f"geom_{self.clave}")
            if guardada:
                self.restoreGeometry(QByteArray.fromHex(guardada.encode()))
            else:
                area = QGuiApplication.primaryScreen().availableGeometry()
                self.move(area.center() - self.rect().center())
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        self.asistente.config[f"geom_{self.clave}"] = bytes(self.saveGeometry().toHex()).decode()
        self.asistente.config.guardar()
        super().closeEvent(e)
