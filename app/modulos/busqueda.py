"""Búsqueda rápida de archivos con un índice propio (SQLite FTS5).

Se indexan los nombres de archivos y carpetas de las carpetas/discos que elijas en Ajustes.
La búsqueda es por partes del nombre ("fact 2024" encuentra "Factura_marzo_2024.pdf"),
sin importar mayúsculas, y tarda milisegundos aunque haya cientos de miles de archivos.
"""
import os
import sqlite3
import subprocess
import sys
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileIconProvider, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from ..rutas import carpeta_datos
from ..tareas import en_segundo_plano
from ..ventana_base import VentanaBase

TIPOS = {
    "Todo": None,
    "Carpetas": "__carpetas__",
    "Documentos": {"pdf", "doc", "docx", "odt", "rtf", "txt", "md", "xls", "xlsx", "ods", "csv", "ppt", "pptx",
                   "odp", "epub"},
    "Imágenes": {"jpg", "jpeg", "png", "gif", "bmp", "webp", "svg", "heic", "tif", "tiff", "ico", "psd", "raw"},
    "Música": {"mp3", "wav", "flac", "ogg", "m4a", "aac", "wma", "opus"},
    "Videos": {"mp4", "mkv", "avi", "mov", "wmv", "webm", "flv", "m4v", "mpg", "mpeg"},
    "Programas": {"exe", "msi", "lnk", "bat", "cmd", "appx", "msix"},
    "Comprimidos": {"zip", "rar", "7z", "tar", "gz", "bz2", "xz", "iso"},
    "Código": {"py", "js", "ts", "html", "css", "java", "c", "cpp", "h", "cs", "json", "xml", "sql", "gd", "sh", "ps1"},
}
EXCLUSIONES_POR_DEFECTO = ["AppData", "node_modules", ".git", "__pycache__", "$Recycle.Bin",
                           "System Volume Information", "Windows", ".venv", "venv", ".cache", "$WinREAgent",
                           "ProgramData", ".gradle", ".m2", ".nuget"]


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, para que "cancion" encuentre "Canción"."""
    t = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def tiene_trigram() -> bool:
    try:
        c = sqlite3.connect(":memory:")
        c.execute("CREATE VIRTUAL TABLE t USING fts5(n, tokenize='trigram')")
        c.close()
        return True
    except sqlite3.OperationalError:
        return False


TRIGRAM = tiene_trigram()


def abrir_archivo(ruta: str):
    if sys.platform == "win32":
        os.startfile(ruta)  # noqa: S606 - abre con el programa asociado
    elif sys.platform == "darwin":
        subprocess.Popen(["open", ruta])
    else:
        subprocess.Popen(["xdg-open", ruta])


def mostrar_en_carpeta(ruta: str):
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(ruta)], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        abrir_archivo(str(Path(ruta).parent))


def tamano_legible(n: int) -> str:
    for unidad in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unidad == "TB":
            return f"{n:.0f} {unidad}" if unidad == "B" else f"{n:.1f} {unidad}"
        n /= 1024
    return ""


class Indice(QObject):
    """Construye y consulta el índice. Reindexa en segundo plano sin bloquear las búsquedas."""
    progreso = Signal(int)          # archivos indexados hasta ahora
    terminado = Signal(int, float)  # total, segundos
    fallo = Signal(str)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.ruta = carpeta_datos() / "indice_archivos.db"
        self.indexando = False
        self._cancelar = threading.Event()

    # --------------------------------------------------------------- info
    def existe(self) -> bool:
        return self.ruta.exists()

    def info(self) -> tuple[int, float | None]:
        """(cantidad de entradas, fecha del índice en epoch)."""
        if not self.existe():
            return 0, None
        try:
            c = sqlite3.connect(f"file:{self.ruta}?mode=ro", uri=True)
            total = c.execute("SELECT valor FROM meta WHERE clave='total'").fetchone()
            fecha = c.execute("SELECT valor FROM meta WHERE clave='fecha'").fetchone()
            c.close()
            return int(total[0]) if total else 0, float(fecha[0]) if fecha else None
        except sqlite3.Error:
            return 0, None

    def necesita_actualizar(self) -> bool:
        _, fecha = self.info()
        horas = float(self.config["busqueda_reindexar_horas"] or 0)
        return fecha is None or (horas > 0 and time.time() - fecha > horas * 3600)

    def carpetas(self) -> list[str]:
        carpetas = [c for c in (self.config["busqueda_carpetas"] or []) if c]
        return carpetas or [str(Path.home())]

    # ----------------------------------------------------------- indexar
    def reindexar(self):
        if self.indexando:
            return
        self.indexando = True
        self._cancelar.clear()
        en_segundo_plano(self._construir, al_terminar=self._fin, al_fallar=self._error)

    def cancelar(self):
        self._cancelar.set()

    def _fin(self, resultado):
        self.indexando = False
        total, segundos = resultado
        if total >= 0:
            self.terminado.emit(total, segundos)

    def _error(self, e):
        self.indexando = False
        self.fallo.emit(str(e))

    def _construir(self):
        inicio = time.time()
        excluir = {normalizar(x) for x in (self.config["busqueda_exclusiones"] or EXCLUSIONES_POR_DEFECTO)}
        temporal = self.ruta.with_suffix(".nuevo")
        if temporal.exists():
            temporal.unlink()
        c = sqlite3.connect(temporal)
        c.execute("PRAGMA journal_mode=OFF")
        c.execute("PRAGMA synchronous=OFF")
        c.execute("CREATE TABLE archivos (id INTEGER PRIMARY KEY, nombre TEXT, normal TEXT, carpeta TEXT, "
                  "ext TEXT, tam INTEGER, mod REAL, es_dir INTEGER)")
        c.execute("CREATE TABLE meta (clave TEXT PRIMARY KEY, valor TEXT)")
        lote, total = [], 0
        vistos: set[str] = set()

        def volcar():
            c.executemany("INSERT INTO archivos (nombre, normal, carpeta, ext, tam, mod, es_dir) "
                          "VALUES (?,?,?,?,?,?,?)", lote)
            lote.clear()
            self.progreso.emit(total)

        for raiz in self.carpetas():
            raiz = os.path.normpath(raiz)
            if not os.path.isdir(raiz):
                continue
            pila = [raiz]
            while pila:
                if self._cancelar.is_set():
                    c.close()
                    temporal.unlink(missing_ok=True)
                    return -1, 0.0
                actual = pila.pop()
                clave = os.path.normcase(actual)
                if clave in vistos:          # carpetas incluidas dos veces (C:\ y C:\Users...)
                    continue
                vistos.add(clave)
                try:
                    with os.scandir(actual) as it:
                        for e in it:
                            try:
                                es_dir = e.is_dir(follow_symlinks=False)
                                if e.is_symlink():
                                    continue
                                if es_dir:
                                    if normalizar(e.name) in excluir or e.name.startswith("$"):
                                        continue
                                    pila.append(e.path)
                                    st = e.stat(follow_symlinks=False)
                                    lote.append((e.name, normalizar(e.name), actual, "", 0, st.st_mtime, 1))
                                else:
                                    st = e.stat(follow_symlinks=False)
                                    ext = e.name.rsplit(".", 1)[-1].lower() if "." in e.name else ""
                                    lote.append((e.name, normalizar(e.name), actual, ext, st.st_size,
                                                 st.st_mtime, 0))
                                total += 1
                            except OSError:
                                continue
                            if len(lote) >= 5000:
                                volcar()
                except OSError:
                    continue   # sin permiso, desconectado, etc.
        if lote:
            volcar()
        if TRIGRAM:
            c.execute("CREATE VIRTUAL TABLE nombres USING fts5(normal, content='archivos', content_rowid='id', "
                      "tokenize='trigram')")
            c.execute("INSERT INTO nombres(nombres) VALUES('rebuild')")
        c.execute("CREATE INDEX idx_ext ON archivos(ext)")
        c.executemany("INSERT INTO meta VALUES (?, ?)", [("total", str(total)), ("fecha", str(time.time())),
                                                         ("carpetas", "|".join(self.carpetas()))])
        c.commit()
        c.close()
        os.replace(temporal, self.ruta)   # cambio atómico: las búsquedas nunca ven un índice a medias
        return total, time.time() - inicio

    # ------------------------------------------------------------ buscar
    def buscar(self, consulta: str, tipo: str = "Todo", limite: int = 300) -> list[dict]:
        """Se puede llamar desde cualquier hilo (abre su propia conexión)."""
        palabras = [p for p in normalizar(consulta).split() if p]
        if not palabras or not self.existe():
            return []
        c = sqlite3.connect(f"file:{self.ruta}?mode=ro", uri=True)
        try:
            largas = [p for p in palabras if len(p) >= 3]
            cortas = [p for p in palabras if len(p) < 3]
            params: list = []
            if TRIGRAM and largas:
                match = " AND ".join('"' + p.replace('"', '""') + '"' for p in largas)
                sql = ("SELECT a.nombre, a.carpeta, a.ext, a.tam, a.mod, a.es_dir, a.normal FROM nombres "
                       "JOIN archivos a ON a.id = nombres.rowid WHERE nombres MATCH ?")
                params.append(match)
                condiciones = cortas
            else:
                sql = "SELECT nombre, carpeta, ext, tam, mod, es_dir, normal FROM archivos a WHERE 1=1"
                condiciones = palabras
            for p in condiciones:
                sql += " AND a.normal LIKE ?"
                params.append(f"%{p}%")
            filtro = TIPOS.get(tipo)
            if filtro == "__carpetas__":
                sql += " AND a.es_dir = 1"
            elif filtro:
                sql += f" AND a.ext IN ({','.join('?' * len(filtro))})"
                params += sorted(filtro)
            sql += " LIMIT 3000"
            filas = c.execute(sql, params).fetchall()
        finally:
            c.close()

        completa = normalizar(consulta).strip()

        def puntaje(f):
            normal, sin_ext = f[6], f[6].rsplit(".", 1)[0]
            p = 0
            if sin_ext == completa or normal == completa:
                p += 1000
            elif normal.startswith(completa):
                p += 500
            elif completa in normal:
                p += 200
            p -= len(normal) * 2                            # nombres cortos primero
            p += max(0, 100 - (time.time() - f[4]) / 86400)  # modificados hace poco suben
            if f[5]:
                p += 30
            return -p

        filas.sort(key=puntaje)
        return [{"nombre": f[0], "carpeta": f[1], "ruta": os.path.join(f[1], f[0]), "ext": f[2],
                 "tam": f[3], "mod": f[4], "es_dir": bool(f[5])} for f in filas[:limite]]


class VentanaBusqueda(VentanaBase):
    def __init__(self, asistente, indice: Indice):
        super().__init__(asistente, "busqueda", "Buscar archivos", 900, 560)
        self.indice = indice
        self._generacion = 0
        self._iconos = QFileIconProvider()

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(18, 16, 18, 14)
        raiz.addLayout(self.encabezado("🔍 Buscar archivos"))

        fila = QHBoxLayout()
        self.entrada = QLineEdit()
        self.entrada.setObjectName("grande")
        self.entrada.setPlaceholderText("Escribí parte del nombre... (ej: factura 2024)")
        self.entrada.setClearButtonEnabled(True)
        self.entrada.textChanged.connect(lambda _: self._timer.start(140))
        self.entrada.returnPressed.connect(self._abrir_elegido)
        fila.addWidget(self.entrada, 1)
        self.tipo = QComboBox()
        self.tipo.addItems(list(TIPOS))
        self.tipo.currentIndexChanged.connect(lambda _: self._buscar())
        fila.addWidget(self.tipo)
        raiz.addLayout(fila)

        self.resultados = QTreeWidget()
        self.resultados.setHeaderLabels(["Nombre", "Carpeta", "Tamaño", "Modificado"])
        self.resultados.setRootIsDecorated(False)
        self.resultados.setUniformRowHeights(True)
        self.resultados.setAlternatingRowColors(False)
        self.resultados.setSelectionMode(QAbstractItemView.SingleSelection)
        self.resultados.itemActivated.connect(lambda *_: self._abrir_elegido())
        h = self.resultados.header()
        h.setSectionResizeMode(0, QHeaderView.Interactive)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        h.resizeSection(0, 300)
        raiz.addWidget(self.resultados, 1)

        pie = QHBoxLayout()
        self.estado = QLabel()
        self.estado.setObjectName("ayuda")
        pie.addWidget(self.estado, 1)
        for texto, funcion in (("📂 Abrir carpeta", self._abrir_carpeta), ("📋 Copiar ruta", self._copiar_ruta),
                               ("🔄 Actualizar índice", self._reindexar)):
            b = QPushButton(texto)
            b.clicked.connect(funcion)
            pie.addWidget(b)
        b = QPushButton("Abrir")
        b.setObjectName("primario")
        b.clicked.connect(self._abrir_elegido)
        pie.addWidget(b)
        raiz.addLayout(pie)

        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self._abrir_carpeta)
        QShortcut(QKeySequence(Qt.Key_Down), self.entrada, activated=self._bajar)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._buscar)

        indice.progreso.connect(lambda n: self.estado.setText(f"Indexando... {n:,} archivos".replace(",", ".")))
        indice.terminado.connect(lambda *_: (self._mostrar_info(), self._buscar()))
        self._mostrar_info()

    def _mostrar_info(self):
        total, fecha = self.indice.info()
        if self.indice.indexando:
            self.estado.setText("Indexando tus archivos...")
        elif fecha is None:
            self.estado.setText("Todavía no hay índice. Tocá 'Actualizar índice' (o esperá: lo armo solo).")
        else:
            hace = int((time.time() - fecha) / 60)
            cuando = f"hace {hace} min" if hace < 120 else f"hace {hace // 60} h"
            self.estado.setText(f"{total:,} archivos indexados · actualizado {cuando} · "
                                "Enter abre · Ctrl+Enter abre la carpeta".replace(",", "."))

    def _bajar(self):
        if self.resultados.topLevelItemCount():
            self.resultados.setFocus()
            self.resultados.setCurrentItem(self.resultados.topLevelItem(0))

    def _buscar(self):
        consulta = self.entrada.text().strip()
        self._generacion += 1
        gen = self._generacion
        if not consulta:
            self.resultados.clear()
            self._mostrar_info()
            return
        inicio = time.perf_counter()
        en_segundo_plano(self.indice.buscar, consulta, self.tipo.currentText(),
                         al_terminar=lambda r: self._mostrar(r, gen, consulta, time.perf_counter() - inicio),
                         al_fallar=lambda e: self.estado.setText(f"Error buscando: {e}"))

    def _mostrar(self, resultados, gen, consulta, segundos):
        if gen != self._generacion:
            return   # llegó tarde: ya escribiste otra cosa
        self.resultados.clear()
        items = []
        for r in resultados:
            fecha = datetime.fromtimestamp(r["mod"]).strftime("%d/%m/%Y %H:%M") if r["mod"] else ""
            it = QTreeWidgetItem([r["nombre"], r["carpeta"], "" if r["es_dir"] else tamano_legible(r["tam"]), fecha])
            it.setData(0, Qt.UserRole, r["ruta"])
            it.setIcon(0, self._iconos.icon(QFileIconProvider.Folder if r["es_dir"] else QFileIconProvider.File))
            it.setToolTip(0, r["ruta"])
            items.append(it)
        self.resultados.addTopLevelItems(items)
        if items:
            self.resultados.setCurrentItem(items[0])
            mas = "+" if len(items) >= 300 else ""
            self.estado.setText(f"{len(items)}{mas} resultados en {segundos * 1000:.0f} ms · "
                                "Enter abre · Ctrl+Enter abre la carpeta")
        elif not self.indice.existe():
            self.estado.setText("Todavía no hay índice: lo estoy armando...")
            self._reindexar()
        else:
            self.estado.setText(f"Nada con \"{consulta}\". ¿Está en una carpeta que no indexo? Mirá Ajustes → Búsqueda.")

    def _ruta_elegida(self) -> str | None:
        it = self.resultados.currentItem()
        return it.data(0, Qt.UserRole) if it else None

    def _abrir_elegido(self):
        ruta = self._ruta_elegida()
        if not ruta:
            return
        if not os.path.exists(ruta):
            self.asistente.error(f"Ese archivo ya no está ahí 🤔\n{ruta}\nActualizo el índice por las dudas.")
            self._reindexar()
            return
        try:
            abrir_archivo(ruta)
            self.asistente.exito()
        except OSError as e:
            self.asistente.error(f"No pude abrirlo: {e}")

    def _abrir_carpeta(self):
        ruta = self._ruta_elegida()
        if ruta:
            mostrar_en_carpeta(ruta)

    def _copiar_ruta(self):
        ruta = self._ruta_elegida()
        if ruta:
            QGuiApplication.clipboard().setText(ruta)
            self.estado.setText(f"Copiado: {ruta}")

    def _reindexar(self):
        if not self.indice.indexando:
            self.indice.reindexar()
            self.estado.setText("Indexando tus archivos...")

    def mostrar(self, texto: str = ""):
        super().mostrar()
        if texto:
            self.entrada.setText(texto)
        self.entrada.setFocus()
        self.entrada.selectAll()
        self._mostrar_info()
