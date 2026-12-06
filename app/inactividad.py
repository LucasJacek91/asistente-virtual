"""¿Hace cuánto que no se usa la computadora? (mouse o teclado, en cualquier programa)

Solo en Windows (GetLastInputInfo). En otros sistemas devuelve None y la función se desactiva.
"""
import sys

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class _LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    def segundos_sin_usar() -> float | None:
        info = _LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(info)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return None
        ahora = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
        return ((ahora - info.dwTime) & 0xFFFFFFFF) / 1000.0
else:
    def segundos_sin_usar() -> float | None:
        return None
