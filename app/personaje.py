"""El personaje: ventana transparente, siempre visible, animada y arrastrable."""
import random

from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter
from PySide6.QtWidgets import QApplication, QWidget

import time

from .skin import Skin

UMBRAL_ARRASTRE = 5        # píxeles que hay que mover el mouse para que cuente como arrastre
VELOCIDAD_CAMINAR = 2      # píxeles por tick
TICK_MOVIMIENTO_MS = 16
SACUDIDAS_PARA_MAREARSE = 6   # cambios de dirección bruscos mientras lo arrastrás...
VENTANA_SACUDIDA_SEG = 1.5    # ...dentro de este tiempo


class Personaje(QWidget):
    clic = Signal()                  # clic simple (se confirma cuando no fue doble clic)
    doble_clic = Signal()
    toque = Signal()                 # cualquier clic, al instante (para contar si lo molestás)
    menu_pedido = Signal(QPoint)
    movido = Signal()
    interaccion = Signal()           # cualquier toque del usuario (para el contador de inactividad)
    arrastre_terminado = Signal()
    sacudido = Signal()              # lo arrastraron sacudiéndolo de un lado a otro
    estado_cambiado = Signal(str)    # cada animación que se muestra

    def __init__(self, skin: Skin):
        super().__init__(None)
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool                     # no aparece en la barra de tareas
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("Asistente")
        self.setCursor(Qt.OpenHandCursor)

        self.skin: Skin | None = None
        self.estado = "idle"
        self.estado_base = "idle"        # a dónde vuelve después de un estado temporal
        self.indice = 0
        self.espejado = False
        self.silenciado = False          # muestra un 🔇 chiquito cuando está en silencio
        self.insignia = ""               # texto chiquito arriba (ej. "🎯 24:10" en modo foco, "🎤" escuchando)

        self._timer_anim = QTimer(self)
        self._timer_anim.setSingleShot(True)      # cada cuadro puede durar distinto (GIFs)
        self._timer_anim.timeout.connect(self._avanzar_cuadro)

        self._timer_volver = QTimer(self)
        self._timer_volver.setSingleShot(True)
        self._timer_volver.timeout.connect(lambda: self.cambiar_estado(self.estado_base))

        self._timer_mov = QTimer(self)
        self._timer_mov.setInterval(TICK_MOVIMIENTO_MS)
        self._timer_mov.timeout.connect(self._paso_caminata)
        self._destino_x: int | None = None

        # paseo automático
        self.paseo_activo = True
        self._timer_paseo = QTimer(self)
        self._timer_paseo.setSingleShot(True)
        self._timer_paseo.timeout.connect(self._quizas_pasear)

        # arrastre
        self._presionado = False
        self._arrastrando = False
        self._inicio_mouse = QPoint()
        self._offset = QPoint()
        self._ultimo_x = 0
        self._direccion = 0
        self._cambios_direccion: list[float] = []
        self._fue_sacudido = False
        self._timer_clic = QTimer(self)
        self._timer_clic.setSingleShot(True)
        self._timer_clic.timeout.connect(self.clic.emit)

        self.aplicar_skin(skin)
        self._programar_paseo()

    # ------------------------------------------------------------------ skin
    def aplicar_skin(self, skin: Skin):
        centro_abajo = self.geometry().center().x(), self.geometry().bottom()
        habia_geometria = self.skin is not None
        self.skin = skin
        self.setFixedSize(skin.ancho, skin.alto)
        if habia_geometria:  # mantener los "pies" en el mismo lugar al cambiar tamaño
            self.move(centro_abajo[0] - skin.ancho // 2, centro_abajo[1] - skin.alto + 1)
        self.cambiar_estado(self.estado)

    # ---------------------------------------------------------------- estados
    def cambiar_estado(self, nombre: str, duracion_ms: int | None = None):
        """Cambia la animación. Con duracion_ms, vuelve sola al estado base."""
        self.estado = nombre
        self.indice = 0
        self._timer_anim.start(self.skin.animacion(nombre).duracion(0))
        self.estado_cambiado.emit(nombre)
        self._timer_volver.stop()
        if duracion_ms:
            self._timer_volver.start(duracion_ms)
        self.update()

    def fijar_estado_base(self, nombre: str):
        self.estado_base = nombre
        if not self._timer_volver.isActive() and not self.caminando:
            self.cambiar_estado(nombre)

    @property
    def caminando(self) -> bool:
        return self._timer_mov.isActive()

    @property
    def dormido(self) -> bool:
        return self.estado_base == "dormir"

    def dormir(self):
        self.detener_caminata()
        self.fijar_estado_base("dormir")
        self.cambiar_estado("dormir")

    def despertar(self):
        self.fijar_estado_base("idle")
        self.cambiar_estado("idle")

    def _avanzar_cuadro(self):
        anim = self.skin.animacion(self.estado)
        if not anim.loop and self.indice >= len(anim.cuadros) - 1:
            return
        self.indice += 1
        self._timer_anim.start(anim.duracion(self.indice))
        self.update()

    # ---------------------------------------------------------------- dibujo
    def paintEvent(self, _evento):
        anim = self.skin.animacion(self.estado)
        pix = anim.cuadro(self.indice, self.espejado)
        p = QPainter(self)
        # centrado y apoyado abajo: así GIFs de distinto tamaño quedan con los pies en el mismo lugar
        p.drawPixmap((self.width() - pix.width()) // 2, self.height() - pix.height(), pix)
        if self.silenciado:
            tam = max(14, self.width() // 7)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 220))
            p.drawEllipse(2, 2, tam + 6, tam + 6)
            f = QFont(self.font())
            f.setPixelSize(tam)
            p.setFont(f)
            p.setPen(QColor(40, 40, 40))
            p.drawText(QRect(2, 2, tam + 6, tam + 6), Qt.AlignCenter, "🔇")
        if self.insignia:
            p.setRenderHint(QPainter.Antialiasing)
            f = QFont(self.font())
            f.setPixelSize(max(10, self.width() // 9))
            f.setBold(True)
            p.setFont(f)
            ancho = p.fontMetrics().horizontalAdvance(self.insignia) + 12
            alto = p.fontMetrics().height() + 4
            r = QRect(self.width() - ancho - 2, 2, ancho, alto)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 225))
            p.drawRoundedRect(r, alto / 2, alto / 2)
            p.setPen(QColor(40, 40, 40))
            p.drawText(r, Qt.AlignCenter, self.insignia)
        p.end()

    def poner_insignia(self, texto: str):
        if texto != self.insignia:
            self.insignia = texto
            self.update()

    # -------------------------------------------------------------- pantalla
    def area_pantalla(self) -> QRect:
        pantalla = QGuiApplication.screenAt(self.geometry().center()) or self.screen()
        return pantalla.availableGeometry()

    def posicion_inicial(self, guardada):
        if guardada and len(guardada) == 2:
            punto = QPoint(int(guardada[0]), int(guardada[1]))
            # si la pantalla donde estaba ya no existe, lo traemos a la principal
            if QGuiApplication.screenAt(punto + QPoint(self.width() // 2, self.height() // 2)):
                self.move(punto)
                return
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.move(area.right() - self.width() - 40, area.bottom() - self.height() + 1)

    # ------------------------------------------------------------- caminata
    def caminar_hacia(self, x_destino: int):
        area = self.area_pantalla()
        x_destino = max(area.left(), min(x_destino, area.right() - self.width()))
        if abs(x_destino - self.x()) < 4:
            return
        self._destino_x = x_destino
        hacia_derecha = x_destino > self.x()
        if not hacia_derecha and self.skin.tiene("caminar_izquierda"):
            self.espejado = False
            self.cambiar_estado("caminar_izquierda")   # la skin trae su propio "caminar a la izquierda"
        else:
            self.espejado = hacia_derecha != self.skin.mira_a_la_derecha
            self.cambiar_estado("caminar")
        self._timer_mov.start()

    def detener_caminata(self):
        if self._timer_mov.isActive():
            self._timer_mov.stop()
            self._destino_x = None
            self.espejado = False
            self.cambiar_estado(self.estado_base)

    def _paso_caminata(self):
        if self._destino_x is None:
            self._timer_mov.stop()
            return
        dx = self._destino_x - self.x()
        paso = max(-VELOCIDAD_CAMINAR, min(VELOCIDAD_CAMINAR, dx))
        self.move(self.x() + paso, self.y())
        if abs(dx) <= VELOCIDAD_CAMINAR:
            self.detener_caminata()

    def _programar_paseo(self):
        self._timer_paseo.start(random.randint(8_000, 25_000))

    def _quizas_pasear(self):
        libre = (self.paseo_activo and self.isVisible() and not self.dormido
                 and self.estado == "idle" and not self._presionado)
        if libre and random.random() < 0.5:
            distancia = random.choice([-1, 1]) * random.randint(80, 320)
            self.caminar_hacia(self.x() + distancia)
        self._programar_paseo()

    # ---------------------------------------------------------------- mouse
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._presionado = True
            self._arrastrando = False
            self._inicio_mouse = e.globalPosition().toPoint()
            self._offset = self._inicio_mouse - self.pos()
            self._ultimo_x = self._inicio_mouse.x()
            self._direccion = 0
            self._cambios_direccion.clear()
            self._fue_sacudido = False
            self.interaccion.emit()

    def mouseMoveEvent(self, e):
        if not self._presionado:
            return
        actual = e.globalPosition().toPoint()
        if not self._arrastrando and (actual - self._inicio_mouse).manhattanLength() > UMBRAL_ARRASTRE:
            self._arrastrando = True
            self.detener_caminata()
            self.setCursor(Qt.ClosedHandCursor)
            self.cambiar_estado("arrastrar")      # si la skin no la tiene, usa "alerta"
        if self._arrastrando:
            self.move(actual - self._offset)
            self._detectar_sacudida(actual.x())

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or not self._presionado:
            return
        self._presionado = False
        self.setCursor(Qt.OpenHandCursor)
        if self._arrastrando:
            self._arrastrando = False
            self.cambiar_estado(self.estado_base)
            self.arrastre_terminado.emit()
            if self._fue_sacudido:
                self.sacudido.emit()
        else:
            self.toque.emit()
            self._timer_clic.start(QApplication.doubleClickInterval())

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._timer_clic.stop()
            self.toque.emit()
            self.interaccion.emit()
            self.doble_clic.emit()

    def _detectar_sacudida(self, x: int):
        dx = x - self._ultimo_x
        if abs(dx) < 6:
            return
        self._ultimo_x = x
        direccion = 1 if dx > 0 else -1
        if self._direccion and direccion != self._direccion:
            ahora = time.monotonic()
            self._cambios_direccion = [t for t in self._cambios_direccion if ahora - t < VENTANA_SACUDIDA_SEG]
            self._cambios_direccion.append(ahora)
            if len(self._cambios_direccion) >= SACUDIDAS_PARA_MAREARSE:
                self._fue_sacudido = True
        self._direccion = direccion

    def contextMenuEvent(self, e):
        self.interaccion.emit()
        self.menu_pedido.emit(e.globalPos())

    def moveEvent(self, e):
        super().moveEvent(e)
        self.movido.emit()
