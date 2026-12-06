"""Pestaña de Ajustes → Apariencia: temas y colores de cada parte (como Windows 98)."""
import copy

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QFontComboBox, QFormLayout, QHBoxLayout,
                               QInputDialog, QLabel, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from . import temas


class VistaPrevia(QWidget):
    """Mini escena con todos los elementos. Clic en una parte = elegir ese elemento (como en Windows 98)."""
    elemento_tocado = Signal(str)
    doble_clic = Signal(str)

    def __init__(self):
        super().__init__()
        self.tema = copy.deepcopy(temas.actual())
        self.zonas: list[tuple[QRect, str]] = []
        self.setMinimumSize(360, 300)
        self.setCursor(Qt.PointingHandCursor)

    def set_tema(self, tema: dict):
        self.tema = tema
        self.update()

    def c(self, clave) -> QColor:
        return QColor(self.tema.get(clave, "#ff00ff"))

    def _zona(self, rect, clave):
        self.zonas.insert(0, (QRect(rect), clave))     # las últimas dibujadas tienen prioridad

    def paintEvent(self, _e):
        self.zonas = []
        t = self.tema
        radio = int(t.get("radio", 7))
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        fuente = QFont(t.get("fuente", "Segoe UI"), int(t.get("fuente_tamano", 10)))
        p.setFont(fuente)

        # ventana
        ven = QRect(4, 4, 200, 196)
        p.setPen(QPen(self.c("borde"), 1))
        p.setBrush(self.c("ventana_fondo"))
        p.drawRoundedRect(ven, radio, radio)
        self._zona(ven, "ventana_fondo")
        p.setPen(self.c("borde"))
        p.drawLine(ven.left(), ven.bottom() + 1, ven.right(), ven.bottom() + 1)
        self._zona(QRect(ven.left(), ven.bottom() - 2, ven.width(), 4), "borde")
        f = QFont(fuente)
        f.setBold(True)
        f.setPointSize(int(t.get("fuente_tamano", 10)) + 3)
        p.setFont(f)
        p.setPen(self.c("acento"))
        r = QRect(14, 10, 180, 24)
        p.drawText(r, Qt.AlignVCenter, "Ventana")
        self._zona(r, "acento")
        p.setFont(fuente)
        p.setPen(self.c("ventana_texto"))
        r = QRect(14, 34, 180, 18)
        p.drawText(r, Qt.AlignVCenter, "Texto normal")
        self._zona(r, "ventana_texto")
        p.setPen(self.c("texto_suave"))
        r = QRect(14, 52, 180, 16)
        p.drawText(r, Qt.AlignVCenter, "texto secundario")
        self._zona(r, "texto_suave")
        # campo con selección
        campo = QRect(14, 72, 180, 54)
        p.setPen(QPen(self.c("borde"), 1))
        p.setBrush(self.c("campo_fondo"))
        p.drawRoundedRect(campo, max(0, radio - 1), max(0, radio - 1))
        self._zona(campo, "campo_fondo")
        p.setPen(self.c("campo_texto"))
        r = QRect(22, 76, 160, 20)
        p.drawText(r, Qt.AlignVCenter, "Un campo de texto")
        self._zona(r, "campo_texto")
        sel = QRect(16, 100, 176, 22)
        p.fillRect(sel, self.c("seleccion"))
        self._zona(sel, "seleccion")
        p.setPen(self.c("seleccion_texto"))
        r = QRect(22, 100, 160, 22)
        p.drawText(r, Qt.AlignVCenter, "Seleccionado")
        self._zona(QRect(22, 103, 90, 16), "seleccion_texto")
        # botón
        boton = QRect(14, 134, 84, 28)
        p.setPen(Qt.NoPen)
        p.setBrush(self.c("acento"))
        p.drawRoundedRect(boton, radio, radio)
        self._zona(boton, "acento")
        p.setPen(self.c("acento_texto"))
        p.drawText(boton, Qt.AlignCenter, "Botón")
        self._zona(QRect(34, 140, 44, 16), "acento_texto")
        # barras
        for i, clave in enumerate(("barra_ok", "barra_alto", "barra_critico")):
            b = QRect(108, 136 + i * 9, 86, 6)
            p.setPen(Qt.NoPen)
            p.setBrush(self.c("borde"))
            p.drawRoundedRect(b, 3, 3)
            p.setBrush(self.c(clave))
            p.drawRoundedRect(QRect(b.left(), b.top(), int(b.width() * (0.4 + i * 0.25)), b.height()), 3, 3)
            self._zona(b.adjusted(0, -2, 0, 2), clave)
        # globo
        g = QRectF(214, 10, 140, 74)
        camino = QPainterPath()
        camino.addRoundedRect(g, 10 if radio else 0, 10 if radio else 0)
        cola = QPainterPath()
        cola.addPolygon(QPolygonF([QPointF(270, g.bottom() - 2), QPointF(286, g.bottom() - 2), QPointF(276, g.bottom() + 12)]))
        camino = camino.united(cola)
        p.setPen(QPen(self.c("globo_borde"), 2))
        p.setBrush(self.c("globo_fondo"))
        p.drawPath(camino)
        self._zona(g.toRect(), "globo_fondo")
        self._zona(QRect(g.toRect().left() - 3, g.toRect().top() - 3, 6, 80), "globo_borde")
        f = QFont(fuente)
        f.setBold(True)
        f.setPointSize(int(t.get("globo_fuente_tamano", 10)))
        p.setFont(f)
        p.setPen(self.c("globo_titulo"))
        r = QRect(224, 16, 120, 18)
        p.drawText(r, Qt.AlignVCenter, "Título del globo")
        self._zona(r, "globo_titulo")
        f.setBold(False)
        p.setFont(f)
        p.setPen(self.c("globo_texto"))
        r = QRect(224, 36, 124, 40)
        p.drawText(r, Qt.TextWordWrap, "¡Hola! Así me ven cuando hablo 😄")
        self._zona(r, "globo_texto")
        # pizarra
        piz = QRect(214, 104, 140, 96)
        p.setPen(QPen(self.c("pizarra_marco").darker(160), 1))
        p.setBrush(self.c("pizarra_marco"))
        p.drawRoundedRect(piz, 6 if radio else 0, 6 if radio else 0)
        self._zona(piz, "pizarra_marco")
        corcho = piz.adjusted(8, 18, -8, -8)
        p.setBrush(self.c("pizarra_corcho"))
        p.drawRect(corcho)
        self._zona(corcho, "pizarra_corcho")
        p.setFont(fuente)
        p.setPen(self.c("pizarra_titulo"))
        r = QRect(222, 104, 100, 18)
        p.drawText(r, Qt.AlignVCenter, "📌 Notas")
        self._zona(r, "pizarra_titulo")
        for i in range(6):
            n = QRect(corcho.left() + 4 + (i % 3) * 40, corcho.top() + 4 + (i // 3) * 33, 36, 29)
            p.setPen(Qt.NoPen)
            p.setBrush(self.c(f"nota_{i + 1}"))
            p.drawRect(n)
            self._zona(n, f"nota_{i + 1}")
            p.setBrush(self.c("chinche"))
            p.drawEllipse(QPointF(n.center().x(), n.top() + 4), 3, 3)
            self._zona(QRect(n.center().x() - 4, n.top(), 8, 8), "chinche")
            if i == 0:
                fn = QFont(fuente)
                fn.setPointSize(7)
                p.setFont(fn)
                p.setPen(self.c("nota_texto"))
                p.drawText(n.adjusted(3, 9, 0, 0), Qt.AlignLeft, "nota")
                self._zona(n.adjusted(3, 10, -10, -6), "nota_texto")
        p.end()

    def _clave_en(self, pos) -> str | None:
        for rect, clave in self.zonas:
            if rect.contains(pos):
                return clave
        return None

    def mousePressEvent(self, e):
        clave = self._clave_en(e.position().toPoint())
        if clave:
            self.elemento_tocado.emit(clave)

    def mouseDoubleClickEvent(self, e):
        clave = self._clave_en(e.position().toPoint())
        if clave:
            self.doble_clic.emit(clave)


class PestanaApariencia(QWidget):
    def __init__(self, asistente):
        super().__init__()
        self.asistente = asistente
        self.c = asistente.config
        self.tema = temas.desde_config(self.c)

        caja = QHBoxLayout(self)
        caja.setContentsMargins(16, 16, 16, 16)
        izq = QVBoxLayout()
        caja.addLayout(izq, 1)
        fila = QHBoxLayout()
        fila.addWidget(QLabel("Tema:"))
        self.combo_tema = QComboBox()
        fila.addWidget(self.combo_tema, 1)
        izq.addLayout(fila)
        self.vista = VistaPrevia()
        self.vista.set_tema(self.tema)
        self.vista.elemento_tocado.connect(self._elegir_elemento)
        self.vista.doble_clic.connect(lambda k: (self._elegir_elemento(k), self._elegir_color()))
        izq.addWidget(self.vista, 1)
        ayuda = QLabel("Tocá una parte de la vista previa para elegirla (doble clic: cambiar su color).")
        ayuda.setObjectName("ayuda")
        ayuda.setWordWrap(True)
        izq.addWidget(ayuda)

        der = QFormLayout()
        der.setVerticalSpacing(9)
        caja.addLayout(der)
        self.combo_elemento = QComboBox()
        for clave, nombre in temas.ELEMENTOS:
            self.combo_elemento.addItem(nombre, clave)
        self.combo_elemento.currentIndexChanged.connect(self._mostrar_color)
        der.addRow("Elemento:", self.combo_elemento)
        self.boton_color = QPushButton()
        self.boton_color.clicked.connect(self._elegir_color)
        der.addRow("Color:", self.boton_color)
        self.fuente = QFontComboBox()
        self.fuente.currentFontChanged.connect(lambda f: self._cambiar("fuente", f.family()))
        der.addRow("Letra:", self.fuente)
        self.tam_ventanas = QSpinBox()
        self.tam_ventanas.setRange(8, 16)
        self.tam_ventanas.setSuffix(" pt")
        self.tam_ventanas.valueChanged.connect(lambda v: self._cambiar("fuente_tamano", v))
        der.addRow("Tamaño (ventanas):", self.tam_ventanas)
        self.tam_globo = QSpinBox()
        self.tam_globo.setRange(8, 20)
        self.tam_globo.setSuffix(" pt")
        self.tam_globo.valueChanged.connect(lambda v: self._cambiar("globo_fuente_tamano", v))
        der.addRow("Tamaño (globo):", self.tam_globo)
        self.redondeado = QCheckBox("Esquinas redondeadas")
        self.redondeado.toggled.connect(lambda v: self._cambiar("radio", 7 if v else 0))
        der.addRow("", self.redondeado)
        botones = QVBoxLayout()
        for texto, funcion, nombre in (("💾 Guardar como tema nuevo...", self._guardar_como, ""),
                                       ("↩️ Deshacer mis cambios", self._restablecer, ""),
                                       ("🗑 Borrar este tema", self._borrar, "peligro")):
            b = QPushButton(texto)
            if nombre:
                b.setObjectName(nombre)
            b.clicked.connect(funcion)
            botones.addWidget(b)
        der.addRow("", botones)
        self.nota = QLabel("Los cambios se aplican al tocar «Guardar».")
        self.nota.setObjectName("ayuda")
        self.nota.setWordWrap(True)
        der.addRow("", self.nota)

        self._llenar_temas(self.c["tema"])
        self.combo_tema.currentTextChanged.connect(self._cambiar_tema_base)
        self._sincronizar_controles()

    # --------------------------------------------------------------- helpers
    def _llenar_temas(self, elegido: str):
        self.combo_tema.blockSignals(True)
        self.combo_tema.clear()
        for nombre in temas.todos(self.c):
            self.combo_tema.addItem(nombre)
        self.combo_tema.setCurrentText(elegido if elegido in temas.todos(self.c) else temas.TEMA_POR_DEFECTO)
        self.combo_tema.blockSignals(False)

    def _sincronizar_controles(self):
        for w in (self.fuente, self.tam_ventanas, self.tam_globo, self.redondeado):
            w.blockSignals(True)
        self.fuente.setCurrentFont(QFont(self.tema.get("fuente", "Segoe UI")))
        self.tam_ventanas.setValue(int(self.tema.get("fuente_tamano", 10)))
        self.tam_globo.setValue(int(self.tema.get("globo_fuente_tamano", 10)))
        self.redondeado.setChecked(int(self.tema.get("radio", 7)) > 0)
        for w in (self.fuente, self.tam_ventanas, self.tam_globo, self.redondeado):
            w.blockSignals(False)
        self._mostrar_color()
        self.vista.set_tema(self.tema)

    def _mostrar_color(self):
        clave = self.combo_elemento.currentData()
        color = self.tema.get(clave, "#000000")
        pix = QPixmap(36, 18)
        pix.fill(QColor(color))
        self.boton_color.setIcon(pix)
        self.boton_color.setIconSize(pix.size())
        self.boton_color.setText(f"  {color.upper()}  (cambiar...)")

    def _elegir_elemento(self, clave: str):
        i = self.combo_elemento.findData(clave)
        if i >= 0:
            self.combo_elemento.setCurrentIndex(i)

    def _elegir_color(self):
        clave = self.combo_elemento.currentData()
        actual = QColor(self.tema.get(clave, "#000000"))
        nuevo = QColorDialog.getColor(actual, self, f"Color: {self.combo_elemento.currentText()}")
        if nuevo.isValid():
            self._cambiar(clave, nuevo.name())
            self._mostrar_color()

    def _cambiar(self, clave, valor):
        self.tema[clave] = valor
        self.vista.set_tema(self.tema)

    def _cambiar_tema_base(self, nombre: str):
        base = temas.todos(self.c).get(nombre)
        if base:
            self.tema = {**copy.deepcopy(temas._BASE), **copy.deepcopy(base)}
            self._sincronizar_controles()

    def _restablecer(self):
        self._cambiar_tema_base(self.combo_tema.currentText())

    def _guardar_como(self):
        nombre, ok = QInputDialog.getText(self, "Guardar tema", "Nombre del tema:", text="Mi tema")
        nombre = nombre.strip()
        if not ok or not nombre:
            return
        if nombre in temas.TEMAS:
            nombre += " (mío)"
        guardados = dict(self.c["temas_guardados"] or {})
        guardados[nombre] = copy.deepcopy(self.tema)
        self.c["temas_guardados"] = guardados
        self._llenar_temas(nombre)
        self.nota.setText(f"Tema «{nombre}» creado. Tocá «Guardar» para usarlo.")

    def _borrar(self):
        nombre = self.combo_tema.currentText()
        guardados = dict(self.c["temas_guardados"] or {})
        if nombre not in guardados:
            self.nota.setText("Los temas que vienen incluidos no se pueden borrar (pero sí modificar).")
            return
        guardados.pop(nombre)
        self.c["temas_guardados"] = guardados
        self._llenar_temas(temas.TEMA_POR_DEFECTO)
        self._cambiar_tema_base(temas.TEMA_POR_DEFECTO)

    def guardar(self):
        """Pasa lo elegido a la config (se aplica en asistente.ajustes_cambiados)."""
        nombre = self.combo_tema.currentText()
        base = {**temas._BASE, **temas.todos(self.c).get(nombre, temas.TEMAS[temas.TEMA_POR_DEFECTO])}
        self.c["tema"] = nombre
        self.c["tema_retoques"] = {k: v for k, v in self.tema.items() if base.get(k) != v}
