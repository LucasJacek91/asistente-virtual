"""Monitor del sistema: CPU, RAM, discos, batería, red y temperatura, con alertas."""
import json
import socket
import subprocess
import sys
import time
from collections import deque

import psutil
from PySide6.QtCore import QObject, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton,
                               QVBoxLayout, QWidget)

from ..tareas import en_segundo_plano
from ..ventana_base import VentanaBase
from .busqueda import tamano_legible

SIN_VENTANA = 0x08000000 if sys.platform == "win32" else 0
PRUEBAS_RED = [("1.1.1.1", 53), ("8.8.8.8", 53), ("208.67.222.222", 53)]


# =========================================================================== mediciones
def leer_temperatura() -> tuple[float | None, str]:
    """Temperatura de la CPU en °C, y de dónde salió (o por qué no se pudo)."""
    if hasattr(psutil, "sensors_temperatures"):          # Linux / Mac
        try:
            sensores = psutil.sensors_temperatures() or {}
            for clave in ("coretemp", "k10temp", "cpu_thermal", "acpitz", "zenpower"):
                if sensores.get(clave):
                    return max(s.current for s in sensores[clave]), clave
            todos = [s.current for lista in sensores.values() for s in lista if s.current]
            if todos:
                return max(todos), "sensores"
        except Exception:  # noqa: BLE001
            pass
    if sys.platform != "win32":
        return None, "No encontré sensores de temperatura."

    def powershell(comando: str):
        r = subprocess.run(stdin=subprocess.DEVNULL, args=["powershell", "-NoProfile", "-NonInteractive", "-Command", comando],
                           capture_output=True, text=True, timeout=10, creationflags=SIN_VENTANA)
        salida = r.stdout.strip()
        return json.loads(salida) if salida else None

    # 1) LibreHardwareMonitor / OpenHardwareMonitor abiertos (los más precisos)
    for espacio in ("root/LibreHardwareMonitor", "root/OpenHardwareMonitor"):
        try:
            datos = powershell(f"Get-CimInstance -Namespace {espacio} -ClassName Sensor -ErrorAction Stop | "
                               "Where-Object {$_.SensorType -eq 'Temperature'} | Select-Object Name,Value | "
                               "ConvertTo-Json -Compress")
            if datos:
                datos = datos if isinstance(datos, list) else [datos]
                cpu = [d["Value"] for d in datos if "cpu" in d["Name"].lower() or "package" in d["Name"].lower()
                       or "core" in d["Name"].lower()]
                valores = cpu or [d["Value"] for d in datos]
                if valores:
                    return float(max(valores)), espacio.split("/")[1]
        except Exception:  # noqa: BLE001
            continue
    # 2) Zonas térmicas de Windows (no necesita administrador en la mayoría de las PCs)
    try:
        datos = powershell("Get-CimInstance Win32_PerfFormattedData_Counters_ThermalZoneInformation "
                           "-ErrorAction Stop | Select-Object HighPrecisionTemperature,Temperature | "
                           "ConvertTo-Json -Compress")
        if datos:
            datos = datos if isinstance(datos, list) else [datos]
            temps = []
            for d in datos:
                if d.get("HighPrecisionTemperature"):
                    temps.append(d["HighPrecisionTemperature"] / 10 - 273.15)
                elif d.get("Temperature"):
                    temps.append(d["Temperature"] - 273.15)
            temps = [t for t in temps if 5 < t < 120]
            if temps:
                return round(max(temps), 1), "Windows"
    except Exception:  # noqa: BLE001
        pass
    return None, "Windows no expone la temperatura. Abrí LibreHardwareMonitor y la leo de ahí."


def probar_red() -> dict:
    """Prueba la conexión con varios servidores. estado: ok / lenta / caida / sin_red."""
    interfaces = psutil.net_if_stats()
    alguna_arriba = any(s.isup for nombre, s in interfaces.items()
                        if not nombre.lower().startswith(("lo", "loopback")))
    if not alguna_arriba:
        return {"estado": "sin_red", "latencia": None, "perdidas": len(PRUEBAS_RED)}
    tiempos, perdidas = [], 0
    for host, puerto in PRUEBAS_RED:
        inicio = time.perf_counter()
        try:
            with socket.create_connection((host, puerto), timeout=2.5):
                tiempos.append((time.perf_counter() - inicio) * 1000)
        except OSError:
            perdidas += 1
    if not tiempos:
        return {"estado": "caida", "latencia": None, "perdidas": perdidas}
    latencia = sum(tiempos) / len(tiempos)
    estado = "lenta" if latencia > 250 or perdidas >= 2 else "ok"
    return {"estado": estado, "latencia": round(latencia), "perdidas": perdidas}


def procesos_top(cantidad: int = 5) -> dict:
    """Los procesos que más CPU y RAM usan (tarda ~1 segundo: correr en segundo plano)."""
    procs = []
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            p.cpu_percent(None)
            procs.append(p)
        except (psutil.Error, OSError):
            pass
    time.sleep(1.0)
    filas = []
    nucleos = psutil.cpu_count() or 1
    for p in procs:
        try:
            filas.append((p.info["name"] or "?", p.cpu_percent(None) / nucleos,
                          p.info["memory_info"].rss if p.info["memory_info"] else 0))
        except (psutil.Error, OSError):
            pass
    por_cpu = sorted(filas, key=lambda f: f[1], reverse=True)[:cantidad]
    por_ram = sorted(filas, key=lambda f: f[2], reverse=True)[:cantidad]
    return {"cpu": por_cpu, "ram": por_ram}


def discos() -> list[dict]:
    lista, vistos = [], set()
    for part in psutil.disk_partitions(all=False):
        opciones = part.opts.lower()
        if sys.platform == "win32" and ("cdrom" in opciones or "fixed" not in opciones and "removable" not in opciones):
            continue
        if part.fstype in ("squashfs", "tmpfs", "devtmpfs", "overlay") or part.mountpoint.startswith(("/snap", "/boot")):
            continue
        try:
            uso = psutil.disk_usage(part.mountpoint)
        except (PermissionError, OSError):
            continue
        if (uso.total, uso.used) in vistos:
            continue
        vistos.add((uso.total, uso.used))
        lista.append({"nombre": part.mountpoint, "total": uso.total, "usado": uso.used, "libre": uso.free,
                      "porcentaje": uso.percent, "interno": "removable" not in opciones})
    return lista


# =============================================================================== monitor
class Monitor(QObject):
    actualizado = Signal(dict)
    enchufe = Signal(bool)          # se enchufó (True) o desenchufó (False) la compu
    red_cambiada = Signal(str, str)  # (estado anterior, estado nuevo)

    def __init__(self, asistente):
        super().__init__()
        self.asistente = asistente
        self.datos: dict = {"red": {"estado": "?", "latencia": None}, "temp": (None, "midiendo...")}
        self.historial_cpu: deque = deque(maxlen=60)
        self._ultima_alerta: dict[str, float] = {}
        self._estado_red_anterior = None
        self._bateria_avisada = None
        self._enchufada_antes = None
        self._discos_cache, self._discos_hora = [], 0.0
        psutil.cpu_percent(None)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._medir)
        self._timer.start(3000)
        self._timer_lento = QTimer(self)
        self._timer_lento.timeout.connect(self._medir_lento)
        self._timer_lento.start(30_000)
        QTimer.singleShot(5000, self._medir_lento)

    def cfg(self, clave):
        return self.asistente.config[clave]

    def _medir(self):
        cpu = psutil.cpu_percent(None)
        self.historial_cpu.append(cpu)
        ram = psutil.virtual_memory()
        if time.time() - self._discos_hora > 60:
            self._discos_cache, self._discos_hora = discos(), time.time()
        bat = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
        self.datos.update({
            "cpu": cpu, "ram": ram.percent, "ram_usada": ram.used, "ram_total": ram.total,
            "discos": self._discos_cache,
            "bateria": None if bat is None else {"porcentaje": bat.percent, "enchufada": bat.power_plugged,
                                                 "segundos": bat.secsleft},
            "encendida_hace": time.time() - psutil.boot_time(),
        })
        self.actualizado.emit(self.datos)
        if bat is not None:
            if self._enchufada_antes is not None and bat.power_plugged != self._enchufada_antes:
                self.enchufe.emit(bool(bat.power_plugged))
            self._enchufada_antes = bat.power_plugged
        if self.cfg("alertas_sistema"):
            self._revisar_alertas()

    def _medir_lento(self):
        en_segundo_plano(probar_red, al_terminar=self._red_medida, al_fallar=lambda e: None)
        if time.time() - self._ultima_alerta.get("_temp_medida", 0) > 25:
            self._ultima_alerta["_temp_medida"] = time.time()
            en_segundo_plano(leer_temperatura, al_terminar=self._temp_medida, al_fallar=lambda e: None)

    def _temp_medida(self, resultado):
        self.datos["temp"] = resultado
        temp = resultado[0]
        if temp is not None and self.cfg("alertas_sistema") and temp >= float(self.cfg("alerta_temp")):
            self._alertar("temp", 15 * 60, lambda: self.asistente.notificar(
                "🌡 Temperatura alta", f"La CPU está a {temp:.0f} °C. Fijate que no estén tapadas las rejillas "
                                      "de ventilación o cerrá programas pesados."))
        else:
            # midiendo temperatura con PowerShell: no hace falta cada 30 s si no está disponible
            if temp is None:
                self._ultima_alerta["_temp_medida"] = time.time() + 570

    def _red_medida(self, red):
        anterior = self._estado_red_anterior
        self._estado_red_anterior = red["estado"]
        self.datos["red"] = red
        if anterior is not None and anterior != red["estado"]:
            self.red_cambiada.emit(anterior, red["estado"])
        if not self.cfg("alertas_sistema") or not self.cfg("alerta_red") or anterior is None:
            return
        estado = red["estado"]
        if estado in ("caida", "sin_red") and anterior not in ("caida", "sin_red"):
            texto = ("Se desconectó la red 🔌 (no hay ninguna conexión activa)." if estado == "sin_red"
                     else "Se cayó internet 📡 No llego a ningún servidor.")
            self.asistente.notificar("Sin conexión", texto)
        elif estado == "ok" and anterior in ("caida", "sin_red"):
            if not self.asistente.silenciado:
                self.asistente.decir("¡Volvió internet! 🎉", animo="normal")
        elif estado == "lenta" and anterior == "ok" and not self.asistente.silenciado:
            lat = f"{red['latencia']} ms" if red["latencia"] else "?"
            self._alertar("red_lenta", 30 * 60, lambda: self.asistente.decir(
                f"Internet anda lento 🐢 (tarda {lat} en responder y se perdieron {red['perdidas']} de "
                f"{len(PRUEBAS_RED)} pruebas).", titulo="Conexión lenta", estado="alerta"))

    def _alertar(self, clave: str, espera_seg: float, funcion):
        if time.time() - self._ultima_alerta.get(clave, 0) < espera_seg:
            return
        self._ultima_alerta[clave] = time.time()
        funcion()

    def _revisar_alertas(self):
        d = self.datos
        # batería
        bat = d.get("bateria")
        if bat:
            if bat["enchufada"]:
                self._bateria_avisada = None
            else:
                pct = bat["porcentaje"]
                critica, baja = float(self.cfg("alerta_bateria_critica")), float(self.cfg("alerta_bateria"))
                if pct <= critica and self._bateria_avisada != "critica":
                    self._bateria_avisada = "critica"
                    self.asistente.notificar("🪫 Batería crítica", f"¡Queda {pct:.0f}% de batería! "
                                             "Enchufá la compu ya o guardá lo que estés haciendo.")
                elif pct <= baja and self._bateria_avisada is None:
                    self._bateria_avisada = "baja"
                    resto = ""
                    if bat["segundos"] and bat["segundos"] > 0 and bat["segundos"] != psutil.POWER_TIME_UNLIMITED:
                        resto = f" (alcanza para unos {int(bat['segundos'] // 60)} minutos)"
                    self.asistente.notificar("🔋 Batería baja", f"Queda {pct:.0f}% de batería{resto}. "
                                             "Conviene enchufarla.")
        # discos
        for disco in d.get("discos", []):
            if not disco.get("interno", True):
                continue   # pendrives: no molestamos con avisos de espacio
            libre_pct = 100 - disco["porcentaje"]
            libre_gb = disco["libre"] / 1024 ** 3
            if libre_pct <= float(self.cfg("alerta_disco_pct")) or libre_gb <= float(self.cfg("alerta_disco_gb")):
                self._alertar(f"disco_{disco['nombre']}", 6 * 3600, lambda disco=disco, libre_gb=libre_gb:
                              self.asistente.notificar(
                                  "💾 Poco espacio", f"Al disco {disco['nombre']} le quedan {libre_gb:.1f} GB libres "
                                  f"({100 - disco['porcentaje']:.0f}%). Podés vaciar la papelera o la carpeta "
                                  "Descargas."))
        # CPU sostenida: todo el último minuto y medio por encima del límite
        limite_cpu = float(self.cfg("alerta_cpu"))
        ultimos = list(self.historial_cpu)[-30:]
        if len(ultimos) == 30 and min(ultimos) >= limite_cpu and not self.asistente.silenciado:
            self._alertar("cpu", 30 * 60, lambda: en_segundo_plano(
                procesos_top, 1, al_terminar=lambda t: self.asistente.glitch(
                    f"¡La CPU está al {self.datos['cpu']:.0f}% hace rato y me estoy recalentando! 🔥"
                    + (f"\nEl que más consume es {t['cpu'][0][0]}." if t["cpu"] else ""),
                    recuperacion="Ya me recompuse 😮‍💨 Igual fijate qué programa está consumiendo tanto.")))
        if d.get("ram", 0) >= float(self.cfg("alerta_ram")) and not self.asistente.silenciado:
            self._alertar("ram", 30 * 60, lambda: en_segundo_plano(
                procesos_top, 1, al_terminar=lambda t: self.asistente.glitch(
                    f"¡La memoria RAM está al {self.datos['ram']:.0f}%! Me cuesta pensar 🧠💥"
                    + (f"\nEl que más usa es {t['ram'][0][0]} ({tamano_legible(t['ram'][0][2])})." if t["ram"] else ""),
                    recuperacion="Uf... ya estoy mejor. Si cerrás algún programa, la compu te lo agradece 🙏")))

    def resumen(self) -> str:
        """Texto corto para el globo o el chat."""
        d = self.datos
        if "cpu" not in d:
            return "Todavía estoy midiendo, preguntame en unos segundos."
        partes = [f"CPU {d['cpu']:.0f}%", f"RAM {d['ram']:.0f}% ({tamano_legible(d['ram_usada'])} de "
                                          f"{tamano_legible(d['ram_total'])})"]
        temp, _ = d.get("temp", (None, ""))
        if temp is not None:
            partes.append(f"temperatura {temp:.0f} °C")
        if d.get("bateria"):
            b = d["bateria"]
            partes.append(f"batería {b['porcentaje']:.0f}%" + (" (enchufada)" if b["enchufada"] else ""))
        for disco in d.get("discos", []):
            partes.append(f"disco {disco['nombre']} {tamano_legible(disco['libre'])} libres")
        red = d.get("red", {})
        estados = {"ok": "internet OK", "lenta": "internet lento", "caida": "sin internet", "sin_red": "sin red"}
        if red.get("estado") in estados:
            partes.append(estados[red["estado"]] + (f" ({red['latencia']} ms)" if red.get("latencia") else ""))
        return " · ".join(partes)

    def resumen_html(self) -> str:
        """Estado de la PC con barritas de colores, para mostrar en el globo."""
        from .. import temas
        d = self.datos
        if "cpu" not in d:
            return "Todavía estoy midiendo, preguntame en unos segundos ⏳"
        fondo = temas.hex_("borde")

        def barra(pct: float, alto: float = 75, critico: float = 90, nivel: float | None = None) -> str:
            """Barrita de 12 bloques. pct = cuánto se llena; nivel = valor que decide el color."""
            pct = max(0.0, min(100.0, pct))
            n = pct if nivel is None else nivel
            color = temas.hex_("barra_critico" if n >= critico else "barra_alto" if n >= alto else "barra_ok")
            llenos = max(1, round(pct / 100 * 12)) if pct > 0 else 0
            fuente = "font-family:Consolas,monospace; font-size:9pt"
            return (f"<span style='{fuente}; color:{color}'>{'█' * llenos}</span>"
                    f"<span style='{fuente}; color:{fondo}'>{'█' * (12 - llenos)}</span>")

        filas = [("🧮 CPU", barra(d["cpu"]), f"{d['cpu']:.0f}%"),
                 ("🧠 RAM", barra(d["ram"], 80, 92),
                  f"{d['ram']:.0f}% <span style='font-size:8pt'>({tamano_legible(d['ram_usada'])} de "
                  f"{tamano_legible(d['ram_total'])})</span>")]
        for disco in d.get("discos", []):
            filas.append((f"💾 {disco['nombre']}", barra(disco["porcentaje"], 85, 95),
                          f"{tamano_legible(disco['libre'])} libres"))
        if d.get("bateria"):
            b = d["bateria"]
            filas.append(("🔋 Batería", barra(b["porcentaje"], 70, 85, nivel=100 - b["porcentaje"]),
                          f"{b['porcentaje']:.0f}%" + (" ⚡" if b["enchufada"] else "")))
        html = "<table cellspacing='4' cellpadding='0'>" + "".join(
            f"<tr><td>{a}&nbsp;</td><td valign='middle'>{b}</td><td>&nbsp;{c}</td></tr>" for a, b, c in filas) + "</table>"
        extras = []
        temp, _ = d.get("temp", (None, ""))
        if temp is not None:
            extras.append(f"🌡 {temp:.0f} °C")
        red = d.get("red", {})
        textos = {"ok": "📡 Internet OK", "lenta": "🐢 Internet lento", "caida": "❌ Sin internet",
                  "sin_red": "🔌 Sin red"}
        if red.get("estado") in textos:
            extras.append(textos[red["estado"]] + (f" ({red['latencia']} ms)" if red.get("latencia") else ""))
        horas = int(d["encendida_hace"] // 3600)
        extras.append(f"⏱ prendida hace {horas // 24} d {horas % 24} h" if horas >= 24 else f"⏱ prendida hace {horas} h")
        return html + "<br>" + " · ".join(extras)

    def tooltip(self) -> str:
        d = self.datos
        if "cpu" not in d:
            return f"{self.asistente.config['asistente_nombre'] or 'Bit'} · Asistente Virtual"
        nombre = (self.asistente.config["asistente_nombre"] or "Bit").strip()
        t = f"{nombre} · Asistente Virtual\nCPU {d['cpu']:.0f}% · RAM {d['ram']:.0f}%"
        if d.get("bateria"):
            t += f" · 🔋 {d['bateria']['porcentaje']:.0f}%"
        return t


# =============================================================================== ventana
class Grafico(QWidget):
    def __init__(self, historial: deque):
        super().__init__()
        self.historial = historial
        self.setMinimumHeight(70)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(1, 1, -1, -1)
        from .. import temas
        p.setPen(QPen(temas.color("borde"), 1))
        p.setBrush(temas.color("campo_fondo"))
        p.drawRoundedRect(r, 6, 6)
        valores = list(self.historial)
        if len(valores) < 2:
            return
        paso = r.width() / (self.historial.maxlen - 1)
        x0 = r.right() - paso * (len(valores) - 1)
        puntos = [QPointF(x0 + i * paso, r.bottom() - v / 100 * (r.height() - 4) - 2) for i, v in enumerate(valores)]
        camino = QPainterPath(puntos[0])
        for pt in puntos[1:]:
            camino.lineTo(pt)
        relleno = QPainterPath(camino)
        relleno.lineTo(puntos[-1].x(), r.bottom())
        relleno.lineTo(puntos[0].x(), r.bottom())
        p.setPen(Qt.NoPen)
        relleno_color = temas.color("barra_ok")
        relleno_color.setAlpha(55)
        p.setBrush(relleno_color)
        p.drawPath(relleno)
        p.setPen(QPen(temas.color("barra_ok"), 2))
        p.setBrush(Qt.NoBrush)
        p.drawPath(camino)


class Tarjeta(QFrame):
    def __init__(self, titulo: str):
        super().__init__()
        self.setObjectName("tarjeta")
        self.caja = QVBoxLayout(self)
        self.caja.setContentsMargins(12, 10, 12, 10)
        t = QLabel(titulo)
        t.setObjectName("titulo_tarjeta")
        f = t.font()
        f.setBold(True)
        t.setFont(f)
        self.caja.addWidget(t)

    def etiqueta(self, texto: str = "") -> QLabel:
        lbl = QLabel(texto)
        lbl.setWordWrap(True)
        self.caja.addWidget(lbl)
        return lbl

    def barra(self) -> QProgressBar:
        b = QProgressBar()
        b.setRange(0, 100)
        b.setTextVisible(False)
        self.caja.addWidget(b)
        return b


def nivel(barra: QProgressBar, valor: float, alto: float = 75, critico: float = 90):
    barra.setValue(int(valor))
    n = "critico" if valor >= critico else ("alto" if valor >= alto else "")
    if barra.property("nivel") != n:
        barra.setProperty("nivel", n)
        barra.style().unpolish(barra)
        barra.style().polish(barra)


class VentanaSistema(VentanaBase):
    def __init__(self, asistente, monitor: Monitor):
        super().__init__(asistente, "sistema", "Sistema", 720, 560)
        self.monitor = monitor
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(18, 16, 18, 14)
        raiz.addLayout(self.encabezado("📊 Estado de la computadora"))
        grilla = QGridLayout()
        grilla.setSpacing(10)
        raiz.addLayout(grilla, 1)

        t = Tarjeta("🧮 Procesador (CPU)")
        self.cpu_txt = t.etiqueta()
        self.cpu_barra = t.barra()
        t.caja.addWidget(Grafico(monitor.historial_cpu))
        grilla.addWidget(t, 0, 0)

        t = Tarjeta("🧠 Memoria (RAM)")
        self.ram_txt = t.etiqueta()
        self.ram_barra = t.barra()
        self.temp_txt = t.etiqueta()
        t.caja.addStretch()
        grilla.addWidget(t, 0, 1)

        t = Tarjeta("💾 Discos")
        self.caja_discos = t.caja
        self.filas_discos: dict[str, tuple[QLabel, QProgressBar]] = {}
        grilla.addWidget(t, 1, 0)

        t = Tarjeta("🔋 Batería y 📡 red")
        self.bat_txt = t.etiqueta()
        self.bat_barra = t.barra()
        self.red_txt = t.etiqueta()
        self.uptime_txt = t.etiqueta()
        t.caja.addStretch()
        grilla.addWidget(t, 1, 1)

        t = Tarjeta("🏋️ Lo que más consume")
        self.top_txt = t.etiqueta("Tocá 'Ver procesos' para medir.")
        self.top_txt.setStyleSheet("font-family: Consolas, monospace; font-size: 9pt;")
        fila = QHBoxLayout()
        b = QPushButton("Ver procesos")
        b.clicked.connect(self._medir_procesos)
        fila.addWidget(b)
        b = QPushButton("Abrir Administrador de tareas")
        b.clicked.connect(lambda: subprocess.Popen(["taskmgr"], stdin=subprocess.DEVNULL, creationflags=SIN_VENTANA)
                          if sys.platform == "win32" else None)
        fila.addWidget(b)
        fila.addStretch()
        t.caja.addLayout(fila)
        grilla.addWidget(t, 2, 0, 1, 2)

        monitor.actualizado.connect(self._actualizar)

    def _actualizar(self, d):
        if not self.isVisible() or "cpu" not in d:
            return
        self.cpu_txt.setText(f"{d['cpu']:.0f}% en uso · {psutil.cpu_count()} núcleos")
        nivel(self.cpu_barra, d["cpu"])
        self.ram_txt.setText(f"{d['ram']:.0f}% · {tamano_legible(d['ram_usada'])} de {tamano_legible(d['ram_total'])}")
        nivel(self.ram_barra, d["ram"], 80, 92)
        temp, fuente = d.get("temp", (None, ""))
        self.temp_txt.setText(f"🌡 Temperatura: {temp:.0f} °C ({fuente})" if temp is not None
                              else f"🌡 Temperatura: no disponible.\n{fuente}")
        for disco in d.get("discos", []):
            if disco["nombre"] not in self.filas_discos:
                lbl, barra = QLabel(), QProgressBar()
                barra.setRange(0, 100)
                barra.setTextVisible(False)
                self.caja_discos.addWidget(lbl)
                self.caja_discos.addWidget(barra)
                self.filas_discos[disco["nombre"]] = (lbl, barra)
            lbl, barra = self.filas_discos[disco["nombre"]]
            lbl.setText(f"{disco['nombre']}  ·  {tamano_legible(disco['libre'])} libres de "
                        f"{tamano_legible(disco['total'])}")
            nivel(barra, disco["porcentaje"], 85, 95)
        bat = d.get("bateria")
        if bat:
            estado = "enchufada ⚡" if bat["enchufada"] else "con batería"
            self.bat_txt.setText(f"{bat['porcentaje']:.0f}% · {estado}")
            self.bat_barra.show()
            nivel(self.bat_barra, 100 - bat["porcentaje"], 70, 85)
            self.bat_barra.setValue(int(bat["porcentaje"]))
        else:
            self.bat_txt.setText("Sin batería (PC de escritorio)")
            self.bat_barra.hide()
        red = d.get("red", {})
        textos = {"ok": "✅ Internet funcionando", "lenta": "🐢 Internet lento", "caida": "❌ Sin internet",
                  "sin_red": "🔌 Sin conexión de red", "?": "Probando conexión..."}
        lat = f" · {red['latencia']} ms" if red.get("latencia") else ""
        self.red_txt.setText(textos.get(red.get("estado", "?"), "?") + lat)
        horas = int(d["encendida_hace"] // 3600)
        self.uptime_txt.setText(f"⏱ Encendida hace {horas // 24} d {horas % 24} h" if horas >= 24
                                else f"⏱ Encendida hace {horas} h {int(d['encendida_hace'] % 3600 // 60)} min")

    def _medir_procesos(self):
        self.top_txt.setText("Midiendo...")
        en_segundo_plano(procesos_top, 5, al_terminar=self._mostrar_procesos)

    def _mostrar_procesos(self, t):
        cpu = "\n".join(f"{n[:26]:26} {c:5.1f}%" for n, c, _ in t["cpu"])
        ram = "\n".join(f"{n[:26]:26} {tamano_legible(r):>9}" for n, _, r in t["ram"])
        self.top_txt.setText(f"CPU:\n{cpu}\n\nRAM:\n{ram}")

    def mostrar(self):
        super().mostrar()
        self._actualizar(self.monitor.datos)
