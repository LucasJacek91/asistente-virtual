"""Reacciona a lo que estás haciendo: programas, sitios, juegos, música, reuniones y sesiones largas.
Habla poco: cada regla tiene su propia espera y además hay una espera general (Ajustes → Útiles).
Cada comentario trae un botón para que no te vuelva a decir eso."""
import random
import re
import time
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer

from ..inactividad import segundos_sin_usar

NAVEGADORES = ("chrome", "firefox", "msedge", "opera", "brave", "vivaldi", "iexplore", "arc", "librewolf", "waterfox")

# clave, dónde mirar ("proceso" o "sitio" = título de una pestaña del navegador), patrón, frases, extras
REGLAS = [
    ("youtube", "sitio", r"youtube", [
        "¿Qué estás mirando en YouTube? 📺 Si es un tutorial, anotá lo importante en la pizarra 📌",
        "YouTube 📺 ...«un video más y sigo», ¿no? 😏",
        "Si encontrás un video bueno, mandámelo... ah, no tengo ojos 😅 Disfrutalo igual 📺"], {}),
    ("streaming", "sitio", r"netflix|prime video|disney\+|star\+|\bmax\b|paramount\+|crunchyroll|\bflow\b|mubi", [
        "¡Hora de serie! 🍿 Yo me quedo calladit{o}.", "¿Qué estás mirando? 🍿 Después contame si está buena.",
        "Modo pochoclo activado 🍿 Si la ponés en pantalla completa, me escondo."], {}),
    ("mails", "sitio", r"gmail|outlook\.|hotmail|correo|bandeja de entrada|inbox", [
        "¿Revisando mails? 📧 Si alguno hay que contestarlo después, decime y te armo un recordatorio.",
        "Mails, mails, mails 📧 Ánimo, que la bandeja de entrada no se vacía sola."], {}),
    ("whatsapp", "sitio", r"whatsapp", [
        "¡Saludos a quien sea que te esté escribiendo! 💬", "WhatsApp 💬 ...¿chisme nuevo? 👀"], {}),
    ("programacion_web", "sitio", r"github|gitlab|stack overflow|stackoverflow|docs\.python|mdn web docs", [
        "¿Investigando código? 👨‍💻 Si encontrás la solución, anotala en la pizarra para la próxima 📌",
        "Stack Overflow, el mejor amigo de quien programa 😄"], {}),
    ("compras", "sitio", r"mercado ?libre|amazon|tienda|carrito|aliexpress|temu|shein", [
        "¿De compras? 🛒 Si necesitás saber a cuánto está el dólar, preguntame.",
        "Mirando cositas para comprar 👀 ¿Lo necesitás o lo querés? 😏"], {}),
    ("twitch", "sitio", r"twitch|kick\.com", ["¿Mirando un stream? 🎮 ¡Que lo disfrutes!"], {}),
    ("redes", "sitio", r"instagram|facebook|tiktok|reddit|/ x$| x$|twitter|threads", [
        "Mmm... ¿redes sociales? 👀 No digo nada... ¿y si te aviso en 15 minutos? 😏",
        "Scroll, scroll, scroll... 📱 ¿Ponemos un límite? Te aviso en 15 minutos."],
     {"boton": ("⏰ Avisame en 15", "@recordar15:Ya pasaron 15 minutos en redes 😏")}),
    ("spotify", "proceso", r"^spotify", [
        "🎶 Qué temazo: «{titulo}»", "🎶 Sonando: «{titulo}». ¡Buen gusto!", "🎧 «{titulo}»... me dan ganas de bailar 💃"],
     {"espera_min": 25, "requiere": r" - "}),
    ("word", "proceso", r"^winword", [
        "¿Escribiendo? ✍️ Acordate de guardar seguido (Ctrl+G) 💾",
        "Word abierto ✍️ Si te bloqueás, escribí cualquier cosa y después corregís."], {}),
    ("excel", "proceso", r"^excel", [
        "¡Excel! 📊 ¿Sabías que Ctrl+; pone la fecha de hoy en una celda?",
        "Planillas 📊 Si necesitás una cuenta rápida, preguntame: «el 21% de 15000»."], {}),
    ("powerpoint", "proceso", r"^powerpnt", [
        "¿Preparando una presentación? 🎤 Cuando la proyectes me escondo solo, tranqui."], {}),
    ("outlook", "proceso", r"^(outlook|olk)", ["¿Revisando el correo? 📧 Yo te espero acá."], {}),
    ("codigo", "proceso", r"^(code|pycharm|idea|sublime_text|notepad\+\+|devenv|rider|webstorm|android studio|studio64|cursor)", [
        "¿Programando? 👨‍💻 Te dejo tranquil{o}... bueno, a vos 🤫",
        "Modo código 👨‍💻 Si querés concentrarte, decime «foco» y no hablo por 25 minutos.",
        "Recordá: el bug casi siempre está en la línea que jurás que está bien 🐛"], {}),
    ("godot", "proceso", r"^godot", ["¡Godot! 🎮 ¿Cómo viene ese juego?", "Haciendo un juego 🎮 ¡Qué lindo! ¿Me ponés de personaje? 😄"], {}),
    ("arte", "proceso", r"^(photoshop|gimp|krita|aseprite|blender|clipstudiopaint|paintdotnet|inkscape|illustrator|"
                        r"affinity)", ["¡Modo artista! 🎨 Que te salga hermoso.", "🎨 Creando cosas lindas... me encanta."], {}),
    ("obs", "proceso", r"^obs(64|32)?\.exe", [
        "¿Grabando o transmitiendo? 🎥 ¿Querés que me esconda para no salir en cámara?"],
     {"boton": ("🙈 Escondete", "@ocultar")}),
    ("discord", "proceso", r"^discord", ["¡Saludos a la banda de Discord! 🎧", "Discord 🎧 ¿Se viene partida?"], {}),
    ("taskmgr", "proceso", r"^taskmgr", ["¿Algo anda lento? 📊 Te muestro cómo anda la PC."],
     {"boton": ("📊 Mostrame", "@estado_pc")}),
    ("lanzadores", "proceso", r"^(steam|epicgameslauncher|battle\.net|riotclientux|eadesktop|ubisoftconnect|gog galaxy|"
                              r"galaxyclient|xboxpcapp)", [
        "¿Se viene un vicio? 🎮 Cuando entres al juego me escondo solo.",
        "¡A jugar! 🎮 Que ganes mucho."], {}),
    ("reunion", "proceso", r"^(zoom|teams|ms-teams|webex|skype)", [
        "¿Reunión? 🤫 Me quedo calladit{o} un rato."], {"silencio": 60}),
    ("reunion_web", "sitio", r"\bmeet\b|google meet|zoom|teams|jitsi", [
        "¿Reunión? 🤫 Me quedo calladit{o} un rato."], {"silencio": 60}),
    ("calculadora", "proceso", r"^(calculatorapp|calc|calculator)", [
        "¿Cuentas? 🧮 Yo también sé hacer: escribime «el 15% de 3000» o «10 km a millas»."], {}),
    ("descargas", "titulo_proceso", r"^explorer\.exe::(descargas|downloads)$", [
        "¿Revisando Descargas? 🧹 Te ayudo a limpiarla si querés."],
     {"boton": ("🧹 Ayudame", "@descargas")}),
]


class Reacciones(QObject):
    def __init__(self, asistente, vigia):
        super().__init__()
        self.asistente = asistente
        self.vigia = vigia
        self._ultima: dict[str, float] = {}
        self._ultima_general = time.time() - 4 * 60     # no comenta nada en los primeros minutos
        self._pendiente: tuple[str, str] | None = None
        self._estable = QTimer(self)
        self._estable.setSingleShot(True)
        self._estable.timeout.connect(self._evaluar)
        self.quieto_hasta = 0.0                          # reuniones: no habla solo hasta esta hora
        vigia.ventana.connect(self._ventana)
        # sesión larga frente a la compu
        self._inicio_sesion = time.time()
        self._timer_sesion = QTimer(self)
        self._timer_sesion.timeout.connect(self._revisar_sesion)
        if segundos_sin_usar() is not None:
            self._timer_sesion.start(60_000)

    def cfg(self, clave):
        return self.asistente.config[clave]

    def _ventana(self, proceso: str, titulo: str):
        self._pendiente = (proceso, titulo)
        self._estable.start(5000)                         # que la ventana quede adelante al menos 5 segundos

    def _evaluar(self):
        if not self._pendiente:
            return
        proceso, titulo = self._pendiente
        if (self.vigia.proceso, self.vigia.titulo) != (proceso, titulo):
            return
        a = self.asistente
        # recordatorios "cuando abra..."
        a.programador.evento("abrir", f"{proceso} {titulo}".lower())
        if not self.cfg("reacciones") or self.vigia.en_pantalla_completa:
            return
        regla = self.regla_para(proceso, titulo)
        if not regla:
            return
        clave, _, _, frases, extra = regla
        if clave in (self.cfg("reacciones_apagadas") or []):
            return
        ahora = time.time()
        if extra.get("silencio"):
            self.quieto_hasta = ahora + extra["silencio"] * 60
        if ahora - self._ultima.get(clave, 0) < extra.get("espera_min", 60) * 60:
            return
        if ahora - self._ultima_general < float(self.cfg("reacciones_cada_minutos") or 8) * 60:
            return
        if not a.puede_hablar_solo(ignorar_quieto=bool(extra.get("silencio"))) or a.globo.isVisible():
            return
        self._ultima[clave] = self._ultima_general = ahora
        cancion = re.sub(r"\s+", " ", titulo).strip()
        texto = random.choice(frases).replace("{titulo}", cancion)
        botones = []
        if "boton" in extra:
            etiqueta, accion = extra["boton"]
            botones.append((etiqueta, lambda: self._accion(accion)))
        botones.append(("🚫 No me avises de esto", lambda: self._apagar(clave)))
        a.poner_animo("normal")
        a.decir(texto, duracion_ms=9000, botones=botones)

    @staticmethod
    def regla_para(proceso: str, titulo: str):
        p, t = proceso.lower(), titulo.lower()
        es_navegador = any(p.startswith(n) for n in NAVEGADORES)
        for regla in REGLAS:
            clave, donde, patron, _, extra = regla
            if donde == "sitio":
                if not es_navegador:
                    continue
                pagina = re.sub(r"\s[-—–]\s(google chrome|mozilla firefox|microsoft​? edge|opera|brave|vivaldi)$", "", t)
                pagina = re.sub(r"\s[-—–]\s[^-—–]*(edge|chrome|firefox)[^-—–]*$", "", pagina)
                if not re.search(patron, pagina):
                    continue
            elif donde == "proceso":
                if not re.search(patron, p):
                    continue
            elif donde == "titulo_proceso":
                if not re.search(patron, f"{p}::{t}"):
                    continue
            if extra.get("requiere") and not re.search(extra["requiere"], titulo):
                continue
            return regla
        return None

    def _accion(self, accion: str):
        a = self.asistente
        if accion.startswith("@recordar"):
            m = re.match(r"@recordar(\d+):(.+)", accion)
            a.programador.agregar(m.group(2), datetime.now() + timedelta(minutes=int(m.group(1))))
            a.decir(f"Dale, te aviso en {m.group(1)} minutos ⏰")
        elif accion == "@ocultar":
            a.ocultar_un_rato(30)
        elif accion == "@estado_pc":
            a.mostrar_estado_pc()
        elif accion == "@descargas":
            a.descargas.revisar(pedido=True)

    def _apagar(self, clave: str):
        apagadas = list(self.cfg("reacciones_apagadas") or [])
        if clave not in apagadas:
            apagadas.append(clave)
        self.asistente.config["reacciones_apagadas"] = apagadas
        self.asistente.config.guardar()
        self.asistente.decir("Entendido, no te digo más nada de eso 🤐 (se vuelve a activar en Ajustes → Útiles)")

    # ------------------------------------------------------------ sesión larga
    def _revisar_sesion(self):
        sin_usar = segundos_sin_usar()
        if sin_usar is None:
            return
        if sin_usar > 5 * 60:                          # una pausa de 5 minutos reinicia la cuenta
            self._inicio_sesion = time.time()
            return
        horas = float(self.cfg("aviso_sesion_larga_horas") or 0)
        if horas <= 0 or time.time() - self._inicio_sesion < horas * 3600:
            return
        a = self.asistente
        if self.vigia.en_pantalla_completa or not a.puede_hablar_solo() or a.globo.isVisible():
            return
        self._inicio_sesion = time.time() - (horas * 3600 - 30 * 60)   # si no hace la pausa, insiste en 30 min
        total = int((time.time() - self._inicio_sesion) // 3600) or int(horas)
        a.decir(random.choice([
            f"Llevás más de {total} hora{'s' if total > 1 else ''} seguidas en la compu 😮 ¿Una pausa?",
            "¡Ey! Hace rato que no parás 🙆 Levantate, estirate, tomá agua. Yo te espero.",
            "Tus ojos me pidieron que te diga: «¡descanso, por favor!» 👀"]),
            titulo="⏸ Pausa", estado="alerta", duracion_ms=20000, botones=[
                ("🙆 Voy", lambda: self._pausa_aceptada()),
                ("⏰ En 15 min", lambda: a.programador.agregar("Pausa: levantate y estirate 🙆",
                                                                datetime.now() + timedelta(minutes=15)))])

    def _pausa_aceptada(self):
        self._inicio_sesion = time.time()
        self.asistente.decir("¡Bien ahí! 🙌 Acá te espero.")
