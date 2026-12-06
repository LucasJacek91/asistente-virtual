"""Copiar texto de la pantalla (OCR): marcás un rectángulo y te copia el texto que hay adentro.
En Windows 10/11 usa el reconocedor de texto que trae Windows (sin instalar nada). Si no está, prueba con
Tesseract (si lo tenés instalado: pip install pytesseract + el programa tesseract)."""
import os
import subprocess
import sys
import tempfile

from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from ..tareas import en_segundo_plano
from . import traductor

SCRIPT_PS = r'''
param([string]$ruta)
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Esperar($operacion, $tipo) {
    $t = $asTask.MakeGenericMethod($tipo).Invoke($null, @($operacion))
    $t.Wait(-1) | Out-Null
    $t.Result
}
$archivo = Esperar ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ruta)) ([Windows.Storage.StorageFile])
$flujo = Esperar ($archivo.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$deco = Esperar ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($flujo)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bmp = Esperar ($deco.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($motor -eq $null) { Write-Error "NO_MOTOR"; exit 2 }
$res = Esperar ($motor.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
$res.Lines | ForEach-Object { $_.Text }
$flujo.Dispose()
'''


class ErrorOCR(Exception):
    pass


def leer_texto(ruta_png: str) -> str:
    """Bloqueante: devuelve el texto de la imagen."""
    if sys.platform == "win32":
        script = os.path.join(tempfile.gettempdir(), "asistente_ocr.ps1")
        with open(script, "w", encoding="utf-8-sig") as f:
            f.write(SCRIPT_PS)
        try:
            r = subprocess.run(stdin=subprocess.DEVNULL, args=["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script, "-ruta", ruta_png],
                               capture_output=True, timeout=40, creationflags=0x08000000)   # sin ventana
        except (OSError, subprocess.TimeoutExpired) as e:
            raise ErrorOCR(f"No pude usar el lector de texto de Windows: {e}") from e
        salida = r.stdout.decode("utf-8", "replace").strip()
        if r.returncode == 0:
            return salida
        error = r.stderr.decode("utf-8", "replace")
        if "NO_MOTOR" in error:
            raise ErrorOCR("Windows no tiene instalado el reconocimiento de texto para tu idioma. "
                           "Agregalo en Configuración → Hora e idioma → Idioma → Español → Opciones.")
        # si falla, probamos con Tesseract abajo
    try:
        import pytesseract
        from PIL import Image
        return pytesseract.image_to_string(Image.open(ruta_png), lang="spa+eng").strip()
    except ImportError as e:
        raise ErrorOCR("Para leer texto de la pantalla necesito Windows 10/11 o Tesseract instalado.") from e
    except Exception as e:  # noqa: BLE001
        raise ErrorOCR(f"No pude leer el texto: {e}") from e


class SelectorPantalla(QWidget):
    """Congela la pantalla y te deja marcar un rectángulo con el mouse."""
    elegido = Signal(QPixmap)
    cancelado = Signal()

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setCursor(Qt.CrossCursor)
        self.setAttribute(Qt.WA_DeleteOnClose)
        pantalla = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        self.foto = pantalla.grabWindow(0)
        self.setGeometry(pantalla.geometry())
        self._inicio: QPoint | None = None
        self._fin: QPoint | None = None

    def mostrar(self):
        self.showFullScreen()
        self.raise_()
        self.activateWindow()

    def _rect(self) -> QRect:
        if self._inicio is None or self._fin is None:
            return QRect()
        return QRect(self._inicio, self._fin).normalized()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.drawPixmap(self.rect(), self.foto)
        p.fillRect(self.rect(), QColor(0, 0, 0, 110))
        r = self._rect()
        if r.isValid():
            dpr = self.foto.devicePixelRatio()
            fuente = QRect(int(r.x() * dpr), int(r.y() * dpr), int(r.width() * dpr), int(r.height() * dpr))
            p.drawPixmap(r, self.foto, fuente)
            p.setPen(QPen(QColor(80, 200, 255), 2))
            p.drawRect(r)
        p.setPen(QColor(255, 255, 255))
        p.drawText(self.rect().adjusted(0, 20, 0, 0), Qt.AlignHCenter | Qt.AlignTop,
                   "Marcá con el mouse el texto que querés copiar · Esc para cancelar")
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self._cancelar()
            return
        self._inicio = self._fin = e.position().toPoint()
        self.update()

    def mouseMoveEvent(self, e):
        if self._inicio is not None:
            self._fin = e.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, _e):
        r = self._rect()
        if r.width() < 8 or r.height() < 8:
            self._cancelar()
            return
        dpr = self.foto.devicePixelRatio()
        recorte = self.foto.copy(QRect(int(r.x() * dpr), int(r.y() * dpr), int(r.width() * dpr), int(r.height() * dpr)))
        self.hide()
        self.elegido.emit(recorte)
        self.close()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self._cancelar()

    def _cancelar(self):
        self.hide()
        self.cancelado.emit()
        self.close()


class LectorPantalla:
    def __init__(self, asistente):
        self.asistente = asistente
        self._selector = None

    def capturar(self):
        a = self.asistente
        a.globo.ocultar()
        # esperamos un instante a que se cierre el globo/menú para que no salga en la foto
        QTimer.singleShot(250, self._abrir_selector)

    def _abrir_selector(self):
        self._selector = SelectorPantalla()
        self._selector.elegido.connect(self._recortado)
        self._selector.cancelado.connect(lambda: None)
        self._selector.mostrar()

    def _recortado(self, imagen: QPixmap):
        a = self.asistente
        if imagen.width() < 500:      # el reconocedor anda mejor con letras grandes
            imagen = imagen.scaledToWidth(imagen.width() * 2, Qt.SmoothTransformation)
        ruta = os.path.join(tempfile.gettempdir(), "asistente_ocr.png")
        imagen.save(ruta, "PNG")
        a.pensar()
        a.decir("Leyendo... 🔍", estado="pensando", duracion_ms=3000)
        en_segundo_plano(leer_texto, ruta, al_terminar=self._leido,
                         al_fallar=lambda e: a.error(f"No pude leer el texto 😵\n{e}"))

    def _leido(self, texto: str):
        a = self.asistente
        texto = texto.strip()
        if not texto:
            a.error("No encontré texto en esa parte de la pantalla 🤔 Probá marcando un poco más grande.")
            return
        a.portapapeles.copiar(texto, avisar=False)
        a.exito()
        muestra = texto if len(texto) < 500 else texto[:497] + "..."
        botones = [("👍 Gracias", None), ("📌 A la pizarra", lambda: a.pizarra.nueva_nota(texto, enfocar=False))]
        if traductor.parece_ingles(texto):
            botones.insert(0, ("🌐 Traducir", lambda: a.portapapeles.traducir(texto)))
        a.responder(f"📋 Copié esto (pegalo con Ctrl+V):\n\n{muestra}", titulo="Texto de la pantalla",
                    duracion_ms=25000, botones=botones)
