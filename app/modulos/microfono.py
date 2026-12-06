"""Hablarle por micrófono: reconocimiento de voz SIN internet con Vosk (modelo chico en español, ~40 MB).
El asistente te escucha y escribe lo que dijiste en el chat. (Él no habla: contesta en el globo, como siempre.)

Necesita dos paquetes opcionales:  pip install vosk sounddevice
y el modelo en español, que se descarga solo la primera vez (o a mano desde https://alphacephei.com/vosk/models).
"""
import json
import queue
import shutil
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ..rutas import carpeta_datos

URL_MODELO = "https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip"
NOMBRE_MODELO = "vosk-model-small-es-0.42"
MAX_SEGUNDOS = 20             # como mucho escucha esto por vez
SILENCIO_SEGUNDOS = 6         # si no decís nada en este tiempo, deja de escuchar


def carpeta_modelo() -> Path:
    base = carpeta_datos() / "vosk"
    if base.is_dir():
        for p in base.iterdir():                       # cualquier modelo de Vosk que pongas a mano
            if p.is_dir() and ((p / "am").exists() or (p / "conf").exists()):
                return p
    return base / NOMBRE_MODELO


def faltan_paquetes() -> list[str]:
    faltan = []
    try:
        import vosk  # noqa: F401
    except ImportError:
        faltan.append("vosk")
    try:
        import sounddevice  # noqa: F401
    except (ImportError, OSError):
        faltan.append("sounddevice")
    return faltan


def hay_modelo() -> bool:
    p = carpeta_modelo()
    return p.is_dir() and any(p.iterdir())


class Microfono(QObject):
    parcial = Signal(str)          # lo que va entendiendo mientras hablás
    final = Signal(str)            # la frase terminada
    termino = Signal(str)          # "" si terminó bien, o el motivo si falló
    progreso = Signal(int)         # descarga del modelo, 0-100
    descargado = Signal(str)       # "" ok, o el error

    def __init__(self, parent=None):
        super().__init__(parent)
        self.escuchando = False
        self._parar = threading.Event()
        self._modelo = None
        self._dispositivo = None

    def set_dispositivo(self, d):
        self._dispositivo = d

    # ------------------------------------------------------------------ escuchar
    def escuchar(self):
        if self.escuchando:
            self.detener()
            return
        self.escuchando = True
        self._parar.clear()
        threading.Thread(target=self._bucle, name="microfono", daemon=True).start()

    def detener(self):
        self._parar.set()

    def _bucle(self):
        motivo = ""
        try:
            import sounddevice as sd
            import vosk
            vosk.SetLogLevel(-1)
            if self._modelo is None:
                self._modelo = vosk.Model(str(carpeta_modelo()))
            rec = vosk.KaldiRecognizer(self._modelo, 16000)
            cola: queue.Queue = queue.Queue()

            def recibir(datos, _frames, _tiempo, _estado):
                cola.put(bytes(datos))

            inicio = ultimo_sonido = time.time()
            ultimo_parcial = ""
            emitido = False
            with sd.RawInputStream(samplerate=16000, blocksize=4000, dtype="int16", channels=1,
                                   device=self._dispositivo, callback=recibir):
                while not self._parar.is_set():
                    if time.time() - inicio > MAX_SEGUNDOS or time.time() - ultimo_sonido > SILENCIO_SEGUNDOS:
                        break
                    try:
                        datos = cola.get(timeout=0.5)
                    except queue.Empty:
                        continue
                    if rec.AcceptWaveform(datos):
                        texto = json.loads(rec.Result()).get("text", "").strip()
                        if texto:
                            self.final.emit(texto)
                            emitido = True
                            break
                    else:
                        p = json.loads(rec.PartialResult()).get("partial", "").strip()
                        if p and p != ultimo_parcial:
                            ultimo_parcial = p
                            ultimo_sonido = time.time()
                            self.parcial.emit(p)
            if not emitido:
                # lo cortaste a mano o se acabó el tiempo: usamos lo que haya entendido
                texto = json.loads(rec.FinalResult()).get("text", "").strip()
                if texto:
                    self.final.emit(texto)
                elif not self._parar.is_set():
                    motivo = "silencio"
        except ImportError:
            motivo = "faltan_paquetes"
        except Exception as e:  # noqa: BLE001 - sin micrófono, permisos, modelo roto...
            motivo = f"No pude usar el micrófono: {e}"
        finally:
            self.escuchando = False
            self.termino.emit(motivo)

    # ------------------------------------------------------------------ modelo
    def descargar_modelo(self):
        threading.Thread(target=self._descargar, name="vosk-descarga", daemon=True).start()

    def _descargar(self):
        destino = carpeta_datos() / "vosk"
        destino.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.gettempdir()) / "asistente_vosk.zip"
        try:
            req = urllib.request.Request(URL_MODELO, headers={"User-Agent": "AsistenteVirtual"})
            with urllib.request.urlopen(req, timeout=30) as r, open(tmp, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                leido = 0
                while True:
                    bloque = r.read(256 * 1024)
                    if not bloque:
                        break
                    f.write(bloque)
                    leido += len(bloque)
                    if total:
                        self.progreso.emit(int(leido * 100 / total))
            with zipfile.ZipFile(tmp) as z:
                z.extractall(destino)
            self.descargado.emit("")
        except Exception as e:  # noqa: BLE001
            shutil.rmtree(destino / NOMBRE_MODELO, ignore_errors=True)
            self.descargado.emit(str(e))
        finally:
            tmp.unlink(missing_ok=True)
