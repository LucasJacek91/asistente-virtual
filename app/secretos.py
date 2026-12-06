"""Cifrado de claves sueltas (clave de IA, token de Telegram) para que no queden en texto plano en config.json.

En Windows usa DPAPI: solo se pueden leer con tu usuario de Windows en esta PC.
Si no se puede (otro sistema, falla), se guarda como siempre. Nunca se pierde un valor:
si no se puede descifrar, se conserva tal cual para no borrarlo."""
import base64
import sys

PREFIJO = "dpapi:"


def disponible() -> bool:
    return sys.platform == "win32"


def _blob(datos: bytes):
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(datos, len(datos))
    return DATA_BLOB(len(datos), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf, DATA_BLOB


def _llamar(funcion: str, datos: bytes) -> bytes:
    import ctypes
    from ctypes import wintypes
    entrada, _buf, DATA_BLOB = _blob(datos)
    salida = DATA_BLOB()
    f = getattr(ctypes.windll.crypt32, funcion)
    f.argtypes = [ctypes.POINTER(DATA_BLOB), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                  wintypes.DWORD, ctypes.POINTER(DATA_BLOB)]
    if not f(ctypes.byref(entrada), None, None, None, None, 0, ctypes.byref(salida)):
        raise OSError(ctypes.GetLastError(), "DPAPI falló")
    try:
        return ctypes.string_at(salida.pbData, salida.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(salida.pbData)


def cifrar(texto: str) -> str:
    """Devuelve 'dpapi:...' o el mismo texto si no se puede cifrar (vacío o sin DPAPI)."""
    if not texto or texto.startswith(PREFIJO) or not disponible():
        return texto
    try:
        return PREFIJO + base64.b64encode(_llamar("CryptProtectData", texto.encode("utf-8"))).decode("ascii")
    except Exception:  # noqa: BLE001 - mejor texto plano que perder la clave
        return texto


def descifrar(valor: str) -> str | None:
    """Devuelve el texto, o None si estaba cifrado y no se pudo abrir (otro usuario u otra PC)."""
    if not isinstance(valor, str) or not valor.startswith(PREFIJO):
        return valor
    if not disponible():
        return None
    try:
        return _llamar("CryptUnprotectData", base64.b64decode(valor[len(PREFIJO):])).decode("utf-8")
    except Exception:  # noqa: BLE001
        return None
