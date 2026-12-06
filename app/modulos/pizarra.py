"""Pizarra de corcho con post-its, que vive detrás del personaje.

- La pizarra se mueve desde el marco y se agranda o achica desde cualquier borde o esquina.
- Cada nota se arrastra desde su franja de arriba y se agranda desde la esquina de abajo a la derecha.
- Clic derecho en una nota: color, tamaño de letra, borrar. Los colores salen del tema (Ajustes → Apariencia).
"""
import json
import random
import uuid

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QGuiApplication, QLinearGradient, QPainter, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import QMenu, QPlainTextEdit, QWidget

from .. import temas
from ..rutas import carpeta_datos

ANCHO_NOTA, ALTO_NOTA = 170, 160
MIN_NOTA, MAX_NOTA = (110, 90), (600, 520)
MARCO = 16             # grosor del marco de madera
ALTO_BARRA = 30        # franja de arriba con el título y los botones
BORDE_AGARRE = 9       # píxeles del borde que sirven para cambiar el tamaño
ESQUINA_NOTA = 16
LETRAS = {"Chica": 9, "Normal": 11, "Grande": 14, "Enorme": 18}


def _textura_corcho(base: QColor, ancho: int = 256, alto: int = 256) -> QPixmap:
    """Textura de corcho con puntitos al azar sobre el color del tema (se repite como mosaico)."""
    pix = QPixmap(ancho, alto)
    pix.fill(base)
    p = QPainter(pix)
    azar = random.Random(42)
    r0, g0, b0 = base.red(), base.green(), base.blue()
    p.setPen(Qt.NoPen)
    for _ in range(2600):
        x, y = azar.randint(0, ancho), azar.randint(0, alto)
        r = azar.choice((1, 1, 1, 2, 2, 3))
        tono = azar.randint(-45, 35)
        p.setBrush(QColor(max(0, min(255, r0 + tono)), max(0, min(255, g0 + tono)), max(0, min(255, b0 + tono))))
        p.drawEllipse(QPointF(x, y), r, r * azar.uniform(0.6, 1.0))
    p.end()
    return pix


class PostIt(QWidget):
    cambiado = Signal()
    borrar = Signal(object)

    def __init__(self, padre, datos: dict):
        super().__init__(padre)
        self.datos = datos
        self.setMouseTracking(True)
        self._arrastre: QPoint | None = None
        self._redimension: QPoint | None = None
        self._hover = False

        self.editor = QPlainTextEdit(self)
        self.editor.setFrameStyle(0)
        self.editor.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.editor.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.editor.setPlaceholderText("Escribí acá...")
        self.editor.setPlainText(datos.get("texto", ""))
        self.editor.textChanged.connect(self._texto_cambiado)
        self._aplicar_estilo()
        self.setFixedSize(int(datos.get("w", ANCHO_NOTA)), int(datos.get("h", ALTO_NOTA)))
        self.move(datos.get("x", 20), datos.get("y", 40))

    @property
    def color(self) -> QColor:
        return temas.color_nota(self.datos.get("color", "amarillo"))

    def _aplicar_estilo(self):
        fuente = QFont("Segoe Print", int(self.datos.get("letra", 10)))
        if not QFont(fuente).exactMatch():
            fuente = QFont("Comic Sans MS", int(self.datos.get("letra", 10)))
        fuente.setStyleHint(QFont.Cursive)
        self.editor.setFont(fuente)
        self.editor.setStyleSheet(f"QPlainTextEdit {{ background: transparent; border: none; "
                                  f"color: {temas.hex_('nota_texto')}; }}")
        self.update()

    def resizeEvent(self, e):
        self.editor.setGeometry(12, 30, self.width() - 22, self.height() - 30 - ESQUINA_NOTA)
        super().resizeEvent(e)

    def _texto_cambiado(self):
        self.datos["texto"] = self.editor.toPlainText()
        self.cambiado.emit()

    def _rect_cruz(self) -> QRect:
        return QRect(self.width() - 24, 6, 18, 18)

    def _rect_esquina(self) -> QRect:
        return QRect(self.width() - ESQUINA_NOTA - 6, self.height() - ESQUINA_NOTA - 6, ESQUINA_NOTA, ESQUINA_NOTA)

    def paintEvent(self, _e):
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 45))
        p.drawRoundedRect(QRectF(5, 6, w - 7, h - 7), 3, 3)
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0, self.color.lighter(108))
        grad.setColorAt(1, self.color.darker(104))
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(QRectF(1, 2, w - 6, h - 6), 2, 2)
        p.setBrush(QColor(0, 0, 0, 14))
        p.drawRect(QRectF(1, 2, w - 6, 22))
        # chinche
        centro = QPointF(w / 2, 13)
        base = temas.color("chinche")
        rg = QRadialGradient(centro + QPointF(-2, -2), 8)
        rg.setColorAt(0, base.lighter(150))
        rg.setColorAt(1, base)
        p.setBrush(QBrush(rg))
        p.setPen(QPen(base.darker(160), 1))
        p.drawEllipse(centro, 7, 7)
        # esquina para agrandar (rayitas diagonales)
        esq = self._rect_esquina()
        p.setPen(QPen(QColor(0, 0, 0, 70 if self._hover else 35), 1.5))
        for i in (4, 8, 12):
            p.drawLine(esq.right() - i, esq.bottom(), esq.right(), esq.bottom() - i)
        if self._hover:
            r = self._rect_cruz()
            p.setPen(QPen(QColor(110, 90, 60), 2))
            p.drawLine(r.topLeft() + QPoint(4, 4), r.bottomRight() - QPoint(4, 4))
            p.drawLine(r.topRight() + QPoint(-4, 4), r.bottomLeft() + QPoint(4, -4))
        p.end()

    def enterEvent(self, _e):
        self._hover = True
        self.update()

    def leaveEvent(self, _e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        pos = e.position().toPoint()
        if e.button() != Qt.LeftButton:
            return
        if self._hover and self._rect_cruz().contains(pos):
            self.borrar.emit(self)
        elif self._rect_esquina().adjusted(-4, -4, 6, 6).contains(pos):
            self._redimension = pos
            self.raise_()
        else:
            self._arrastre = pos
            self.raise_()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        pos = e.position().toPoint()
        area = self.parent().area_notas()
        if self._redimension is not None:
            w = max(MIN_NOTA[0], min(pos.x() + 8, MAX_NOTA[0], area.right() - self.x()))
            h = max(MIN_NOTA[1], min(pos.y() + 8, MAX_NOTA[1], area.bottom() - self.y()))
            self.setFixedSize(w, h)
        elif self._arrastre is not None:
            nuevo = self.mapToParent(pos - self._arrastre)
            nuevo.setX(max(area.left(), min(nuevo.x(), area.right() - self.width())))
            nuevo.setY(max(area.top(), min(nuevo.y(), area.bottom() - self.height())))
            self.move(nuevo)
        elif self._rect_esquina().adjusted(-4, -4, 6, 6).contains(pos):
            self.setCursor(Qt.SizeFDiagCursor)
        else:
            self.setCursor(Qt.PointingHandCursor if self._hover and self._rect_cruz().contains(pos)
                           else Qt.OpenHandCursor)

    def mouseReleaseEvent(self, _e):
        if self._arrastre is not None or self._redimension is not None:
            self._arrastre = self._redimension = None
            self.setCursor(Qt.OpenHandCursor)
            self.datos.update(x=self.x(), y=self.y(), w=self.width(), h=self.height())
            self.cambiado.emit()

    def contextMenuEvent(self, e):
        m = QMenu(self)
        for i, nombre in enumerate(temas.NOMBRES_NOTAS, 1):
            pix = QPixmap(14, 14)
            pix.fill(temas.color(f"nota_{i}"))
            a = m.addAction(f"Color {i}")
            a.setIcon(pix)
            a.triggered.connect(lambda _=False, n=nombre: self._cambiar("color", n))
        sub = m.addMenu("🔠  Letra")
        for etiqueta, tam in LETRAS.items():
            a = sub.addAction(etiqueta)
            a.setCheckable(True)
            a.setChecked(int(self.datos.get("letra", 10)) == tam)
            a.triggered.connect(lambda _=False, t=tam: self._cambiar("letra", t))
        m.addAction("↩️  Tamaño original").triggered.connect(self._tamano_original)
        m.addSeparator()
        m.addAction("🗑  Borrar nota").triggered.connect(lambda: self.borrar.emit(self))
        m.exec(e.globalPos())

    def _cambiar(self, clave, valor):
        self.datos[clave] = valor
        self._aplicar_estilo()
        self.cambiado.emit()

    def _tamano_original(self):
        self.setFixedSize(ANCHO_NOTA, ALTO_NOTA)
        self.datos.update(w=ANCHO_NOTA, h=ALTO_NOTA)
        self.cambiado.emit()


class Pizarra(QWidget):
    """La pizarra: una ventana sin bordes con marco de madera y fondo de corcho."""

    def __init__(self, asistente):
        super().__init__(None)
        self.asistente = asistente
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Pizarra · Asistente Virtual")
        self.setMinimumSize(320, 260)
        self.setMouseTracking(True)
        self.ruta = carpeta_datos() / "notas.json"
        self.notas: list[PostIt] = []
        self._arrastre: QPoint | None = None
        self._borde: str = ""                # bordes que se están arrastrando para cambiar el tamaño ("", "d", "ia"...)
        self._geom_inicial = QRect()
        self._mouse_inicial = QPoint()
        self.corcho = _textura_corcho(temas.color("pizarra_corcho"))

        self._timer_guardar = QTimer(self)
        self._timer_guardar.setSingleShot(True)
        self._timer_guardar.timeout.connect(self.guardar)

        self.resize(560, 400)
        self._cargar()
        temas.notificador.cambiado.connect(self._tema_cambiado)

    def _tema_cambiado(self):
        self.corcho = _textura_corcho(temas.color("pizarra_corcho"))
        for n in self.notas:
            n._aplicar_estilo()
        self.update()

    # --------------------------------------------------------------- datos
    def _cargar(self):
        datos = []
        if self.ruta.exists():
            try:
                datos = json.loads(self.ruta.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError) as e:
                print(f"[pizarra] No pude leer {self.ruta}: {e}")
        for d in datos:
            self._crear_widget(d)

    def guardar(self):
        datos = [n.datos for n in self.notas]
        self.ruta.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
        self.asistente.config["pizarra_geom"] = [self.x(), self.y(), self.width(), self.height()]
        self.asistente.config.guardar()

    def _guardar_luego(self):
        self._timer_guardar.start(700)

    def _crear_widget(self, datos: dict) -> PostIt:
        nota = PostIt(self, datos)
        nota.cambiado.connect(self._guardar_luego)
        nota.borrar.connect(self._borrar)
        nota.show()
        self.notas.append(nota)
        return nota

    @property
    def cantidad(self) -> int:
        return len(self.notas)

    def textos(self) -> list[str]:
        return [n.datos.get("texto", "").strip() for n in self.notas if n.datos.get("texto", "").strip()]

    # ------------------------------------------------------------- acciones
    def nueva_nota(self, texto: str = "", color: str | None = None, enfocar: bool = True) -> PostIt:
        self.mostrar()
        area = self.area_notas()
        libres = []
        for y in range(area.top(), area.bottom() - ALTO_NOTA + 1, ALTO_NOTA + 8):
            for x in range(area.left(), area.right() - ANCHO_NOTA + 1, ANCHO_NOTA + 8):
                r = QRect(x, y, ANCHO_NOTA, ALTO_NOTA)
                if not any(r.intersects(n.geometry()) for n in self.notas):
                    libres.append((x, y))
        if libres:
            x, y = libres[0]
        else:
            x = random.randint(area.left(), max(area.left(), area.right() - ANCHO_NOTA))
            y = random.randint(area.top(), max(area.top(), area.bottom() - ALTO_NOTA))
        datos = {"id": uuid.uuid4().hex[:8], "texto": texto, "x": x, "y": y, "w": ANCHO_NOTA, "h": ALTO_NOTA,
                 "color": color or random.choice(temas.NOMBRES_NOTAS), "letra": 10}
        nota = self._crear_widget(datos)
        nota.raise_()
        if enfocar:
            self.activateWindow()
            nota.editor.setFocus()
        self.update()
        self.guardar()
        return nota

    def _borrar(self, nota: PostIt):
        self.notas.remove(nota)
        nota.deleteLater()
        self.guardar()
        self.update()
        if not self.notas:
            self.asistente.decir("Pizarra vacía. ¡Todo hecho! 🎉")
            QTimer.singleShot(1500, self.hide)

    def mostrar(self):
        if not self.isVisible():
            geom = self.asistente.config["pizarra_geom"]
            if geom and len(geom) == 4 and QGuiApplication.screenAt(QPoint(geom[0] + 40, geom[1] + 20)):
                self.setGeometry(*geom)
            else:
                self._ubicar_detras_del_personaje()
        self.show()
        self.raise_()
        self.asistente.personaje.raise_()      # el personaje siempre adelante
        self.asistente.config["pizarra_visible"] = True
        self.asistente.config.guardar()

    def ocultar(self):
        self.guardar()
        self.hide()
        self.asistente.config["pizarra_visible"] = False
        self.asistente.config.guardar()

    def alternar(self):
        if self.isVisible():
            self.ocultar()
        else:
            self.mostrar()

    def _ubicar_detras_del_personaje(self):
        """La pizarra aparece detrás y arriba del personaje, como si estuviera parado delante."""
        g = self.asistente.personaje.frameGeometry()
        area = (QGuiApplication.screenAt(g.center()) or QGuiApplication.primaryScreen()).availableGeometry()
        x = g.center().x() - self.width() + 90
        y = g.bottom() - self.height() - 10
        x = max(area.left() + 8, min(x, area.right() - self.width() - 8))
        y = max(area.top() + 8, min(y, area.bottom() - self.height() - 8))
        self.move(x, y)

    # --------------------------------------------------------------- dibujo
    def area_notas(self) -> QRect:
        return QRect(MARCO + 4, MARCO + ALTO_BARRA, self.width() - 2 * MARCO - 8,
                     self.height() - 2 * MARCO - ALTO_BARRA - 4)

    def _rect_boton(self, i: int) -> QRect:
        return QRect(self.width() - MARCO - 32 * (i + 1), MARCO + 4, 26, 22)

    def resizeEvent(self, e):
        area = self.area_notas()
        for n in self.notas:      # que ninguna nota quede afuera
            n.move(max(area.left(), min(n.x(), area.right() - n.width())),
                   max(area.top(), min(n.y(), area.bottom() - n.height())))
        super().resizeEvent(e)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -4, -4)
        radio = 10 if int(temas.actual().get("radio", 7)) > 0 else 0
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawRoundedRect(r.translated(3, 4), radio, radio)
        marco = temas.color("pizarra_marco")
        madera = QLinearGradient(0, 0, 0, self.height())
        madera.setColorAt(0, marco.lighter(112))
        madera.setColorAt(1, marco.darker(118))
        p.setBrush(QBrush(madera))
        p.setPen(QPen(marco.darker(170), 2))
        p.drawRoundedRect(r, radio, radio)
        interior = r.adjusted(MARCO - 2, MARCO - 2, -(MARCO - 2), -(MARCO - 2))
        p.setPen(QPen(marco.darker(140), 2))
        p.setBrush(QBrush(self.corcho))
        p.drawRoundedRect(interior, 4 if radio else 0, 4 if radio else 0)
        titulo = temas.color("pizarra_titulo")
        p.setPen(titulo)
        f = QFont(self.font())
        f.setBold(True)
        f.setPointSize(10)
        p.setFont(f)
        p.drawText(QRect(MARCO + 10, MARCO + 4, 250, 22), Qt.AlignVCenter | Qt.AlignLeft,
                   f"📌 Notas ({len(self.notas)})")
        for i, simbolo in enumerate(("—", "+")):
            br = self._rect_boton(i)
            p.setBrush(QColor(255, 248, 230, 220))
            p.setPen(QPen(marco.darker(150), 1))
            p.drawRoundedRect(QRectF(br), 6 if radio else 0, 6 if radio else 0)
            p.setPen(QColor(70, 45, 20))
            p.drawText(br, Qt.AlignCenter, simbolo)
        # agarradera de la esquina (para que se note que se puede agrandar)
        p.setPen(QPen(marco.lighter(160), 2))
        for i in (6, 11, 16):
            p.drawLine(self.width() - 6 - i, self.height() - 6, self.width() - 6, self.height() - 6 - i)
        if not self.notas:
            p.setPen(QColor(255, 250, 235))
            p.drawText(self.area_notas(), Qt.AlignCenter, "Tocá + para agregar una nota")
        p.end()

    # ------------------------------------------------------- mover / agrandar
    def _bordes_en(self, pos: QPoint) -> str:
        b = ""
        if pos.y() <= BORDE_AGARRE:
            b += "a"
        elif pos.y() >= self.height() - BORDE_AGARRE - 2:
            b += "b"
        if pos.x() <= BORDE_AGARRE:
            b += "i"
        elif pos.x() >= self.width() - BORDE_AGARRE - 2:
            b += "d"
        return b

    @staticmethod
    def _cursor_para(bordes: str):
        return {"a": Qt.SizeVerCursor, "b": Qt.SizeVerCursor, "i": Qt.SizeHorCursor, "d": Qt.SizeHorCursor,
                "ai": Qt.SizeFDiagCursor, "bd": Qt.SizeFDiagCursor, "ad": Qt.SizeBDiagCursor,
                "bi": Qt.SizeBDiagCursor}.get(bordes, Qt.ArrowCursor)

    def mousePressEvent(self, e):
        pos = e.position().toPoint()
        if e.button() != Qt.LeftButton:
            return
        bordes = self._bordes_en(pos)
        if bordes:
            self._borde = bordes
            self._geom_inicial = self.geometry()
            self._mouse_inicial = e.globalPosition().toPoint()
        elif self._rect_boton(1).contains(pos):
            self.nueva_nota()
        elif self._rect_boton(0).contains(pos):
            self.ocultar()
        else:
            self._arrastre = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        global_pos = e.globalPosition().toPoint()
        if self._borde:
            g = QRect(self._geom_inicial)
            d = global_pos - self._mouse_inicial
            minw, minh = self.minimumWidth(), self.minimumHeight()
            if "d" in self._borde:
                g.setWidth(max(minw, self._geom_inicial.width() + d.x()))
            if "b" in self._borde:
                g.setHeight(max(minh, self._geom_inicial.height() + d.y()))
            if "i" in self._borde:
                g.setLeft(min(self._geom_inicial.right() - minw, self._geom_inicial.left() + d.x()))
            if "a" in self._borde:
                g.setTop(min(self._geom_inicial.bottom() - minh, self._geom_inicial.top() + d.y()))
            self.setGeometry(g)
        elif self._arrastre is not None:
            self.move(global_pos - self._arrastre)
        else:
            self.setCursor(self._cursor_para(self._bordes_en(e.position().toPoint())))

    def mouseReleaseEvent(self, _e):
        if self._arrastre is not None or self._borde:
            self._arrastre = None
            self._borde = ""
            self.asistente.personaje.raise_()
            self.guardar()

    def leaveEvent(self, _e):
        if not self._borde:
            self.unsetCursor()

    def mouseDoubleClickEvent(self, e):
        if self.area_notas().contains(e.position().toPoint()):
            self.nueva_nota()

    def contextMenuEvent(self, e):
        m = QMenu(self)
        m.addAction("➕  Nueva nota").triggered.connect(lambda: self.nueva_nota())
        m.addAction("🧹  Acomodar notas").triggered.connect(self.acomodar)
        m.addAction("📍  Poner detrás del personaje").triggered.connect(self._ubicar_detras_del_personaje)
        m.addAction("🎨  Cambiar colores...").triggered.connect(self._abrir_colores)
        m.addAction("🙈  Ocultar pizarra").triggered.connect(self.ocultar)
        m.exec(e.globalPos())

    def acomodar(self):
        """Ordena las notas en grilla."""
        area = self.area_notas()
        x, y, alto_fila = area.left(), area.top(), 0
        for n in self.notas:
            if x + n.width() > area.right() and x > area.left():
                x, y = area.left(), y + alto_fila + 8
                alto_fila = 0
            n.move(x, min(y, max(area.top(), area.bottom() - n.height())))
            n.datos.update(x=n.x(), y=n.y())
            x += n.width() + 8
            alto_fila = max(alto_fila, n.height())
        self.guardar()

    def _abrir_colores(self):
        v = self.asistente.ventana_ajustes()
        v.mostrar()
        v.pestanas.setCurrentIndex(v.indice_pestana_apariencia)
