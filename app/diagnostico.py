"""Texto de diagnóstico para pegar en un reporte de error: sin claves, tokens ni datos personales."""
import platform
import sys

from . import __version__
from .config import SECRETOS
from .rutas import carpeta_datos

PRIVADOS = {"nombre_usuario", "clima_ciudad", "clima_ubicacion", "telegram_chat", "posicion", "frases", "cumple"}


def config_segura(config) -> dict:
    out = {}
    for k, v in config.datos.items():
        if k in SECRETOS:
            out[k] = "(configurada)" if v else "(vacía)"
        elif k in PRIVADOS:
            out[k] = "(oculto)"
        else:
            out[k] = v
    return out


def ultimas_lineas_error(n: int = 40) -> str:
    ruta = carpeta_datos() / "error.log"
    try:
        lineas = ruta.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "(sin error.log)"
    return "\n".join(lineas[-n:]) or "(vacío)"


def paquetes() -> str:
    from importlib import metadata
    res = []
    for p in ("PySide6", "psutil", "edge-tts", "kokoro-onnx", "piper-tts", "vosk", "pillow"):
        try:
            res.append(f"{p} {metadata.version(p)}")
        except metadata.PackageNotFoundError:
            res.append(f"{p} —")
    return ", ".join(res)


def generar(config) -> str:
    import json
    return (f"Asistente Virtual v{__version__}\n"
            f"Python {sys.version.split()[0]} · {platform.platform()}\n"
            f"Paquetes: {paquetes()}\n\n"
            f"--- Config (sin claves ni datos personales) ---\n"
            f"{json.dumps(config_segura(config), indent=1, ensure_ascii=False, default=str)}\n\n"
            f"--- Últimas líneas de error.log ---\n{ultimas_lineas_error()}\n")
