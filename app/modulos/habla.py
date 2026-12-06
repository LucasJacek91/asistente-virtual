"""La voz del asistente: lee en voz alta lo que dice (se activa en Ajustes → Voz del asistente).

Tres motores, todos con voces naturales (nada de robot):
  • Microsoft (online): las voces neuronales de Edge. La mejor calidad, sin descargar nada. Paquete: edge-tts
  • Kokoro (sin internet): un modelo de ~190 MB con voces en español, inglés y japonés. Paquete: kokoro-onnx
      (para japonés además: pyopenjtalk-plus, que lee los kanji)
  • Piper (sin internet): cada voz se baja aparte (~60-110 MB). Español de Argentina, México, España e inglés.
      Paquete: piper-tts

Si la voz es en inglés o japonés, el asistente traduce lo que dice y lo lee en ese idioma,
pero en el globo vos seguís leyendo en español.
"""
import asyncio
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unicodedata
import urllib.request
import wave
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QUrl, Signal

from ..rutas import carpeta_datos
from ..texto import sin_formato

IDIOMAS = {"es": "Español", "en": "English (inglés)", "ja": "日本語 (japonés)"}
MOTORES = {
    "edge": "Microsoft — online, la más natural (no se descarga nada)",
    "kokoro": "Kokoro — sin internet (un modelo de ~190 MB para todas sus voces)",
    "piper": "Piper — sin internet (cada voz se baja aparte)",
}
PAQUETES = {"edge": ["edge-tts"], "kokoro": ["kokoro-onnx"], "piper": ["piper-tts"],
            "japones": ["pyopenjtalk-plus"]}
MODULOS = {"edge": "edge_tts", "kokoro": "kokoro_onnx", "piper": "piper", "japones": "pyopenjtalk"}

URL_KOKORO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
ARCHIVOS_KOKORO = {"kokoro-v1.0.fp16.onnx": 164_000_000, "voices-v1.0.bin": 28_000_000}
URL_PIPER = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/"


@dataclass
class Voz:
    id: str                 # "edge:es-AR-ElenaNeural", "kokoro:ef_dora", "piper:es_AR-daniela-high"
    nombre: str
    idioma: str             # es, en, ja
    genero: str             # f / m
    detalle: str = ""
    mb: int = 0             # tamaño a descargar (piper)
    extra: dict = field(default_factory=dict)

    @property
    def motor(self) -> str:
        return self.id.split(":", 1)[0]

    @property
    def clave(self) -> str:
        return self.id.split(":", 1)[1]


CATALOGO = [
    # ---------------- Microsoft (online)
    Voz("edge:es-AR-ElenaNeural", "Elena · Argentina", "es", "f", "voseo y tonada porteña"),
    Voz("edge:es-AR-TomasNeural", "Tomás · Argentina", "es", "m", "voseo y tonada porteña"),
    Voz("edge:es-MX-DaliaNeural", "Dalia · México", "es", "f"),
    Voz("edge:es-MX-JorgeNeural", "Jorge · México", "es", "m"),
    Voz("edge:es-ES-ElviraNeural", "Elvira · España", "es", "f"),
    Voz("edge:es-ES-AlvaroNeural", "Álvaro · España", "es", "m"),
    Voz("edge:ja-JP-NanamiNeural", "Nanami · 日本", "ja", "f", "dulce y clara"),
    Voz("edge:ja-JP-KeitaNeural", "Keita · 日本", "ja", "m"),
    Voz("edge:en-US-AvaNeural", "Ava · USA", "en", "f", "muy natural"),
    Voz("edge:en-US-AndrewNeural", "Andrew · USA", "en", "m", "muy natural"),
    Voz("edge:en-US-EmmaNeural", "Emma · USA", "en", "f"),
    Voz("edge:en-US-BrianNeural", "Brian · USA", "en", "m"),
    Voz("edge:en-US-JennyNeural", "Jenny · USA", "en", "f"),
    Voz("edge:en-GB-SoniaNeural", "Sonia · UK", "en", "f"),
    Voz("edge:en-GB-RyanNeural", "Ryan · UK", "en", "m"),
    # ---------------- Kokoro (sin internet)
    Voz("kokoro:ef_dora", "Dora", "es", "f", extra={"lang": "es"}),
    Voz("kokoro:em_alex", "Alex", "es", "m", extra={"lang": "es"}),
    Voz("kokoro:em_santa", "Santa", "es", "m", "voz grave, de abuelo", extra={"lang": "es"}),
    Voz("kokoro:jf_alpha", "Alpha", "ja", "f", "la mejor en japonés", extra={"lang": "ja"}),
    Voz("kokoro:jf_gongitsune", "Gongitsune", "ja", "f", extra={"lang": "ja"}),
    Voz("kokoro:jf_nezumi", "Nezumi", "ja", "f", "aguda", extra={"lang": "ja"}),
    Voz("kokoro:jf_tebukuro", "Tebukuro", "ja", "f", extra={"lang": "ja"}),
    Voz("kokoro:jm_kumo", "Kumo", "ja", "m", extra={"lang": "ja"}),
    Voz("kokoro:af_heart", "Heart · USA", "en", "f", "la mejor de Kokoro", extra={"lang": "en-us"}),
    Voz("kokoro:af_bella", "Bella · USA", "en", "f", extra={"lang": "en-us"}),
    Voz("kokoro:af_nicole", "Nicole · USA", "en", "f", "susurrada", extra={"lang": "en-us"}),
    Voz("kokoro:am_michael", "Michael · USA", "en", "m", extra={"lang": "en-us"}),
    Voz("kokoro:am_fenrir", "Fenrir · USA", "en", "m", extra={"lang": "en-us"}),
    Voz("kokoro:bf_emma", "Emma · UK", "en", "f", extra={"lang": "en-gb"}),
    Voz("kokoro:bm_george", "George · UK", "en", "m", extra={"lang": "en-gb"}),
    # ---------------- Piper (sin internet, cada una se descarga)
    Voz("piper:es_AR-daniela-high", "Daniela · Argentina", "es", "f", "acento argentino", 114),
    Voz("piper:es_MX-claude-high", "Claude · México", "es", "f", mb=114),
    Voz("piper:es_MX-ald-medium", "Ald · México", "es", "m", mb=63),
    Voz("piper:es_ES-davefx-medium", "Davefx · España", "es", "m", mb=63),
    Voz("piper:en_US-lessac-high", "Lessac · USA", "en", "f", mb=114),
    Voz("piper:en_US-ryan-high", "Ryan · USA", "en", "m", mb=121),
    Voz("piper:en_US-amy-medium", "Amy · USA", "en", "f", mb=63),
    Voz("piper:en_GB-cori-high", "Cori · UK", "en", "f", mb=114),
    Voz("piper:en_GB-alba-medium", "Alba · UK", "en", "f", mb=63),
]
VOZ_POR_DEFECTO = "edge:es-AR-ElenaNeural"


def buscar_voz(id_: str) -> Voz | None:
    return next((v for v in CATALOGO + _EXTRA_EDGE if v.id == id_), None)


_EXTRA_EDGE: list[Voz] = []     # voces de Microsoft que se cargan con "más voces"


def cargar_mas_voces_edge() -> int:
    """Bloqueante: pide a Microsoft la lista completa de voces en es/en/ja. Devuelve cuántas nuevas sumó."""
    import edge_tts
    lista = asyncio.run(edge_tts.list_voices())
    conocidas = {v.id for v in CATALOGO + _EXTRA_EDGE}
    nuevas = 0
    for v in lista:
        loc = v.get("Locale", "")
        idioma = loc.split("-")[0]
        if idioma not in IDIOMAS:
            continue
        id_ = "edge:" + v["ShortName"]
        if id_ in conocidas:
            continue
        nombre = v["ShortName"].split("-", 2)[-1].replace("Neural", "").replace("Multilingual", " (multilingüe)")
        _EXTRA_EDGE.append(Voz(id_, f"{nombre} · {loc}", idioma, "f" if v.get("Gender") == "Female" else "m"))
        nuevas += 1
    return nuevas


def voces(motor: str, idioma: str) -> list[Voz]:
    return [v for v in CATALOGO + _EXTRA_EDGE if v.motor == motor and v.idioma == idioma]


# ------------------------------------------------------------------------- instalación y descargas
def carpeta_voces(motor: str) -> Path:
    c = carpeta_datos() / "voces" / motor
    c.mkdir(parents=True, exist_ok=True)
    return c


def paquete_instalado(motor: str) -> bool:
    import importlib
    import importlib.util
    importlib.invalidate_caches()
    try:
        return importlib.util.find_spec(MODULOS[motor]) is not None
    except (ImportError, ValueError):
        return False


def modelo_kokoro_listo() -> bool:
    c = carpeta_voces("kokoro")
    return all((c / n).exists() and (c / n).stat().st_size > 1_000_000 for n in ARCHIVOS_KOKORO)


def voz_descargada(voz: Voz) -> bool:
    if voz.motor == "edge":
        return True
    if voz.motor == "kokoro":
        return modelo_kokoro_listo()
    c = carpeta_voces("piper")
    return (c / f"{voz.clave}.onnx").exists() and (c / f"{voz.clave}.onnx.json").exists()


def urls_piper(voz: Voz) -> list[tuple[str, Path]]:
    clave = voz.clave                                # es_AR-daniela-high
    loc, nombre, calidad = clave.split("-")
    base = f"{URL_PIPER}{loc.split('_')[0]}/{loc}/{nombre}/{calidad}/{clave}"
    c = carpeta_voces("piper")
    return [(base + ".onnx.json", c / f"{clave}.onnx.json"), (base + ".onnx", c / f"{clave}.onnx")]


def urls_kokoro() -> list[tuple[str, Path]]:
    c = carpeta_voces("kokoro")
    return [(URL_KOKORO + n, c / n) for n in ARCHIVOS_KOKORO]


class Descargador(QObject):
    """Baja archivos en un hilo aparte avisando el progreso."""
    progreso = Signal(int)          # 0-100
    terminado = Signal(str)         # "" si salió bien, o el error

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ocupado = False

    def bajar(self, archivos: list[tuple[str, Path]]):
        if self.ocupado:
            return
        self.ocupado = True
        threading.Thread(target=self._bajar, args=(archivos,), daemon=True, name="voz-descarga").start()

    def _bajar(self, archivos):
        error = ""
        try:
            tamanos, hechos = [], 0
            for url, _ in archivos:
                req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "AsistenteVirtual"})
                try:
                    with urllib.request.urlopen(req, timeout=20) as r:
                        tamanos.append(int(r.headers.get("Content-Length") or 0))
                except Exception:  # noqa: BLE001
                    tamanos.append(0)
            total = sum(tamanos) or 1
            for url, destino in archivos:
                tmp = destino.with_suffix(destino.suffix + ".parcial")
                req = urllib.request.Request(url, headers={"User-Agent": "AsistenteVirtual"})
                with urllib.request.urlopen(req, timeout=30) as r, open(tmp, "wb") as f:
                    while bloque := r.read(512 * 1024):
                        f.write(bloque)
                        hechos += len(bloque)
                        self.progreso.emit(min(99, int(hechos * 100 / total)))
                tmp.replace(destino)
            self.progreso.emit(100)
        except Exception as e:  # noqa: BLE001
            error = str(e)
            for _, destino in archivos:
                destino.with_suffix(destino.suffix + ".parcial").unlink(missing_ok=True)
        finally:
            self.ocupado = False
            self.terminado.emit(error)


def instalar_paquetes(nombres: list[str]) -> tuple[bool, str]:
    """Bloqueante: pip install en el mismo Python del asistente."""
    if getattr(sys, "frozen", False):
        return False, "En la versión .exe no se pueden instalar paquetes: usá la versión con instalar.bat."
    if sys.version_info[:2] > (3, 13) and any(n in ("kokoro-onnx", "piper-tts", "pyopenjtalk-plus") for n in nombres):
        v = f"{sys.version_info[0]}.{sys.version_info[1]}"
        return False, (f"Esta voz no funciona con Python {v}. Instalá Python 3.13, cerrame "
                       "y ejecutá instalar.bat de nuevo: elige solo el Python correcto.")
    salida = []
    ok = True
    for nombre in nombres:
        r = subprocess.run(stdin=subprocess.DEVNULL, args=[sys.executable, "-m", "pip", "install", "--disable-pip-version-check", nombre],
                           capture_output=True, text=True, timeout=900,
                           creationflags=0x08000000 if sys.platform == "win32" else 0)
        salida.append(r.stdout[-400:] + r.stderr[-800:])
        ok = ok and r.returncode == 0
    return ok, "\n".join(salida)


# ------------------------------------------------------------------------- texto
_EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍⃣←-⇿⌀-⏿"
                    "■-◿▀-▟]")


def limpiar(texto: str, maximo: int = 420) -> str:
    """Saca formato, emojis, links y barritas; deja algo que se pueda leer en voz alta."""
    t = sin_formato(texto)
    t = "\n".join(linea for linea in t.splitlines()
                  if not re.search(r"open-meteo|dolarapi|actualizado|historial|nueva charla", linea, re.I))
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"[*_`#>|]", "", t)
    t = _EMOJI.sub(" ", t)
    t = "".join(c for c in t if unicodedata.category(c)[0] != "S" or c in "$%°+=<")
    t = re.sub(r"°\s*([CcFf])\b", lambda m: " grados" + (" Fahrenheit" if m.group(1) in "Ff" else ""), t)
    t = t.replace("°", " grados").replace("•", ",").replace("—", ",").replace("·", ",")
    t = re.sub(r"(?m)^\s*[-–]\s+", "", t)
    t = re.sub(r"\s*\n+\s*", ". ", t)
    t = re.sub(r"\s+,", ",", t)
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"([.,!?¡¿])(\s*[.,])+", r"\1", t).strip(" ,.")
    if len(t) > maximo:
        corte = max(t.rfind(". ", 0, maximo), t.rfind("! ", 0, maximo), t.rfind("? ", 0, maximo))
        t = t[:corte + 1] if corte > maximo // 3 else t[:maximo].rsplit(" ", 1)[0] + "..."
    return t


def dividir(texto: str) -> list[str]:
    """En oraciones (así la primera suena enseguida mientras se generan las demás)."""
    partes = re.split(r"(?<=[.!?。！？])\s+|(?<=[。！？])", texto)
    salida, actual = [], ""
    for p in partes:
        p = p.strip()
        if not p:
            continue
        if len(actual) + len(p) < 90:
            actual = f"{actual} {p}".strip()
        else:
            if actual:
                salida.append(actual)
            actual = p
    if actual:
        salida.append(actual)
    return salida


# ------------------------------------------------------------------------- síntesis
def _tono(audio, semitonos: float):
    """Sube o baja el tono cambiando la velocidad de muestreo (la duración se compensa al generar)."""
    import numpy as np
    if not semitonos:
        return audio
    factor = 2 ** (semitonos / 12)
    n = max(1, int(len(audio) / factor))
    return np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype("float32")


def _guardar_wav(ruta: Path, audio, sr: int):
    import numpy as np
    datos = (np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes()
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(datos)


PRIORIDAD = {"charla": 1, "chat": 2, "aviso": 3}


class Cancelado(Exception):
    """Se pidió otra frase (o se calló al asistente) mientras ésta esperaba su turno para sintetizarse."""


class Motores:
    """Carga cada motor una sola vez (los modelos tardan en abrirse)."""

    def __init__(self):
        self._kokoro = None
        self._piper: dict[str, object] = {}
        self._lock = threading.Lock()
        self._sintesis = threading.Lock()      # de a una síntesis por vez (si no, se pisan y trabajan de más)

    def kokoro(self):
        with self._lock:
            if self._kokoro is None:
                from kokoro_onnx import Kokoro
                c = carpeta_voces("kokoro")
                nombres = list(ARCHIVOS_KOKORO)
                self._kokoro = Kokoro(str(c / nombres[0]), str(c / nombres[1]))
            return self._kokoro

    def piper(self, clave: str):
        with self._lock:
            if clave not in self._piper:
                from piper import PiperVoice
                self._piper[clave] = PiperVoice.load(str(carpeta_voces("piper") / f"{clave}.onnx"))
            return self._piper[clave]

    def generar(self, voz: Voz, texto: str, ruta_base: Path, velocidad: float, tono: float,
                expresividad: float, cancelado=None) -> Path:
        """Genera el audio de un pedazo de texto. Devuelve el archivo. Lanza Cancelado si ya no hace falta."""
        if voz.motor == "edge":
            return self._generar(voz, texto, ruta_base, velocidad, tono, expresividad)
        with self._sintesis:
            if cancelado and cancelado():
                raise Cancelado()
            return self._generar(voz, texto, ruta_base, velocidad, tono, expresividad)

    def _generar(self, voz: Voz, texto: str, ruta_base: Path, velocidad: float, tono: float,
                 expresividad: float) -> Path:
        factor = 2 ** (tono / 12)
        if voz.motor == "edge":
            import edge_tts
            hz = round(200 * (factor - 1))
            com = edge_tts.Communicate(texto, voz.clave, rate=f"{round((velocidad - 1) * 100):+d}%",
                                       pitch=f"{hz:+d}Hz")
            ruta = ruta_base.with_suffix(".mp3")
            asyncio.run(com.save(str(ruta)))
            return ruta
        ruta = ruta_base.with_suffix(".wav")
        if voz.motor == "kokoro":
            k = self.kokoro()
            vel = max(0.5, min(2.0, velocidad / factor))
            if voz.extra.get("lang") == "ja":
                from .japones import a_fonemas, disponible
                if not disponible():
                    raise RuntimeError("Para las voces japonesas de Kokoro falta el paquete pyopenjtalk-plus "
                                       "(Ajustes → Voz del asistente → Instalar japonés).")
                audio, sr = k.create(a_fonemas(texto), voice=voz.clave, speed=vel, is_phonemes=True)
            else:
                audio, sr = k.create(texto, voice=voz.clave, speed=vel, lang=voz.extra.get("lang", "es"))
            _guardar_wav(ruta, _tono(audio, tono), sr)
            return ruta
        if voz.motor == "piper":
            import numpy as np
            from piper import SynthesisConfig
            v = self.piper(voz.clave)
            cfg = SynthesisConfig(length_scale=factor / max(0.3, velocidad), noise_scale=0.2 + expresividad * 0.8,
                                  noise_w_scale=0.4 + expresividad * 0.6)
            trozos, sr = [], 22050
            for chunk in v.synthesize(texto, syn_config=cfg):
                trozos.append(chunk.audio_float_array)
                sr = chunk.sample_rate
            audio = np.concatenate(trozos) if trozos else np.zeros(1, dtype="float32")
            _guardar_wav(ruta, _tono(audio, tono), sr)
            return ruta
        raise ValueError(f"Motor desconocido: {voz.motor}")


# ------------------------------------------------------------------------- el que habla
class Hablador(QObject):
    _listo = Signal(int, str)           # generación, archivo
    _fallo = Signal(int, str)
    hablando = Signal(bool)

    def __init__(self, asistente):
        super().__init__()
        self.asistente = asistente
        self.motores = Motores()
        self._gen = 0
        self._hilo: threading.Thread | None = None
        self._tipo_actual = ""
        self._cola: list[str] = []
        self._traducciones: OrderedDict[tuple, str] = OrderedDict()
        self._errores_mostrados: set[str] = set()
        self.temporal = Path(tempfile.gettempdir()) / "asistente_voz"
        shutil.rmtree(self.temporal, ignore_errors=True)
        self.temporal.mkdir(exist_ok=True)
        self._player = None
        self._salida = None
        self._listo.connect(self._audio_listo, Qt.QueuedConnection)
        self._fallo.connect(self._audio_fallo, Qt.QueuedConnection)

    def cfg(self, clave):
        return self.asistente.config[clave]

    def _reproductor(self):
        if self._player is None:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
            self._salida = QAudioOutput(self)
            self._player = QMediaPlayer(self)
            self._player.setAudioOutput(self._salida)
            self._player.mediaStatusChanged.connect(self._estado_media)
        self._salida.setVolume(max(0.0, min(1.0, int(self.cfg("habla_volumen") or 0) / 100)))
        return self._player

    @property
    def voz(self) -> Voz:
        return buscar_voz(self.cfg("habla_voz") or "") or buscar_voz(VOZ_POR_DEFECTO)

    @property
    def ocupado(self) -> bool:
        return bool(self._cola) or (self._player is not None and self._player.isPlaying())

    # -------------------------------------------------------------- API
    def hablar(self, texto: str, tipo: str = "charla", forzar: bool = False):
        """tipo: "charla" (lo que dice solo), "chat" (respuestas) o "aviso" (recordatorios, alertas)."""
        a = self.asistente
        if not forzar:
            if not self.cfg("habla_activa") or getattr(a, "no_molestar", False):
                return
            que = self.cfg("habla_que") or "todo"
            if que == "avisos" and tipo != "aviso":
                return
            if que == "chat" and tipo == "charla":
                return
            if tipo != "aviso" and (a.silenciado or (getattr(a, "foco", None) and a.foco.activo)):
                return
            if getattr(a, "microfono", None) and a.microfono.escuchando:
                return
        limpio = limpiar(texto)
        if not limpio or not re.search(r"\w", limpio):
            return
        # un comentario suelto no corta un aviso ni una respuesta que se está leyendo
        if not forzar and self._leyendo() and PRIORIDAD.get(tipo, 1) < PRIORIDAD.get(self._tipo_actual, 1):
            return
        voz = self.voz
        if not paquete_instalado(voz.motor) or not voz_descargada(voz):
            if forzar:
                a.error("Esa voz todavía no está lista: instalá el motor o bajá la voz en Ajustes → Voz del asistente.")
            return
        self.detener()
        self._gen += 1
        self._tipo_actual = tipo
        ajustes = (float(self.cfg("habla_velocidad") or 100) / 100, float(self.cfg("habla_tono") or 0),
                   float(self.cfg("habla_expresividad") or 60) / 100)
        self._hilo = threading.Thread(target=self._generar, args=(self._gen, limpio, voz, ajustes),
                                      daemon=True, name="voz")
        self._hilo.start()

    def _leyendo(self) -> bool:
        """¿Está generando o reproduciendo algo ahora mismo?"""
        return self.ocupado or bool(self._hilo and self._hilo.is_alive())

    def detener(self):
        self._gen += 1
        self._hilo = None
        self._tipo_actual = ""
        self._cola.clear()
        if self._player is not None:
            self._player.stop()
        self.hablando.emit(False)

    # -------------------------------------------------------------- hilo de generación
    def _traducir(self, texto: str, idioma: str) -> str:
        clave = (texto, idioma)
        if clave in self._traducciones:
            self._traducciones.move_to_end(clave)
            return self._traducciones[clave]
        from .traductor import traducir
        resultado = traducir(texto, self.asistente.cerebro, a=idioma, de="es")
        self._traducciones[clave] = resultado
        while len(self._traducciones) > 300:
            self._traducciones.popitem(last=False)
        return resultado

    def _generar(self, gen: int, texto: str, voz: Voz, ajustes: tuple):
        velocidad, tono, expresividad = ajustes
        try:
            if voz.idioma != "es":
                texto = self._traducir(texto, voz.idioma)
            partes = [texto] if voz.motor == "edge" else dividir(texto)
            for i, parte in enumerate(partes):
                if gen != self._gen:
                    return
                ruta = self.motores.generar(voz, parte, self.temporal / f"{gen}_{i}", velocidad, tono, expresividad,
                                            cancelado=lambda: gen != self._gen)
                self._listo.emit(gen, str(ruta))
        except Cancelado:
            return
        except Exception as e:  # noqa: BLE001 - sin internet, modelo roto, etc.
            self._fallo.emit(gen, f"{type(e).__name__}: {e}")

    # -------------------------------------------------------------- reproducción
    def _audio_listo(self, gen: int, ruta: str):
        if gen != self._gen:
            return
        p = self._reproductor()
        from PySide6.QtMultimedia import QMediaPlayer
        if p.playbackState() == QMediaPlayer.PlayingState or self._cola:
            self._cola.append(ruta)
        else:
            self._reproducir(ruta)

    def _reproducir(self, ruta: str):
        p = self._reproductor()
        p.setSource(QUrl.fromLocalFile(ruta))
        p.play()
        self.hablando.emit(True)

    def _estado_media(self, estado):
        from PySide6.QtMultimedia import QMediaPlayer
        if estado == QMediaPlayer.LoadedMedia or estado == QMediaPlayer.BufferedMedia:
            ms = self._player.duration()
            if ms > 0:
                self.asistente.mover_boca(ms)
        if estado in (QMediaPlayer.EndOfMedia, QMediaPlayer.InvalidMedia):
            anterior = self._player.source().toLocalFile()
            if self._cola:
                self._reproducir(self._cola.pop(0))
            else:
                self.hablando.emit(False)
            try:
                os.remove(anterior)
            except OSError:
                pass

    def _audio_fallo(self, gen: int, error: str):
        if gen != self._gen:
            return
        print(f"[voz] {error}")
        tipo = error.split(":", 1)[0]
        if tipo in self._errores_mostrados:
            return
        self._errores_mostrados.add(tipo)
        if "ErrorRed" in error or "ClientConnector" in error or "WSServerHandshake" in error:
            texto = ("No pude hablar: la voz de Microsoft necesita internet (o falló la traducción). "
                     "Si querés voz sin internet, elegí Kokoro o Piper en Ajustes → Voz del asistente.")
        else:
            texto = f"No pude hablar 😶\n{error[:300]}"
        self.asistente.error(texto, titulo="🔊 Voz", hablar=False)
