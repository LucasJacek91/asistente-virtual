"""Encontrar y abrir aplicaciones, carpetas y sitios web por su nombre ("abrime firefox").

Se buscan los accesos directos del menú Inicio y del escritorio (lo mismo que ves al tocar
la tecla Windows), más algunos programas de Windows conocidos y los que agregues en Ajustes → Apps.
Por seguridad solo se abre lo que aparece en esas listas: nunca se ejecutan comandos arbitrarios.
"""
import difflib
import os
import re
import sys
import webbrowser
from pathlib import Path

from .busqueda import abrir_archivo, normalizar

PROGRAMAS_WINDOWS = {
    "calculadora": "calc.exe", "bloc de notas": "notepad.exe", "notepad": "notepad.exe",
    "paint": "mspaint.exe", "explorador de archivos": "explorer.exe", "explorador": "explorer.exe",
    "administrador de tareas": "taskmgr.exe", "panel de control": "control.exe",
    "configuracion": "ms-settings:", "ajustes de windows": "ms-settings:", "consola": "cmd.exe",
    "simbolo del sistema": "cmd.exe", "cmd": "cmd.exe", "powershell": "powershell.exe",
    "terminal": "wt.exe", "recortes": "snippingtool.exe", "herramienta de recortes": "snippingtool.exe",
    "editor del registro": "regedit.exe", "teclado en pantalla": "osk.exe", "lupa": "magnify.exe",
    "wordpad": "write.exe", "monitor de recursos": "resmon.exe", "tienda": "ms-windows-store:",
    "microsoft store": "ms-windows-store:",
}

CARPETAS = {
    "descargas": "Downloads", "documentos": "Documents", "escritorio": "Desktop", "imagenes": "Pictures",
    "fotos": "Pictures", "musica": "Music", "videos": "Videos", "mi carpeta": "", "carpeta personal": "",
}

SITIOS = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com", "gmail": "https://mail.google.com",
    "whatsapp": "https://web.whatsapp.com", "whatsapp web": "https://web.whatsapp.com",
    "facebook": "https://www.facebook.com", "instagram": "https://www.instagram.com", "twitter": "https://x.com",
    "x": "https://x.com", "netflix": "https://www.netflix.com", "mercado libre": "https://www.mercadolibre.com.ar",
    "mercadolibre": "https://www.mercadolibre.com.ar", "github": "https://github.com", "chatgpt": "https://chatgpt.com",
    "claude": "https://claude.ai", "google drive": "https://drive.google.com", "drive": "https://drive.google.com",
    "maps": "https://maps.google.com", "google maps": "https://maps.google.com", "spotify web": "https://open.spotify.com",
    "outlook web": "https://outlook.live.com", "itch": "https://itch.io", "itch.io": "https://itch.io",
}

IGNORAR = ("uninstall", "desinstalar", "readme", "léame", "leame", "help", "ayuda", "license", "licencia",
           "website", "sitio web", "documentation", "documentación")


def _carpetas_menu_inicio() -> list[Path]:
    rutas = []
    if sys.platform == "win32":
        for var in ("APPDATA", "PROGRAMDATA"):
            base = os.environ.get(var)
            if base:
                rutas.append(Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
        rutas.append(Path.home() / "Desktop")
        if os.environ.get("PUBLIC"):
            rutas.append(Path(os.environ["PUBLIC"]) / "Desktop")
    else:
        rutas += [Path("/usr/share/applications"), Path.home() / ".local/share/applications"]
    return [r for r in rutas if r.is_dir()]


class Aplicaciones:
    def __init__(self, config):
        self.config = config
        self.entradas: dict[str, str] = {}      # nombre normalizado → ruta/comando
        self.nombres: dict[str, str] = {}       # nombre normalizado → nombre lindo
        self.actualizar()

    def actualizar(self):
        entradas, nombres = {}, {}
        for carpeta in _carpetas_menu_inicio():
            for ruta in carpeta.rglob("*"):
                if ruta.suffix.lower() not in (".lnk", ".url", ".appref-ms", ".desktop"):
                    continue
                nombre = ruta.stem
                if any(x in nombre.lower() for x in IGNORAR):
                    continue
                clave = normalizar(nombre)
                if clave not in entradas:
                    entradas[clave], nombres[clave] = str(ruta), nombre
        if sys.platform == "win32":
            for alias, comando in PROGRAMAS_WINDOWS.items():
                entradas.setdefault(alias, comando)
                nombres.setdefault(alias, alias.capitalize())
        for alias, ruta in (self.config["apps_personalizadas"] or {}).items():
            clave = normalizar(alias)
            entradas[clave], nombres[clave] = ruta, alias
        self.entradas, self.nombres = entradas, nombres

    def buscar(self, pedido: str) -> list[tuple[str, str, float]]:
        """Devuelve [(nombre lindo, ruta, puntaje)] ordenado de mejor a peor."""
        q = normalizar(pedido).strip()
        q = re.sub(r"^(el|la|los|las|un|una|programa|aplicacion|app)\s+", "", q)
        if not q:
            return []
        candidatos = []
        for clave, ruta in self.entradas.items():
            if clave == q:
                p = 1.0
            elif clave.startswith(q) or q.startswith(clave):
                p = 0.9 - min(0.3, abs(len(clave) - len(q)) / 100)
            elif re.search(r"\b" + re.escape(q) + r"\b", clave):
                p = 0.85 - min(0.3, len(clave) / 200)
            elif q in clave:
                p = 0.7
            else:
                p = difflib.SequenceMatcher(None, q, clave).ratio() * 0.8
                if p < 0.55:
                    continue
            candidatos.append((self.nombres.get(clave, clave), ruta, p))
        return sorted(candidatos, key=lambda c: c[2], reverse=True)[:5]

    def abrir(self, pedido: str) -> tuple[bool, str]:
        """Intenta abrir lo pedido. Devuelve (salió bien, mensaje para el usuario)."""
        q = normalizar(pedido).strip(" .!?¿¡")
        q_sin_art = re.sub(r"^(el|la|los|las|mi|mis)\s+", "", q)
        q_sin_art = re.sub(r"^carpeta\s+(de\s+)?", "", q_sin_art)
        # 1) carpetas conocidas
        if q_sin_art in CARPETAS:
            ruta = Path.home() / CARPETAS[q_sin_art] if CARPETAS[q_sin_art] else Path.home()
            if not ruta.exists() and sys.platform == "win32":   # Windows en castellano a veces usa otro nombre
                ruta = Path.home()
            abrir_archivo(str(ruta))
            return True, f"Abrí la carpeta {ruta.name or ruta} 📂"
        # 2) sitios web conocidos o algo que parece una dirección
        if q_sin_art in SITIOS:
            webbrowser.open(SITIOS[q_sin_art])
            return True, f"Abrí {q_sin_art} en el navegador 🌐"
        if re.fullmatch(r"(https?://)?[\w-]+(\.[\w-]+)+(/\S*)?", q_sin_art):
            url = q_sin_art if q_sin_art.startswith("http") else "https://" + q_sin_art
            webbrowser.open(url)
            return True, f"Abrí {url} 🌐"
        # 3) programas
        candidatos = self.buscar(q_sin_art)
        if not candidatos:
            return False, f"No encontré ningún programa que se llame \"{pedido}\" 🤔"
        nombre, ruta, puntaje = candidatos[0]
        if puntaje < 0.6:
            otros = ", ".join(c[0] for c in candidatos[:3])
            return False, f"No estoy seguro de cuál es \"{pedido}\". ¿Quisiste decir: {otros}?"
        try:
            abrir_archivo(ruta)
        except OSError as e:
            return False, f"Encontré {nombre}, pero no pude abrirlo: {e}"
        return True, f"Abriendo {nombre} 🚀"
