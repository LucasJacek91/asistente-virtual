"""Rutas del programa: recursos incluidos y carpeta de datos del usuario."""
import os
import sys
from pathlib import Path

NOMBRE_APP = "AsistenteVirtual"


def carpeta_recursos() -> Path:
    """Carpeta donde están los assets. Funciona también empaquetado con PyInstaller."""
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def carpeta_datos() -> Path:
    """Carpeta de datos del usuario (config, base de datos, skins propias).

    Windows: %APPDATA%\\AsistenteVirtual
    Linux/Mac: ~/.config/AsistenteVirtual
    """
    if os.name == "nt" and os.environ.get("APPDATA"):
        base = Path(os.environ["APPDATA"])
    else:
        base = Path.home() / ".config"
    ruta = base / NOMBRE_APP
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta


def carpetas_skins() -> list[Path]:
    """Lugares donde se buscan skins: primero las del usuario, después las incluidas."""
    propias = carpeta_datos() / "skins"
    propias.mkdir(exist_ok=True)
    return [propias, carpeta_recursos() / "assets" / "skins"]
