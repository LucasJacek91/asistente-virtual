"""Controlador principal: une personaje, globo, bandeja, configuración y ánimos.

ÁNIMOS
------
Cada ánimo tiene una animación en reposo y otra para hablar:

    normal      idle         / hablar
    pensando    pensando     / pensandohablar     menú abierto, acciones que tardan
    tonto       tonto        / tontohablar        un error o no encontró algo
    desafiante  desafiante   / desafiantehablar   te enseña algo que no conocías
    errorgrave  errorgrave   / errorgravehablar   error serio o varios errores seguidos
    enojado     enojado      / enojadohablar      lo molestaste mucho

API para los módulos que vengan (recordatorios, búsqueda, chat con IA...):

    asistente.decir(texto, titulo="", animo=None)   # habla con la animación del ánimo actual
    asistente.notificar(titulo, texto, botones)     # aviso importante (Windows + globo + alerta)
    asistente.pensar()                              # empieza una tarea larga
    asistente.responder(texto)                      # termina de pensar y contesta
    asistente.error(texto)                          # algo salió mal (tonto; si se repite → errorgrave)
    asistente.error_grave(texto)                    # falla seria
    asistente.exito()                               # algo salió bien: se le pasa lo tonto
    asistente.ensenar()                             # cuenta un consejo que no viste (desafiante)
    asistente.enojarse(texto)
"""
import random
import time
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer, QUrl
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

import html as html_mod
import re
from urllib.parse import unquote

from . import __version__, tareas, temas, voz
from .atajos import AtajosGlobales
from .config import Config
from .consejos import CONSEJOS, siguiente_no_visto
from .globo import Globo
from .inactividad import segundos_sin_usar
from .modulos.apps import Aplicaciones
from .modulos.busqueda import Indice, mostrar_en_carpeta
from .modulos.cerebro import Cerebro
from .modulos.clima import ATRIBUCION, Clima
from .modulos.descargas import Descargas
from .modulos.foco import Foco
from .modulos.frases import Frases
from .modulos.habla import Hablador
from .modulos.memoria import Memoria, saludo_cumple
from .modulos.microfono import Microfono, faltan_paquetes, hay_modelo
from .modulos.ocr import LectorPantalla
from .modulos.portapapeles import Portapapeles
from .modulos.reacciones import Reacciones
from .modulos.telegram import Telegram
from .modulos.vigia import Vigia
from .modulos.pizarra import Pizarra
from .modulos.recordatorios import Programador
from .modulos.sistema import Monitor
from .personaje import Personaje
from .rutas import carpeta_datos, carpetas_skins
from .skin import archivos_sueltos_en_skins, cargar_skin, listar_skins
from .texto import markdown_simple

ESCALAS = [("Chico (50%)", 0.5), ("Mediano (75%)", 0.75), ("Normal (100%)", 1.0),
           ("Grande (150%)", 1.5), ("Enorme (200%)", 2.0)]

# cuánto dura cada ánimo antes de volver a la normalidad (None = hasta que algo lo cambie)
DURACION_ANIMO_SEG = {
    "normal": None,
    "pensando": 60,       # por seguridad: si una tarea nunca responde, no queda pensando para siempre
    "tonto": 60,
    "desafiante": 20,
    "errorgrave": None,   # hasta que le hagas clic (se "reinicia") o algo salga bien
    "enojado": 30,
}

ERRORES_PARA_GRAVE = 3          # errores...
VENTANA_ERRORES_SEG = 5 * 60    # ...dentro de este tiempo → error grave
CLICS_PARA_ENOJARSE = 5         # clics...
VENTANA_CLICS_SEG = 3           # ...dentro de este tiempo → se enoja
DESPERTADAS_PARA_ENOJARSE = 3   # lo despertás esta cantidad de veces...
VENTANA_DESPERTADAS_SEG = 10 * 60

FRASES = {
    "despertar": ["¡Uy! Me quedé dormid{o} 😅", "¿Eh? ¡Estoy despiert{o}, estoy despiert{o}!",
                  "Mmm... cinco minutitos más..."],
    "clics": ["¡Basta de hacerme clic! 😠", "¡Ey! ¡Que no soy un botón! 😤",
              "Uno, dos, tres, cuatro, cinco clics... ¡¿en serio?! 😠"],
    "sigue_clic": ["¡Te dije que pares! 😤", "Grrr... 😠", "No te hablo más. Bueno, sí, pero estoy enojad{o}."],
    "sacudido": ["¡Me mareaste! 😵 No me sacudas así.", "¡Ey! ¡Que no soy un sonajero! 😠",
                 "Todo me da vueltas... ¡y es culpa tuya! 😤", "¡Estoy todo maread{o}! 😵‍💫"],
    "despertado_mucho": ["¡¿Otra vez?! ¡Dejame dormir un rato! 😤", "¡Me despertaste mil veces! 😠"],
    "se_le_pasa": ["Bueno... ya se me pasó. 😌", "Ok, ok. Respiro hondo... ya está. 😌"],
    "tonto_clic": ["Perdón, sigo medio confundid{o}... 😅", "Eh... ¿qué estaba haciendo? 🤔",
                   "Dame un segundito que me acomodo..."],
    "pensando_clic": ["Shh... estoy pensando 🤔", "Esperá, esperá, ya casi lo tengo..."],
    "reiniciando": ["Reiniciando sistemas... 🔧", "Apagando y prendiendo de nuevo... 🔌"],
    "reiniciado": ["¡Listo! Ya estoy bien. Perdón por eso 😅", "¡Volví! Como nuev{o} ✨"],
    "aviso_ignorado": "¡Hace {min} minutos que te estoy avisando! 😠\n",
}


class Asistente(QObject):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.config = Config()
        self.animo = "normal"
        temas.aplicar(temas.desde_config(self.config))

        self._error_skin = ""
        try:
            skin = cargar_skin(self.config["skin"], float(self.config["escala"]))
        except Exception as e:  # skin rota: arrancamos con la de siempre y avisamos
            self._error_skin = f"No pude cargar la apariencia '{self.config['skin']}':\n{e}"
            self.config["skin"] = "default"
            skin = cargar_skin("default", float(self.config["escala"]))
        self.personaje = Personaje(skin)
        self.personaje.paseo_activo = bool(self.config["paseo_automatico"])
        self.globo = Globo()

        # señales del personaje
        tareas.iniciar()
        self.personaje.toque.connect(self._toque)
        self.personaje.clic.connect(self._al_hacer_clic)
        self.personaje.doble_clic.connect(self._doble_clic)
        self.personaje.menu_pedido.connect(lambda pos: self.menu.exec(pos))
        self.personaje.movido.connect(self._seguir_con_globo)
        self.personaje.interaccion.connect(self._reiniciar_inactividad)
        self.personaje.arrastre_terminado.connect(self._guardar_posicion)
        self.personaje.sacudido.connect(lambda: self.enojarse(random.choice(FRASES["sacudido"])))
        self.globo.cerrado.connect(self._globo_cerrado)
        self.globo.enviado.connect(self._entrada_enviada)
        self._modo_entrada = "chat"            # qué hacer con lo que se escribe en el globo: "chat" o "nombre"
        self.globo.accion.connect(self._accion_globo)

        # funciones
        self.programador = Programador(self)
        self.pizarra = Pizarra(self)
        self.indice = Indice(self.config)
        self.indice.terminado.connect(self._indice_listo)
        self.indice.fallo.connect(lambda e: self.error(f"No pude indexar tus archivos:\n{e}"))
        self.monitor = Monitor(self)
        self.clima = Clima(self)
        self.apps = Aplicaciones(self.config)
        self.frases = Frases(self)
        self.memoria = Memoria(self)
        self.cerebro = Cerebro(self)
        self.historial_chat: list[tuple[str, str]] = []    # (quién, texto) para la ventana de historial
        if self.config["memoria_charlas"] and self.memoria.charla:   # retomamos la última charla
            self.cerebro.historial = list(self.memoria.charla[-20:])
            self.historial_chat = [("yo" if m["role"] == "user" else "bot", m["content"]) for m in self.memoria.charla]
        self._charlo_en_sesion = False
        self.hablador = Hablador(self)
        self.globo.cerrado_a_mano.connect(self.hablador.detener)
        self.foco = Foco(self)
        self.vigia = Vigia(self)
        self.reacciones = Reacciones(self, self.vigia)
        self.portapapeles = Portapapeles(self)
        self.descargas = Descargas(self)
        self.ocr = LectorPantalla(self)
        self.microfono = Microfono(self)
        self.microfono.parcial.connect(self._micro_parcial)
        self.microfono.final.connect(self._micro_final)
        self.microfono.termino.connect(self._micro_termino)
        self.microfono.progreso.connect(self._micro_progreso)
        self.microfono.descargado.connect(self._micro_descargado)
        self.globo.microfono.connect(self.escuchar)
        self.no_molestar = False
        self._pendientes_no_molestar: list[tuple[str, str]] = []
        self._visible_antes_no_molestar = (True, False)
        self.vigia.pantalla_completa.connect(self._pantalla_completa)
        self.monitor.enchufe.connect(lambda si: self.programador.evento("enchufar" if si else "desenchufar"))
        self.monitor.red_cambiada.connect(
            lambda antes, ahora: self.programador.evento("internet") if ahora == "ok" and antes in ("caida", "sin_red")
            else None)
        self.telegram = Telegram(self)
        self._chat_ocupado = False
        self._ventanas: dict = {}

        # menú (lo comparten el clic derecho y la bandeja)
        self.menu = self._construir_menu()
        self.menu.aboutToShow.connect(self._menu_abierto)
        self.menu.aboutToHide.connect(lambda: QTimer.singleShot(60, self._menu_cerrado))
        self._pensando_por_menu = False
        self._pensando_ocupado = False   # True mientras una acción real lo tiene pensando

        # bandeja del sistema (zona de íconos junto al reloj)
        self.bandeja = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.bandeja = QSystemTrayIcon(skin.icono, self)
            self.bandeja.setToolTip("Asistente Virtual")
            self.bandeja.setContextMenu(self.menu)
            self.bandeja.activated.connect(self._al_activar_bandeja)
            self.bandeja.show()
            self.monitor.actualizado.connect(lambda _: self.bandeja.setToolTip(self.monitor.tooltip()))

        # atajo global para buscar archivos
        self.atajos = AtajosGlobales(app)
        self._registrar_atajos()

        # temporizadores
        self._timer_animo = self._timer(self._animo_vencido)
        self._timer_inactividad = self._timer(self._dormirse)
        self._timer_consejo = self._timer(self._consejo_espontaneo)
        self._timer_aviso = self._timer(self._aviso_ignorado)
        self._timer_chat = self._timer(self._cerrar_chat_inactivo)
        self._timer_silencio = QTimer(self)
        self._timer_silencio.timeout.connect(self._revisar_silencio)
        self._timer_silencio.start(30_000)
        # ¿volviste a la compu después de un rato? (solo Windows)
        self._ausente = False
        self._ausente_desde = 0.0
        self._timer_ausencia = QTimer(self)
        self._timer_ausencia.timeout.connect(self._revisar_ausencia)
        if segundos_sin_usar() is not None:
            self._timer_ausencia.start(15_000)
        self._aviso_pendiente: tuple | None = None

        # historial para detectar insistencia
        self._errores: list[float] = []
        self._clics: list[float] = []
        self._despertadas: list[float] = []

        self._reiniciar_inactividad()
        self._timer_consejo.start(4 * 60_000)     # primer consejo a los 4 minutos
        self._timer_indice = self._timer(self._revisar_indice)
        self._timer_indice.start(60_000)          # el índice de archivos se arma un minuto después de abrir
        self._indice_era_nuevo = not self.indice.existe()
        self._timer_descargas = QTimer(self)
        self._timer_descargas.timeout.connect(self.descargas.revision_periodica)
        self._timer_descargas.start(60 * 60_000)
        QTimer.singleShot(12 * 60_000, self.descargas.revision_periodica)
        QTimer.singleShot(9000, self._quizas_recien_prendida)

        self.personaje.posicion_inicial(self.config["posicion"])
        self.personaje.silenciado = self.silenciado
        self._aplicar_nombre()
        self.personaje.show()
        if self.pizarra.cantidad and self.config["pizarra_visible"]:
            QTimer.singleShot(400, self.pizarra.mostrar)
        QTimer.singleShot(700, self._saludo_inicial)

    def _timer(self, funcion) -> QTimer:
        t = QTimer(self)
        t.setSingleShot(True)
        t.timeout.connect(funcion)
        return t

    # ========================================================== API: hablar
    def decir(self, texto: str, titulo: str = "", animo: str | None = None, estado: str | None = None,
              duracion_ms: int | None = None, persistente: bool = False, botones: list | None = None,
              entrada: bool = False, html: bool = False, hablar: bool = True):
        """Hace que el personaje diga algo en su globo.

        animo: cambia el ánimo antes de hablar ("tonto", "enojado"...). None = el actual.
        estado: fuerza una animación concreta (ej. "alerta") en vez de la de hablar del ánimo.
        botones: [(texto, función)]. entrada: muestra un campo para escribir (chat).
        html: el texto ya viene en HTML.
        """
        texto = voz.aplicar(texto, self.config)
        titulo = voz.aplicar(titulo, self.config)
        largo = len(html_mod.unescape(texto)) if not html else len(texto) // 2
        if duracion_ms is None:
            minimo = int(self.config["duracion_globo_min_seg"]) * 1000
            maximo = int(self.config["duracion_globo_max_seg"]) * 1000
            duracion_ms = max(minimo, min(maximo, 2000 + largo * 60))
        habla_ms = max(1500, min(6000, largo * 55))

        if self.personaje.dormido and estado != "dormir":
            self.personaje.despertar()
            self._actualizar_texto_dormir()
        if animo is not None:
            self.poner_animo(animo, extra_seg=duracion_ms / 1000)
        if not self.personaje.isVisible():
            self.personaje.show()
        self.personaje.detener_caminata()
        self.personaje.cambiar_estado(estado or self._animacion_hablar(), duracion_ms=habla_ms)
        self.globo.mostrar(texto, self.personaje.frameGeometry(), titulo=titulo, duracion_ms=duracion_ms,
                           persistente=persistente, botones=botones, entrada=entrada, html=html)
        if hablar and not entrada and getattr(self, "hablador", None):
            tipo = "aviso" if (estado == "alerta" and persistente) else "charla"
            self.hablador.hablar(texto, tipo)

    def notificar(self, titulo: str, texto: str, botones: list | None = None):
        """Aviso importante: notificación de Windows + alerta del personaje.
        Si no lo cerrás en unos minutos, se enoja y te lo vuelve a decir.
        En pantalla completa (juego, peli) se guarda para después y, si está vinculado, va al celular."""
        texto_plano = voz.aplicar(texto, self.config)
        if getattr(self, "telegram", None):
            self.telegram.enviar_si_corresponde(f"{voz.aplicar(titulo, self.config)}\n{texto_plano}")
        if self.no_molestar:
            self._pendientes_no_molestar.append((voz.aplicar(titulo, self.config), texto_plano))
            return
        if self.bandeja:
            self.bandeja.showMessage(titulo, texto, QSystemTrayIcon.Information, 10_000)
        self.poner_animo("normal")
        self.decir(texto, titulo=titulo, estado="alerta", persistente=True, botones=botones)
        self._aviso_pendiente = (titulo, texto, botones)
        minutos = float(self.config["minutos_aviso_ignorado"] or 0)
        if minutos > 0:
            self._timer_aviso.start(int(minutos * 60_000))

    # ========================================================== API: ánimos
    def poner_animo(self, animo: str, extra_seg: float = 0, dura_seg: float | None = None):
        """Cambia el ánimo. dura_seg pisa la duración por defecto del ánimo."""
        if animo not in DURACION_ANIMO_SEG:
            animo = "normal"
        if self.personaje.dormido and animo != "normal":
            self.personaje.despertar()
            self._actualizar_texto_dormir()
        self.animo = animo
        self.personaje.fijar_estado_base("idle" if animo == "normal" else animo)
        if animo != "pensando":
            self._pensando_ocupado = False
            self._pensando_por_menu = False
        self._timer_animo.stop()
        duracion = dura_seg if dura_seg is not None else DURACION_ANIMO_SEG[animo]
        if duracion:
            self._timer_animo.start(int((max(duracion, extra_seg) + 2) * 1000))

    def pensar(self, ocupado: bool = True):
        """El personaje se pone a pensar (tarea larga en curso)."""
        if ocupado:
            self._pensando_ocupado = True
        self.personaje.detener_caminata()
        self.poner_animo("pensando")
        self.personaje.cambiar_estado("pensando")   # aunque estuviera a mitad de una frase

    def responder(self, texto: str, titulo: str = "", **kwargs):
        """Termina de pensar y da la respuesta con 'pensandohablar'; después vuelve a la normalidad."""
        self._pensando_ocupado = False
        self.animo = "pensando"
        self.personaje.fijar_estado_base("pensando")
        self.decir(texto, titulo=titulo, estado="pensandohablar", **kwargs)
        self._timer_animo.start(max(1500, min(6000, len(texto) * 55)) + 800)

    def error(self, texto: str, titulo: str = "", **kwargs):
        """Algo salió mal o no encontró algo. Si pasa varias veces seguidas → error grave."""
        ahora = time.monotonic()
        self._errores = [t for t in self._errores if ahora - t < VENTANA_ERRORES_SEG] + [ahora]
        if len(self._errores) >= ERRORES_PARA_GRAVE:
            self._errores.clear()
            extra = ("<br><br>" if kwargs.get("html") else "\n\n") + ("Ya van varios errores seguidos... algo no "
                                                                       "me anda bien. Haceme clic para reiniciarme.")
            kwargs.setdefault("persistente", True)
            self.personaje.detener_caminata()
            self.decir(texto + extra, titulo=titulo or "Error grave", animo="errorgrave", **kwargs)
        else:
            self.decir(texto, titulo=titulo, animo="tonto", **kwargs)

    def error_grave(self, texto: str, titulo: str = "Error grave"):
        self.personaje.detener_caminata()
        self.decir(texto, titulo=titulo, animo="errorgrave", persistente=True)

    def exito(self):
        """Algo salió bien: se le pasa lo tonto / el error grave."""
        self._errores.clear()
        if self.animo in ("tonto", "errorgrave"):
            self.poner_animo("normal")

    def ensenar(self, forzar: bool = False) -> bool:
        """Cuenta un consejo que todavía no viste, en modo desafiante."""
        vistos = list(self.config["consejos_vistos"] or [])
        consejo = siguiente_no_visto(vistos)
        if consejo is None:
            if not forzar:
                return False
            _, texto = random.choice(CONSEJOS)
            self.decir("Ya te enseñé todo lo que sé... por ahora 😏 Pero repasemos:\n" + texto,
                       titulo="Repaso", animo="desafiante")
            return True
        id_, texto = consejo
        vistos.append(id_)
        self.config["consejos_vistos"] = vistos
        self.config.guardar()
        self.decir(texto, titulo="¿Sabías que...?", animo="desafiante")
        return True

    def enojarse(self, texto: str, titulo: str = "", persistente: bool = False):
        self.personaje.detener_caminata()
        self.decir(texto, titulo=titulo, animo="enojado", persistente=persistente)

    def _animacion_hablar(self) -> str:
        return "hablar" if self.animo == "normal" else self.animo + "hablar"

    def _animo_vencido(self):
        anterior = self.animo
        if anterior == "pensando" and self._pensando_ocupado:
            return   # sigue trabajando; el tope de seguridad se renueva al responder
        self.poner_animo("normal")
        if anterior == "enojado" and self.puede_hablar_solo():
            self.decir(random.choice(FRASES["se_le_pasa"]))

    # ============================================================= silencio
    @property
    def silenciado(self) -> bool:
        hasta = float(self.config["silencio_hasta"] or 0)
        return hasta == -1 or hasta > time.time()

    def silenciar(self, minutos: float | None):
        """Deja de hablar solo (frases, chistes, consejos...). Los recordatorios y avisos importantes siguen.
        minutos=None → hasta que lo vuelvas a activar."""
        self.config["silencio_hasta"] = -1 if minutos is None else time.time() + minutos * 60
        self.config.guardar()
        self.personaje.silenciado = True
        self.personaje.update()
        if minutos is None:
            self.decir("Bueno... me callo 😤\n(Mentira, no me enojo 😄 Cuando quieras, Menú → 🤫 → Volver a hablar. "
                       "Los recordatorios te los sigo avisando.)", animo="enojado", duracion_ms=7000)
            return
        elif minutos >= 60 * 12:
            cuanto = "hasta mañana"
        elif minutos >= 60:
            cuanto = f"por {minutos / 60:g} hora{'s' if minutos > 60 else ''}"
        else:
            cuanto = f"por {minutos:g} minutos"
        self.decir(f"Shh... me quedo callad{{o}} {cuanto} 🤫\nLos recordatorios y avisos importantes te los "
                   "sigo mostrando.", duracion_ms=5000)

    def activar_voz(self):
        self.config["silencio_hasta"] = 0
        self.config.guardar()
        self.personaje.silenciado = False
        self.personaje.update()
        self.decir("¡Volví a hablar! 😄")

    def _revisar_silencio(self):
        if self.personaje.silenciado and not self.silenciado:   # se terminó el tiempo
            self.config["silencio_hasta"] = 0
            self.config.guardar()
            self.personaje.silenciado = False
            self.personaje.update()

    def puede_hablar_solo(self, ignorar_quieto: bool = False) -> bool:
        """¿Puede decir algo por iniciativa propia? (no si está en silencio, dormido, ocupado, hablando,
        en modo foco, en pantalla completa o en una reunión)"""
        if getattr(self, "no_molestar", False) or (getattr(self, "foco", None) and self.foco.activo):
            return False
        if not ignorar_quieto and getattr(self, "reacciones", None) and time.time() < self.reacciones.quieto_hasta:
            return False
        return (not self.silenciado and self.personaje.isVisible() and not self.personaje.dormido
                and self.animo == "normal" and not self.globo.isVisible())

    def _llenar_menu_silencio(self):
        m = self.sub_silencio
        m.clear()
        if self.silenciado:
            hasta = float(self.config["silencio_hasta"] or 0)
            texto = "hasta que lo actives" if hasta == -1 else f"hasta las {datetime.fromtimestamp(hasta):%H:%M}"
            m.addAction(f"🔇 Callad{voz.aplicar('{o}', self.config)} {texto}").setEnabled(False)
            m.addAction("🔊  Volver a hablar").triggered.connect(self.activar_voz)
            return
        for etiqueta, minutos in (("30 minutos", 30), ("1 hora", 60), ("3 horas", 180)):
            m.addAction(f"🤫  {etiqueta}").triggered.connect(lambda _=False, x=minutos: self.silenciar(x))
        manana = datetime.now().replace(hour=8, minute=0, second=0)
        if manana <= datetime.now():
            manana += timedelta(days=1)
        m.addAction("🌙  Hasta mañana a las 8").triggered.connect(
            lambda: self.silenciar((manana - datetime.now()).total_seconds() / 60))
        m.addAction("🔇  Hasta que lo vuelva a activar").triggered.connect(lambda: self.silenciar(None))

    # ================================================================== menú
    def _construir_menu(self) -> QMenu:
        m = QMenu()
        acciones = [
            ("💬  Charlar  (doble clic en mí)", self.abrir_chat),
            ("⏰  Recordatorios", lambda: self.ventana_recordatorios().mostrar()),
            ("📌  Nueva nota", lambda: self.pizarra.nueva_nota()),
            ("🗒  Mostrar / ocultar pizarra", self._alternar_pizarra),
            ("🔍  Buscar archivos", lambda: self.ventana_busqueda().mostrar()),
            ("📊  ¿Cómo anda la PC?", self.mostrar_estado_pc),
            ("🌤  ¿Cómo está el clima?", self.clima.contar),
            ("📋  Resumen del día", self.contar_resumen),
        ]
        for texto, funcion in acciones:
            m.addAction(texto).triggered.connect(funcion)
        self.accion_buscar = m.actions()[4]

        sub = m.addMenu("🧰  Útiles")
        self.menu_foco = sub.addMenu("🎯  Modo foco")
        self.menu_foco.aboutToShow.connect(self._llenar_menu_foco)
        self.accion_ocr = sub.addAction("🔠  Copiar texto de la pantalla")
        self.accion_ocr.triggered.connect(self.ocr.capturar)
        self.accion_micro = sub.addAction("🎤  Hablarme")
        self.accion_micro.triggered.connect(self._escuchar_por_atajo)
        sub.addAction("🧹  Limpiar Descargas").triggered.connect(lambda: self.descargas.revisar(pedido=True))
        sub.addAction("💵  ¿A cuánto está el dólar?").triggered.connect(lambda: self.preguntar("dólar"))
        sub.addAction("🧠  ¿Qué sabés de mí?").triggered.connect(lambda: self.preguntar("¿qué sabés de mí?"))
        sub.addAction("📱  Vincular el celular").triggered.connect(lambda: self.abrir_ajustes("Celular"))

        sub = m.addMenu("💭  Contame algo")
        for etiqueta, cat in (("😂  Un chiste", "chistes"), ("🧠  Una curiosidad", "curiosidades"),
                              ("⌨️  Un atajo de Windows", "atajos"),
                              ("🌿  Un consejo para la pausa", "bienestar"), ("🚀  Un tip de productividad", "productividad"),
                              ("✨  Algo para motivarme", "motivacion"), ("🧩  Un acertijo", "acertijos"),
                              ("❓  Una trivia", "trivia"), ("📖  Una palabra linda", "palabras"),
                              ("📜  Un dicho", "dichos"), ("🎯  Un mini desafío", "desafios"),
                              ("📚  Una historia tuya", "historias"), ("💛  Algo lindo", "cumplidos"),
                              ("💬  Charlemos de algo", "charla"), ("🎲  Lo que quieras", None)):
            sub.addAction(etiqueta).triggered.connect(lambda _=False, c=cat: self.frases.contar(c, pensando=True))
        sub.addSeparator()
        sub.addAction("🎓  Enseñame a usarte").triggered.connect(lambda: self.ensenar(forzar=True))

        self.sub_silencio = m.addMenu("🤫  Silenciar")
        self.sub_silencio.aboutToShow.connect(self._llenar_menu_silencio)
        m.addSeparator()

        self.accion_habla = QAction("🔊  Hablar en voz alta", m, checkable=True)
        self.accion_habla.setChecked(bool(self.config["habla_activa"]))
        self.accion_habla.toggled.connect(self._alternar_habla)
        m.addAction(self.accion_habla)

        sub = m.addMenu("🤖  Personaje")
        sub.addAction("✏️  Cambiar mi nombre").triggered.connect(self.pedir_nombre)
        sub.addAction("🎭  Editar mis animaciones").triggered.connect(lambda: self.abrir_ajustes("Animaciones"))
        self.accion_dormir = sub.addAction("😴  Dormir")
        self.accion_dormir.triggered.connect(self._alternar_sueno)
        self.accion_paseo = QAction("🚶  Paseo automático", sub, checkable=True)
        self.accion_paseo.setChecked(bool(self.config["paseo_automatico"]))
        self.accion_paseo.toggled.connect(self._alternar_paseo)
        sub.addAction(self.accion_paseo)
        sub.addSeparator()
        sub_tam = sub.addMenu("📏  Tamaño")
        grupo_tam = QActionGroup(sub_tam)
        for etiqueta, valor in ESCALAS:
            act = QAction(etiqueta, sub_tam, checkable=True)
            act.setChecked(abs(float(self.config["escala"]) - valor) < 0.01)
            act.triggered.connect(lambda _=False, v=valor: self._cambiar_escala(v))
            grupo_tam.addAction(act)
            sub_tam.addAction(act)
        self.sub_skins = sub.addMenu("🎨  Apariencia")
        self.sub_skins.aboutToShow.connect(self._llenar_menu_skins)
        sub_prueba = sub.addMenu("🎭  Probar ánimos")
        pruebas = [
            ("🙂  Normal", lambda: self.decir("Así hablo normalmente. 🙂", animo="normal")),
            ("🤔  Pensando → respuesta", self._probar_pensando),
            ("😵  Tonto", lambda: self.error("No encontré lo que buscabas... ¿dónde lo habré puesto? 🤔")),
            ("😏  Desafiante", lambda: self.ensenar(forzar=True)),
            ("💥  Error grave", lambda: self.error_grave(
                "ERROR 0xB17: no entendí nada de nada.\nHaceme clic para reiniciarme.")),
            ("😠  Enojado", lambda: self.enojarse("¡Ahora sí me enojé! 😠")),
            ("🔔  Notificación", lambda: self.notificar(
                "Recordatorio de prueba", "¡Es hora de hacer ejercicio! 💪",
                botones=[("✔ Listo", None), ("⏰ 10 min más", lambda: self.programador.posponer(
                    ["¡Es hora de hacer ejercicio! 💪"], 10))])),
        ]
        for texto, funcion in pruebas:
            sub_prueba.addAction(texto).triggered.connect(funcion)
        sub.addSeparator()
        sub.addAction("📜  Historial del chat").triggered.connect(lambda: self.ventana_chat().mostrar())
        sub.addAction("📊  Detalle de la PC").triggered.connect(lambda: self.ventana_sistema().mostrar())

        m.addAction("⚙️  Ajustes y apariencia").triggered.connect(lambda: self.ventana_ajustes().mostrar())
        m.addAction("📁  Abrir carpeta de datos").triggered.connect(lambda: self._abrir_carpeta(carpeta_datos()))
        m.addAction("🩺  Copiar diagnóstico").triggered.connect(self.copiar_diagnostico)
        m.addAction("👋  Repetir la bienvenida").triggered.connect(self.mostrar_bienvenida)
        m.addSeparator()
        self.accion_visible = m.addAction("🙈  Ocultar")
        self.accion_visible.triggered.connect(self._alternar_visible)
        m.addAction(f"ℹ️  Acerca de (v{__version__})").triggered.connect(lambda: self.decir(
            f"Asistente Virtual v{__version__}.\nRecordatorios, notas, búsqueda de archivos, estado de la PC, "
            f"clima y chat con IA.\nClima: {ATRIBUCION}", titulo="Acerca de"))
        m.addAction("❌  Salir").triggered.connect(self.salir)
        return m

    # ================================================================ chat en el globo
    def _pie_chat(self) -> str:
        suave = temas.hex_("texto_suave")
        enlaces = ["<a href='accion:nueva'>🧹 nueva charla</a>"]
        if self.historial_chat:
            enlaces.insert(0, "<a href='accion:historial'>📜 historial</a>")
        if self.cerebro.proveedor == "ninguno" or not self.historial_chat:
            enlaces.append("<a href='accion:ajustes_ia'>🤖 IA</a>")
        return f"<br><span style='color:{suave}; font-size:8pt'>{' · '.join(enlaces)}</span>"

    def abrir_chat(self):
        """Abre el chat adentro del globo (sin ventanas)."""
        self._modo_entrada = "chat"
        self.globo.entrada.setPlaceholderText("Escribime acá...")
        if self.personaje.dormido:
            self.personaje.despertar()
            self._actualizar_texto_dormir()
        self.globo.btn_micro.setVisible(bool(self.config["microfono"]))
        nombre = (self.config["nombre_usuario"] or "").strip()
        if self._charlo_en_sesion:
            intro = "¿Qué más necesitás? 😊"
        else:
            intro = (f"¿Qué necesitás{', ' + nombre if nombre else ''}? Puedo abrir programas, recordarte cosas, "
                     "anotar en la pizarra, buscar archivos o en internet, contarte el clima... o charlar 😊")
        self.poner_animo("normal")
        self.decir(markdown_simple(voz.aplicar(intro, self.config)) + self._pie_chat(),
                   titulo=f"💬 {self.config['asistente_nombre'] or 'Bit'}", entrada=True, html=True)
        self._timer_chat.start(4 * 60_000)

    def _chat_enviar(self, texto: str):
        if self._chat_ocupado:
            return
        self._chat_ocupado = True
        self._charlo_en_sesion = True
        self._timer_chat.start(4 * 60_000)
        self.historial_chat.append(("yo", texto))
        suave = temas.hex_("texto_suave")
        self._ultima_pregunta = texto
        self.pensar()
        self.globo.esperando(f"<span style='color:{suave}'><b>Vos:</b> {html_mod.escape(texto)}</span>"
                             "<br><br>🤔 Pensando...")
        tareas.en_segundo_plano(self.cerebro.procesar, texto, al_terminar=self._chat_respuesta,
                                al_fallar=self._chat_fallo)

    def _cuerpo_chat(self, cuerpo_html: str) -> str:
        suave = temas.hex_("texto_suave")
        pregunta = html_mod.escape(getattr(self, "_ultima_pregunta", ""))
        return f"<span style='color:{suave}'><b>Vos:</b> {pregunta}</span><br><br>{cuerpo_html}{self._pie_chat()}"

    def _chat_respuesta(self, r):
        self._chat_ocupado = False
        if not r.texto and r.despues:          # el pedido abre otra cosa (un chiste con botones, una ventana...)
            self.poner_animo("normal")
            self.globo.ocultar()
            r.despues()
            return
        self.historial_chat.append(("bot", r.texto))
        cuerpo = r.texto if r.html else markdown_simple(voz.aplicar(r.texto, self.config))
        titulo = f"💬 {self.config['asistente_nombre'] or 'Bit'}"
        kwargs = {"titulo": titulo, "html": True, "entrada": True}
        if r.fallo:
            self.error(self._cuerpo_chat(cuerpo), **kwargs)
        elif r.animo in ("enojado", "desafiante", "tonto"):
            self.poner_animo(r.animo)
            self.decir(self._cuerpo_chat(cuerpo), **kwargs)
        elif r.estado:
            self.exito()
            self.poner_animo("normal")
            self.decir(self._cuerpo_chat(cuerpo), estado=r.estado, **kwargs)
        else:
            self.exito()
            self.responder(self._cuerpo_chat(cuerpo), **kwargs)
        self.hablador.hablar(r.texto, "chat")
        if r.despues:
            r.despues()
        if "chat" in self._ventanas:
            self._ventanas["chat"].refrescar()

    def _chat_fallo(self, e: Exception):
        self._chat_ocupado = False
        self.historial_chat.append(("bot", f"Uy, algo falló: {e}"))
        self.error(self._cuerpo_chat(f"No pude responder 😵<br>{html_mod.escape(str(e))}"),
                   titulo="💬 Ups", html=True, entrada=True)

    def _cerrar_chat_inactivo(self):
        if self.globo.isVisible() and self.globo.modo_entrada and not self._chat_ocupado:
            self.globo.ocultar()

    def _accion_globo(self, accion: str):
        """Links especiales dentro del globo: 'accion:...'."""
        nombre, _, valor = accion.partition(":")
        valor = unquote(valor)
        if nombre == "historial":
            self.ventana_chat().mostrar()
        elif nombre == "nueva":
            self.cerebro.reiniciar()
            self.historial_chat.clear()
            self.memoria.guardar_mensajes([])
            self._charlo_en_sesion = False
            self.abrir_chat()
        elif nombre == "ajustes_ia":
            v = self.ventana_ajustes()
            v.mostrar()
            v.pestanas.setCurrentIndex(v.indice_pestana_ia)
        elif nombre == "buscar":
            self.ventana_busqueda().mostrar(valor)
        elif nombre == "carpeta":
            mostrar_en_carpeta(valor)
        elif nombre == "detalle_pc":
            self.ventana_sistema().mostrar()
        elif nombre == "chat":
            self.abrir_chat()

    # ======================================================================= nombre
    def _aplicar_nombre(self):
        nombre = (self.config["asistente_nombre"] or "Bit").strip() or "Bit"
        self.personaje.setWindowTitle(nombre)
        if self.bandeja:
            self.bandeja.setToolTip(self.monitor.tooltip())

    def pedir_nombre(self):
        """Muestra un campo en el globo para escribir el nombre nuevo."""
        self._modo_entrada = "nombre"
        self.poner_animo("normal")
        self.decir("¿Cómo querés que me llame? Ahora me llamo {yo} 😊", titulo="✏️ Mi nombre", entrada=True)
        self.globo.entrada.setPlaceholderText("Escribí mi nuevo nombre...")

    def cambiar_nombre(self, nuevo: str, hablar: bool = True) -> str:
        """Cambia el nombre del asistente. Devuelve el mensaje para el usuario."""
        nuevo = re.sub(r"[\"'«»“”.!¡?¿]", "", nuevo).strip()
        nuevo = " ".join(nuevo.split())[:20]
        if not nuevo:
            mensaje = "Mmm, ese nombre no me sirve 🤔 Probá con otro."
            if hablar:
                self.error(mensaje)
            return mensaje
        nuevo = nuevo[0].upper() + nuevo[1:]
        anterior = self.config["asistente_nombre"] or "Bit"
        self.config["asistente_nombre"] = nuevo
        self.config.guardar()
        self._aplicar_nombre()
        if "ajustes" in self._ventanas:
            self._ventanas["ajustes"].nombre_asistente.setText(nuevo)
        mensaje = (f"¡Me encanta! Desde ahora me llamo {nuevo} 😄" if nuevo != anterior
                   else f"¡Si ya me llamo {nuevo}! 😄")
        if hablar:
            self.decir(mensaje, estado="alerta")
        return mensaje

    def _entrada_enviada(self, texto: str):
        if self._modo_entrada == "nombre":
            self._modo_entrada = "chat"
            self.cambiar_nombre(texto)
        else:
            self._chat_enviar(texto)

    # ======================================================== glitch (error grave de mentira)
    def glitch(self, texto: str, recuperacion: str | None = None):
        """Un 'error grave' que se arregla solo a los pocos segundos."""
        self.personaje.detener_caminata()
        self.decir(texto, animo="errorgrave", duracion_ms=4500)
        QTimer.singleShot(4800, lambda: self._fin_glitch(recuperacion))

    def _fin_glitch(self, recuperacion: str | None):
        if self.animo != "errorgrave":
            return
        self.exito()
        self.decir(recuperacion or random.choice(["...¡era broma! 😄 Ya estoy bien.", "Bip... bup... ¡listo! Todo en orden 😅",
                                                  "Reinicio exprés completado ✨"]))

    # ============================================================ volviste a la compu
    def _revisar_ausencia(self):
        s = segundos_sin_usar()
        if s is None:
            return
        if s >= 600 and not self._ausente:
            self._ausente = True
            self._ausente_desde = time.time() - s
        elif self._ausente and s < 15:
            self._ausente = False
            self._bienvenida((time.time() - self._ausente_desde) / 60)

    def _bienvenida(self, minutos: float):
        if self.programador.evento("volver"):
            return
        if self.no_molestar or (self.foco and self.foco.activo):
            return
        if self.silenciado or not self.personaje.isVisible() or (self.globo.isVisible() and self.globo.modo_entrada):
            return
        if self.personaje.dormido:
            self.personaje.despertar()
            self._actualizar_texto_dormir()
            texto = random.choice(["¡Ah! ¡Volviste! 👋 Me había quedado dormid{o} esperándote 😅",
                                   "¿Eh? ¡Hola! 👋 Estaba soñando con píxeles 😴"])
        elif minutos >= 90:
            texto = random.choice(["¡Cuánto tiempo! 👋 Ya te extrañaba.", "¡Volviste después de un buen rato! 😄"])
        else:
            texto = random.choice(["¡Volviste! 👋", "¡Hola de nuevo! 😄", "¡Ey, volviste! Te estaba esperando 👋"])
        hoy = [r for r in self.programador.proximos() if r.fecha_hora.date() == datetime.now().date()]
        if hoy:
            texto += f"\nTe quedan {len(hoy)} recordatorio{'s' if len(hoy) > 1 else ''} para hoy ⏰"
        self.poner_animo("normal")
        self.decir(texto, estado="alerta")

    # ======================================================= estado de la PC en el globo
    def mostrar_estado_pc(self):
        self.poner_animo("normal")
        self.decir(self.monitor.resumen_html(), titulo="📊 Así anda la PC", html=True, duracion_ms=20000,
                   botones=[("👍 Gracias", None), ("Ver detalle", lambda: self.ventana_sistema().mostrar())])

    # ============================================================== ventanas
    def _ventana(self, clave: str, crear):
        """Las ventanas se crean recién la primera vez que se usan (arranque más rápido)."""
        if clave not in self._ventanas:
            self._ventanas[clave] = crear()
        return self._ventanas[clave]

    def ventana_chat(self):
        from .modulos.chat import VentanaChat
        return self._ventana("chat", lambda: VentanaChat(self))

    def ventana_recordatorios(self):
        from .modulos.recordatorios import VentanaRecordatorios
        return self._ventana("recordatorios", lambda: VentanaRecordatorios(self, self.programador))

    def ventana_busqueda(self):
        from .modulos.busqueda import VentanaBusqueda
        return self._ventana("busqueda", lambda: VentanaBusqueda(self, self.indice))

    def ventana_sistema(self):
        from .modulos.sistema import VentanaSistema
        return self._ventana("sistema", lambda: VentanaSistema(self, self.monitor))

    def ventana_ajustes(self):
        from .ajustes import VentanaAjustes
        return self._ventana("ajustes", lambda: VentanaAjustes(self))

    def _alternar_pizarra(self):
        if self.pizarra.cantidad == 0 and not self.pizarra.isVisible():
            self.pizarra.nueva_nota()
            self.decir("Te armé la pizarra con una nota en blanco. ¡Escribí lo que quieras! 📌")
        else:
            self.pizarra.alternar()

    def _registrar_atajos(self):
        self.atajos.quitar_todos()
        if not self.atajos.disponible:
            return
        for clave, funcion, accion, texto in (
                ("busqueda_atajo", lambda: self.ventana_busqueda().mostrar(), self.accion_buscar, "🔍  Buscar archivos"),
                ("ocr_atajo", self.ocr.capturar, self.accion_ocr, "🔠  Copiar texto de la pantalla"),
                ("microfono_atajo", self._escuchar_por_atajo, self.accion_micro, "🎤  Hablarme")):
            atajo = (self.config[clave] or "").strip()
            if not atajo:
                continue
            error = self.atajos.registrar(atajo, funcion)
            if error:
                print(f"[atajos] {error}")
            else:
                accion.setText(f"{texto}  ({atajo})")

    def _revisar_indice(self):
        if self.indice.necesita_actualizar() and not self.indice.indexando:
            self.indice.reindexar()
        self._timer_indice.start(30 * 60_000)

    def _indice_listo(self, total: int, segundos: float):
        if self._indice_era_nuevo and not self.silenciado:
            self._indice_era_nuevo = False
            self.exito()
            self.decir(f"¡Listo! Indexé {total:,} archivos en {segundos:.0f} s 🗂️\n".replace(",", ".")
                       + "Ahora podés buscarlos al instante" + (
                           f" con {self.config['busqueda_atajo']}." if self.atajos.disponible else "."))

    def ajustes_cambiados(self, genero_anterior: str | None = None):
        """Se llama al guardar en Ajustes: aplica todo sin reiniciar."""
        temas.aplicar(temas.desde_config(self.config))
        genero = self.config["asistente_genero"]
        if genero_anterior and genero != genero_anterior and self.config["skin"] in ("default", "bita"):
            self.config["skin"] = "bita" if genero == "mujer" else "default"
            self.config.guardar()
            self._recargar_skin()
            self.decir("¿Qué tal me veo? ✨ Ya me acostumbro a ser yo 😄" if genero == "mujer"
                       else "¡Listo! Volví a mi look de siempre 😎")
        self.accion_paseo.setChecked(bool(self.config["paseo_automatico"]))
        self.accion_habla.blockSignals(True)
        self.accion_habla.setChecked(bool(self.config["habla_activa"]))
        self.accion_habla.blockSignals(False)
        if not self.config["habla_activa"]:
            self.hablador.detener()
        self._reiniciar_inactividad()
        self.frases.reprogramar()
        self.apps.actualizar()
        self._registrar_atajos()
        if "chat" in self._ventanas:
            self._ventanas["chat"].refrescar()

    def _menu_abierto(self):
        """Mientras mirás su menú, se queda pensando."""
        if self.personaje.isVisible() and not self.personaje.dormido and self.animo == "normal":
            self._pensando_por_menu = True
            self.pensar(ocupado=False)

    def _menu_cerrado(self):
        if self._pensando_por_menu and self.animo == "pensando" and not self._pensando_ocupado:
            self.poner_animo("normal")
        self._pensando_por_menu = False

    def _abrir_carpeta(self, ruta):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(ruta))):
            self.error(f"No pude abrir la carpeta:\n{ruta}")

    def _abrir_carpeta_skins(self):
        self._abrir_carpeta(carpetas_skins()[0])
        self._explicar_skins()

    def _explicar_skins(self):
        sueltos = archivos_sueltos_en_skins()
        if sueltos:
            self.error("Veo imágenes sueltas en la carpeta skins (" + ", ".join(sueltos[:3])
                       + ("..." if len(sueltos) > 3 else "") + ").\n"
                       "Tienen que ir dentro de una subcarpeta, por ejemplo skins\\gato\\idle.gif",
                       titulo="Casi, casi")
        else:
            self.decir("Creá una carpeta (ej. \"gato\") y poné adentro tus GIFs. Solo idle.gif es obligatorio.\n"
                       "Básicas: hablar, caminar, alerta, dormir, arrastrar.\n"
                       "Ánimos: pensando, tonto, desafiante, errorgrave, enojado "
                       "(cada uno con su versión ...hablar.gif).\n"
                       "Después elegila en Apariencia.",
                       titulo="Apariencias con GIFs", persistente=True)

    def _llenar_menu_skins(self):
        self.sub_skins.clear()
        grupo = QActionGroup(self.sub_skins)
        for nombre in listar_skins():
            act = QAction(nombre, self.sub_skins, checkable=True)
            act.setChecked(nombre == self.config["skin"])
            act.triggered.connect(lambda _=False, n=nombre: self._cambiar_skin(n))
            grupo.addAction(act)
            self.sub_skins.addAction(act)
        self.sub_skins.addSeparator()
        a = self.sub_skins.addAction("📂  Abrir carpeta de apariencias")
        a.triggered.connect(self._abrir_carpeta_skins)
        a = self.sub_skins.addAction("❓  ¿Cómo agrego una?")
        a.triggered.connect(self._explicar_skins)

    # ============================================================ reacciones
    def _toque(self):
        """Cada clic, al instante: si son muchos seguidos, se enoja."""
        self.frases.clics_hoy += 1
        ahora = time.monotonic()
        self._clics = [t for t in self._clics if ahora - t < VENTANA_CLICS_SEG] + [ahora]
        if len(self._clics) >= CLICS_PARA_ENOJARSE:
            self._clics.clear()
            self._ignorar_clic_hasta = ahora + 0.6
            frases = FRASES["sigue_clic"] if self.animo == "enojado" else FRASES["clics"]
            self.enojarse(random.choice(frases))

    def _doble_clic(self):
        if time.monotonic() < getattr(self, "_ignorar_clic_hasta", 0):
            return
        if self.globo.isVisible() and self.globo.modo_entrada:
            self.globo.ocultar()
            return
        self.abrir_chat()

    def _al_hacer_clic(self):
        ahora = time.monotonic()
        if ahora < getattr(self, "_ignorar_clic_hasta", 0):
            return

        if self.personaje.dormido:
            self.personaje.despertar()
            self._actualizar_texto_dormir()
            self._despertadas = [t for t in self._despertadas if ahora - t < VENTANA_DESPERTADAS_SEG] + [ahora]
            if len(self._despertadas) >= DESPERTADAS_PARA_ENOJARSE:
                self._despertadas.clear()
                self.enojarse(random.choice(FRASES["despertado_mucho"]))
            else:
                self.decir(random.choice(FRASES["despertar"]))
        elif self.animo == "errorgrave":
            self.decir(random.choice(FRASES["reiniciando"]))
            QTimer.singleShot(2500, self._reiniciado)
        elif self.animo == "enojado":
            self.decir(random.choice(FRASES["sigue_clic"]))
        elif self.animo == "tonto":
            self.decir(random.choice(FRASES["tonto_clic"]))
        elif self.animo == "pensando":
            self.decir(random.choice(FRASES["pensando_clic"]))
        elif self.globo.isVisible():
            self.globo.ocultar()
            self.personaje.cambiar_estado(self.personaje.estado_base)
        elif random.random() < 0.12 and self.ensenar():
            pass   # de vez en cuando, en vez de una frase, te enseña algo
        elif random.random() < 0.38:
            self.frases.reaccion_clic()   # una reacción cortita
        else:
            self.frases.contar()

    def _reiniciado(self):
        if self.animo == "errorgrave":
            self.exito()
            self.decir(random.choice(FRASES["reiniciado"]))

    def _decime_algo(self):
        """Piensa un ratito y después cuenta algo."""
        self.pensar()
        QTimer.singleShot(random.randint(1000, 2000), lambda: self.frases.contar(pensando=True))

    def _probar_pensando(self):
        self.pensar()
        QTimer.singleShot(3000, lambda: self.responder("¡Ya sé! 💡 Pensé durante 3 segundos enteros. "
                                                       "Así voy a contestar cuando haga cosas que tardan."))

    def _consejo_espontaneo(self):
        if self.puede_hablar_solo() and not self.personaje.caminando:
            if not self.ensenar():
                return   # ya vio todos: no hace falta seguir programando
        self._timer_consejo.start(random.randint(25, 45) * 60_000)

    def _globo_cerrado(self):
        if self._aviso_pendiente:          # cerraste el aviso: ya no hace falta insistir
            self._aviso_pendiente = None
            self._timer_aviso.stop()

    def _aviso_ignorado(self):
        if not self._aviso_pendiente:
            return
        titulo, texto, botones = self._aviso_pendiente
        self._aviso_pendiente = None
        minutos = self.config["minutos_aviso_ignorado"]
        self.personaje.detener_caminata()
        self.decir(FRASES["aviso_ignorado"].format(min=f"{minutos:g}") + texto, titulo=titulo,
                   animo="enojado", persistente=True, botones=botones)

    def _saludo_inicial(self):
        if self._error_skin:
            self.error(self._error_skin, titulo="Ups")
            return
        if not self.config["primer_arranque_hecho"]:
            self.mostrar_bienvenida()
            return
        if self.silenciado:
            return
        hora = datetime.now().hour
        if 5 <= hora < 13:
            saludo = "¡Buen día"
        elif 13 <= hora < 20:
            saludo = "¡Buenas tardes"
        else:
            saludo = "¡Buenas noches"
        nombre = (self.config["nombre_usuario"] or "").strip()
        saludo += f", {nombre}!" if nombre else "!"
        hoy = datetime.now().strftime("%Y-%m-%d")
        primer_saludo_del_dia = self.config["ultimo_saludo"] != hoy
        self.config["ultimo_saludo"] = hoy
        self.config.guardar()
        if primer_saludo_del_dia and self.memoria.es_mi_cumple():
            self.decir(saludo_cumple(nombre), titulo="🎂 ¡Feliz cumple!", estado="alerta", duracion_ms=30000)
            if self.config["resumen_al_iniciar"]:
                QTimer.singleShot(32_000, self.contar_resumen)
            return
        if primer_saludo_del_dia and self.config["resumen_al_iniciar"]:
            self.contar_resumen()          # el primer saludo del día trae el resumen (clima, recordatorios...)
            return
        pendientes = len([r for r in self.programador.proximos() if r.fecha_hora.date() == datetime.now().date()])
        extra = f"\nHoy tenés {pendientes} recordatorio{'s' if pendientes != 1 else ''} ⏰" if pendientes else ""
        if primer_saludo_del_dia and self.config["clima_en_saludo"] and self.config["clima_ciudad"]:
            # primer saludo del día: piensa, mira el clima y te lo cuenta
            self.pensar()
            tareas.en_segundo_plano(
                self.clima.obtener,
                al_terminar=lambda d: self.responder(f"{saludo}{extra}\n{self.clima.texto(d)}", titulo="Buen comienzo"),
                al_fallar=lambda e: self.responder(f"{saludo} Ya estoy list{{o}}.{extra}"))
            return
        self.decir(f"{saludo} Ya estoy list{{o}}.{extra}\nDoble clic en mí para charlar, clic derecho para el menú.")

    def copiar_diagnostico(self):
        from .diagnostico import generar
        QApplication.clipboard().setText(generar(self.config))
        self.decir("Copié el diagnóstico 📋 (sin claves ni datos personales). Pegalo donde reportes el problema.",
                   titulo="Diagnóstico")

    def mostrar_bienvenida(self):
        """Bienvenida guiada (primer arranque, o desde el menú)."""
        from .primer_arranque import Bienvenida
        dlg = Bienvenida(self)
        self._ventanas["bienvenida"] = dlg
        resultado = dlg.exec()
        self._ventanas.pop("bienvenida", None)
        if resultado and dlg.configurar_voz_despues:
            v = self.ventana_ajustes()
            v.mostrar()
            v.ir_a("Voz del asistente")

    def aplicar_bienvenida(self):
        """Aplica en vivo lo elegido en la bienvenida."""
        temas.aplicar(temas.desde_config(self.config))
        self._aplicar_nombre()
        self._recargar_skin()
        self.apps.actualizar()
        self.frases.reprogramar()
        self._registrar_atajos()
        hoy = datetime.now().strftime("%Y-%m-%d")
        self.config["ultimo_saludo"] = hoy
        self.config.guardar()
        nombre = (self.config["nombre_usuario"] or "").strip()
        QTimer.singleShot(300, lambda: self.decir(
            f"¡Listo{', ' + nombre if nombre else ''}! Soy {{yo}}, tu nuev{{o}} compañer{{o}} 😊\n"
            "Doble clic en mí para charlar, clic derecho para el menú.", titulo="¡Hola!", estado="alerta"))

    def _seguir_con_globo(self):
        if self.globo.isVisible():
            self.globo.reposicionar(self.personaje.frameGeometry())

    def _al_activar_bandeja(self, motivo):
        if motivo in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._alternar_visible()

    # ============================================================== acciones
    def _alternar_visible(self):
        if self.personaje.isVisible():
            self.globo.ocultar()
            self.personaje.hide()
            self.accion_visible.setText("👀  Mostrar")
        else:
            self.personaje.show()
            self.accion_visible.setText("🙈  Ocultar")
            self.decir("¡Volví! 👋")

    def _alternar_sueno(self):
        if self.personaje.dormido:
            self.personaje.despertar()
            self.decir("¡Listo, despiert{o}!")
        else:
            self.globo.ocultar()
            self.poner_animo("normal")
            self.personaje.dormir()
        self._actualizar_texto_dormir()
        self._reiniciar_inactividad()

    def _actualizar_texto_dormir(self):
        self.accion_dormir.setText("☀️  Despertar" if self.personaje.dormido else "😴  Dormir")

    def _alternar_paseo(self, activo: bool):
        self.personaje.paseo_activo = activo
        if not activo:
            self.personaje.detener_caminata()
        self.config["paseo_automatico"] = activo
        self.config.guardar()

    def _cambiar_escala(self, escala: float):
        self.config["escala"] = escala
        self.config.guardar()
        self._recargar_skin()

    def _cambiar_skin(self, nombre: str):
        anterior = self.config["skin"]
        self.config["skin"] = nombre
        if self._recargar_skin():
            self.config.guardar()
            self.exito()
            self.decir("¿Qué tal mi nuevo look? ✨")
        else:
            self.config["skin"] = anterior

    def _recargar_skin(self) -> bool:
        try:
            skin = cargar_skin(self.config["skin"], float(self.config["escala"]))
        except Exception as e:  # skin mal armada: avisamos y seguimos con la actual
            self.error(f"No pude cargar esa apariencia:\n{e}", titulo="Ups")
            return False
        self.personaje.aplicar_skin(skin)
        if self.bandeja:
            self.bandeja.setIcon(skin.icono)
        self._seguir_con_globo()
        self._guardar_posicion()
        return True

    # ============================================================ inactividad
    def _reiniciar_inactividad(self):
        minutos = float(self.config["dormir_tras_minutos"] or 0)
        hora = datetime.now().hour
        if minutos > 0 and (hora >= 23 or hora < 6):
            minutos = max(2.0, minutos / 2)      # de noche le da sueño más rápido
        self._timer_inactividad.stop()
        if minutos > 0:
            self._timer_inactividad.start(int(minutos * 60_000))

    def _dormirse(self):
        # no se duerme si está mostrando algo o si tiene un ánimo especial
        if self.globo.isVisible() or self.animo != "normal":
            self._timer_inactividad.start(60_000)
            return
        if self.puede_hablar_solo() and random.random() < 0.7:
            self.decir(random.choice(["🥱 Me está dando sueño...", "🥱 Creo que voy a descansar los ojos un ratito...",
                                      "🥱 Uaaah... cinco minutitos y vuelvo."]), estado="dormir", duracion_ms=3000)
            QTimer.singleShot(3300, self._dormirse_ya)
        else:
            self._dormirse_ya()

    def _dormirse_ya(self):
        if self.animo != "normal" or (self.globo.isVisible() and self.globo.modo_entrada):
            return
        self.globo.ocultar()
        self.personaje.dormir()
        self._actualizar_texto_dormir()

    # ================================================================ salida
    def _guardar_posicion(self):
        self.config["posicion"] = [self.personaje.x(), self.personaje.y()]
        self.config.guardar()

    # ======================================================== útiles del día a día
    def preguntar(self, texto: str):
        """Hace una pregunta al cerebro como si la hubieras escrito en el chat."""
        self.abrir_chat()
        self._chat_enviar(texto)

    def contar_resumen(self):
        from .modulos.resumen import armar
        self.pensar()
        self.decir("Armando tu resumen... 📋", estado="pensando", duracion_ms=3000)
        tareas.en_segundo_plano(armar, self, al_terminar=self._resumen_listo,
                                al_fallar=lambda e: self.error(f"No pude armar el resumen 😵\n{e}"))

    def _resumen_listo(self, texto: str):
        self.exito()
        self.config["ultimo_resumen"] = datetime.now().strftime("%Y-%m-%d")
        self.config.guardar()
        self.responder(markdown_simple(voz.aplicar(texto, self.config)), titulo="📋 Resumen del día", html=True,
                       duracion_ms=45000, botones=[("👍 Gracias", None),
                                                   ("⏰ Recordatorios", lambda: self.ventana_recordatorios().mostrar())])

    def _llenar_menu_foco(self):
        m = self.menu_foco
        m.clear()
        if self.foco.estado:
            m.addAction(f"⏳  {self.foco.estado_texto().replace('**', '')}").setEnabled(False)
            m.addAction("⏹  Terminar").triggered.connect(self.foco.terminar)
            return
        for minutos in (25, 50, 15):
            m.addAction(f"▶  {minutos} minutos").triggered.connect(lambda _=False, x=minutos: self.foco.iniciar(x))
        n = self.foco.hechos_hoy()
        if n:
            m.addSeparator()
            m.addAction(f"Hoy: {n} bloque{'s' if n > 1 else ''} 💪").setEnabled(False)

    def abrir_ajustes(self, seccion: str | None = None):
        v = self.ventana_ajustes()
        v.mostrar()
        if seccion:
            v.ir_a(seccion)

    def ocultar_un_rato(self, minutos: int = 30):
        self.globo.ocultar()
        self.personaje.hide()
        self.accion_visible.setText("👀  Mostrar")
        QTimer.singleShot(minutos * 60_000, lambda: (self.personaje.show(), self.accion_visible.setText("🙈  Ocultar"))
                          if not self.personaje.isVisible() and not self.no_molestar else None)

    def _quizas_recien_prendida(self):
        """Recordatorios "la próxima vez que prenda la compu": una vez por arranque de Windows."""
        try:
            import psutil
            arranque = int(psutil.boot_time())
        except Exception:  # noqa: BLE001
            return
        if self.config.datos.get("ultimo_arranque") != arranque:
            self.config["ultimo_arranque"] = arranque
            self.config.guardar()
            self.programador.evento("iniciar")

    # ------------------------------------------------------------ no molestar
    def _pantalla_completa(self, activa: bool):
        if not self.config["no_molestar_pantalla_completa"]:
            return
        if activa and not self.no_molestar:
            self.no_molestar = True
            self._visible_antes_no_molestar = (self.personaje.isVisible(), self.pizarra.isVisible())
            self.globo.ocultar()
            self.personaje.hide()
            self.pizarra.hide()
        elif not activa and self.no_molestar:
            self.no_molestar = False
            personaje, pizarra = self._visible_antes_no_molestar
            if personaje:
                self.personaje.show()
            if pizarra:
                self.pizarra.show()
            pendientes, self._pendientes_no_molestar = self._pendientes_no_molestar, []
            if pendientes and personaje:
                if len(pendientes) == 1:
                    titulo, texto = pendientes[0]
                    self.notificar(titulo, "Mientras estabas en pantalla completa:\n" + texto)
                else:
                    lista = "\n".join(f"• {t}: {x}" if t else f"• {x}" for t, x in pendientes[:8])
                    self.notificar(f"📬 Te perdiste {len(pendientes)} avisos",
                                   "Mientras estabas en pantalla completa pasó esto:\n" + lista)

    # ------------------------------------------------------------ micrófono
    def _escuchar_por_atajo(self):
        if not (self.globo.isVisible() and self.globo.modo_entrada):
            self.abrir_chat()
        self.escuchar()

    def escuchar(self):
        if not self.config["microfono"]:
            self.decir("El micrófono está apagado en Ajustes → Micrófono 🎤")
            return
        if self.microfono.escuchando:
            self.microfono.detener()
            return
        faltan = faltan_paquetes()
        if faltan:
            self.error("Para escucharte me faltan unos paquetes 🎤\nCerrame y ejecutá *instalar.bat* de nuevo "
                       "(o en una consola: pip install vosk sounddevice).", titulo="🎤 Micrófono", persistente=True)
            return
        if not hay_modelo():
            self.decir("Para entenderte sin internet necesito bajar un modelo de voz en español (unos 40 MB, una sola "
                       "vez). ¿Lo bajo ahora?", titulo="🎤 Micrófono", persistente=True, botones=[
                           ("⬇️ Bajarlo", self._bajar_modelo), ("Ahora no", None)])
            return
        if not self.globo.isVisible() or not self.globo.modo_entrada:
            self.abrir_chat()
        self.hablador.detener()
        self.personaje.poner_insignia("🎤")
        self.globo.entrada.setPlaceholderText("🎤 Te escucho... (tocá 🎤 para cortar)")
        self.globo.btn_micro.setText("⏹")
        self.microfono.set_dispositivo(self.config["microfono_dispositivo"])
        self.microfono.escuchar()

    def _bajar_modelo(self):
        self.pensar()
        self.decir("Bajando el modelo de voz... 0% ⬇️", estado="pensando", persistente=True)
        self.microfono.descargar_modelo()

    def _micro_progreso(self, pct: int):
        if pct % 5 == 0:
            self.globo.mostrar(f"Bajando el modelo de voz... {pct}% ⬇️", self.personaje.frameGeometry(),
                               persistente=True)

    def _micro_descargado(self, error: str):
        if error:
            self.error(f"No pude bajar el modelo de voz 😵\n{error}")
            return
        self.exito()
        self.decir("¡Listo! Ya te puedo escuchar 🎤 Tocá el 🎤 en el chat (o usá el atajo) y hablame.",
                   estado="alerta", botones=[("🎤 Probar", self.escuchar)])

    def _micro_parcial(self, texto: str):
        if self.globo.isVisible() and self.globo.modo_entrada:
            self.globo.entrada.setText(texto)

    def _micro_final(self, texto: str):
        self.globo.entrada.clear()
        texto = texto.strip()
        if texto:
            self._chat_enviar(texto[:1].upper() + texto[1:])

    def _micro_termino(self, motivo: str):
        self.personaje.poner_insignia("")
        self.globo.entrada.setPlaceholderText("Escribime acá...")
        self.globo.btn_micro.setText("🎤")
        if self.foco.estado:
            self.foco._tic()
        if motivo == "silencio":
            self.globo.entrada.setPlaceholderText("No te escuché 🙉 Tocá 🎤 para probar de nuevo")
        elif motivo == "faltan_paquetes":
            self.error("Me faltan los paquetes del micrófono (pip install vosk sounddevice) 🎤")
        elif motivo:
            self.error(motivo)

    # ------------------------------------------------------------ voz
    def mover_boca(self, ms: int):
        """Mientras suena la voz, el personaje mueve la boca."""
        if self.personaje.isVisible() and not self.personaje.dormido and not self.personaje.caminando:
            self.personaje.cambiar_estado(self._animacion_hablar(), duracion_ms=ms + 200)

    def _alternar_habla(self, activa: bool):
        self.config["habla_activa"] = activa
        self.config.guardar()
        if activa:
            self.hablador.hablar("¡Listo! Ahora te hablo en voz alta 🔊", forzar=True)
            self.decir("¡Listo! Ahora te hablo en voz alta 🔊 (la voz se elige en Ajustes → Voz del asistente)",
                       hablar=False)
        else:
            self.hablador.detener()
            self.decir("Ok, vuelvo a hablar solo por escrito 🤐", hablar=False)

    def salir(self):
        self._guardar_posicion()
        self.pizarra.guardar()
        self.atajos.quitar_todos()
        self.indice.cancelar()
        self.telegram.detener()
        self.microfono.detener()
        self.hablador.detener()
        if self.bandeja:
            self.bandeja.hide()
        self.globo.hide()
        self.personaje.hide()
        self.app.quit()
