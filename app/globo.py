"""Globo de diálogo que sale del personaje (estilo cómic).

Puede mostrar texto con formato y links, desplazarse si es largo, tener botones
y un campo para escribir (así el chat ocurre adentro del globo, sin abrir ventanas).
Los links especiales "accion:algo" emiten la señal accion("algo").
"""
import webbrowser

from PySide6.QtCore import (QEasingCurve, QEvent, QPointF, QPropertyAnimation, QRect, QRectF, Qt, QTimer,
                            QUrl, Signal)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QToolButton,
                               QVBoxLayout, QWidget)

from . import temas
from .texto import markdown_simple, sin_formato

RELLENO = 12
COLA = 12          # alto del "piquito" que apunta al personaje
SOMBRA = 3


class Globo(QWidget):
    cerrado = Signal()
    enviado = Signal(str)       # texto escrito en el campo (modo chat)
    accion = Signal(str)        # link "accion:..." tocado
    microfono = Signal()        # tocaron el 🎤 del chat
    cerrado_a_mano = Signal()   # lo cerraste vos (✕ o clic): se corta la voz

    def __init__(self):
        super().__init__(None)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

        self.texto = ""          # texto plano de lo último mostrado (para pruebas y para el historial)
        self.titulo = ""
        self.botones: list[tuple[str, object]] = []
        self.modo_entrada = False
        self.cola_abajo = True
        self.cola_x = 40.0
        self._ancla = QRect()
        self._link_bajo_mouse = ""

        self.capa = QVBoxLayout(self)
        self.capa.setSpacing(7)

        # título + cerrar
        cab = QHBoxLayout()
        cab.setSpacing(4)
        self.lbl_titulo = QLabel()
        self.lbl_titulo.setObjectName("gtitulo")
        cab.addWidget(self.lbl_titulo, 1)
        cab.addStretch()
        self.btn_cerrar = QToolButton()
        self.btn_cerrar.setText("✕")
        self.btn_cerrar.setCursor(Qt.PointingHandCursor)
        self.btn_cerrar.setToolTip("Cerrar")
        self.btn_cerrar.clicked.connect(lambda: (self.cerrado_a_mano.emit(), self.ocultar()))
        cab.addWidget(self.btn_cerrar, 0, Qt.AlignTop)
        self.capa.addLayout(cab)

        # cuerpo con scroll
        self.lbl = QLabel()
        self.lbl.setWordWrap(True)
        self.lbl.setTextFormat(Qt.RichText)
        self.lbl.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
        self.lbl.setOpenExternalLinks(False)
        self.lbl.linkActivated.connect(self._enlace)
        self.lbl.linkHovered.connect(lambda url: setattr(self, "_link_bajo_mouse", url))
        self.lbl.installEventFilter(self)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.lbl)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setStyleSheet("background: transparent;")
        self.capa.addWidget(self.scroll)

        # botones
        self.fila_botones = QHBoxLayout()
        self.fila_botones.setSpacing(6)
        self.capa.addLayout(self.fila_botones)

        # campo para escribir
        self.fila_entrada = QWidget()
        fe = QHBoxLayout(self.fila_entrada)
        fe.setContentsMargins(0, 2, 0, 0)
        fe.setSpacing(5)
        self.entrada = QLineEdit()
        self.entrada.setPlaceholderText("Escribime acá...")
        self.entrada.returnPressed.connect(self._enviar)
        fe.addWidget(self.entrada, 1)
        self.btn_micro = QPushButton("🎤")
        self.btn_micro.setObjectName("gboton")
        self.btn_micro.setCursor(Qt.PointingHandCursor)
        self.btn_micro.setToolTip("Hablame (sin internet)")
        self.btn_micro.clicked.connect(self.microfono.emit)
        self.btn_micro.hide()
        fe.addWidget(self.btn_micro)
        self.btn_enviar = QPushButton("➤")
        self.btn_enviar.setObjectName("gprimario")
        self.btn_enviar.setCursor(Qt.PointingHandCursor)
        self.btn_enviar.clicked.connect(self._enviar)
        fe.addWidget(self.btn_enviar)
        self.capa.addWidget(self.fila_entrada)
        self.fila_entrada.hide()

        self._timer_ocultar = QTimer(self)
        self._timer_ocultar.setSingleShot(True)
        self._timer_ocultar.timeout.connect(self.ocultar)
        self._restante = 0

        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(170)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        self._fade.finished.connect(self._fin_fade)
        self._ocultando = False

        temas.notificador.cambiado.connect(self._aplicar_tema)
        self._aplicar_tema()

    # ------------------------------------------------------------------ tema
    def _aplicar_tema(self):
        t = temas.actual()
        fs = int(t.get("globo_fuente_tamano", 10))
        suave = QColor(t["globo_fondo"]).darker(106).name()
        self.setStyleSheet(f"""
            QLabel {{ color: {t['globo_texto']}; background: transparent; font-size: {fs}pt; }}
            QLabel#gtitulo {{ color: {t['globo_titulo']}; font-weight: 700; }}
            QToolButton {{ color: {t['globo_titulo']}; border: none; background: transparent; font-weight: bold;
                           font-size: {fs}pt; padding: 0 2px; }}
            QToolButton:hover {{ color: {t['barra_critico']}; }}
            QPushButton#gboton {{ background: {suave}; color: {t['globo_titulo']}; border: 1px solid {t['globo_borde']};
                border-radius: 11px; padding: 3px 11px; font-weight: 600; font-size: {fs}pt; }}
            QPushButton#gboton:hover {{ background: {t['globo_titulo']}; color: {t['globo_fondo']}; }}
            QPushButton#gprimario {{ background: {t['globo_titulo']}; color: {t['globo_fondo']}; border: none;
                border-radius: 11px; padding: 4px 12px; font-weight: 700; font-size: {fs}pt; }}
            QLineEdit {{ background: {t['campo_fondo']}; color: {t['campo_texto']}; border: 1px solid {t['globo_borde']};
                border-radius: 9px; padding: 5px 8px; font-size: {fs}pt; }}
            QScrollBar:vertical {{ background: transparent; width: 8px; }}
            QScrollBar::handle:vertical {{ background: {t['globo_borde']}; border-radius: 3px; min-height: 20px; }}
            QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
        """)
        self.update()

    def _html(self, contenido: str) -> str:
        t = temas.actual()
        return (f"<style>a {{ color: {t['globo_titulo']}; font-weight: 600; }} "
                f"code {{ background: {QColor(t['globo_fondo']).darker(110).name()}; }}</style>{contenido}")

    # --------------------------------------------------------------- público
    def mostrar(self, texto: str, ancla: QRect, titulo: str = "", duracion_ms: int = 5000,
                persistente: bool = False, botones: list | None = None, entrada: bool = False,
                html: bool = False):
        """Muestra el globo apuntando a 'ancla' (geometría del personaje en pantalla).

        botones: lista de (texto, función). Al tocar uno se cierra el globo y se ejecuta la función.
        entrada: muestra un campo para escribir (señal 'enviado').
        html: el texto ya viene en HTML (si no, se interpreta como markdown simple).
        """
        self.texto = sin_formato(texto) if html else texto
        self._tiene_tabla = html and "<table" in texto
        self.titulo = titulo or ""
        self.botones = list(botones or [])
        self.modo_entrada = entrada

        self.lbl_titulo.setText(self.titulo)
        self.lbl_titulo.setVisible(bool(self.titulo))
        self.btn_cerrar.setVisible(persistente or entrada or bool(self.botones))
        self.lbl.setText(self._html(texto if html else markdown_simple(texto)))

        while self.fila_botones.count():
            item = self.fila_botones.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()                      # que no se vea ni un instante junto a los botones nuevos
                w.setParent(None)
                w.deleteLater()
        if self.botones:
            self.fila_botones.addStretch()
            for i, (etiqueta, funcion) in enumerate(self.botones):
                b = QPushButton(etiqueta)
                b.setObjectName("gprimario" if i == 0 else "gboton")
                b.setCursor(Qt.PointingHandCursor)
                b.clicked.connect(lambda _=False, f=funcion: self._boton(f))
                self.fila_botones.addWidget(b)

        self.fila_entrada.setVisible(entrada)
        self.entrada.setEnabled(True)
        self.btn_enviar.setEnabled(True)

        self._ajustar_tamano()
        self.reposicionar(ancla)

        self._timer_ocultar.stop()
        self._restante = 0 if (persistente or entrada) else duracion_ms
        if self._restante:
            self._timer_ocultar.start(self._restante)

        self._ocultando = False
        self._fade.stop()
        if not self.isVisible():
            self.setWindowOpacity(0.0)
            self.show()
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(1.0)
        self._fade.start()
        self.scroll.verticalScrollBar().setValue(0)
        if entrada:
            self.raise_()
            self.activateWindow()
            self.entrada.setFocus()

    def esperando(self, texto_html: str):
        """Modo chat: muestra 'pensando...' y bloquea el campo hasta que llegue la respuesta."""
        self.lbl.setText(self._html(texto_html))
        self.entrada.setEnabled(False)
        self.btn_enviar.setEnabled(False)
        self._ajustar_tamano()
        self.reposicionar(self._ancla)

    def ocultar(self):
        if not self.isVisible() or self._ocultando:
            return
        self._timer_ocultar.stop()
        self._ocultando = True
        self._fade.stop()
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(0.0)
        self._fade.start()

    def reposicionar(self, ancla: QRect):
        """Ubica el globo arriba del personaje (o abajo si no entra) sin salirse de la pantalla."""
        self._ancla = QRect(ancla)
        if not self.isVisible() and not self.texto and not self.modo_entrada:
            return
        pantalla = QGuiApplication.screenAt(ancla.center()) or QGuiApplication.primaryScreen()
        area = pantalla.availableGeometry()
        w, h = self.width(), self.height()
        cx = ancla.center().x()
        x = max(area.left() + 4, min(cx - w // 2, area.right() - w - 4))
        solape = int(ancla.height() * 0.12)   # los sprites suelen tener aire arriba
        y = ancla.top() - h + solape
        cola_abajo = True
        if y < area.top():
            y = ancla.bottom() - solape
            cola_abajo = False
        if cola_abajo != self.cola_abajo:
            self.cola_abajo = cola_abajo
            self._ajustar_tamano()
            h = self.height()
            y = ancla.top() - h + solape if cola_abajo else ancla.bottom() - solape
        self.cola_x = float(max(RELLENO + 10, min(cx - x, w - RELLENO - 10)))
        self.move(x, y)
        self.update()

    # ------------------------------------------------------------- interno
    def _ajustar_tamano(self):
        arriba = RELLENO + (0 if self.cola_abajo else COLA)
        abajo = RELLENO + (COLA if self.cola_abajo else 0) + SOMBRA
        self.capa.setContentsMargins(RELLENO + 2, arriba, RELLENO + 2 + SOMBRA, abajo)

        plano = self.texto
        fuente = QFont(self.font())
        fuente.setPointSize(int(temas.actual().get("globo_fuente_tamano", 10)))
        fm = QFontMetrics(fuente)
        largo_linea = max((fm.horizontalAdvance(l) for l in plano.split("\n")), default=0) + 12
        if self.modo_entrada or len(plano) > 260 or getattr(self, "_tiene_tabla", False):
            ancho = 360
        else:
            ancho = max(110, min(largo_linea, 290 if len(plano) < 120 else 330))
        ancho = max(ancho, fm.horizontalAdvance(self.titulo) + 40)
        self.lbl.setFixedWidth(ancho)
        alto_texto = self.lbl.heightForWidth(ancho)
        if alto_texto < 0:
            alto_texto = self.lbl.sizeHint().height()
        pantalla = QGuiApplication.screenAt(self._ancla.center()) or QGuiApplication.primaryScreen()
        alto_max = int(pantalla.availableGeometry().height() * 0.45)
        if alto_texto > alto_max:
            self.scroll.setFixedSize(ancho + 12, alto_max)
            self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        else:
            self.scroll.setFixedSize(ancho, alto_texto)
            self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.capa.activate()
        self.setFixedSize(self.capa.sizeHint())

    def _forma(self) -> QPainterPath:
        w = self.width() - SOMBRA
        h_cuerpo = self.height() - COLA - SOMBRA
        top = 0 if self.cola_abajo else COLA
        radio = 12 if int(temas.actual().get("radio", 7)) > 0 else 0
        cuerpo = QPainterPath()
        cuerpo.addRoundedRect(QRectF(1, top + 1, w - 2, h_cuerpo - 2), radio, radio)
        cx = self.cola_x
        if self.cola_abajo:
            base_y = top + h_cuerpo - 3
            pts = [QPointF(cx - 9, base_y), QPointF(cx + 9, base_y), QPointF(cx + 2, base_y + COLA + 1)]
        else:
            base_y = top + 3
            pts = [QPointF(cx - 9, base_y), QPointF(cx + 9, base_y), QPointF(cx + 2, base_y - COLA - 1)]
        cola = QPainterPath()
        cola.addPolygon(QPolygonF(pts))
        cola.closeSubpath()
        return cuerpo.united(cola)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        forma = self._forma()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 50))
        p.drawPath(forma.translated(SOMBRA, SOMBRA))
        p.setBrush(temas.color("globo_fondo"))
        p.setPen(QPen(temas.color("globo_borde"), 2))
        p.drawPath(forma)
        p.end()

    def eventFilter(self, obj, ev):
        # clic en el texto (no en un link) → se cierra, como si tocaras el globo
        if obj is self.lbl and ev.type() == QEvent.MouseButtonRelease and not self._link_bajo_mouse \
                and not self.modo_entrada and not self.botones:
            self.ocultar()
        return False

    def mousePressEvent(self, _e):
        if not self.modo_entrada:
            self.cerrado_a_mano.emit()
            self.ocultar()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.ocultar()
        else:
            super().keyPressEvent(e)

    def enterEvent(self, _e):
        # mientras el mouse está encima, el globo no se va (para poder leer tranquilo)
        if self._timer_ocultar.isActive():
            self._restante = max(1500, self._timer_ocultar.remainingTime())
            self._timer_ocultar.stop()

    def leaveEvent(self, _e):
        if self._restante and self.isVisible() and not self._ocultando:
            self._timer_ocultar.start(max(1500, self._restante))

    def _boton(self, funcion):
        self.ocultar()
        if funcion:
            funcion()          # en el momento: si abre otro globo, reemplaza a este sin esperar

    def _enviar(self):
        texto = self.entrada.text().strip()
        if texto and self.entrada.isEnabled():
            self.entrada.clear()
            self.enviado.emit(texto)

    def _enlace(self, url: str):
        if url.startswith("accion:"):
            self.accion.emit(url[len("accion:"):])
        elif url.startswith(("http://", "https://", "mailto:")):
            webbrowser.open(url)
        elif url.startswith("file:"):
            from .modulos.busqueda import abrir_archivo
            try:
                abrir_archivo(QUrl(url).toLocalFile())
            except OSError:
                pass

    def _fin_fade(self):
        if self._ocultando:
            self._ocultando = False
            self.modo_entrada = False
            self.hide()
            self.cerrado.emit()
