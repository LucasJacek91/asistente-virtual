"""Historial del chat (ventana opcional). La charla normal ocurre en el globo del personaje;
esta ventana solo se abre si la pedís (link "historial" en el globo, o Personaje → Historial del chat)."""
import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QTextBrowser, QVBoxLayout

from .. import temas, voz
from ..tareas import en_segundo_plano
from ..texto import markdown_simple, sin_formato
from ..ventana_base import VentanaBase


class VentanaChat(VentanaBase):
    def __init__(self, asistente):
        super().__init__(asistente, "chat", "Historial del chat", 520, 640)
        self.ocupado = False

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(16, 14, 16, 12)
        cab = QHBoxLayout()
        cab.addLayout(self.encabezado("📜 Historial del chat"), 1)
        b = QPushButton("🧹 Nueva charla")
        b.clicked.connect(self._nueva)
        cab.addWidget(b, 0, Qt.AlignTop)
        raiz.addLayout(cab)
        self.estado = QLabel()
        self.estado.setObjectName("ayuda")
        self.estado.setWordWrap(True)
        raiz.addWidget(self.estado)

        self.vista = QTextBrowser()
        self.vista.setOpenLinks(False)
        self.vista.anchorClicked.connect(lambda url: self.asistente.globo._enlace(url.toString()))
        raiz.addWidget(self.vista, 1)

        fila = QHBoxLayout()
        self.entrada = QLineEdit()
        self.entrada.setObjectName("grande")
        self.entrada.setPlaceholderText("Escribí acá... (ej: abrime firefox)")
        self.entrada.returnPressed.connect(lambda: self.enviar(self.entrada.text()))
        fila.addWidget(self.entrada, 1)
        self.boton = QPushButton("Enviar")
        self.boton.setObjectName("primario")
        self.boton.setMinimumHeight(40)
        self.boton.clicked.connect(lambda: self.enviar(self.entrada.text()))
        fila.addWidget(self.boton)
        raiz.addLayout(fila)
        temas.notificador.cambiado.connect(self.refrescar)

    @property
    def cerebro(self):
        return self.asistente.cerebro

    def _burbuja(self, quien: str, texto: str) -> str:
        t = temas.actual()
        if quien == "yo":
            return (f"<table width='100%' cellspacing='0' cellpadding='0'><tr><td width='18%'></td>"
                    f"<td align='right'><table cellpadding='9' style='background:{t['acento']}'><tr><td "
                    f"style='color:{t['acento_texto']}'>{html.escape(texto)}</td></tr></table></td></tr></table>")
        cuerpo = texto if texto.lstrip().startswith("<table") else markdown_simple(voz.aplicar(texto, self.asistente.config))
        return (f"<table width='100%' cellspacing='0' cellpadding='0'><tr><td>"
                f"<table cellpadding='9' style='background:{t['seleccion']}; color:{t['seleccion_texto']}'><tr><td>"
                f"🤖 {cuerpo}</td></tr></table></td><td width='12%'></td></tr></table>")

    def refrescar(self):
        self.vista.clear()
        if not self.asistente.historial_chat:
            self.vista.append(self._burbuja("bot", "Todavía no charlamos. Escribí abajo o hacé doble clic en mí 😊"))
        for quien, texto in self.asistente.historial_chat:
            self.vista.append(self._burbuja(quien, texto) + "<div style='font-size:4pt'>&nbsp;</div>")
        self.vista.verticalScrollBar().setValue(self.vista.verticalScrollBar().maximum())
        self.estado.setText(self.cerebro.descripcion_ia())

    def _nueva(self):
        self.cerebro.reiniciar()
        self.asistente.historial_chat.clear()
        self.refrescar()

    def enviar(self, texto: str):
        texto = texto.strip()
        if not texto or self.ocupado:
            return
        self.entrada.clear()
        self.asistente.historial_chat.append(("yo", texto))
        self.refrescar()
        self.ocupado = True
        self.boton.setEnabled(False)
        self.estado.setText("Pensando... 🤔")
        self.asistente.pensar()
        en_segundo_plano(self.cerebro.procesar, texto, al_terminar=self._respuesta, al_fallar=self._fallo)

    def _respuesta(self, r):
        self._listo()
        self.asistente.historial_chat.append(("bot", r.texto))
        self.refrescar()
        corto = sin_formato(r.texto)
        if len(corto) > 150 or "\n" in corto.strip() or r.html:
            corto = "Te contesté en el historial 📜"
        if r.animo == "tonto":
            self.asistente.error(corto)
        else:
            self.asistente.exito()
            self.asistente.responder(corto)

    def _fallo(self, e: Exception):
        self._listo()
        self.asistente.historial_chat.append(("bot", f"Uy, algo falló: {e}"))
        self.refrescar()
        self.asistente.error(f"No pude responder 😵\n{e}")

    def _listo(self):
        self.ocupado = False
        self.boton.setEnabled(True)
        self.entrada.setFocus()

    def mostrar(self):
        super().mostrar()
        self.refrescar()
        self.entrada.setFocus()
