"""Atajos de teclado globales (funcionan aunque el asistente no tenga el foco). Solo Windows.

Formato del atajo en config.json: "Ctrl+Shift+Space", "Ctrl+Alt+K", "Win+Shift+F", etc.
"""
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QTimer

WM_HOTKEY = 0x0312
MODIFICADORES = {"alt": 0x1, "ctrl": 0x2, "control": 0x2, "shift": 0x4, "win": 0x8}
MOD_NOREPEAT = 0x4000
TECLAS_ESPECIALES = {"space": 0x20, "espacio": 0x20, "enter": 0x0D, "tab": 0x09, "esc": 0x1B,
                     **{f"f{i}": 0x6F + i for i in range(1, 13)}}


def interpretar_atajo(texto: str) -> tuple[int, int] | None:
    partes = [p.strip().lower() for p in texto.split("+") if p.strip()]
    if not partes:
        return None
    mods, tecla = 0, None
    for p in partes:
        if p in MODIFICADORES:
            mods |= MODIFICADORES[p]
        elif p in TECLAS_ESPECIALES:
            tecla = TECLAS_ESPECIALES[p]
        elif len(p) == 1 and p.isalnum():
            tecla = ord(p.upper())
        else:
            return None
    if tecla is None or mods == 0:
        return None
    return mods, tecla


class AtajosGlobales(QAbstractNativeEventFilter):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.funciones: dict[int, object] = {}
        self._siguiente_id = 0xB170
        self.disponible = sys.platform == "win32"
        if self.disponible:
            import ctypes
            from ctypes import wintypes
            self._user32 = ctypes.windll.user32
            self._MSG = wintypes.MSG
            app.installNativeEventFilter(self)

    def registrar(self, texto: str, funcion) -> str | None:
        """Devuelve None si salió bien, o un mensaje de error."""
        if not self.disponible:
            return "Los atajos globales solo funcionan en Windows."
        combinacion = interpretar_atajo(texto)
        if combinacion is None:
            return f"No entiendo el atajo '{texto}'."
        mods, tecla = combinacion
        id_ = self._siguiente_id
        self._siguiente_id += 1
        if not self._user32.RegisterHotKey(None, id_, mods | MOD_NOREPEAT, tecla):
            return f"El atajo {texto} ya lo usa otro programa."
        self.funciones[id_] = funcion
        return None

    def quitar_todos(self):
        if self.disponible:
            for id_ in list(self.funciones):
                self._user32.UnregisterHotKey(None, id_)
        self.funciones.clear()

    def nativeEventFilter(self, tipo, mensaje):
        try:
            if tipo in (b"windows_generic_MSG", b"windows_dispatcher_MSG", "windows_generic_MSG",
                        "windows_dispatcher_MSG"):
                msg = self._MSG.from_address(int(mensaje))
                if msg.message == WM_HOTKEY and msg.wParam in self.funciones:
                    # se ejecuta después de salir del filtro nativo (así un diálogo o una ventana
                    # no corre adentro del manejo de mensajes de Windows)
                    QTimer.singleShot(0, self.funciones[msg.wParam])
                    return True, 0
        except Exception as e:  # noqa: BLE001 - nunca romper el bucle de eventos
            print(f"[atajos] {e}")
        return False, 0
