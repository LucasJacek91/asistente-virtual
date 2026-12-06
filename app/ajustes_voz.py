"""Ajustes → 🔊 Voz del asistente: motor, idioma, voz, descargas y ajustes finos (velocidad, tono...)."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QProgressBar,
                               QPushButton, QSlider, QWidget)

from .modulos import habla
from .tareas import en_segundo_plano

FRASE_PRUEBA = "¡Hola! Soy {yo}. Así suena mi voz, ¿te gusta? Si querés, la cambiamos."


def _ayuda(texto: str) -> QLabel:
    lbl = QLabel(texto)
    lbl.setObjectName("ayuda")
    lbl.setWordWrap(True)
    lbl.setTextFormat(Qt.RichText)
    return lbl


class Deslizador(QWidget):
    def __init__(self, minimo, maximo, valor, formato, al_cambiar):
        super().__init__()
        fila = QHBoxLayout(self)
        fila.setContentsMargins(0, 0, 0, 0)
        self.s = QSlider(Qt.Horizontal)
        self.s.setRange(minimo, maximo)
        self.s.setValue(int(valor))
        self.lbl = QLabel()
        self.lbl.setMinimumWidth(70)
        self.formato = formato
        self.s.valueChanged.connect(lambda v: (self._texto(v), al_cambiar(v)))
        self._texto(self.s.value())
        fila.addWidget(self.s, 1)
        fila.addWidget(self.lbl)

    def _texto(self, v):
        self.lbl.setText(self.formato(v))

    def valor(self) -> int:
        return self.s.value()


class PestanaVoz(QWidget):
    def __init__(self, asistente):
        super().__init__()
        self.asistente = asistente
        self.c = asistente.config
        self.descargador = habla.Descargador(self)
        self.descargador.progreso.connect(lambda p: (self.barra.show(), self.barra.setValue(p)))
        self.descargador.terminado.connect(self._descarga_terminada)
        self._instalando = False

        f = QFormLayout(self)
        f.setContentsMargins(16, 16, 16, 16)
        f.setVerticalSpacing(10)
        f.setLabelAlignment(Qt.AlignRight)
        f.addRow("", _ayuda("Que te hable con una voz natural (nada de robot). Si elegís una voz en "
                            "<b>inglés</b> o <b>japonés</b>, te habla en ese idioma pero en el globo seguís "
                            "leyendo todo en español (traduce por internet)."))
        self.activa = QCheckBox("Leer en voz alta lo que dice")
        self.activa.setChecked(bool(self.c["habla_activa"]))
        self.activa.toggled.connect(lambda v: self._poner("habla_activa", v))
        f.addRow("", self.activa)
        self.que = QComboBox()
        for texto, valor in (("Todo lo que dice", "todo"), ("Respuestas del chat y avisos", "chat"),
                             ("Solo avisos y recordatorios", "avisos")):
            self.que.addItem(texto, valor)
        self.que.setCurrentIndex(max(0, self.que.findData(self.c["habla_que"])))
        self.que.currentIndexChanged.connect(lambda _i: self._poner("habla_que", self.que.currentData()))
        f.addRow("Qué leer:", self.que)

        voz_actual = habla.buscar_voz(self.c["habla_voz"] or "") or habla.buscar_voz(habla.VOZ_POR_DEFECTO)
        self.motor = QComboBox()
        for clave, texto in habla.MOTORES.items():
            self.motor.addItem(texto, clave)
        self.motor.setCurrentIndex(self.motor.findData(voz_actual.motor))
        self.motor.currentIndexChanged.connect(lambda _i: self._llenar_voces())
        f.addRow("Motor:", self.motor)

        fila = QHBoxLayout()
        self.estado = QLabel()
        self.estado.setWordWrap(True)
        fila.addWidget(self.estado, 1)
        self.b_instalar = QPushButton()
        self.b_instalar.clicked.connect(self._instalar)
        fila.addWidget(self.b_instalar)
        self.b_bajar = QPushButton()
        self.b_bajar.clicked.connect(self._bajar)
        fila.addWidget(self.b_bajar)
        f.addRow("Estado:", fila)
        self.barra = QProgressBar()
        self.barra.setRange(0, 100)
        self.barra.hide()
        f.addRow("", self.barra)

        self.idioma = QComboBox()
        for clave, texto in habla.IDIOMAS.items():
            self.idioma.addItem(texto, clave)
        self.idioma.setCurrentIndex(self.idioma.findData(voz_actual.idioma))
        self.idioma.currentIndexChanged.connect(lambda _i: self._llenar_voces())
        f.addRow("Idioma de la voz:", self.idioma)

        fila = QHBoxLayout()
        self.voz = QComboBox()
        self.voz.currentIndexChanged.connect(self._voz_elegida)
        fila.addWidget(self.voz, 1)
        self.b_mas = QPushButton("🔄 Más voces")
        self.b_mas.setToolTip("Trae la lista completa de voces de Microsoft en este idioma")
        self.b_mas.clicked.connect(self._mas_voces)
        fila.addWidget(self.b_mas)
        f.addRow("Voz:", fila)

        self.velocidad = Deslizador(50, 200, self.c["habla_velocidad"] or 100, lambda v: f"{v}%",
                                    lambda v: self._poner("habla_velocidad", v))
        f.addRow("Velocidad:", self.velocidad)
        self.tono = Deslizador(-12, 12, self.c["habla_tono"] or 0,
                               lambda v: "normal" if v == 0 else f"{v:+d} (más {'agudo' if v > 0 else 'grave'})",
                               lambda v: self._poner("habla_tono", v))
        f.addRow("Tono:", self.tono)
        self.volumen = Deslizador(0, 100, self.c["habla_volumen"] or 85, lambda v: f"{v}%",
                                  lambda v: self._poner("habla_volumen", v))
        f.addRow("Volumen:", self.volumen)
        self.expresividad = Deslizador(0, 100, self.c["habla_expresividad"] or 60,
                                       lambda v: "monótona" if v < 25 else ("expresiva" if v > 70 else "natural"),
                                       lambda v: self._poner("habla_expresividad", v))
        self.lbl_expresividad = QLabel("Expresividad:")
        f.addRow(self.lbl_expresividad, self.expresividad)

        fila = QHBoxLayout()
        from . import voz
        self.prueba = QLineEdit(voz.aplicar(FRASE_PRUEBA, self.c))
        fila.addWidget(self.prueba, 1)
        b = QPushButton("▶ Probar")
        b.setObjectName("primario")
        b.clicked.connect(self._probar)
        fila.addWidget(b)
        b = QPushButton("⏹")
        b.setToolTip("Parar")
        b.clicked.connect(self.asistente.hablador.detener)
        fila.addWidget(b)
        f.addRow("Probar:", fila)
        self.nota = _ayuda("")
        f.addRow("", self.nota)
        self._llenar_voces(elegir=voz_actual.id)

    # ------------------------------------------------------------------ datos
    def _poner(self, clave, valor):
        self.c[clave] = valor
        self.c.guardar()
        if clave == "habla_activa" and getattr(self.asistente, "accion_habla", None):
            self.asistente.accion_habla.blockSignals(True)
            self.asistente.accion_habla.setChecked(bool(valor))
            self.asistente.accion_habla.blockSignals(False)
            if not valor:
                self.asistente.hablador.detener()

    def _motor(self) -> str:
        return self.motor.currentData()

    def _llenar_voces(self, elegir: str | None = None):
        motor, idioma = self._motor(), self.idioma.currentData()
        elegir = elegir or self.c["habla_voz"]
        self.voz.blockSignals(True)
        self.voz.clear()
        for v in habla.voces(motor, idioma):
            marca = "" if motor == "edge" else ("✅ " if habla.voz_descargada(v) else "⬇️ ")
            sexo = "♀" if v.genero == "f" else "♂"
            extra = f" — {v.detalle}" if v.detalle else ""
            tam = f" ({v.mb} MB)" if v.mb and not habla.voz_descargada(v) else ""
            self.voz.addItem(f"{marca}{sexo} {v.nombre}{extra}{tam}", v.id)
        i = self.voz.findData(elegir)
        self.voz.setCurrentIndex(max(0, i))
        self.voz.blockSignals(False)
        self._voz_elegida()

    def _voz_actual(self):
        return habla.buscar_voz(self.voz.currentData() or "")

    def _voz_elegida(self, *_):
        v = self._voz_actual()
        if v:
            self._poner("habla_voz", v.id)
        self._refrescar()

    def _refrescar(self):
        motor = self._motor()
        v = self._voz_actual()
        instalado = habla.paquete_instalado(motor)
        self.b_mas.setVisible(motor == "edge" and instalado)
        es_piper = motor == "piper"
        self.lbl_expresividad.setVisible(es_piper)
        self.expresividad.setVisible(es_piper)
        self.b_instalar.hide()
        self.b_bajar.hide()
        if self._instalando:
            self.estado.setText("⏳ Instalando... (puede tardar unos minutos)")
            return
        if not instalado:
            self.estado.setText(f"❌ Falta instalar el motor ({', '.join(habla.PAQUETES[motor])}).")
            self.b_instalar.setText("⬇️ Instalar motor")
            self.b_instalar.show()
        elif motor == "kokoro" and not habla.modelo_kokoro_listo():
            self.estado.setText("⚠️ Falta bajar el modelo de Kokoro (una sola vez, sirve para todas sus voces).")
            self.b_bajar.setText("⬇️ Bajar modelo (190 MB)")
            self.b_bajar.show()
        elif motor == "piper" and v and not habla.voz_descargada(v):
            self.estado.setText("⚠️ Esta voz no está descargada todavía.")
            self.b_bajar.setText(f"⬇️ Bajar voz ({v.mb} MB)")
            self.b_bajar.show()
        elif motor == "kokoro" and v and v.idioma == "ja" and not habla.paquete_instalado("japones"):
            self.estado.setText("⚠️ Para japonés falta el lector de kanji (pyopenjtalk-plus, ~100 MB).")
            self.b_instalar.setText("⬇️ Instalar japonés")
            self.b_instalar.show()
        else:
            self.estado.setText("✅ Lista para hablar" + (" (necesita internet)" if motor == "edge" else
                                                          " (sin internet)"))
        if v and v.idioma != "es":
            self.nota.setText(f"🌐 Te va a hablar en {habla.IDIOMAS[v.idioma].split(' ')[0]}: traduzco cada frase "
                              "por internet antes de decirla. En el globo lo seguís leyendo en español.")
        else:
            self.nota.setText("")
        self.barra.setVisible(self.descargador.ocupado)

    # ------------------------------------------------------------------ acciones
    def _instalar(self):
        motor = self._motor()
        v = self._voz_actual()
        paquetes = list(habla.PAQUETES[motor])
        if motor == "kokoro" and v and v.idioma == "ja" and habla.paquete_instalado("kokoro"):
            paquetes = list(habla.PAQUETES["japones"])
        self._instalando = True
        self._refrescar()
        self.asistente.pensar()
        en_segundo_plano(habla.instalar_paquetes, paquetes, al_terminar=self._instalado,
                         al_fallar=lambda e: self._instalado((False, str(e))))

    def _instalado(self, resultado):
        ok, salida = resultado
        self._instalando = False
        if ok:
            self.asistente.exito()
            self.asistente.decir("¡Listo, instalado! 🔊", hablar=False)
        else:
            self.asistente.error("No pude instalarlo 😵\n" + salida[-400:], hablar=False)
        self._llenar_voces()

    def _bajar(self):
        motor = self._motor()
        v = self._voz_actual()
        if motor == "kokoro":
            archivos = habla.urls_kokoro()
        elif motor == "piper" and v:
            archivos = habla.urls_piper(v)
        else:
            return
        self.barra.show()
        self.barra.setValue(0)
        self.b_bajar.setEnabled(False)
        self.descargador.bajar(archivos)

    def _descarga_terminada(self, error: str):
        self.b_bajar.setEnabled(True)
        self.barra.hide()
        if error:
            self.asistente.error(f"No pude bajar la voz 😵\n{error}", hablar=False)
        else:
            self.asistente.exito()
            self.asistente.decir("¡Voz descargada! Tocá ▶ Probar 🔊", hablar=False)
        self._llenar_voces()

    def _mas_voces(self):
        self.b_mas.setEnabled(False)
        en_segundo_plano(habla.cargar_mas_voces_edge,
                         al_terminar=lambda n: (self.b_mas.setEnabled(True), self._llenar_voces(),
                                                self.estado.setText(f"✅ Sumé {n} voces más de Microsoft.")),
                         al_fallar=lambda e: (self.b_mas.setEnabled(True),
                                              self.estado.setText(f"❌ No pude traer la lista: {e}")))

    def _probar(self):
        from . import voz
        motor, v = self._motor(), self._voz_actual()
        if not habla.paquete_instalado(motor):
            self.asistente.decir("Primero tocá ⬇️ Instalar motor, así puedo hablar con esta voz 🙂", hablar=False)
            return
        if v and v.motor in ("kokoro", "piper") and not habla.voz_descargada(v):
            self.asistente.decir("Primero bajá la voz con el botón ⬇️, después la probamos 🙂", hablar=False)
            return
        if v and v.motor == "kokoro" and v.idioma == "ja" and not habla.paquete_instalado("japones"):
            self.asistente.decir("Para japonés falta una cosita: tocá ⬇️ Instalar japonés 🙂", hablar=False)
            return
        texto = voz.aplicar(self.prueba.text().strip() or FRASE_PRUEBA, self.c)
        self.asistente.hablador.hablar(texto, forzar=True)

    def guardar(self):
        self.c["habla_activa"] = self.activa.isChecked()
        self.c["habla_que"] = self.que.currentData()
        if self._voz_actual():
            self.c["habla_voz"] = self._voz_actual().id
        self.c["habla_velocidad"] = self.velocidad.valor()
        self.c["habla_tono"] = self.tono.valor()
        self.c["habla_volumen"] = self.volumen.valor()
        self.c["habla_expresividad"] = self.expresividad.valor()
