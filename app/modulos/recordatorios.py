"""Recordatorios por fecha y hora, con repetición, posponer y ventana con calendario."""
import json
import os
import shutil
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta

from PySide6.QtCore import QDate, QLocale, QObject, Qt, QTime, QTimer, Signal
from PySide6.QtGui import QFont, QTextCharFormat
from PySide6.QtWidgets import (QCalendarWidget, QCheckBox, QComboBox, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPushButton, QTimeEdit,
                               QVBoxLayout)

from .. import temas
from ..rutas import carpeta_datos
from ..ventana_base import VentanaBase
from .fechas import (REPETICIONES, cuando_amigable, describir_evento, fecha_larga, interpretar,
                     interpretar_situacion, siguiente)

ICONO_REPETIR = {"no": "⏰", "diario": "🔁", "habiles": "💼", "semanal": "📅", "mensual": "🗓", "anual": "🎂"}


@dataclass
class Recordatorio:
    id: str
    texto: str
    cuando: str                 # ISO: próxima vez que suena
    repetir: str = "no"
    activo: bool = True
    hecho: bool = False         # los de una sola vez quedan "hechos" después de sonar
    dia_original: int | None = None
    evento: str = ""            # recordatorios por situación: "enchufar", "internet", "abrir:excel"...

    @property
    def fecha_hora(self) -> datetime:
        return datetime.fromisoformat(self.cuando)

    @fecha_hora.setter
    def fecha_hora(self, dt: datetime):
        self.cuando = dt.replace(second=0, microsecond=0).isoformat(timespec="minutes")

    def ocurrencias(self, desde: datetime, hasta: datetime, limite: int = 400):
        """Todas las veces que suena entre dos fechas (para el calendario)."""
        dt = self.fecha_hora
        for _ in range(limite):
            if dt > hasta:
                return
            if dt >= desde:
                yield dt
            if self.repetir == "no":
                return
            dt = siguiente(dt, self.repetir, self.dia_original)

    def descripcion(self) -> str:
        if self.evento:
            return describir_evento(self.evento) + (" (cada vez)" if self.repetir == "siempre" else "")
        if self.repetir == "no":
            return cuando_amigable(self.fecha_hora)
        return f"{REPETICIONES[self.repetir].lower()}, próximo {cuando_amigable(self.fecha_hora)}"


class Programador(QObject):
    """Guarda los recordatorios y los hace sonar a horario."""
    cambiado = Signal()

    def __init__(self, asistente):
        super().__init__()
        self.asistente = asistente
        self.ruta = carpeta_datos() / "recordatorios.json"
        self.lista: list[Recordatorio] = []
        self.cargar()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.revisar)
        self._timer.start(5_000)
        QTimer.singleShot(4_000, lambda: self.revisar(al_iniciar=True))

    # ----------------------------------------------------------- datos
    def cargar(self):
        self.lista = []
        if not self.ruta.exists():
            return
        try:
            datos = json.loads(self.ruta.read_text(encoding="utf-8"))
            if not isinstance(datos, list):
                raise TypeError("se esperaba una lista")
        except (json.JSONDecodeError, TypeError, OSError, UnicodeDecodeError) as e:
            print(f"[recordatorios] No pude leer {self.ruta}: {e}")
            self._copia_de_seguridad()
            return
        campos = set(Recordatorio.__dataclass_fields__)
        descartados = 0
        for d in datos:
            try:
                if not isinstance(d, dict):
                    raise TypeError("entrada que no es un objeto")
                r = Recordatorio(**{k: v for k, v in d.items() if k in campos})
                r.fecha_hora                                  # valida la fecha
                if r.repetir not in REPETICIONES and r.repetir not in ("no", "siempre"):
                    r.repetir = "no"
                self.lista.append(r)
            except (TypeError, ValueError, KeyError):
                descartados += 1
        if descartados:
            print(f"[recordatorios] Descarté {descartados} entradas rotas.")
            self._copia_de_seguridad()

    def _copia_de_seguridad(self):
        try:
            if self.ruta.exists():
                shutil.copy2(self.ruta, self.ruta.with_name(f"recordatorios.roto-{time.strftime('%Y%m%d-%H%M%S')}.json"))
        except OSError:
            pass

    def guardar(self):
        limite = datetime.now() - timedelta(days=30)   # los hechos viejos se borran solos
        self.lista = [r for r in self.lista if not (r.hecho and r.fecha_hora < limite)]
        try:
            temporal = self.ruta.with_suffix(".tmp")
            temporal.write_text(json.dumps([asdict(r) for r in self.lista], indent=2, ensure_ascii=False),
                                encoding="utf-8")
            os.replace(temporal, self.ruta)               # nunca queda el archivo a medio escribir
        except OSError as e:
            print(f"[recordatorios] No pude guardar: {e}")
        self.cambiado.emit()

    def agregar(self, texto: str, cuando: datetime, repetir: str = "no") -> Recordatorio:
        r = Recordatorio(id=uuid.uuid4().hex[:10], texto=texto.strip() or "Recordatorio", cuando="",
                         repetir=repetir, dia_original=cuando.day if repetir in ("mensual", "anual") else None)
        r.fecha_hora = cuando
        self.lista.append(r)
        self.guardar()
        return r

    def agregar_situacion(self, texto: str, evento: str, siempre: bool = False) -> Recordatorio:
        r = Recordatorio(id=uuid.uuid4().hex[:10], texto=texto.strip() or "Recordatorio", cuando="",
                         repetir="siempre" if siempre else "no", evento=evento)
        r.fecha_hora = datetime.now()
        self.lista.append(r)
        self.guardar()
        return r

    def situacionales(self) -> list[Recordatorio]:
        return [r for r in self.lista if r.evento and r.activo and not r.hecho]

    def evento(self, nombre: str, detalle: str = "") -> bool:
        """Algo pasó (enchufaste, volvió internet, abriste una app...). Avisa lo que corresponda."""
        detalle = (detalle or "").lower()
        avisos = []
        for r in self.situacionales():
            if r.evento.startswith("abrir:"):
                if nombre != "abrir" or not _coincide_app(r.evento[6:], detalle):
                    continue
            elif r.evento != nombre:
                continue
            if r.repetir != "siempre":
                r.hecho = True
                r.fecha_hora = datetime.now()
            avisos.append((r.texto, ""))
        if not avisos:
            return False
        self.guardar()
        app = detalle.split(".exe")[0].split(" ")[0] if nombre == "abrir" else ""
        titulos = {"enchufar": "🔌 ¡Enchufaste la compu!", "desenchufar": "🔋 Desenchufaste la compu",
                   "internet": "📶 ¡Volvió internet!", "volver": "👋 ¡Volviste!", "iniciar": "💻 ¡Prendiste la compu!",
                   "abrir": f"🚀 Abriste {app.capitalize()}"}
        self._avisar(avisos, False, titulo=titulos.get(nombre, "🔔 Recordatorio"))
        return True

    def eliminar(self, id_: str):
        self.lista = [r for r in self.lista if r.id != id_]
        self.guardar()

    def buscar(self, id_: str) -> Recordatorio | None:
        return next((r for r in self.lista if r.id == id_), None)

    def proximos(self) -> list[Recordatorio]:
        return sorted((r for r in self.lista if r.activo and not r.hecho and not r.evento),
                      key=lambda r: r.fecha_hora)

    def de_hoy(self) -> list[tuple[datetime, Recordatorio]]:
        ahora = datetime.now()
        fin = datetime.combine(ahora.date(), datetime.max.time())
        filas = []
        for r in self.proximos():
            filas += [(dt, r) for dt in r.ocurrencias(ahora, fin)]
        return sorted(filas, key=lambda x: x[0])

    def posponer(self, textos: list[str], minutos: int = 10):
        for t in textos:
            self.agregar(t, datetime.now() + timedelta(minutes=minutos))
        self.asistente.decir(f"Listo, te lo vuelvo a recordar en {minutos} minutos 👍")

    # ----------------------------------------------------------- reloj
    def revisar(self, al_iniciar: bool = False):
        ahora = datetime.now()
        avisos: list[tuple[str, str]] = []   # (texto, nota)
        hubo_cambios = False
        for r in self.lista:
            try:
                if not r.activo or r.hecho or r.evento or r.fecha_hora > ahora:
                    continue
            except ValueError:                      # fecha ilegible: se apaga en vez de fallar cada 5 segundos
                r.activo = False
                hubo_cambios = True
                continue
            atraso = ahora - r.fecha_hora
            nota = ""
            if atraso > timedelta(minutes=2):
                nota = f" (era para {cuando_amigable(r.fecha_hora, ahora)})"
            if r.repetir == "no":
                r.hecho = True
                avisos.append((r.texto, nota))
            else:
                # en los repetitivos solo avisamos lo atrasado si fue hace poco
                if atraso < timedelta(hours=2):
                    avisos.append((r.texto, nota))
                dt = r.fecha_hora
                try:
                    for _ in range(100000):
                        if dt > ahora:
                            break
                        dt = siguiente(dt, r.repetir, r.dia_original)
                except (ValueError, OverflowError):
                    r.activo = False                # repetición desconocida: se apaga
                    hubo_cambios = True
                    continue
                r.fecha_hora = dt
            hubo_cambios = True
        if hubo_cambios:
            self.guardar()
        if avisos:
            self._avisar(avisos, al_iniciar)

    def _avisar(self, avisos, al_iniciar, titulo=None):
        textos = [t for t, _ in avisos]
        if len(avisos) == 1:
            cuerpo = avisos[0][0] + avisos[0][1]
            titulo = titulo or "⏰ Recordatorio"
        else:
            cuerpo = "\n".join(f"• {t}{n}" for t, n in avisos)
            titulo = titulo or f"⏰ {len(avisos)} recordatorios"
        if al_iniciar and any(n for _, n in avisos):
            titulo += " pendientes"
        self.asistente.notificar(titulo, cuerpo, botones=[
            ("✔ Listo", None),
            ("⏰ 10 min más", lambda: self.posponer(textos, 10)),
        ])


ALIAS_APPS = {
    "word": ["winword"], "excel": ["excel"], "powerpoint": ["powerpnt"], "power point": ["powerpnt"],
    "outlook": ["outlook"], "chrome": ["chrome"], "firefox": ["firefox"], "edge": ["msedge"],
    "vscode": ["code"], "visual studio code": ["code"], "vs code": ["code"], "el code": ["code"],
    "spotify": ["spotify"], "discord": ["discord"], "steam": ["steam"], "whatsapp": ["whatsapp"],
    "photoshop": ["photoshop"], "godot": ["godot"], "obs": ["obs64", "obs"], "zoom": ["zoom"],
    "teams": ["teams", "ms-teams"], "bloc de notas": ["notepad"], "notepad": ["notepad"],
    "explorador": ["explorer"], "calculadora": ["calculator", "calc"], "youtube": ["youtube"],
    "gmail": ["gmail"], "netflix": ["netflix"],
}


def _coincide_app(app: str, detalle: str) -> bool:
    """¿La app/ventana que se abrió ('excel.exe — Libro1 - Excel') es la que pidió?"""
    app = app.lower().strip()
    claves = ALIAS_APPS.get(app, []) + [app]
    return any(c and c in detalle for c in claves)


class VentanaRecordatorios(VentanaBase):
    def __init__(self, asistente, programador: Programador):
        super().__init__(asistente, "recordatorios", "Recordatorios", 860, 560)
        self.prog = programador
        self.editando: str | None = None

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(18, 16, 18, 16)
        raiz.addLayout(self.encabezado("⏰ Recordatorios",
                                       "Elegí un día en el calendario, escribí qué querés que te recuerde y a qué hora."))

        cuerpo = QHBoxLayout()
        raiz.addLayout(cuerpo, 1)

        # --- calendario
        col_izq = QVBoxLayout()
        self.calendario = QCalendarWidget()
        self.calendario.setLocale(QLocale(QLocale.Spanish, QLocale.Argentina))
        self.calendario.setGridVisible(False)
        self.calendario.setFirstDayOfWeek(Qt.Monday)
        self.calendario.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.calendario.setMinimumWidth(330)
        self.calendario.selectionChanged.connect(self._dia_elegido)
        self.calendario.currentPageChanged.connect(lambda *_: self._marcar_calendario())
        col_izq.addWidget(self.calendario)
        hoy = QPushButton("Ir a hoy")
        hoy.clicked.connect(lambda: self.calendario.setSelectedDate(QDate.currentDate()))
        col_izq.addWidget(hoy, 0, Qt.AlignLeft)
        col_izq.addStretch()
        cuerpo.addLayout(col_izq)

        # --- formulario y lista
        col_der = QVBoxLayout()
        cuerpo.addLayout(col_der, 1)

        rapido = QGroupBox("Escribilo como hablás")
        lr = QHBoxLayout(rapido)
        self.entrada_rapida = QLineEdit()
        self.entrada_rapida.setPlaceholderText("Ej: recordame mañana a las 9 llamar al médico")
        self.entrada_rapida.returnPressed.connect(self._agregar_rapido)
        lr.addWidget(self.entrada_rapida)
        b = QPushButton("Agregar")
        b.setObjectName("primario")
        b.clicked.connect(self._agregar_rapido)
        lr.addWidget(b)
        col_der.addWidget(rapido)

        self.grupo_form = QGroupBox("Nuevo recordatorio")
        lf = QVBoxLayout(self.grupo_form)
        self.texto = QLineEdit()
        self.texto.setPlaceholderText("¿Qué te recuerdo? Ej: Es hora de hacer ejercicio 💪")
        self.texto.returnPressed.connect(self._guardar)
        lf.addWidget(self.texto)
        fila = QHBoxLayout()
        self.etiqueta_fecha = QLabel()
        fila.addWidget(self.etiqueta_fecha, 1)
        fila.addWidget(QLabel("a las"))
        self.hora = QTimeEdit()
        self.hora.setDisplayFormat("HH:mm")
        fila.addWidget(self.hora)
        self.repetir = QComboBox()
        for clave, etiqueta in REPETICIONES.items():
            self.repetir.addItem(etiqueta, clave)
        fila.addWidget(self.repetir)
        lf.addLayout(fila)
        chips = QHBoxLayout()
        for etiqueta, minutos in (("En 10 min", 10), ("En 30 min", 30), ("En 1 hora", 60)):
            c = QPushButton(etiqueta)
            c.setObjectName("chip")
            c.clicked.connect(lambda _=False, m=minutos: self._en_minutos(m))
            chips.addWidget(c)
        c = QPushButton("Mañana 9:00")
        c.setObjectName("chip")
        c.clicked.connect(self._manana_temprano)
        chips.addWidget(c)
        chips.addStretch()
        self.boton_cancelar = QPushButton("Cancelar")
        self.boton_cancelar.clicked.connect(self._limpiar_form)
        self.boton_cancelar.hide()
        chips.addWidget(self.boton_cancelar)
        self.boton_guardar = QPushButton("Agregar recordatorio")
        self.boton_guardar.setObjectName("primario")
        self.boton_guardar.clicked.connect(self._guardar)
        chips.addWidget(self.boton_guardar)
        lf.addLayout(chips)
        col_der.addWidget(self.grupo_form)

        cab_lista = QHBoxLayout()
        self.titulo_lista = QLabel()
        self.titulo_lista.setStyleSheet("font-weight: 600;")
        cab_lista.addWidget(self.titulo_lista, 1)
        self.ver_todos = QCheckBox("Ver todos los próximos")
        self.ver_todos.toggled.connect(self._refrescar_lista)
        cab_lista.addWidget(self.ver_todos)
        col_der.addLayout(cab_lista)

        self.lista = QListWidget()
        self.lista.itemDoubleClicked.connect(lambda _: self._editar())
        col_der.addWidget(self.lista, 1)
        botones = QHBoxLayout()
        for texto, funcion, nombre in (("✏️ Editar", self._editar, ""), ("⏯ Activar / pausar", self._alternar, ""),
                                       ("🗑 Eliminar", self._eliminar, "peligro")):
            b = QPushButton(texto)
            if nombre:
                b.setObjectName(nombre)
            b.clicked.connect(funcion)
            botones.addWidget(b)
        botones.addStretch()
        col_der.addLayout(botones)

        self.prog.cambiado.connect(self._refrescar)
        temas.notificador.cambiado.connect(self._refrescar)
        self._limpiar_form()
        self._refrescar()

    # ---------------------------------------------------------------- helpers
    def _fecha_elegida(self) -> date:
        return self.calendario.selectedDate().toPython()

    def _dia_elegido(self):
        self.etiqueta_fecha.setText("📆 " + fecha_larga(self._fecha_elegida()).capitalize())
        self._refrescar_lista()

    def _refrescar(self):
        self._marcar_calendario()
        self._refrescar_lista()

    def _marcar_calendario(self):
        self.calendario.setDateTextFormat(QDate(), QTextCharFormat())   # limpia todo
        anio, mes = self.calendario.yearShown(), self.calendario.monthShown()
        desde = datetime(anio, mes, 1) - timedelta(days=7)
        hasta = desde + timedelta(days=50)
        formato = QTextCharFormat()
        formato.setFontWeight(QFont.Bold)
        formato.setForeground(temas.color("seleccion_texto"))
        formato.setBackground(temas.color("seleccion"))
        for r in self.prog.proximos():
            if r.repetir in ("diario", "habiles"):
                continue   # pintarían todo el mes: se ven en la lista de cada día
            for dt in r.ocurrencias(desde, hasta):
                self.calendario.setDateTextFormat(QDate(dt.year, dt.month, dt.day), formato)

    def _refrescar_lista(self):
        self.lista.clear()
        filas: list[tuple[datetime, Recordatorio]] = []
        if self.ver_todos.isChecked():
            self.titulo_lista.setText("Todos los próximos")
            filas = [(r.fecha_hora, r) for r in self.prog.proximos()]
            pausados = [r for r in self.prog.lista if not r.activo and not r.hecho]
            filas += [(r.fecha_hora, r) for r in pausados]
        else:
            dia = self._fecha_elegida()
            self.titulo_lista.setText(f"Recordatorios del {fecha_larga(dia)}")
            desde = datetime.combine(dia, datetime.min.time())
            hasta = desde + timedelta(days=1) - timedelta(seconds=1)
            for r in self.prog.lista:
                if r.evento:
                    continue
                if r.hecho and r.fecha_hora.date() == dia:
                    filas.append((r.fecha_hora, r))
                elif not r.hecho:
                    filas += [(dt, r) for dt in r.ocurrencias(desde, hasta)]
        for r in self.prog.lista:
            if r.evento and not r.hecho:
                item = QListWidgetItem(f"{'🔔' if r.activo else '⏸'}  {r.descripcion().capitalize()}  —  {r.texto}")
                item.setData(Qt.UserRole, r.id)
                if not r.activo:
                    item.setForeground(temas.color("texto_suave"))
                self.lista.addItem(item)
        for dt, r in sorted(filas, key=lambda x: x[0]):
            icono = "✅" if r.hecho else ("⏸" if not r.activo else ICONO_REPETIR.get(r.repetir, "⏰"))
            momento = dt.strftime("%H:%M") if not self.ver_todos.isChecked() else cuando_amigable(dt)
            extra = "" if r.repetir == "no" else f"  ·  {REPETICIONES[r.repetir].lower()}"
            item = QListWidgetItem(f"{icono}  {momento}  —  {r.texto}{extra}")
            item.setData(Qt.UserRole, r.id)
            if r.hecho or not r.activo:
                item.setForeground(temas.color("texto_suave"))
            self.lista.addItem(item)
        if not filas and not self.lista.count():
            vacio = QListWidgetItem("Nada para este día. ¡Agregá uno arriba! ✍️")
            vacio.setFlags(Qt.NoItemFlags)
            self.lista.addItem(vacio)

    def _id_elegido(self) -> str | None:
        item = self.lista.currentItem()
        return item.data(Qt.UserRole) if item else None

    def _limpiar_form(self):
        self.editando = None
        self.texto.clear()
        ahora = datetime.now() + timedelta(hours=1)
        self.hora.setTime(QTime(ahora.hour, 0))
        self.repetir.setCurrentIndex(0)
        self.grupo_form.setTitle("Nuevo recordatorio")
        self.boton_guardar.setText("Agregar recordatorio")
        self.boton_cancelar.hide()
        self._dia_elegido()

    # ---------------------------------------------------------------- acciones
    def _guardar(self):
        texto = self.texto.text().strip()
        if not texto:
            self.texto.setFocus()
            self.texto.setPlaceholderText("👈 Primero escribí qué te recuerdo")
            return
        cuando = datetime.combine(self._fecha_elegida(), self.hora.time().toPython())
        repetir = self.repetir.currentData()
        if cuando <= datetime.now() and repetir == "no":
            self.asistente.error("Esa fecha y hora ya pasaron 🤔 Elegí una en el futuro.")
            return
        while cuando <= datetime.now():
            cuando = siguiente(cuando, repetir)
        if self.editando and (r := self.prog.buscar(self.editando)):
            r.texto, r.repetir, r.hecho, r.activo = texto, repetir, False, True
            r.fecha_hora = cuando
            r.dia_original = cuando.day if repetir == "mensual" else None
            self.prog.guardar()
            mensaje = "Cambios guardados ✍️"
        else:
            r = self.prog.agregar(texto, cuando, repetir)
            mensaje = f"¡Anotado! Te aviso {r.descripcion()} ✍️"
        self.asistente.exito()
        self.asistente.decir(mensaje)
        self._limpiar_form()

    def _agregar_rapido(self):
        texto = self.entrada_rapida.text().strip()
        if not texto:
            return
        if sit := interpretar_situacion(texto):
            r = self.prog.agregar_situacion(sit["texto"], sit["evento"], sit["siempre"])
            self.entrada_rapida.clear()
            self.asistente.exito()
            self.asistente.decir(f"¡Anotado! \"{r.texto}\" — te aviso {r.descripcion()} 🔔")
            return
        datos = interpretar(texto)
        if not datos:
            self.asistente.error("No entendí cuándo 🤔 Probá con algo como:\n"
                                 "\"mañana a las 9 llamar al médico\", \"en 20 minutos sacar la pizza\"\n"
                                 "o \"cuando enchufe la compu, cargar el celu\".")
            return
        r = self.prog.agregar(datos["texto"], datos["cuando"], datos["repetir"])
        self.entrada_rapida.clear()
        self.calendario.setSelectedDate(QDate(r.fecha_hora.year, r.fecha_hora.month, r.fecha_hora.day))
        self.asistente.exito()
        self.asistente.decir(f"¡Anotado! \"{r.texto}\" — te aviso {r.descripcion()} ✍️")

    def _en_minutos(self, minutos: int):
        dt = datetime.now() + timedelta(minutes=minutos)
        self.calendario.setSelectedDate(QDate(dt.year, dt.month, dt.day))
        self.hora.setTime(QTime(dt.hour, dt.minute))
        self.repetir.setCurrentIndex(0)
        self.texto.setFocus()

    def _manana_temprano(self):
        dt = datetime.now() + timedelta(days=1)
        self.calendario.setSelectedDate(QDate(dt.year, dt.month, dt.day))
        self.hora.setTime(QTime(9, 0))
        self.texto.setFocus()

    def _editar(self):
        r = self.prog.buscar(self._id_elegido() or "")
        if not r:
            return
        if r.evento:
            self.entrada_rapida.setText(f"{r.descripcion()} {r.texto}")
            self.prog.eliminar(r.id)
            self.entrada_rapida.setFocus()
            return
        self.editando = r.id
        self.texto.setText(r.texto)
        dt = r.fecha_hora
        self.calendario.setSelectedDate(QDate(dt.year, dt.month, dt.day))
        self.hora.setTime(QTime(dt.hour, dt.minute))
        self.repetir.setCurrentIndex(max(0, self.repetir.findData(r.repetir)))
        self.grupo_form.setTitle("Editando recordatorio")
        self.boton_guardar.setText("Guardar cambios")
        self.boton_cancelar.show()
        self.texto.setFocus()

    def _alternar(self):
        r = self.prog.buscar(self._id_elegido() or "")
        if r and not r.hecho:
            r.activo = not r.activo
            if r.activo:
                while r.fecha_hora <= datetime.now() and r.repetir != "no":
                    r.fecha_hora = siguiente(r.fecha_hora, r.repetir, r.dia_original)
            self.prog.guardar()

    def _eliminar(self):
        id_ = self._id_elegido()
        if id_:
            self.prog.eliminar(id_)
            if self.editando == id_:
                self._limpiar_form()

    def mostrar(self):
        super().mostrar()
        self._refrescar()
        self.texto.setFocus()
