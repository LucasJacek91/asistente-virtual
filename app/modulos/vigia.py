"""Mira qué ventana tenés adelante (programa y título) y si hay algo en pantalla completa.
Solo funciona en Windows; en otros sistemas no hace nada.

  • ventana(proceso, titulo): cambió la ventana activa (ej. "excel.exe", "Presupuesto.xlsx - Excel")
  • pantalla_completa(bool): un juego, una peli o una presentación ocupa toda la pantalla
"""
import os
import sys

from PySide6.QtCore import QObject, QTimer, Signal

ES_WINDOWS = sys.platform == "win32"

if ES_WINDOWS:
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.windll.user32
    _shell32 = ctypes.windll.shell32

    class _RECT(ctypes.Structure):
        _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

    class _MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", _RECT), ("rcWork", _RECT), ("dwFlags", wintypes.DWORD)]

    _user32.GetForegroundWindow.restype = wintypes.HWND
    _user32.MonitorFromWindow.restype = wintypes.HANDLE
    _user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    _user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MONITORINFO)]
    _user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(_RECT)]
    _user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]

CLASES_ESCRITORIO = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


def _nombre_proceso(pid: int) -> str:
    try:
        import psutil
        return psutil.Process(pid).name().lower()
    except Exception:  # noqa: BLE001 - proceso que ya cerró o sin permisos
        return ""


def ventana_activa() -> tuple[str, str, int, str] | None:
    """(proceso, título, pid, clase) de la ventana de adelante, o None si no se puede saber."""
    if not ES_WINDOWS:
        return None
    hwnd = _user32.GetForegroundWindow()
    if not hwnd:
        return None
    largo = _user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(largo + 1)
    _user32.GetWindowTextW(hwnd, buf, largo + 1)
    clase = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(hwnd, clase, 256)
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return _nombre_proceso(pid.value), buf.value, pid.value, clase.value


def pantalla_completa() -> bool:
    """¿Hay un juego, video o presentación en pantalla completa?"""
    if not ES_WINDOWS:
        return False
    estado = ctypes.c_int(0)
    try:
        if _shell32.SHQueryUserNotificationState(ctypes.byref(estado)) == 0 and estado.value in (2, 3, 4):
            # 2 = app en pantalla completa, 3 = juego Direct3D, 4 = modo presentación
            return _ventana_cubre_monitor() or estado.value in (3, 4)
    except (AttributeError, OSError):
        pass
    return _ventana_cubre_monitor()


def _ventana_cubre_monitor() -> bool:
    hwnd = _user32.GetForegroundWindow()
    if not hwnd:
        return False
    clase = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(hwnd, clase, 256)
    if clase.value in CLASES_ESCRITORIO:
        return False
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == os.getpid():
        return False
    r = _RECT()
    if not _user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return False
    monitor = _user32.MonitorFromWindow(hwnd, 2)   # MONITOR_DEFAULTTONEAREST
    info = _MONITORINFO()
    info.cbSize = ctypes.sizeof(_MONITORINFO)
    if not _user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return False
    m = info.rcMonitor
    return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom


class Vigia(QObject):
    ventana = Signal(str, str)         # proceso, título
    pantalla_completa = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proceso = ""
        self.titulo = ""
        self.en_pantalla_completa = False
        self._contador_pc = 0
        self.disponible = ES_WINDOWS
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._revisar)
        if self.disponible:
            self._timer.start(2000)

    def _revisar(self):
        try:
            datos = ventana_activa()
        except OSError:
            return
        if datos:
            proceso, titulo, pid, _clase = datos
            if pid != os.getpid() and (proceso, titulo) != (self.proceso, self.titulo):
                self.proceso, self.titulo = proceso, titulo
                self.ventana.emit(proceso, titulo)
        try:
            completa = pantalla_completa()
        except OSError:
            completa = False
        # pedimos dos lecturas iguales seguidas para no reaccionar a un parpadeo
        if completa != self.en_pantalla_completa:
            self._contador_pc += 1
            if self._contador_pc >= 2:
                self._contador_pc = 0
                self.en_pantalla_completa = completa
                self.pantalla_completa.emit(completa)
        else:
            self._contador_pc = 0
