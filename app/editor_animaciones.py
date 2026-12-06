"""Ajustes → 🎭 Animaciones: un casillero por cada estado del personaje. Arrastrás un GIF (o PNG/WEBP)
encima y listo: se copia a la carpeta de la apariencia con el nombre correcto. Sin renombrar nada a mano.

Las apariencias que vienen incluidas no se tocan: al editarlas se crea una copia tuya.
"""
import json
import re
import shutil
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFrame, QGraphicsOpacityEffect, QGridLayout,
                               QHBoxLayout, QInputDialog, QLabel, QMessageBox, QPushButton, QToolButton, QVBoxLayout,
                               QWidget)

from . import temas
from .rutas import carpeta_recursos, carpetas_skins
from .skin import CAIDA, _imagenes_en, _leer_animado, _leer_tira, animacion_por_nombre, buscar_skin, listar_skins

EXT_OK = {".gif", ".webp", ".png", ".apng", ".jpg", ".jpeg", ".bmp"}
FILTRO = "Imágenes y animaciones (*.gif *.webp *.png *.apng *.jpg *.jpeg *.bmp)"
TAM_VISTA = 104

ESTADOS = [
    ("idle", "😐 Quieto", "Cuando no hace nada. ¡La única obligatoria!"),
    ("hablar", "💬 Hablando", "Mientras dice algo"),
    ("caminar", "🚶 Caminando", "Cuando pasea (si mira a un lado, se espeja solo)"),
    ("caminar_izquierda", "🚶 Caminando ←", "Opcional: si no está, espeja la de caminar"),
    ("alerta", "❗ Alerta", "Avisos, recordatorios, cuando salta de alegría"),
    ("dormir", "😴 Durmiendo", "Cuando no lo usás por un rato"),
    ("arrastrar", "🖐 Arrastrado", "Mientras lo movés con el mouse"),
    ("pensando", "🤔 Pensando", "Mientras busca o espera a la IA"),
    ("pensandohablar", "🤔💬 Responde", "Cuando termina de pensar y contesta"),
    ("tonto", "😵 Tonto", "No encontró algo o se equivocó"),
    ("tontohablar", "😵💬 Tonto hablando", ""),
    ("desafiante", "😏 Canchero", "Cuando te enseña algo o te gana la trivia"),
    ("desafiantehablar", "😏💬 Canchero hablando", ""),
    ("errorgrave", "💥 Error grave", "Muchos errores seguidos o un glitch"),
    ("errorgravehablar", "💥💬 Error hablando", ""),
    ("enojado", "😠 Enojado", "Si le hacés muchos clics o lo sacudís"),
    ("enojadohablar", "😠💬 Enojado hablando", ""),
]
NOMBRES = {k: t for k, t, _ in ESTADOS}
_RESERVADOS_WINDOWS = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


# ======================================================================= archivos
def es_incluida(carpeta: Path) -> bool:
    try:
        carpeta.resolve().relative_to((carpeta_recursos() / "assets" / "skins").resolve())
        return True
    except ValueError:
        return False


def leer_json(carpeta: Path) -> dict | None:
    ruta = carpeta / "skin.json"
    if not ruta.exists():
        return None
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def escribir_json(carpeta: Path, info: dict):
    (carpeta / "skin.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")


def _usa_json(info: dict | None) -> bool:
    return bool(info and info.get("animaciones"))


def archivo_de(carpeta: Path, estado: str) -> Path | None:
    info = leer_json(carpeta)
    if _usa_json(info) and estado in info["animaciones"]:
        p = carpeta / info["animaciones"][estado].get("archivo", "")
        return p if p.is_file() else None
    for p in _imagenes_en(carpeta) + [x for x in carpeta.glob("*") if x.suffix.lower() in {".jpg", ".jpeg", ".bmp"}]:
        if animacion_por_nombre(p.stem) == estado:
            return p
    return None


def cuadros_de(carpeta: Path, estado: str):
    """(cuadros, demoras) del estado, leídos como los lee el personaje. None si no tiene."""
    ruta = archivo_de(carpeta, estado)
    if ruta is None:
        return None
    info = leer_json(carpeta)
    datos = (info or {}).get("animaciones", {}).get(estado, {}) if _usa_json(info) else {}
    try:
        if ruta.suffix.lower() == ".png" and "fps" in datos and int(datos.get("cuadros", 2) or 2) > 1:
            cuadros = _leer_tira(ruta, int(info.get("ancho_cuadro", 128)), int(info.get("alto_cuadro", 128)),
                                 int(datos["cuadros"]) if datos.get("cuadros") else None)
            return cuadros, [int(1000 / max(float(datos.get("fps", 6)), 0.1))] * len(cuadros)
        return _leer_animado(ruta)
    except (ValueError, OSError):
        return None


MAX_MB = 40


def problema_con(ruta: Path) -> str | None:
    """None si el archivo sirve como animación; si no, el motivo en castellano."""
    try:
        if not ruta.is_file():
            return "no existe"
        tam = ruta.stat().st_size
        if tam == 0:
            return "está vacío"
        if tam > MAX_MB * 1024 * 1024:
            return f"pesa más de {MAX_MB} MB"
        cuadros, _ = _leer_animado(ruta)
    except (ValueError, OSError):
        return "no es una imagen válida o está dañado"
    if any(c.isNull() for c in cuadros):
        return "tiene cuadros dañados"
    if len(cuadros) > 400:
        return "tiene demasiados cuadros (más de 400)"
    if max(max(c.width(), c.height()) for c in cuadros) > 4096:
        return "es demasiado grande (más de 4096 px)"
    return None


def asignar(carpeta: Path, estado: str, origen: Path) -> Path:
    destino = carpeta / f"{estado}{origen.suffix.lower()}"
    temporal = None
    if origen.resolve().parent == carpeta.resolve():          # ya estaba en la carpeta: lo guardamos aparte
        temporal = carpeta / f".mover_{origen.name}"
        shutil.copy2(origen, temporal)
        origen = temporal
    quitar(carpeta, estado, tocar_json=False)
    shutil.copy2(origen, destino)
    if temporal:
        temporal.unlink(missing_ok=True)
    info = leer_json(carpeta)
    if _usa_json(info):
        info["animaciones"][estado] = {"archivo": destino.name}
        escribir_json(carpeta, info)
    return destino


def quitar(carpeta: Path, estado: str, tocar_json: bool = True):
    info = leer_json(carpeta)
    anterior = archivo_de(carpeta, estado)
    if anterior and anterior.exists():
        anterior.unlink()
    for p in list(carpeta.iterdir()):
        if p.is_file() and p.suffix.lower() in EXT_OK and p.stem.lower() != "icono" \
                and animacion_por_nombre(p.stem) == estado:
            p.unlink()
    if tocar_json and _usa_json(info) and estado in info["animaciones"]:
        del info["animaciones"][estado]
        escribir_json(carpeta, info)


def nombre_libre(base: str) -> str:
    propias = carpetas_skins()[0]
    nombre, n = base, 2
    while (propias / nombre).exists():
        nombre = f"{base}_{n}"
        n += 1
    return nombre


def copia_editable(nombre: str) -> str:
    """Si es una apariencia incluida, hace una copia tuya y devuelve su nombre."""
    carpeta = buscar_skin(nombre)
    if carpeta is None or not es_incluida(carpeta):
        return nombre
    nuevo = nombre_libre(f"{nombre}_mia")
    shutil.copytree(carpeta, carpetas_skins()[0] / nuevo)
    info = leer_json(carpetas_skins()[0] / nuevo)
    if info is not None:
        info["nombre"] = nuevo
        escribir_json(carpetas_skins()[0] / nuevo, info)
    return nuevo


def archivos_de_evento(evento) -> list[Path]:
    if not evento.mimeData().hasUrls():
        return []
    return [Path(u.toLocalFile()) for u in evento.mimeData().urls()
            if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in EXT_OK]


# ======================================================================= interfaz
class Vista(QLabel):
    """Muestra una animación (cuadros + demoras) en bucle."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(TAM_VISTA, TAM_VISTA)
        self.setAlignment(Qt.AlignCenter)
        self._cuadros: list[QPixmap] = []
        self._demoras: list[int] = []
        self._i = 0
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._siguiente)

    def poner(self, datos, apagada: bool = False):
        self._timer.stop()
        self._cuadros, self._demoras, self._i = [], [], 0
        if not datos:
            self.clear()
            self.setText("➕\nArrastrá\nacá")
            self.setGraphicsEffect(None)
            return
        cuadros, demoras = datos
        self._cuadros = [c.scaled(QSize(TAM_VISTA - 8, TAM_VISTA - 8), Qt.KeepAspectRatio, Qt.SmoothTransformation)
                         for c in cuadros]
        self._demoras = demoras
        efecto = None
        if apagada:
            efecto = QGraphicsOpacityEffect(self)
            efecto.setOpacity(0.35)
        self.setGraphicsEffect(efecto)
        self._siguiente()

    def _siguiente(self):
        if not self._cuadros:
            return
        self.setPixmap(self._cuadros[self._i % len(self._cuadros)])
        if len(self._cuadros) > 1:
            self._timer.start(max(20, self._demoras[self._i % len(self._demoras)]))
        self._i += 1

    def detener(self):
        self._timer.stop()


class Casillero(QFrame):
    soltado = Signal(str, object)     # estado, Path
    quitado = Signal(str)

    def __init__(self, estado: str, titulo: str, ayuda: str):
        super().__init__()
        self.estado = estado
        self.setObjectName("casillero")
        self.setAcceptDrops(True)
        self.setToolTip(ayuda or titulo)
        self.setFixedWidth(150)
        caja = QVBoxLayout(self)
        caja.setContentsMargins(8, 6, 8, 6)
        caja.setSpacing(3)
        t = QLabel(f"<b>{titulo}</b>")
        t.setAlignment(Qt.AlignCenter)
        t.setWordWrap(True)
        caja.addWidget(t)
        self.vista = Vista()
        caja.addWidget(self.vista, 0, Qt.AlignHCenter)
        self.info = QLabel()
        self.info.setObjectName("ayuda")
        self.info.setAlignment(Qt.AlignCenter)
        self.info.setWordWrap(True)
        caja.addWidget(self.info)
        fila = QHBoxLayout()
        b = QToolButton()
        b.setText("📁")
        b.setToolTip("Elegir un archivo")
        b.clicked.connect(self._elegir)
        fila.addWidget(b)
        self.b_quitar = QToolButton()
        self.b_quitar.setText("✕")
        self.b_quitar.setToolTip("Quitar esta animación")
        self.b_quitar.clicked.connect(lambda: self.quitado.emit(self.estado))
        fila.addWidget(self.b_quitar)
        caja.addLayout(fila)
        self._resaltar(False)

    def _resaltar(self, si: bool):
        borde = temas.hex_("acento") if si else temas.hex_("borde")
        fondo = temas.hex_("seleccion") if si else temas.hex_("campo_fondo")
        self.setStyleSheet(f"QFrame#casillero {{ border: 2px {'solid' if si else 'dashed'} {borde}; "
                           f"border-radius: 10px; background: {fondo}; }}")

    def mostrar(self, carpeta: Path | None):
        if carpeta is None:
            self.vista.poner(None)
            self.info.setText("")
            self.b_quitar.setEnabled(False)
            return
        propio = cuadros_de(carpeta, self.estado)
        archivo = archivo_de(carpeta, self.estado)
        if propio:
            self.vista.poner(propio)
            cuadros = len(propio[0])
            self.info.setText(f"{archivo.name}\n{cuadros} cuadro{'s' if cuadros != 1 else ''}")
            self.b_quitar.setEnabled(self.estado != "idle")
            return
        self.b_quitar.setEnabled(False)
        for alternativa in [*CAIDA.get(self.estado, []), "idle"]:
            if alternativa != self.estado and (datos := cuadros_de(carpeta, alternativa)):
                self.vista.poner(datos, apagada=True)
                self.info.setText(f"Vacía: usa «{NOMBRES.get(alternativa, alternativa)}»")
                return
        self.vista.poner(None)
        self.info.setText("Vacía")

    def _elegir(self):
        ruta, _ = QFileDialog.getOpenFileName(self, f"Animación para «{self.estado}»", str(Path.home()), FILTRO)
        if ruta:
            self.soltado.emit(self.estado, Path(ruta))

    def dragEnterEvent(self, e):
        if archivos_de_evento(e):
            e.acceptProposedAction()
            self._resaltar(True)

    def dragLeaveEvent(self, _e):
        self._resaltar(False)

    def dropEvent(self, e):
        self._resaltar(False)
        archivos = archivos_de_evento(e)
        if archivos:
            e.acceptProposedAction()
            self.soltado.emit(self.estado, archivos[0])


class PestanaAnimaciones(QWidget):
    def __init__(self, asistente):
        super().__init__()
        self.asistente = asistente
        self.setAcceptDrops(True)
        self._extras: list[str] = []
        caja = QVBoxLayout(self)
        caja.setContentsMargins(16, 16, 16, 16)
        ayuda = QLabel("Arrastrá un <b>GIF</b> (o PNG/WEBP) encima de cada casillero y queda puesto. "
                       "También podés soltar <b>varios archivos juntos</b> en cualquier parte: si el nombre dice qué "
                       "son (\"gato_pensando.gif\", \"enojado hablando.gif\"...), los acomodo solos. "
                       "Las vacías usan la más parecida (se ven clarito).")
        ayuda.setObjectName("ayuda")
        ayuda.setWordWrap(True)
        caja.addWidget(ayuda)

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Apariencia:"))
        self.combo = QComboBox()
        self.combo.currentIndexChanged.connect(lambda _i: self.refrescar())
        fila.addWidget(self.combo, 1)
        b = QPushButton("➕ Nueva")
        b.setToolTip("Crear una apariencia vacía para armarla desde cero")
        b.clicked.connect(self._nueva)
        fila.addWidget(b)
        self.b_usar = QPushButton("✔ Usar esta")
        self.b_usar.setObjectName("primario")
        self.b_usar.clicked.connect(self._usar)
        fila.addWidget(self.b_usar)
        b = QPushButton("📂")
        b.setToolTip("Abrir la carpeta de esta apariencia")
        b.clicked.connect(self._abrir_carpeta)
        fila.addWidget(b)
        self.b_borrar = QPushButton("🗑")
        self.b_borrar.setToolTip("Borrar esta apariencia (va a la papelera)")
        self.b_borrar.clicked.connect(self._borrar)
        fila.addWidget(self.b_borrar)
        caja.addLayout(fila)

        self.aviso = QLabel()
        self.aviso.setObjectName("ayuda")
        self.aviso.setWordWrap(True)
        caja.addWidget(self.aviso)
        self.izquierda = QCheckBox("Mis dibujos miran hacia la izquierda (así los espejo bien al caminar)")
        self.izquierda.toggled.connect(self._cambiar_orientacion)
        caja.addWidget(self.izquierda)

        grilla = QGridLayout()
        grilla.setSpacing(10)
        self.casilleros: dict[str, Casillero] = {}
        for i, (estado, titulo, ayuda_estado) in enumerate(ESTADOS):
            c = Casillero(estado, titulo, ayuda_estado)
            c.soltado.connect(self._soltado)
            c.quitado.connect(self._quitar)
            self.casilleros[estado] = c
            grilla.addWidget(c, i // 4, i % 4)
        caja.addLayout(grilla)
        caja.addStretch()
        self._llenar_combo(self.asistente.config["skin"])

    # ------------------------------------------------------------------ datos
    def _llenar_combo(self, elegir: str | None = None):
        nombres = listar_skins() + [e for e in self._extras if e not in listar_skins()]
        self.combo.blockSignals(True)
        self.combo.clear()
        for n in nombres:
            carpeta = self._carpeta(n)
            marca = "  (incluida)" if carpeta and es_incluida(carpeta) else ""
            activa = "  ✔ en uso" if n == self.asistente.config["skin"] else ""
            self.combo.addItem(f"{n}{marca}{activa}", n)
        i = self.combo.findData(elegir) if elegir else -1
        self.combo.setCurrentIndex(max(0, i))
        self.combo.blockSignals(False)
        self.refrescar()

    @staticmethod
    def _carpeta(nombre: str) -> Path | None:
        encontrada = buscar_skin(nombre)
        if encontrada:
            return encontrada
        propia = carpetas_skins()[0] / nombre
        return propia if propia.is_dir() else None

    @property
    def nombre(self) -> str:
        return self.combo.currentData() or ""

    def refrescar(self):
        carpeta = self._carpeta(self.nombre)
        incluida = bool(carpeta and es_incluida(carpeta))
        en_uso = self.nombre == self.asistente.config["skin"]
        self.b_usar.setEnabled(bool(carpeta) and not en_uso and archivo_de(carpeta, "idle") is not None)
        self.b_borrar.setEnabled(bool(carpeta) and not incluida and not en_uso)
        if incluida:
            self.aviso.setText("ℹ️ Esta viene incluida: si cambiás algo, hago una copia tuya y la editás ahí.")
        elif carpeta and archivo_de(carpeta, "idle") is None:
            self.aviso.setText("⚠️ Falta la animación «Quieto»: es la única obligatoria.")
        else:
            self.aviso.setText("")
        info = leer_json(carpeta) if carpeta else None
        self.izquierda.blockSignals(True)
        self.izquierda.setChecked(bool(info) and info.get("mira_a_la_derecha") is False)
        self.izquierda.blockSignals(False)
        for c in self.casilleros.values():
            c.mostrar(carpeta)

    def _carpeta_para_editar(self) -> Path:
        """Devuelve la carpeta donde se puede escribir (copiando la incluida si hace falta)."""
        nombre = self.nombre
        nuevo = copia_editable(nombre)
        if nuevo != nombre:
            if self.asistente.config["skin"] == nombre:
                self.asistente.config["skin"] = nuevo
                self.asistente.config.guardar()
            self._llenar_combo(nuevo)
            self.asistente.decir(f"Hice una copia tuya de «{nombre}» llamada «{nuevo}» para editarla ✂️", hablar=False)
        return self._carpeta(self.nombre)

    def _cambio_aplicado(self):
        self.refrescar()
        if self.nombre == self.asistente.config["skin"]:
            self.asistente._recargar_skin()

    # ------------------------------------------------------------------ acciones
    def _soltado(self, estado: str, archivo: Path):
        if (motivo := problema_con(archivo)):
            self.asistente.error(f"No puedo usar «{archivo.name}»: {motivo}.", hablar=False)
            return
        try:
            carpeta = self._carpeta_para_editar()
            asignar(carpeta, estado, archivo)
        except OSError as e:
            self.asistente.error(f"No pude copiar el archivo:\n{e}", hablar=False)
            return
        self._cambio_aplicado()
        if estado in ("idle", "hablar", "alerta"):
            self.asistente.personaje.cambiar_estado(estado, duracion_ms=2500)

    def _quitar(self, estado: str):
        if estado == "idle":
            return
        try:
            quitar(self._carpeta_para_editar(), estado)
        except OSError as e:
            self.asistente.error(f"No pude borrar el archivo (¿está abierto en otro programa?):\n{e}", hablar=False)
            return
        self._cambio_aplicado()

    def _cambiar_orientacion(self, izquierda: bool):
        carpeta = self._carpeta_para_editar()
        info = leer_json(carpeta) or {}
        info["mira_a_la_derecha"] = not izquierda
        escribir_json(carpeta, info)
        self._cambio_aplicado()

    def _nueva(self):
        nombre, ok = QInputDialog.getText(self, "Nueva apariencia", "¿Cómo se llama? (ej. gato, robot, yo_pixel)")
        nombre = re.sub(r'[\\/:*?"<>|]', "", (nombre or "").strip()).strip(" .")[:40]
        if not ok or not nombre or nombre.upper() in _RESERVADOS_WINDOWS:
            if ok and nombre:
                self.aviso.setText("Ese nombre no se puede usar en Windows. Probá con otro.")
            return
        nombre = nombre_libre(nombre)
        try:
            (carpetas_skins()[0] / nombre).mkdir(parents=True)
        except OSError as e:
            self.asistente.error(f"No pude crear la carpeta:\n{e}", hablar=False)
            return
        self._extras.append(nombre)
        self._llenar_combo(nombre)
        self.aviso.setText("✨ Apariencia nueva. Empezá arrastrando la de «Quieto» y después las que quieras.")

    def _usar(self):
        self.asistente._cambiar_skin(self.nombre)
        self._llenar_combo(self.nombre)

    def _abrir_carpeta(self):
        carpeta = self._carpeta(self.nombre)
        if carpeta:
            self.asistente._abrir_carpeta(carpeta)

    def _borrar(self):
        carpeta = self._carpeta(self.nombre)
        if not carpeta or es_incluida(carpeta):
            return
        if QMessageBox.question(self, "Borrar apariencia", f"¿Mando «{self.nombre}» a la papelera?") != QMessageBox.Yes:
            return
        from .modulos.descargas import a_la_papelera
        a_la_papelera([str(carpeta)])
        if carpeta.exists():
            shutil.rmtree(carpeta, ignore_errors=True)
        self._extras = [e for e in self._extras if e != self.nombre]
        self._llenar_combo(self.asistente.config["skin"])

    # ------------------------------------------------------------------ soltar varios
    def dragEnterEvent(self, e):
        if archivos_de_evento(e):
            e.acceptProposedAction()

    def dropEvent(self, e):
        archivos = archivos_de_evento(e)
        if not archivos:
            return
        e.acceptProposedAction()
        reconocidos, raros = {}, []
        for a in archivos:
            estado = animacion_por_nombre(a.stem)
            if estado in NOMBRES and estado not in reconocidos:
                reconocidos[estado] = a
            else:
                raros.append(a.name)
        if not reconocidos and len(archivos) == 1:
            reconocidos["idle"] = archivos[0]
            raros = []
        for estado, a in list(reconocidos.items()):
            if (motivo := problema_con(a)):
                raros.append(f"{a.name} ({motivo})")
                del reconocidos[estado]
        if reconocidos:
            try:
                carpeta = self._carpeta_para_editar()
                for estado, a in reconocidos.items():
                    asignar(carpeta, estado, a)
            except OSError as e:
                self.asistente.error(f"No pude copiar los archivos:\n{e}", hablar=False)
                return
            self._cambio_aplicado()
        texto = f"Acomodé {len(reconocidos)} animación{'es' if len(reconocidos) != 1 else ''} 🎭"
        if raros:
            texto += ("\nEstas no las pude acomodar (arrastralas a su casillero o revisá que sean imágenes válidas): "
                      + ", ".join(raros[:6]))
        self.asistente.decir(texto, hablar=False)
