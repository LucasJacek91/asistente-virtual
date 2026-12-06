"""Limpieza guiada de la carpeta Descargas: te muestra lo que ocupa lugar (archivos grandes, viejos, instaladores
que ya usaste, duplicados) y vos elegís qué mandar a la papelera. Nada se borra sin que lo marques, y todo va a
la papelera de reciclaje (se puede recuperar). También puede ordenar la carpeta en subcarpetas por tipo."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout)

from ..rutas import carpeta_datos
from ..tareas import en_segundo_plano
from ..ventana_base import VentanaBase
from .busqueda import abrir_archivo, mostrar_en_carpeta, tamano_legible

MB = 1024 ** 2
DIA = 86400
INSTALADORES = {".exe", ".msi", ".msix", ".appx", ".iso", ".dmg", ".deb", ".rpm", ".apk"}
TIPOS = {
    "Imágenes": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".heic", ".tif", ".tiff", ".ico", ".psd"},
    "Documentos": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".csv", ".ppt", ".pptx", ".txt", ".odt", ".ods", ".rtf",
                   ".md", ".epub"},
    "Videos": {".mp4", ".mkv", ".avi", ".mov", ".webm", ".wmv", ".flv", ".m4v"},
    "Música": {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".wma", ".opus"},
    "Comprimidos": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"},
    "Instaladores": INSTALADORES,
    "Código": {".py", ".js", ".html", ".css", ".json", ".xml", ".sql", ".gd", ".java", ".c", ".cpp", ".cs"},
}
GRUPOS = [
    ("grandes", "🐘 Archivos grandes (más de 200 MB)"),
    ("instaladores", "📦 Instaladores que bajaste hace más de un mes"),
    ("duplicados", "👯 Copias repetidas"),
    ("viejos", "🕸 Cosas que no tocás hace más de 3 meses"),
]


def carpeta_descargas() -> Path:
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders") as k:
                ruta = winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0]
                if ruta and Path(ruta).is_dir():
                    return Path(ruta)
        except OSError:
            pass
    for nombre in ("Downloads", "Descargas"):
        if (Path.home() / nombre).is_dir():
            return Path.home() / nombre
    return Path.home() / "Downloads"


def _huella(ruta: Path) -> str:
    h = hashlib.sha1()
    with open(ruta, "rb") as f:
        h.update(f.read(256 * 1024))
    return h.hexdigest()


def analizar(carpeta: Path | None = None) -> dict:
    """Bloqueante. {"carpeta", "grupos": {clave: [ {ruta, tamano, dias} ]}, "total_archivos", "total_bytes"}"""
    carpeta = carpeta or carpeta_descargas()
    ahora = time.time()
    archivos = []
    total = 0
    if carpeta.is_dir():
        for raiz, dirs, nombres in os.walk(carpeta):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for n in nombres:
                p = Path(raiz) / n
                try:
                    st = p.stat()
                except OSError:
                    continue
                if n.lower() in ("desktop.ini", "thumbs.db") or n.endswith((".crdownload", ".part", ".tmp")):
                    continue
                dias = int((ahora - max(st.st_mtime, st.st_atime if st.st_atime < ahora else 0)) / DIA)
                dias_mod = int((ahora - st.st_mtime) / DIA)
                archivos.append({"ruta": str(p), "tamano": st.st_size, "dias": dias_mod, "dias_uso": dias,
                                 "ext": p.suffix.lower()})
                total += st.st_size
    grupos: dict[str, list] = {c: [] for c, _ in GRUPOS}
    usados = set()
    for a in sorted(archivos, key=lambda x: -x["tamano"]):
        if a["tamano"] >= 200 * MB:
            grupos["grandes"].append(a)
            usados.add(a["ruta"])
    for a in archivos:
        if a["ruta"] not in usados and a["ext"] in INSTALADORES and a["dias"] >= 30:
            grupos["instaladores"].append(a)
            usados.add(a["ruta"])
    # duplicados: mismo tamaño y mismo contenido inicial; se marca la copia más nueva
    por_tamano: dict[int, list] = {}
    for a in archivos:
        if a["tamano"] > 0:
            por_tamano.setdefault(a["tamano"], []).append(a)
    for iguales in por_tamano.values():
        if len(iguales) < 2:
            continue
        por_huella: dict[str, list] = {}
        for a in iguales:
            try:
                por_huella.setdefault(_huella(Path(a["ruta"])), []).append(a)
            except OSError:
                continue
        for copias in por_huella.values():
            if len(copias) < 2:
                continue
            copias.sort(key=lambda x: x["dias"], reverse=True)          # el más viejo se queda
            for c in copias[1:]:
                if c["ruta"] not in usados:
                    c["original"] = copias[0]["ruta"]
                    grupos["duplicados"].append(c)
                    usados.add(c["ruta"])
    for a in sorted(archivos, key=lambda x: -x["dias"]):
        if a["ruta"] not in usados and a["dias"] >= 90:
            grupos["viejos"].append(a)
    liberable = sum(a["tamano"] for g in grupos.values() for a in g)
    return {"carpeta": str(carpeta), "grupos": grupos, "total_archivos": len(archivos), "total_bytes": total,
            "liberable": liberable}


# ------------------------------------------------------------------------- papelera
def a_la_papelera(rutas: list[str]) -> tuple[int, list[str]]:
    """Manda archivos a la papelera de reciclaje. Devuelve (cuántos, errores)."""
    if not rutas:
        return 0, []
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class SHFILEOPSTRUCTW(ctypes.Structure):
            _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                        ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL),
                        ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]
        FO_DELETE, FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI = 3, 4, 16, 64, 1024
        hechos, errores = 0, []
        for r in rutas:
            op = SHFILEOPSTRUCTW(hwnd=None, wFunc=FO_DELETE, pFrom=os.path.abspath(r) + "\0\0", pTo=None,
                                 fFlags=FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI)
            if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not op.fAnyOperationsAborted:
                hechos += 1
            else:
                errores.append(r)
        return hechos, errores
    hechos, errores = 0, []
    for r in rutas:
        try:
            if shutil.which("gio"):
                subprocess.run(stdin=subprocess.DEVNULL, args=["gio", "trash", r], check=True, capture_output=True)
            else:
                papelera = Path.home() / ".local/share/Trash/files"
                papelera.mkdir(parents=True, exist_ok=True)
                shutil.move(r, papelera / Path(r).name)
            hechos += 1
        except (OSError, subprocess.CalledProcessError):
            errores.append(r)
    return hechos, errores


# ------------------------------------------------------------------------- ordenar
def plan_de_orden(carpeta: Path) -> list[tuple[str, str]]:
    """[(origen, destino)] para los archivos sueltos de la carpeta."""
    plan = []
    for p in carpeta.iterdir():
        if not p.is_file() or p.name.lower() in ("desktop.ini", "thumbs.db") or p.suffix in (".crdownload", ".part"):
            continue
        tipo = next((t for t, exts in TIPOS.items() if p.suffix.lower() in exts), "Otros")
        destino = carpeta / tipo / p.name
        n = 1
        while destino.exists():
            destino = carpeta / tipo / f"{p.stem} ({n}){p.suffix}"
            n += 1
        plan.append((str(p), str(destino)))
    return plan


def ejecutar_orden(plan: list[tuple[str, str]]) -> int:
    hechos = []
    for origen, destino in plan:
        try:
            Path(destino).parent.mkdir(exist_ok=True)
            shutil.move(origen, destino)
            hechos.append((origen, destino))
        except OSError:
            continue
    registro = carpeta_datos() / "descargas_ultimo_orden.json"
    registro.write_text(json.dumps({"fecha": datetime.now().isoformat(timespec="minutes"), "movidos": hechos},
                                   ensure_ascii=False, indent=1), encoding="utf-8")
    return len(hechos)


def deshacer_orden() -> int:
    registro = carpeta_datos() / "descargas_ultimo_orden.json"
    if not registro.exists():
        return 0
    datos = json.loads(registro.read_text(encoding="utf-8"))
    n = 0
    for origen, destino in reversed(datos.get("movidos", [])):
        try:
            if Path(destino).exists() and not Path(origen).exists():
                shutil.move(destino, origen)
                n += 1
        except OSError:
            continue
    for _, destino in datos.get("movidos", []):          # carpetas que quedaron vacías
        try:
            Path(destino).parent.rmdir()
        except OSError:
            pass
    registro.unlink(missing_ok=True)
    return n


# ------------------------------------------------------------------------- lógica + ventana
class Descargas:
    def __init__(self, asistente):
        self.asistente = asistente
        self.ultimo: dict | None = None
        self.ventana: VentanaDescargas | None = None

    def revisar(self, pedido: bool = False, sugerir: bool = True):
        """pedido=True: lo pediste vos (abre la ventana). False: revisión periódica (solo sugiere)."""
        a = self.asistente
        if pedido:
            a.pensar()
            a.decir("Dame un segundo que reviso tu carpeta de Descargas... 🔍", estado="pensando", duracion_ms=4000)
        en_segundo_plano(analizar, al_terminar=lambda r: self._analizado(r, pedido, sugerir),
                         al_fallar=lambda e: a.error(f"No pude revisar Descargas 😵\n{e}") if pedido else None)

    def _analizado(self, res: dict, pedido: bool, sugerir: bool = True):
        a = self.asistente
        self.ultimo = res
        a.config["descargas_ultima_revision"] = date.today().isoformat()
        a.config.guardar()
        candidatos = sum(len(g) for g in res["grupos"].values())
        if pedido:
            a.exito()
            a.poner_animo("normal")
            if not candidatos:
                a.decir(f"¡Tu carpeta Descargas está impecable! ✨ ({res['total_archivos']} archivos, "
                        f"{tamano_legible(res['total_bytes'])}). No encontré nada para limpiar.", estado="alerta")
                return
            self.abrir_ventana()
            return
        if sugerir and (res["liberable"] >= 1024 * MB or candidatos >= 30):
            if not a.puede_hablar_solo():
                return
            a.decir(f"Estuve mirando tu carpeta Descargas 👀 Podrías liberar unos "
                    f"**{tamano_legible(res['liberable'])}** ({candidatos} archivos). ¿Te ayudo a limpiarla? 🧹",
                    titulo="🧹 Descargas", duracion_ms=20000, botones=[
                        ("🧹 Dale", self.abrir_ventana), ("Otro día", None)])

    def revision_periodica(self):
        dias = int(self.asistente.config["descargas_revisar_dias"] or 0)
        if dias <= 0:
            return
        ultima = self.asistente.config["descargas_ultima_revision"]
        try:
            if ultima and (date.today() - date.fromisoformat(ultima)).days < dias:
                return
        except ValueError:
            pass
        self.revisar(pedido=False)

    def abrir_ventana(self):
        if self.ventana is None:
            self.ventana = VentanaDescargas(self.asistente, self)
        self.ventana.cargar(self.ultimo)
        self.ventana.mostrar()


class VentanaDescargas(VentanaBase):
    def __init__(self, asistente, logica: Descargas):
        super().__init__(asistente, "descargas", "Limpiar Descargas", 760, 560)
        self.logica = logica
        caja = QVBoxLayout(self)
        caja.addLayout(self.encabezado("🧹 Limpiar Descargas",
                                       "Marcá lo que quieras mandar a la papelera de reciclaje (se puede recuperar). "
                                       "Doble clic para abrir un archivo."))
        self.arbol = QTreeWidget()
        self.arbol.setHeaderLabels(["Archivo", "Tamaño", "Última modificación"])
        self.arbol.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.arbol.itemChanged.connect(self._actualizar_total)
        self.arbol.itemDoubleClicked.connect(self._doble_clic)
        caja.addWidget(self.arbol, 1)
        self.total = QLabel()
        caja.addWidget(self.total)
        fila = QHBoxLayout()
        self.boton_borrar = QPushButton("🗑  Mandar lo marcado a la papelera")
        self.boton_borrar.setObjectName("primario")
        self.boton_borrar.clicked.connect(self._borrar)
        b_ordenar = QPushButton("🗂  Ordenar por tipo")
        b_ordenar.setToolTip("Mueve los archivos sueltos a subcarpetas: Imágenes, Documentos, Videos...")
        b_ordenar.clicked.connect(self._ordenar)
        b_deshacer = QPushButton("↩  Deshacer orden")
        b_deshacer.clicked.connect(self._deshacer)
        b_carpeta = QPushButton("📂  Abrir carpeta")
        b_carpeta.clicked.connect(lambda: abrir_archivo(str(carpeta_descargas())))
        b_actualizar = QPushButton("🔄")
        b_actualizar.setToolTip("Volver a revisar")
        b_actualizar.clicked.connect(lambda: self.logica.revisar(pedido=True))
        for b in (self.boton_borrar, b_ordenar, b_deshacer, b_carpeta, b_actualizar):
            fila.addWidget(b)
        caja.addLayout(fila)

    def cargar(self, res: dict | None):
        self.arbol.blockSignals(True)
        self.arbol.clear()
        if res:
            for clave, titulo in GRUPOS:
                items = res["grupos"].get(clave, [])
                if not items:
                    continue
                suma = sum(a["tamano"] for a in items)
                padre = QTreeWidgetItem([f"{titulo}  ({len(items)})", tamano_legible(suma), ""])
                padre.setFlags(padre.flags() | Qt.ItemIsAutoTristate | Qt.ItemIsUserCheckable)
                padre.setCheckState(0, Qt.Unchecked)
                self.arbol.addTopLevelItem(padre)
                for a in items:
                    nombre = Path(a["ruta"]).name
                    fecha = datetime.fromtimestamp(time.time() - a["dias"] * DIA).strftime("%d/%m/%Y")
                    extra = f"  (copia de {Path(a['original']).name})" if a.get("original") else ""
                    hijo = QTreeWidgetItem([nombre + extra, tamano_legible(a["tamano"]), f"{fecha} · hace {a['dias']} días"])
                    hijo.setData(0, Qt.UserRole, a["ruta"])
                    hijo.setData(1, Qt.UserRole, a["tamano"])
                    hijo.setToolTip(0, a["ruta"])
                    hijo.setFlags(hijo.flags() | Qt.ItemIsUserCheckable)
                    # duplicados e instaladores viejos vienen marcados; lo demás lo decidís vos
                    hijo.setCheckState(0, Qt.Checked if clave in ("duplicados", "instaladores") else Qt.Unchecked)
                    padre.addChild(hijo)
                padre.setExpanded(clave != "viejos")
            self.setWindowTitle(f"Limpiar {res['carpeta']} · Asistente Virtual")
        self.arbol.blockSignals(False)
        self._actualizar_total()

    def _marcados(self) -> list[tuple[str, int]]:
        salida = []
        for i in range(self.arbol.topLevelItemCount()):
            padre = self.arbol.topLevelItem(i)
            for j in range(padre.childCount()):
                h = padre.child(j)
                if h.checkState(0) == Qt.Checked:
                    salida.append((h.data(0, Qt.UserRole), int(h.data(1, Qt.UserRole) or 0)))
        return salida

    def _actualizar_total(self, *_):
        marcados = self._marcados()
        total = sum(t for _, t in marcados)
        self.total.setText(f"Marcados: {len(marcados)} archivos · se liberan {tamano_legible(total)}")
        self.boton_borrar.setEnabled(bool(marcados))

    def _doble_clic(self, item, _col):
        ruta = item.data(0, Qt.UserRole)
        if ruta:
            mostrar_en_carpeta(ruta)

    def _borrar(self):
        marcados = self._marcados()
        if not marcados:
            return
        total = tamano_legible(sum(t for _, t in marcados))
        if QMessageBox.question(self, "Mandar a la papelera",
                                f"¿Mando {len(marcados)} archivos ({total}) a la papelera de reciclaje?\n"
                                "Si te arrepentís, los recuperás desde la papelera.") != QMessageBox.Yes:
            return
        hechos, errores = a_la_papelera([r for r, _ in marcados])
        a = self.asistente
        a.exito()
        texto = f"¡Listo! Mandé {hechos} archivos a la papelera y liberaste {total} 🧹✨"
        if errores:
            texto += f"\n{len(errores)} no se pudieron mover (¿están abiertos?)."
        a.decir(texto, estado="alerta")
        self.logica.revisar(pedido=False, sugerir=False)
        self.close()

    def _ordenar(self):
        carpeta = carpeta_descargas()
        plan = plan_de_orden(carpeta)
        if not plan:
            self.asistente.decir("No hay archivos sueltos para ordenar en Descargas 👍")
            return
        resumen: dict[str, int] = {}
        for _, destino in plan:
            resumen[Path(destino).parent.name] = resumen.get(Path(destino).parent.name, 0) + 1
        detalle = "\n".join(f"• {k}: {v}" for k, v in sorted(resumen.items()))
        if QMessageBox.question(self, "Ordenar Descargas",
                                f"Voy a mover {len(plan)} archivos a subcarpetas:\n{detalle}\n\n"
                                "Después lo podés deshacer con «Deshacer orden». ¿Dale?") != QMessageBox.Yes:
            return
        n = ejecutar_orden(plan)
        self.asistente.exito()
        self.asistente.decir(f"¡Ordené {n} archivos en subcarpetas! 🗂️✨", estado="alerta")
        self.logica.revisar(pedido=False, sugerir=False)

    def _deshacer(self):
        n = deshacer_orden()
        self.asistente.decir(f"Listo, devolví {n} archivos a su lugar ↩️" if n else
                             "No hay ningún orden para deshacer 🤔")
