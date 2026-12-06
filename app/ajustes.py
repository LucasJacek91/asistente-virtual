"""Ventana de Ajustes con pestañas."""
import sys
from pathlib import Path

import psutil
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QProgressBar, QPushButton, QRadioButton, QScrollArea, QSpinBox, QStackedWidget,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import contenido
from .ajustes_voz import PestanaVoz
from .apariencia import PestanaApariencia
from .editor_animaciones import PestanaAnimaciones
from .tareas import en_segundo_plano
from .ventana_base import VentanaBase

PROVEEDORES = [("Ninguna (solo comandos)", "ninguno"), ("Ollama — local y gratis", "ollama"),
               ("API compatible con OpenAI (Groq, Gemini, OpenRouter...)", "openai")]
EJEMPLOS_API = {
    "Groq (gratis con cuenta)": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
    "Google Gemini (gratis con cuenta)": ("https://generativelanguage.googleapis.com/v1beta/openai", "gemini-2.5-flash"),
    "OpenRouter (modelos :free)": ("https://openrouter.ai/api/v1", "meta-llama/llama-3.3-70b-instruct:free"),
    "LM Studio (local)": ("http://localhost:1234/v1", "local-model"),
}


def _ayuda(texto: str) -> QLabel:
    lbl = QLabel(texto)
    lbl.setObjectName("ayuda")
    lbl.setWordWrap(True)
    lbl.setOpenExternalLinks(True)
    lbl.setTextFormat(Qt.RichText)
    return lbl


def _spin(minimo, maximo, valor, sufijo="") -> QSpinBox:
    s = QSpinBox()
    s.setRange(minimo, maximo)
    s.setValue(int(valor))
    s.setSuffix(sufijo)
    return s


def iniciar_con_windows(activar: bool) -> str | None:
    """Agrega o quita el asistente del inicio de Windows. Devuelve un error o None."""
    if sys.platform != "win32":
        return "Solo disponible en Windows."
    import winreg
    clave = r"Software\Microsoft\Windows\CurrentVersion\Run"
    if getattr(sys, "frozen", False):
        comando = f'"{sys.executable}"'
    else:
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        main = Path(__file__).resolve().parent.parent / "main.py"
        comando = f'"{pythonw if pythonw.exists() else sys.executable}" "{main}"'
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, clave, 0, winreg.KEY_SET_VALUE) as k:
            if activar:
                winreg.SetValueEx(k, "AsistenteVirtual", 0, winreg.REG_SZ, comando)
            else:
                try:
                    winreg.DeleteValue(k, "AsistenteVirtual")
                except FileNotFoundError:
                    pass
    except OSError as e:
        return str(e)
    return None


class Secciones(QWidget):
    """Menú lateral + páginas (reemplaza a las pestañas: entran muchas más secciones)."""

    def __init__(self):
        super().__init__()
        fila = QHBoxLayout(self)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(10)
        self.menu = QListWidget()
        self.menu.setObjectName("secciones")
        self.menu.setFixedWidth(170)
        self.paginas = QStackedWidget()
        self.menu.currentRowChanged.connect(self.paginas.setCurrentIndex)
        fila.addWidget(self.menu)
        fila.addWidget(self.paginas, 1)
        self.nombres: list[str] = []

    def addTab(self, widget: QWidget, titulo: str) -> int:   # noqa: N802 - mismo nombre que QTabWidget
        envoltorio = QScrollArea()
        envoltorio.setWidgetResizable(True)
        envoltorio.setFrameShape(QFrame.NoFrame)
        envoltorio.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        envoltorio.setWidget(widget)
        self.paginas.addWidget(envoltorio)
        self.menu.addItem(titulo)
        self.nombres.append(titulo.split(" ", 1)[-1].strip())
        if self.menu.currentRow() < 0:
            self.menu.setCurrentRow(0)
        return self.paginas.count() - 1

    def setCurrentIndex(self, i: int):   # noqa: N802
        self.menu.setCurrentRow(i)

    def indice(self, nombre: str) -> int:
        nombre = nombre.lower()
        for i, n in enumerate(self.nombres):
            if n.lower().startswith(nombre):
                return i
        return -1


class VentanaAjustes(VentanaBase):
    def __init__(self, asistente):
        super().__init__(asistente, "ajustes", "Ajustes", 880, 660)
        self.c = asistente.config
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(18, 16, 18, 14)
        raiz.addLayout(self.encabezado("⚙️ Ajustes"))
        self.pestanas = Secciones()
        raiz.addWidget(self.pestanas, 1)
        self.pestanas.addTab(self._general(), "🙂  General")
        self.apariencia = PestanaApariencia(asistente)
        self.indice_pestana_apariencia = self.pestanas.addTab(self.apariencia, "🎨  Apariencia")
        self.animaciones = PestanaAnimaciones(asistente)
        self.pestanas.addTab(self.animaciones, "🎭  Animaciones")
        self.voz_asistente = PestanaVoz(asistente)
        self.pestanas.addTab(self.voz_asistente, "🔊  Voz del asistente")
        self.pestanas.addTab(self._frases(), "💬  Charla")
        self.indice_pestana_ia = self.pestanas.addTab(self._ia(), "🤖  IA / Chat")
        self.pestanas.addTab(self._utiles(), "🧰  Útiles")
        self.pestanas.addTab(self._memoria(), "🧠  Memoria")
        self.pestanas.addTab(self._voz(), "🎤  Micrófono")
        self.pestanas.addTab(self._celular(), "📱  Celular")
        self.pestanas.addTab(self._busqueda(), "🔍  Búsqueda")
        self.pestanas.addTab(self._clima(), "🌤  Clima")
        self.pestanas.addTab(self._sistema(), "📊  Alertas")
        self.pestanas.addTab(self._apps(), "🚀  Apps")

        pie = QHBoxLayout()
        self.mensaje = QLabel()
        self.mensaje.setObjectName("ayuda")
        pie.addWidget(self.mensaje, 1)
        b = QPushButton("Cerrar")
        b.clicked.connect(self.close)
        pie.addWidget(b)
        b = QPushButton("Guardar")
        b.setObjectName("primario")
        b.clicked.connect(self.guardar)
        pie.addWidget(b)
        raiz.addLayout(pie)

    def ir_a(self, seccion: str):
        i = self.pestanas.indice(seccion)
        if i >= 0:
            self.pestanas.setCurrentIndex(i)

    def mostrar(self):
        self._refrescar_memoria()
        self._refrescar_voz()
        self._refrescar_celular()
        self.animaciones._llenar_combo(self.c["skin"])
        # el nombre o el género pudieron cambiar desde el globo o el chat
        self.nombre_asistente.setText(self.c["asistente_nombre"] or "Bit")
        (self.es_mujer if self.c["asistente_genero"] == "mujer" else self.es_varon).setChecked(True)
        self.nombre.setText(self.c["nombre_usuario"] or "")
        super().mostrar()

    # ================================================================ pestañas
    def _pagina(self) -> tuple[QWidget, QFormLayout]:
        w = QWidget()
        f = QFormLayout(w)
        f.setContentsMargins(16, 16, 16, 16)
        f.setVerticalSpacing(10)
        f.setLabelAlignment(Qt.AlignRight)
        return w, f

    def _general(self):
        w, f = self._pagina()
        self.nombre = QLineEdit(self.c["nombre_usuario"] or "")
        self.nombre.setPlaceholderText("¿Cómo te llamo?")
        f.addRow("Tu nombre:", self.nombre)
        self.nombre_asistente = QLineEdit(self.c["asistente_nombre"] or "Bit")
        f.addRow("Nombre del asistente:", self.nombre_asistente)
        fila = QHBoxLayout()
        self.es_varon = QRadioButton("Varón")
        self.es_mujer = QRadioButton("Mujer")
        (self.es_mujer if self.c["asistente_genero"] == "mujer" else self.es_varon).setChecked(True)
        fila.addWidget(self.es_varon)
        fila.addWidget(self.es_mujer)
        fila.addStretch()
        f.addRow("El asistente es:", fila)
        f.addRow("", _ayuda("Cambia cómo habla de sí mismo o misma (\"estoy listo\" / \"estoy lista\") y, si usás la "
                            "apariencia de Bit, también su look."))
        self.dormir = _spin(0, 240, self.c["dormir_tras_minutos"], " min")
        f.addRow("Dormirse después de:", self.dormir)
        f.addRow("", _ayuda("0 = no se duerme nunca."))
        self.aviso_ignorado = _spin(0, 120, self.c["minutos_aviso_ignorado"], " min")
        f.addRow("Insistir con avisos ignorados a los:", self.aviso_ignorado)
        self.paseo = QCheckBox("Caminar solo por la pantalla de vez en cuando")
        self.paseo.setChecked(bool(self.c["paseo_automatico"]))
        f.addRow("", self.paseo)
        self.inicio = QCheckBox("Abrir el asistente al prender la computadora")
        self.inicio.setChecked(bool(self.c["iniciar_con_windows"]))
        f.addRow("", self.inicio)
        return w

    def _frases(self):
        w = QWidget()
        caja = QVBoxLayout(w)
        caja.setContentsMargins(16, 16, 16, 16)
        caja.addWidget(QLabel("<b>¿De qué habla solo?</b>"))
        grilla = QGridLayout()
        self.categorias: dict[str, QCheckBox] = {}
        activas = self.c["frases_categorias"] or {}
        for i, (clave, nombre) in enumerate(contenido.CATEGORIAS.items()):
            ch = QCheckBox(nombre)
            ch.setChecked(bool(activas.get(clave, True)))
            self.categorias[clave] = ch
            grilla.addWidget(ch, i // 2, i % 2)
        caja.addLayout(grilla)
        fila = QHBoxLayout()
        fila.addWidget(QLabel("Hablar solo cada"))
        self.frases_cada = _spin(0, 600, self.c["frases_cada_minutos"], " min")
        fila.addWidget(self.frases_cada)
        fila.addWidget(_ayuda("(0 = solo cuando le hacés clic). Para que no hable por un rato: clic derecho → 🤫 Silenciar."))
        fila.addStretch()
        caja.addLayout(fila)
        caja.addWidget(QLabel("<b>Mis frases</b>"))
        caja.addWidget(_ayuda("Podés usar: <b>{nombre}</b>, <b>{hora}</b>, <b>{dia}</b>, <b>{fecha}</b>, "
                              "<b>{clima}</b>, <b>{cpu}</b>, <b>{ram}</b>, <b>{notas}</b>, <b>{proximo}</b>. "
                              "Doble clic en una frase para editarla."))
        self.lista_frases = QListWidget()
        for frase in self.c["frases"] or []:
            self._agregar_frase(frase)
        caja.addWidget(self.lista_frases, 1)
        fila = QHBoxLayout()
        self.nueva_frase = QLineEdit()
        self.nueva_frase.setPlaceholderText("Nueva frase... ej: ¡Arriba ese ánimo, {nombre}! 💪")
        self.nueva_frase.returnPressed.connect(self._sumar_frase)
        fila.addWidget(self.nueva_frase, 1)
        b = QPushButton("Agregar")
        b.clicked.connect(self._sumar_frase)
        fila.addWidget(b)
        b = QPushButton("Quitar")
        b.setObjectName("peligro")
        b.clicked.connect(lambda: self.lista_frases.takeItem(self.lista_frases.currentRow()))
        fila.addWidget(b)
        b = QPushButton("Probar")
        b.clicked.connect(self._probar_frase)
        fila.addWidget(b)
        caja.addLayout(fila)
        return w

    def _agregar_frase(self, texto: str):
        item = QListWidgetItem(texto)
        item.setFlags(item.flags() | Qt.ItemIsEditable)
        self.lista_frases.addItem(item)

    def _sumar_frase(self):
        if self.nueva_frase.text().strip():
            self._agregar_frase(self.nueva_frase.text().strip())
            self.nueva_frase.clear()

    def _probar_frase(self):
        item = self.lista_frases.currentItem()
        if item:
            self.asistente.decir(self.asistente.frases.completar(item.text()))

    def _ia(self):
        w, f = self._pagina()
        self.proveedor = QComboBox()
        for etiqueta, valor in PROVEEDORES:
            self.proveedor.addItem(etiqueta, valor)
        self.proveedor.setCurrentIndex(max(0, self.proveedor.findData(self.c["ia_proveedor"])))
        self.proveedor.currentIndexChanged.connect(self._cambio_proveedor)
        f.addRow("Proveedor:", self.proveedor)
        self.ejemplos = QComboBox()
        self.ejemplos.addItem("Elegí un servicio para completar...")
        self.ejemplos.addItems(list(EJEMPLOS_API))
        self.ejemplos.currentTextChanged.connect(self._usar_ejemplo)
        f.addRow("Completar con:", self.ejemplos)
        self.form_ia = f
        self.ia_url = QLineEdit(self.c["ia_url"] or "")
        f.addRow("URL:", self.ia_url)
        fila = QHBoxLayout()
        self.ia_modelo = QComboBox()
        self.ia_modelo.setEditable(True)
        self.ia_modelo.setCurrentText(self.c["ia_modelo"] or "")
        self.ia_modelo.lineEdit().setPlaceholderText("vacío = elegir solo")
        fila.addWidget(self.ia_modelo, 1)
        b = QPushButton("Ver modelos de Ollama")
        b.clicked.connect(self._listar_modelos)
        fila.addWidget(b)
        f.addRow("Modelo:", fila)
        self.ia_clave = QLineEdit(self.c["ia_clave"] or "")
        self.ia_clave.setEchoMode(QLineEdit.Password)
        self.ia_clave.setPlaceholderText("Solo para APIs en la nube")
        f.addRow("Clave (API key):", self.ia_clave)
        fila = QHBoxLayout()
        b = QPushButton("🔌 Probar conexión")
        b.clicked.connect(self._probar_ia)
        fila.addWidget(b)
        self.resultado_ia = _ayuda("")
        fila.addWidget(self.resultado_ia, 1)
        f.addRow("", fila)
        f.addRow("", _ayuda(
            "<b>Ollama</b> (recomendado): gratis, sin cuenta y sin internet. Bajalo de "
            "<a href='https://ollama.com/download'>ollama.com/download</a>, instalalo, y en una terminal escribí "
            "<code>ollama pull qwen2.5:3b</code> (≈2 GB; anda bien con 8 GB de RAM). Si tu PC es potente, "
            "<code>qwen2.5:7b</code> responde mejor.<br><br>"
            "<b>API en la nube</b>: más rápida en PCs modestas. Groq y Google Gemini tienen planes gratis: "
            "creá una cuenta, generá una API key y pegala acá.<br><br>"
            "Sin IA igual entiendo comandos: abrir programas, recordatorios, notas, buscar archivos o en internet, "
            "clima y estado de la PC."))
        self._cambio_proveedor()
        return w

    def _cambio_proveedor(self):
        prov = self.proveedor.currentData()
        if hasattr(self, "form_ia"):
            self.form_ia.setRowVisible(self.ejemplos, prov == "openai")
        self.ia_clave.setEnabled(prov == "openai")
        if prov == "ollama" and not self.ia_url.text().strip().startswith("http://localhost:11434"):
            if "11434" not in self.ia_url.text():
                self.ia_url.setText("http://localhost:11434")

    def _usar_ejemplo(self, nombre: str):
        if nombre in EJEMPLOS_API:
            url, modelo = EJEMPLOS_API[nombre]
            self.ia_url.setText(url)
            self.ia_modelo.setCurrentText(modelo)

    def _guardar_ia_temporal(self):
        self.c["ia_proveedor"] = self.proveedor.currentData()
        self.c["ia_url"] = self.ia_url.text().strip()
        self.c["ia_modelo"] = self.ia_modelo.currentText().strip()
        self.c["ia_clave"] = self.ia_clave.text().strip()

    def _listar_modelos(self):
        from .red import get_json
        url = (self.ia_url.text().strip() or "http://localhost:11434").rstrip("/")
        self.resultado_ia.setText("Buscando...")

        def ok(modelos):
            actual = self.ia_modelo.currentText()
            self.ia_modelo.clear()
            self.ia_modelo.addItems(modelos)
            self.ia_modelo.setCurrentText(actual if actual in modelos else (modelos[0] if modelos else ""))
            self.resultado_ia.setText(f"{len(modelos)} modelos instalados." if modelos else
                                      "Ollama no tiene modelos: ollama pull qwen2.5:3b")
        en_segundo_plano(lambda: [m["name"] for m in get_json(f"{url}/api/tags", timeout=5).get("models", [])],
                         al_terminar=ok, al_fallar=lambda e: self.resultado_ia.setText(f"❌ {e}"))

    def _probar_ia(self):
        self._guardar_ia_temporal()
        self.resultado_ia.setText("Probando...")
        chat = self.asistente.ventana_chat()
        en_segundo_plano(chat.cerebro.probar_conexion, al_terminar=lambda m: self.resultado_ia.setText("✅ " + m),
                         al_fallar=lambda e: self.resultado_ia.setText(f"❌ {e}"))

    # ---------------------------------------------------------------- útiles
    def _utiles(self):
        w, f = self._pagina()
        f.addRow(QLabel("<b>Resumen del día</b>"))
        self.resumen_inicio = QCheckBox("Contármelo en el primer saludo del día")
        self.resumen_inicio.setChecked(bool(self.c["resumen_al_iniciar"]))
        f.addRow("", self.resumen_inicio)
        self.resumen_dolar = QCheckBox("Incluir el dólar (oficial y blue)")
        self.resumen_dolar.setChecked(bool(self.c["resumen_dolar"]))
        f.addRow("", self.resumen_dolar)

        f.addRow(QLabel("<b>No molestar</b>"))
        self.no_molestar = QCheckBox("Esconderse en pantalla completa")
        self.no_molestar.setToolTip("Juegos, pelis, presentaciones. Al salir te cuenta lo que te perdiste.")
        self.no_molestar.setChecked(bool(self.c["no_molestar_pantalla_completa"]))
        f.addRow("", self.no_molestar)

        f.addRow(QLabel("<b>Comentar lo que hago</b>"))
        self.reacciones = QCheckBox("Comentar los programas y sitios que uso")
        self.reacciones.setToolTip("YouTube, Excel, juegos, la música de Spotify, reuniones...")
        self.reacciones.setChecked(bool(self.c["reacciones"]))
        f.addRow("", self.reacciones)
        self.reacciones_cada = _spin(1, 240, self.c["reacciones_cada_minutos"], " min")
        f.addRow("Un comentario cada:", self.reacciones_cada)
        self.sesion_larga = _spin(0, 8, self.c["aviso_sesion_larga_horas"], " h sin parar")
        f.addRow("Sugerir pausa tras:", self.sesion_larga)
        apagadas = self.c["reacciones_apagadas"] or []
        self.b_reacciones = QPushButton(f"Reactivar los que apagué ({len(apagadas)})")
        self.b_reacciones.setEnabled(bool(apagadas))
        self.b_reacciones.clicked.connect(self._reactivar_reacciones)
        f.addRow("", self.b_reacciones)

        f.addRow(QLabel("<b>Portapapeles</b>"))
        self.portapapeles = QCheckBox("Ofrecerme ayuda cuando copio algo")
        self.portapapeles.setChecked(bool(self.c["portapapeles"]))
        f.addRow("", self.portapapeles)
        grilla = QGridLayout()
        apagados = self.c["portapapeles_apagados"] or []
        self.porta_tipos = {}
        for i, (clave, nombre) in enumerate((("fecha", "Fechas → recordatorio"), ("link", "Links → abrir"),
                                             ("ingles", "Inglés → traducir"), ("cuenta", "Cuentas → resultado"))):
            ch = QCheckBox(nombre)
            ch.setChecked(clave not in apagados)
            self.porta_tipos[clave] = ch
            grilla.addWidget(ch, i // 2, i % 2)
        f.addRow("", grilla)

        f.addRow(QLabel("<b>Modo foco (Pomodoro)</b>"))
        self.foco_min = _spin(5, 180, self.c["foco_minutos"], " min")
        f.addRow("Foco:", self.foco_min)
        self.foco_desc = _spin(1, 60, self.c["foco_descanso"], " min")
        f.addRow("Descanso:", self.foco_desc)
        self.foco_largo = _spin(5, 60, self.c["foco_descanso_largo"], " min (cada 4 bloques)")
        f.addRow("Descanso largo:", self.foco_largo)

        f.addRow(QLabel("<b>Otros</b>"))
        self.descargas_dias = _spin(0, 90, self.c["descargas_revisar_dias"], " días")
        f.addRow("Revisar Descargas cada:", self.descargas_dias)
        self.ocr_atajo = QLineEdit(self.c["ocr_atajo"] or "")
        self.ocr_atajo.setPlaceholderText("Ctrl+Alt+T")
        f.addRow("Atajo copiar texto:", self.ocr_atajo)
        f.addRow("", _ayuda("Algunas de estas cosas (pantalla completa, comentarios, atajos) solo funcionan en Windows."))
        return w

    def _reactivar_reacciones(self):
        self.c["reacciones_apagadas"] = []
        self.c.guardar()
        self.b_reacciones.setText("Reactivar los que apagué (0)")
        self.b_reacciones.setEnabled(False)

    # ---------------------------------------------------------------- memoria
    def _memoria(self):
        w = QWidget()
        caja = QVBoxLayout(w)
        caja.setContentsMargins(16, 16, 16, 16)
        caja.addWidget(_ayuda("Lo que le contás (tu cumple, tus gustos, tu mascota...) lo recuerda para charlar mejor. "
                              "Todo queda <b>solo en tu compu</b> (memoria.json en la carpeta de datos)."))
        self.memoria_activa = QCheckBox("Recordar cosas sobre mí")
        self.memoria_activa.setChecked(bool(self.c["memoria_activa"]))
        caja.addWidget(self.memoria_activa)
        self.memoria_charlas = QCheckBox("Guardar las últimas charlas del chat para retomarlas otro día")
        self.memoria_charlas.setChecked(bool(self.c["memoria_charlas"]))
        caja.addWidget(self.memoria_charlas)
        caja.addWidget(QLabel("<b>Lo que sé de vos</b>"))
        self.lista_memoria = QListWidget()
        caja.addWidget(self.lista_memoria, 1)
        fila = QHBoxLayout()
        b = QPushButton("Olvidar lo marcado")
        b.clicked.connect(self._olvidar_dato)
        fila.addWidget(b)
        b = QPushButton("Olvidar todo")
        b.setObjectName("peligro")
        b.clicked.connect(self._olvidar_todo)
        fila.addWidget(b)
        fila.addStretch()
        fila.addWidget(_ayuda("También podés escribirle «¿qué sabés de mí?» u «olvidate de...»."))
        caja.addLayout(fila)
        self.asistente.memoria.cambiada.connect(self._refrescar_memoria)
        return w

    def _refrescar_memoria(self):
        self.lista_memoria.clear()
        for clave, texto in self.asistente.memoria.lista():
            item = QListWidgetItem(texto)
            item.setData(Qt.UserRole, clave)
            self.lista_memoria.addItem(item)
        if not self.lista_memoria.count():
            item = QListWidgetItem("Todavía no sé nada de vos. ¡Contame cosas en el chat! 😊")
            item.setFlags(Qt.NoItemFlags)
            self.lista_memoria.addItem(item)

    def _olvidar_dato(self):
        item = self.lista_memoria.currentItem()
        if item and item.data(Qt.UserRole):
            self.asistente.memoria.olvidar(item.data(Qt.UserRole))

    def _olvidar_todo(self):
        if QMessageBox.question(self, "Olvidar todo", "¿Borro todo lo que sé de vos y las charlas guardadas?") \
                == QMessageBox.Yes:
            self.asistente.memoria.olvidar_todo()
            self.asistente.cerebro.reiniciar()
            self.asistente.historial_chat.clear()

    # ---------------------------------------------------------------- voz
    def _voz(self):
        w, f = self._pagina()
        f.addRow("", _ayuda("Hablale y te escucha (sin internet, con <b>Vosk</b>). Tocá 🎤 en el chat o usá el atajo. "
                            "Él no habla: te contesta en el globo, como siempre."))
        self.micro = QCheckBox("Usar el micrófono")
        self.micro.setChecked(bool(self.c["microfono"]))
        f.addRow("", self.micro)
        self.micro_atajo = QLineEdit(self.c["microfono_atajo"] or "")
        self.micro_atajo.setPlaceholderText("Ctrl+Alt+Space")
        f.addRow("Atajo para hablarle:", self.micro_atajo)
        self.micro_disp = QComboBox()
        f.addRow("Micrófono:", self.micro_disp)
        self.voz_estado = QLabel()
        self.voz_estado.setWordWrap(True)
        f.addRow("Estado:", self.voz_estado)
        self.voz_barra = QProgressBar()
        self.voz_barra.setRange(0, 100)
        self.voz_barra.hide()
        f.addRow("", self.voz_barra)
        fila = QHBoxLayout()
        self.b_bajar_modelo = QPushButton("⬇️ Bajar modelo de voz (40 MB)")
        self.b_bajar_modelo.clicked.connect(self._bajar_modelo)
        fila.addWidget(self.b_bajar_modelo)
        b = QPushButton("🎤 Probar")
        b.clicked.connect(lambda: (self.guardar(), self.asistente.escuchar()))
        fila.addWidget(b)
        fila.addStretch()
        f.addRow("", fila)
        m = self.asistente.microfono
        m.progreso.connect(lambda p: (self.voz_barra.show(), self.voz_barra.setValue(p)))
        m.descargado.connect(lambda _e: (self.voz_barra.hide(), self._refrescar_voz()))
        return w

    def _refrescar_voz(self):
        from .modulos.microfono import carpeta_modelo, faltan_paquetes, hay_modelo
        faltan = faltan_paquetes()
        modelo = hay_modelo()
        if faltan:
            texto = (f"❌ Faltan paquetes: {', '.join(faltan)}. Ejecutá <b>instalar.bat</b> de nuevo "
                     "(o <code>pip install vosk sounddevice</code>).")
        elif not modelo:
            texto = "⚠️ Falta el modelo de voz en español. Tocá «Bajar modelo»."
        else:
            texto = f"✅ Listo para escucharte (modelo: {carpeta_modelo().name})."
        self.voz_estado.setText(texto)
        self.b_bajar_modelo.setVisible(not modelo)
        self.micro_disp.clear()
        self.micro_disp.addItem("El predeterminado de Windows", None)
        if "sounddevice" not in faltan:
            try:
                import sounddevice as sd
                for i, d in enumerate(sd.query_devices()):
                    if d.get("max_input_channels", 0) > 0:
                        self.micro_disp.addItem(d["name"], i)
            except Exception:  # noqa: BLE001
                pass
        i = self.micro_disp.findData(self.c["microfono_dispositivo"])
        self.micro_disp.setCurrentIndex(max(0, i))

    def _bajar_modelo(self):
        self.b_bajar_modelo.setEnabled(False)
        self.voz_barra.show()
        self.voz_barra.setValue(0)
        self.asistente.microfono.descargar_modelo()

    # ---------------------------------------------------------------- celular
    def _celular(self):
        w, f = self._pagina()
        f.addRow("", _ayuda(
            "Recibí los recordatorios en el celu y escribile desde cualquier lado, con un bot de <b>Telegram</b> "
            "(gratis):<br>1. En Telegram buscá <b>@BotFather</b>, mandale <code>/newbot</code> y seguí los pasos.<br>"
            "2. Te da un <b>token</b> (algo como <code>123456:ABC-def...</code>): pegalo acá abajo.<br>"
            "3. Tocá <b>Vincular</b> y mandale a tu bot el código que aparece."))
        self.tg_token = QLineEdit(self.c["telegram_token"] or "")
        self.tg_token.setEchoMode(QLineEdit.Password)
        self.tg_token.setPlaceholderText("Token que te dio @BotFather")
        f.addRow("Token del bot:", self.tg_token)
        fila = QHBoxLayout()
        b = QPushButton("Probar token")
        b.clicked.connect(self._probar_tg)
        fila.addWidget(b)
        self.b_vincular = QPushButton("📱 Vincular")
        self.b_vincular.setObjectName("primario")
        self.b_vincular.clicked.connect(self._vincular_tg)
        fila.addWidget(self.b_vincular)
        self.b_desvincular = QPushButton("Desvincular")
        self.b_desvincular.clicked.connect(self._desvincular_tg)
        fila.addWidget(self.b_desvincular)
        b = QPushButton("Mandar prueba")
        b.clicked.connect(lambda: self.asistente.telegram.enviar("¡Hola desde tu compu! 👋 Funciona 🎉"))
        fila.addWidget(b)
        fila.addStretch()
        f.addRow("", fila)
        self.tg_estado = QLabel()
        self.tg_estado.setWordWrap(True)
        self.tg_estado.setTextInteractionFlags(Qt.TextSelectableByMouse)
        f.addRow("Estado:", self.tg_estado)
        self.tg_enviar = QComboBox()
        for texto, valor in (("Solo cuando no estoy en la compu (o en pantalla completa)", "ausente"),
                             ("Siempre", "siempre"), ("Nunca (solo chatear)", "nunca")):
            self.tg_enviar.addItem(texto, valor)
        self.tg_enviar.setCurrentIndex(max(0, self.tg_enviar.findData(self.c["telegram_enviar"])))
        f.addRow("Mandarme los avisos:", self.tg_enviar)
        self.asistente.telegram.estado_cambiado.connect(lambda _e: self._refrescar_celular())
        return w

    def _refrescar_celular(self):
        tg = self.asistente.telegram
        if not tg.token:
            texto = "Sin configurar."
        elif tg.vinculado:
            texto = f"✅ Vinculado · conexión: {tg.estado}"
        elif tg.codigo:
            texto = (f"Mandale este código a tu bot desde Telegram: <b style='font-size:16pt'>{tg.codigo}</b>"
                     f" · conexión: {tg.estado}")
        else:
            texto = f"Token cargado, falta vincular · conexión: {tg.estado}"
        self.tg_estado.setText(texto)
        self.b_desvincular.setEnabled(tg.vinculado)

    def _guardar_token(self):
        token = self.tg_token.text().strip()
        if token != (self.c["telegram_token"] or ""):
            self.c["telegram_token"] = token
            self.c.guardar()
            self.asistente.telegram.reiniciar()

    def _probar_tg(self):
        self._guardar_token()
        if not self.c["telegram_token"]:
            self.tg_estado.setText("Primero pegá el token.")
            return
        self.tg_estado.setText("Probando...")
        self.asistente.telegram.probar(lambda usuario: self.tg_estado.setText(f"✅ Token correcto: tu bot es @{usuario}"),
                                       lambda e: self.tg_estado.setText(f"❌ No funcionó: {e}"))

    def _vincular_tg(self):
        self._guardar_token()
        if not self.c["telegram_token"]:
            self.tg_estado.setText("Primero pegá el token.")
            return
        self.asistente.telegram.nuevo_codigo()
        self._refrescar_celular()

    def _desvincular_tg(self):
        self.asistente.telegram.desvincular()
        self._refrescar_celular()

    def _busqueda(self):
        w = QWidget()
        caja = QVBoxLayout(w)
        caja.setContentsMargins(16, 16, 16, 16)
        caja.addWidget(_ayuda("Carpetas y discos donde busco archivos. Si no elegís nada, uso tu carpeta personal. "
                              "Indexar un disco entero puede tardar unos minutos la primera vez (lo hago de fondo)."))
        caja.addWidget(QLabel("<b>Discos</b>"))
        self.discos: list[QCheckBox] = []
        elegidas = [str(Path(x)) for x in (self.c["busqueda_carpetas"] or [])]
        fila = QHBoxLayout()
        for part in psutil.disk_partitions(all=False):
            if "cdrom" in part.opts.lower() or part.fstype in ("squashfs", "tmpfs") or part.mountpoint.startswith("/snap"):
                continue
            ch = QCheckBox(part.mountpoint)
            ch.setChecked(str(Path(part.mountpoint)) in elegidas)
            self.discos.append(ch)
            fila.addWidget(ch)
        fila.addStretch()
        caja.addLayout(fila)
        caja.addWidget(QLabel("<b>Carpetas</b>"))
        self.lista_carpetas = QListWidget()
        discos = {str(Path(d.text())) for d in self.discos}
        for c in elegidas:
            if c not in discos:
                self.lista_carpetas.addItem(c)
        caja.addWidget(self.lista_carpetas, 1)
        fila = QHBoxLayout()
        b = QPushButton("➕ Agregar carpeta")
        b.clicked.connect(self._sumar_carpeta)
        fila.addWidget(b)
        b = QPushButton("Quitar")
        b.setObjectName("peligro")
        b.clicked.connect(lambda: self.lista_carpetas.takeItem(self.lista_carpetas.currentRow()))
        fila.addWidget(b)
        fila.addStretch()
        b = QPushButton("🔄 Guardar e indexar ahora")
        b.clicked.connect(self._reindexar)
        fila.addWidget(b)
        caja.addLayout(fila)
        f = QFormLayout()
        self.exclusiones = QLineEdit(", ".join(self.c["busqueda_exclusiones"] or []))
        f.addRow("No entrar en carpetas llamadas:", self.exclusiones)
        self.reindexar_horas = _spin(0, 168, self.c["busqueda_reindexar_horas"], " h")
        f.addRow("Actualizar el índice cada:", self.reindexar_horas)
        self.atajo = QLineEdit(self.c["busqueda_atajo"] or "")
        self.atajo.setPlaceholderText("Ej: Ctrl+Shift+Space")
        f.addRow("Atajo global para buscar:", self.atajo)
        caja.addLayout(f)
        return w

    def _sumar_carpeta(self):
        ruta = QFileDialog.getExistingDirectory(self, "Elegí una carpeta para indexar", str(Path.home()))
        if ruta:
            self.lista_carpetas.addItem(str(Path(ruta)))

    def _reindexar(self):
        self.guardar()
        self.asistente.indice.reindexar()
        self.mensaje.setText("Indexando en segundo plano... te aviso cuando termine.")

    def _clima(self):
        w, f = self._pagina()
        fila = QHBoxLayout()
        self.ciudad = QLineEdit(self.c["clima_ciudad"] or "")
        self.ciudad.setPlaceholderText("Ej: Rosario, Santa Fe")
        fila.addWidget(self.ciudad, 1)
        b = QPushButton("Buscar")
        b.clicked.connect(self._probar_ciudad)
        fila.addWidget(b)
        f.addRow("Ciudad:", fila)
        self.ciudad_ok = _ayuda("Podés agregar provincia o país después de una coma para que no se confunda.")
        f.addRow("", self.ciudad_ok)
        self.aviso_lluvia = QCheckBox("Avisarme si se viene lluvia")
        self.aviso_lluvia.setChecked(bool(self.c["clima_aviso_lluvia"]))
        f.addRow("", self.aviso_lluvia)
        self.clima_saludo = QCheckBox("Contarme el clima en el primer saludo del día")
        self.clima_saludo.setChecked(bool(self.c["clima_en_saludo"]))
        f.addRow("", self.clima_saludo)
        f.addRow("", _ayuda("Datos del clima: <a href='https://open-meteo.com'>Open-Meteo.com</a> "
                            "(gratis, sin registro)."))
        return w

    def _probar_ciudad(self):
        from .modulos.clima import geocodificar
        self.ciudad_ok.setText("Buscando...")
        en_segundo_plano(geocodificar, self.ciudad.text(),
                         al_terminar=lambda d: self.ciudad_ok.setText(f"✅ {d['nombre']} ({d['detalle']})"),
                         al_fallar=lambda e: self.ciudad_ok.setText(f"❌ {e}"))

    def _sistema(self):
        w, f = self._pagina()
        self.alertas = QCheckBox("Avisarme de problemas en la computadora")
        self.alertas.setChecked(bool(self.c["alertas_sistema"]))
        f.addRow("", self.alertas)
        self.u_bat = _spin(5, 60, self.c["alerta_bateria"], " %")
        f.addRow("Batería baja:", self.u_bat)
        self.u_bat_crit = _spin(2, 30, self.c["alerta_bateria_critica"], " %")
        f.addRow("Batería crítica:", self.u_bat_crit)
        self.u_disco_pct = _spin(1, 50, self.c["alerta_disco_pct"], " % libre")
        f.addRow("Disco con poco espacio:", self.u_disco_pct)
        self.u_disco_gb = _spin(1, 200, self.c["alerta_disco_gb"], " GB libres")
        f.addRow("...o menos de:", self.u_disco_gb)
        self.u_cpu = _spin(50, 100, self.c["alerta_cpu"], " %")
        f.addRow("CPU alta (sostenida):", self.u_cpu)
        self.u_ram = _spin(50, 100, self.c["alerta_ram"], " %")
        f.addRow("RAM alta:", self.u_ram)
        self.u_temp = _spin(50, 110, self.c["alerta_temp"], " °C")
        f.addRow("Temperatura alta:", self.u_temp)
        self.u_red = QCheckBox("Avisar si se cae internet o anda lento")
        self.u_red.setChecked(bool(self.c["alerta_red"]))
        f.addRow("", self.u_red)
        f.addRow("", _ayuda("La temperatura en Windows a veces no está disponible. Si pasa, abrí "
                            "<a href='https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases'>"
                            "LibreHardwareMonitor</a> y la leo de ahí."))
        return w

    def _apps(self):
        w = QWidget()
        caja = QVBoxLayout(w)
        caja.setContentsMargins(16, 16, 16, 16)
        caja.addWidget(_ayuda("Ya conozco todo lo que está en el menú Inicio y el escritorio. Acá podés agregar "
                              "nombres propios: por ejemplo <b>juego</b> → C:\\Juegos\\CarTycoon\\game.exe, "
                              "y después decirme <i>abrime juego</i>."))
        self.tabla_apps = QTableWidget(0, 2)
        self.tabla_apps.setHorizontalHeaderLabels(["Nombre que vas a usar", "Programa, archivo o dirección web"])
        self.tabla_apps.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tabla_apps.verticalHeader().hide()
        for alias, ruta in (self.c["apps_personalizadas"] or {}).items():
            self._fila_app(alias, ruta)
        caja.addWidget(self.tabla_apps, 1)
        fila = QHBoxLayout()
        b = QPushButton("➕ Agregar programa...")
        b.clicked.connect(self._sumar_app)
        fila.addWidget(b)
        b = QPushButton("Quitar")
        b.setObjectName("peligro")
        b.clicked.connect(lambda: self.tabla_apps.removeRow(self.tabla_apps.currentRow()))
        fila.addWidget(b)
        fila.addStretch()
        self.cantidad_apps = _ayuda(f"Conozco {len(self.asistente.apps.entradas)} programas.")
        fila.addWidget(self.cantidad_apps)
        caja.addLayout(fila)
        return w

    def _fila_app(self, alias: str, ruta: str):
        f = self.tabla_apps.rowCount()
        self.tabla_apps.insertRow(f)
        self.tabla_apps.setItem(f, 0, QTableWidgetItem(alias))
        self.tabla_apps.setItem(f, 1, QTableWidgetItem(ruta))

    def _sumar_app(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "Elegí el programa", "C:\\" if sys.platform == "win32" else "/",
                                              "Programas (*.exe *.lnk *.bat *.cmd);;Todos (*.*)")
        if ruta:
            self._fila_app(Path(ruta).stem.lower(), str(Path(ruta)))

    # ================================================================ guardar
    def guardar(self):
        c = self.c
        genero_anterior = c["asistente_genero"]
        c["nombre_usuario"] = self.nombre.text().strip()
        c["asistente_nombre"] = self.nombre_asistente.text().strip() or "Bit"
        c["asistente_genero"] = "mujer" if self.es_mujer.isChecked() else "varon"
        c["frases_categorias"] = {k: ch.isChecked() for k, ch in self.categorias.items()}
        self.apariencia.guardar()
        c["dormir_tras_minutos"] = self.dormir.value()
        c["minutos_aviso_ignorado"] = self.aviso_ignorado.value()
        c["paseo_automatico"] = self.paseo.isChecked()
        if bool(c["iniciar_con_windows"]) != self.inicio.isChecked():
            error = iniciar_con_windows(self.inicio.isChecked())
            if error:
                self.mensaje.setText(f"No pude cambiar el inicio automático: {error}")
            else:
                c["iniciar_con_windows"] = self.inicio.isChecked()
        c["frases"] = [self.lista_frases.item(i).text() for i in range(self.lista_frases.count())
                       if self.lista_frases.item(i).text().strip()]
        c["frases_cada_minutos"] = self.frases_cada.value()
        self._guardar_ia_temporal()
        carpetas = [d.text() for d in self.discos if d.isChecked()]
        carpetas += [self.lista_carpetas.item(i).text() for i in range(self.lista_carpetas.count())]
        c["busqueda_carpetas"] = carpetas
        c["busqueda_exclusiones"] = [x.strip() for x in self.exclusiones.text().split(",") if x.strip()]
        c["busqueda_reindexar_horas"] = self.reindexar_horas.value()
        c["busqueda_atajo"] = self.atajo.text().strip()
        if self.ciudad.text().strip() != (c["clima_ciudad"] or ""):
            c["clima_ciudad"] = self.ciudad.text().strip()
            self.asistente.clima.ultimo = None
        c["clima_aviso_lluvia"] = self.aviso_lluvia.isChecked()
        c["clima_en_saludo"] = self.clima_saludo.isChecked()
        c["alertas_sistema"] = self.alertas.isChecked()
        c["alerta_bateria"] = self.u_bat.value()
        c["alerta_bateria_critica"] = self.u_bat_crit.value()
        c["alerta_disco_pct"] = self.u_disco_pct.value()
        c["alerta_disco_gb"] = self.u_disco_gb.value()
        c["alerta_cpu"] = self.u_cpu.value()
        c["alerta_ram"] = self.u_ram.value()
        c["alerta_temp"] = self.u_temp.value()
        c["alerta_red"] = self.u_red.isChecked()
        apps = {}
        for f in range(self.tabla_apps.rowCount()):
            alias, ruta = self.tabla_apps.item(f, 0), self.tabla_apps.item(f, 1)
            if alias and ruta and alias.text().strip() and ruta.text().strip():
                apps[alias.text().strip()] = ruta.text().strip()
        c["apps_personalizadas"] = apps
        # útiles
        c["resumen_al_iniciar"] = self.resumen_inicio.isChecked()
        c["resumen_dolar"] = self.resumen_dolar.isChecked()
        c["no_molestar_pantalla_completa"] = self.no_molestar.isChecked()
        c["reacciones"] = self.reacciones.isChecked()
        c["reacciones_cada_minutos"] = self.reacciones_cada.value()
        c["aviso_sesion_larga_horas"] = self.sesion_larga.value()
        c["portapapeles"] = self.portapapeles.isChecked()
        c["portapapeles_apagados"] = [k for k, ch in self.porta_tipos.items() if not ch.isChecked()]
        c["foco_minutos"] = self.foco_min.value()
        c["foco_descanso"] = self.foco_desc.value()
        c["foco_descanso_largo"] = self.foco_largo.value()
        c["descargas_revisar_dias"] = self.descargas_dias.value()
        c["ocr_atajo"] = self.ocr_atajo.text().strip()
        # memoria, voz, celular
        c["memoria_activa"] = self.memoria_activa.isChecked()
        c["memoria_charlas"] = self.memoria_charlas.isChecked()
        c["microfono"] = self.micro.isChecked()
        c["microfono_atajo"] = self.micro_atajo.text().strip()
        c["microfono_dispositivo"] = self.micro_disp.currentData()
        c["telegram_enviar"] = self.tg_enviar.currentData()
        self.voz_asistente.guardar()
        self._guardar_token()
        c.guardar()
        self.asistente.ajustes_cambiados(genero_anterior)
        if not self.mensaje.text().startswith("No pude"):
            self.mensaje.setText("✅ Guardado")
