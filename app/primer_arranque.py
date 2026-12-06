"""Bienvenida guiada: se muestra una sola vez (o desde el menú → Personaje → Repetir la bienvenida).

Cuatro pasos cortos: quién sos y cómo me llamo, cómo me veo, la voz y qué cosas puedo mirar.
Lo que mira tu PC (ventana activa, portapapeles) arranca APAGADO y se explica qué hace cada cosa."""
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QRadioButton, QStackedWidget, QVBoxLayout, QWidget)

from . import skin as modulo_skin

# (clave de config, texto, explicación, marcado por defecto)
MODULOS = [
    ("resumen_al_iniciar", "📋 Resumen del día al saludarte",
     "El primer saludo del día trae tus recordatorios y el clima. No sale de tu PC, salvo el clima.", True),
    ("clima_en_saludo", "🌤 Clima",
     "Consulta el pronóstico de tu ciudad por internet (Open-Meteo, sin cuenta). Solo se envía el nombre de la ciudad.",
     True),
    ("alertas_sistema", "🔋 Alertas de la PC",
     "Te avisa si queda poca batería, poco disco o la PC anda muy cargada. Todo local.", True),
    ("memoria_activa", "🧠 Memoria",
     "Aprende datos que le contás (tu cumpleaños, lo que te gusta). Se guarda solo en tu PC y lo podés borrar.", True),
    ("reacciones", "👀 Comentar lo que hacés",
     "Mira el nombre de la ventana en uso (juegos, sitios, programas) para hacer comentarios. No guarda nada.", False),
    ("portapapeles", "📎 Ayuda al copiar",
     "Mira lo que copiás para ofrecerte cosas (fechas, links, cuentas). No lo guarda ni lo envía.", False),
    ("iniciar_con_windows", "🚀 Abrirme al encender la PC", "Se agrega al inicio de Windows.", False),
]


class Bienvenida(QDialog):
    def __init__(self, asistente, parent=None):
        super().__init__(parent)
        self.asistente = asistente
        self.c = asistente.config
        self.setWindowTitle("¡Bienvenido/a!")
        self.setModal(True)
        self.setMinimumSize(600, 520)
        self.configurar_voz_despues = False
        self._skin_elegida_a_mano = False

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(22, 18, 22, 16)
        self.titulo = QLabel()
        self.titulo.setStyleSheet("font-size: 18px; font-weight: bold;")
        self.pasos = QLabel()
        self.pasos.setStyleSheet("opacity: 0.7;")
        raiz.addWidget(self.titulo)
        raiz.addWidget(self.pasos)
        self.paginas = QStackedWidget()
        raiz.addWidget(self.paginas, 1)

        self._pagina_nombres()
        self._pagina_apariencia()
        self._pagina_voz()
        self._pagina_modulos()

        pie = QHBoxLayout()
        self.saltar = QPushButton("Saltar (usar todo por defecto)")
        self.saltar.setFlat(True)
        self.saltar.clicked.connect(self._saltar)
        self.atras = QPushButton("← Atrás")
        self.atras.clicked.connect(lambda: self._ir(self.paginas.currentIndex() - 1))
        self.siguiente = QPushButton("Siguiente →")
        self.siguiente.setDefault(True)
        self.siguiente.clicked.connect(self._siguiente)
        pie.addWidget(self.saltar)
        pie.addStretch(1)
        pie.addWidget(self.atras)
        pie.addWidget(self.siguiente)
        raiz.addLayout(pie)
        self._ir(0)

    # ------------------------------------------------------------------ páginas
    def _nueva(self, texto_intro: str) -> tuple[QWidget, QVBoxLayout]:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 10, 0, 0)
        intro = QLabel(texto_intro)
        intro.setWordWrap(True)
        v.addWidget(intro)
        self.paginas.addWidget(w)
        return w, v

    def _pagina_nombres(self):
        _, v = self._nueva("Vamos a dejarme a tu gusto. Son cuatro pasos y todo se puede cambiar después en Ajustes.")
        form = QFormLayout()
        form.setVerticalSpacing(12)
        self.tu_nombre = QLineEdit(self.c["nombre_usuario"] or "")
        self.tu_nombre.setPlaceholderText("Tu nombre (opcional)")
        self.mi_nombre = QLineEdit(self.c["asistente_nombre"] or "Bit")
        self.mi_nombre.setMaxLength(20)
        self.es_varon = QRadioButton("Varón (compañero)")
        self.es_mujer = QRadioButton("Mujer (compañera)")
        (self.es_mujer if self.c["asistente_genero"] == "mujer" else self.es_varon).setChecked(True)
        for r in (self.es_varon, self.es_mujer):
            r.toggled.connect(self._genero_cambio)
        genero = QHBoxLayout()
        genero.addWidget(self.es_varon)
        genero.addWidget(self.es_mujer)
        genero.addStretch(1)
        self.ciudad = QLineEdit(self.c["clima_ciudad"] or "")
        self.ciudad.setPlaceholderText("Ej.: Rosario, Santa Fe (para el clima)")
        form.addRow("¿Cómo te llamás?", self.tu_nombre)
        form.addRow("¿Cómo me llamo yo?", self.mi_nombre)
        form.addRow("Hablo como…", genero)
        form.addRow("Tu ciudad", self.ciudad)
        v.addLayout(form)
        v.addStretch(1)

    def _pagina_apariencia(self):
        _, v = self._nueva("Elegí cómo me veo. ¿Tenés tus propios GIF? Después los arrastrás a cada estado en "
                           "Ajustes → Animaciones y me ponés la cara que quieras.")
        fila = QHBoxLayout()
        self.combo_skin = QComboBox()
        self.combo_skin.addItems(modulo_skin.listar_skins() or ["default"])
        self.combo_skin.currentTextChanged.connect(self._skin_cambio)
        fila.addWidget(QLabel("Apariencia:"))
        fila.addWidget(self.combo_skin, 1)
        v.addLayout(fila)
        from .editor_animaciones import Vista
        self.vista = Vista()
        v.addWidget(self.vista, 0, Qt.AlignHCenter)
        v.addStretch(1)
        self._genero_cambio()

    def _pagina_voz(self):
        _, v = self._nueva("Puedo leer en voz alta lo que digo, con voces naturales en español, inglés o japonés. "
                           "Ninguna viene instalada: se elige y se descarga con un botón, solo si querés.")
        self.quiero_voz = QCheckBox("Quiero elegir una voz ahora (te abro Ajustes → Voz del asistente al terminar)")
        v.addWidget(self.quiero_voz)
        nota = QLabel("• 🌐 Microsoft: la más natural, necesita internet.\n"
                      "• 💻 Piper y Kokoro: funcionan sin internet, con un modelo de 60 a 190 MB.\n"
                      "• Con una voz en inglés o japonés, hablo en ese idioma pero lo leés en español en el globo.")
        nota.setWordWrap(True)
        v.addWidget(nota)
        v.addStretch(1)

    def _pagina_modulos(self):
        _, v = self._nueva("¿Qué puedo mirar? Lo que mira tu PC empieza apagado: vos decidís.")
        self.checks: dict[str, QCheckBox] = {}
        for clave, texto, ayuda, defecto in MODULOS:
            marcado = bool(self.c[clave]) if self.c["primer_arranque_hecho"] else defecto
            c = QCheckBox(texto)
            c.setChecked(marcado)
            c.setToolTip(ayuda)
            explicacion = QLabel(ayuda)
            explicacion.setWordWrap(True)
            explicacion.setStyleSheet("margin-left: 24px; font-size: 11px; opacity: 0.8;")
            v.addWidget(c)
            v.addWidget(explicacion)
            self.checks[clave] = c
        if sys.platform != "win32":
            self.checks["iniciar_con_windows"].setEnabled(False)
        v.addStretch(1)

    # ------------------------------------------------------------------ lógica
    def _genero_cambio(self, *_):
        if not hasattr(self, "combo_skin") or self._skin_elegida_a_mano:
            return
        preferida = "bita" if self.es_mujer.isChecked() else "default"
        i = self.combo_skin.findText(preferida)
        if i >= 0:
            self.combo_skin.blockSignals(True)
            self.combo_skin.setCurrentIndex(i)
            self.combo_skin.blockSignals(False)
        self._mostrar_skin(self.combo_skin.currentText())

    def _skin_cambio(self, nombre: str):
        self._skin_elegida_a_mano = True
        self._mostrar_skin(nombre)

    def _mostrar_skin(self, nombre: str):
        try:
            s = modulo_skin.cargar_skin(nombre, 1.0)
            a = s.animacion("idle")
            self.vista.poner((a.cuadros, a.duraciones))
        except Exception:  # noqa: BLE001 - una apariencia rota no debe trabar la bienvenida
            self.vista.poner(None)

    def _ir(self, i: int):
        i = max(0, min(self.paginas.count() - 1, i))
        self.paginas.setCurrentIndex(i)
        titulos = ["👋 ¡Hola!", "🎭 Mi apariencia", "🔊 Mi voz", "🔒 Qué puedo mirar"]
        self.titulo.setText(titulos[i])
        self.pasos.setText(f"Paso {i + 1} de {self.paginas.count()}")
        self.atras.setEnabled(i > 0)
        ultimo = i == self.paginas.count() - 1
        self.siguiente.setText("Listo ✔" if ultimo else "Siguiente →")
        self.saltar.setVisible(not ultimo)

    def _siguiente(self):
        if self.paginas.currentIndex() == self.paginas.count() - 1:
            self.aplicar()
            self.accept()
        else:
            self._ir(self.paginas.currentIndex() + 1)

    def _saltar(self):
        self.c["primer_arranque_hecho"] = True
        self.c.guardar()
        self.reject()

    def closeEvent(self, e):                  # cerrar con la X es lo mismo que saltar
        if not self.c["primer_arranque_hecho"]:
            self.c["primer_arranque_hecho"] = True
            self.c.guardar()
        super().closeEvent(e)

    def valores(self) -> dict:
        v = {
            "nombre_usuario": " ".join(self.tu_nombre.text().split())[:30],
            "asistente_genero": "mujer" if self.es_mujer.isChecked() else "varon",
            "clima_ciudad": " ".join(self.ciudad.text().split())[:60],
            "skin": self.combo_skin.currentText(),
        }
        for clave, caja in self.checks.items():
            v[clave] = caja.isChecked()
        v["clima_aviso_lluvia"] = v["clima_en_saludo"]
        v["memoria_charlas"] = v["memoria_activa"]
        return v

    def aplicar(self):
        """Guarda lo elegido y lo aplica en vivo."""
        v = self.valores()
        quiere_iniciar = v.pop("iniciar_con_windows")
        for clave, valor in v.items():
            self.c[clave] = valor
        nombre = " ".join(self.mi_nombre.text().split())[:20] or "Bit"
        self.c["asistente_nombre"] = nombre[0].upper() + nombre[1:]
        if quiere_iniciar != bool(self.c["iniciar_con_windows"]) and sys.platform == "win32":
            from .ajustes import iniciar_con_windows
            if iniciar_con_windows(quiere_iniciar) is None:
                self.c["iniciar_con_windows"] = quiere_iniciar
        self.c["primer_arranque_hecho"] = True
        self.c.guardar()
        self.configurar_voz_despues = self.quiero_voz.isChecked()
        self.asistente.aplicar_bienvenida()
