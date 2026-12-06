"""Lo que el personaje cuenta solo (o cuando le pedís): charla, chistes, curiosidades, consejos...
El contenido está en app/contenido.py; tus propias frases se agregan en Ajustes → Charla.

Variables que se pueden usar dentro de una frase:
    {nombre} tu nombre   {hora} la hora   {dia} el día   {fecha} la fecha   {clima} el clima (corto)
    {cpu} {ram} uso de la compu   {notas} notas en la pizarra   {proximo} tu próximo recordatorio
"""
import random
import re
import time
from collections import deque
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer

from .. import contenido
from .fechas import DIAS, cuando_amigable, fecha_larga

LISTAS = {
    "charla": contenido.CHARLA, "chistes": contenido.CHISTES, "curiosidades": contenido.CURIOSIDADES,
    "bienestar": contenido.BIENESTAR, "productividad": contenido.PRODUCTIVIDAD, "atajos": contenido.ATAJOS,
    "motivacion": contenido.MOTIVACION, "acertijos": contenido.ACERTIJOS, "trivia": contenido.TRIVIA,
    "cumplidos": contenido.CUMPLIDOS, "dichos": contenido.DICHOS, "palabras": contenido.PALABRAS,
    "desafios": contenido.DESAFIOS, "historias": contenido.HISTORIAS,
}
TITULOS = {"chistes": "😂 Un chiste", "acertijos": "🧩 Acertijo", "trivia": "❓ Trivia", "curiosidades": "🧠 ¿Sabías que...?", "bienestar": "🌿 Pausa",
           "productividad": "🚀 Tip", "atajos": "⌨️ Atajo útil", "motivacion": "✨", "cumplidos": "💛",
           "dichos": "📜 Como dice el dicho...", "palabras": "📖 Palabra linda", "desafios": "🎯 ¿Te animás?",
           "historias": "📚 Historias de {yo}", "recuerdos": "🧠 Me acordé..."}
OTRA = {"curiosidades": "🧠 Otra", "acertijos": "🧩 Otro", "trivia": "❓ Otra", "atajos": "⌨️ Otro", "motivacion": "✨ Otra",
        "bienestar": "🌿 Otro", "productividad": "🚀 Otro", "dichos": "📜 Otro", "palabras": "📖 Otra",
        "desafios": "🎯 Otro", "historias": "📚 Otra", "cumplidos": "💛 Otro"}


class _Valores(dict):
    def __missing__(self, clave):
        return "{" + clave + "}"


class Frases(QObject):
    def __init__(self, asistente):
        super().__init__()
        self.asistente = asistente
        self.recientes: deque = deque(maxlen=120)
        self.inicio = time.time()
        self.clics_hoy = 0
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._hablar_solo)
        self.reprogramar()

    def cfg(self, clave):
        return self.asistente.config[clave]

    def reprogramar(self):
        minutos = float(self.cfg("frases_cada_minutos") or 0)
        self._timer.stop()
        if minutos > 0:
            # un poco al azar para que no parezca un reloj
            self._timer.start(int(minutos * 60_000 * random.uniform(0.7, 1.3)))

    def activa(self, categoria: str) -> bool:
        return bool((self.cfg("frases_categorias") or {}).get(categoria, True))

    # ---------------------------------------------------------- variables
    def completar(self, frase: str) -> str:
        a = self.asistente
        ahora = datetime.now()
        valores = _Valores(nombre=(a.config["nombre_usuario"] or "").strip() or "che",
                           hora=ahora.strftime("%H:%M"), dia=DIAS[ahora.weekday()], fecha=fecha_larga(ahora.date()),
                           clics=str(self.clics_hoy))
        for marca in ("o", "os", "el", "un", "yo"):      # marcas de género: las resuelve voz.aplicar() al hablar
            valores[marca] = "{" + marca + "}"
        if getattr(a, "clima", None) and a.clima.ultimo:
            valores["clima"] = a.clima.texto(a.clima.ultimo, corto=True)
        if getattr(a, "monitor", None) and "cpu" in a.monitor.datos:
            valores["cpu"] = f"{a.monitor.datos['cpu']:.0f}%"
            valores["ram"] = f"{a.monitor.datos['ram']:.0f}%"
        if getattr(a, "pizarra", None) and a.pizarra.cantidad:
            valores["notas"] = str(a.pizarra.cantidad)
        if getattr(a, "programador", None):
            prox = a.programador.proximos()
            if prox:
                valores["proximo"] = f"\"{prox[0].texto}\", {cuando_amigable(prox[0].fecha_hora)}"
        try:
            return frase.format_map(valores)
        except (ValueError, IndexError, AttributeError):   # llaves mal puestas: la decimos tal cual
            return frase

    def _usable(self, item) -> bool:
        """Descarta lo que depende de datos que no hay (ej. {clima} sin internet) y lo dicho hace poco."""
        partes = [self._clave(item)] if not isinstance(item, tuple) or len(item) != 2 else list(item)
        for p in partes:
            texto = self.completar(p)
            quedan = [v for v in ("{nombre}", "{hora}", "{clima}", "{cpu}", "{ram}", "{notas}", "{proximo}")
                      if v in texto]
            if quedan:
                return False
        return self._clave(item) not in self.recientes

    @staticmethod
    def _clave(item) -> str:
        return item if isinstance(item, str) else (item[0] if isinstance(item, tuple) else item["texto"])

    # ------------------------------------------------------ según el contexto
    def contextuales(self) -> list:
        """Comentarios armados con lo que está pasando ahora (hora, clima, batería, uso de la PC...)."""
        a = self.asistente
        ahora = datetime.now()
        salida: list = []
        d = getattr(a, "monitor", None) and a.monitor.datos or {}
        if d.get("cpu", 0) >= 70:
            salida.append({"texto": f"Uf, la compu está haciendo fuerza (CPU al {d['cpu']:.0f}%). Yo también "
                                    "pienso fuerte cuando hace falta 💪", "accion": "pensar"})
        if d.get("ram", 0) >= 80:
            salida.append({"texto": f"La memoria está al {d['ram']:.0f}%... ¿muchas pestañas abiertas? 👀",
                           "animo": "desafiante"})
        bat = d.get("bateria")
        if bat and not bat["enchufada"] and 25 < bat["porcentaje"] < 50:
            salida.append(f"La batería está al {bat['porcentaje']:.0f}%. Todavía hay, pero tené el cargador "
                          "cerca 🔌")
        if bat and bat["enchufada"] and bat["porcentaje"] >= 99:
            salida.append("Batería al 100% y enchufada. Desenchufarla un rato la ayuda a durar más años 🔋")
        horas_prendida = d.get("encendida_hace", 0) / 3600
        if horas_prendida >= 8:
            salida.append(f"La compu está prendida hace {horas_prendida:.0f} horas. ¿Y vos hace cuánto que no te "
                          "levantás de la silla? 😅")
        if horas_prendida >= 72:
            salida.append({"texto": f"¡La compu lleva {horas_prendida / 24:.0f} días sin reiniciarse! Un reinicio "
                                    "de vez en cuando le hace bien 🔄", "accion": "saltar"})
        juntos = (time.time() - self.inicio) / 3600
        if juntos >= 2:
            salida.append(f"Llevamos {juntos:.0f} horas juntos hoy. ¡Qué buen equipo! 🤝")
        if self.clics_hoy >= 15:
            salida.append({"texto": f"Hoy me hiciste {self.clics_hoy} clics. ¿Me querés o me estás probando? 😏",
                           "animo": "desafiante"})
        if getattr(a, "pizarra", None):
            n = a.pizarra.cantidad
            if n >= 6:
                salida.append({"texto": f"Hay {n} notas en la pizarra... ¿hacemos limpieza? 📌", "animo": "tonto"})
        if getattr(a, "programador", None):
            hoy = [r for r in a.programador.proximos() if r.fecha_hora.date() == ahora.date()]
            if len(hoy) >= 2:
                salida.append(f"Hoy te quedan {len(hoy)} recordatorios. Vos tranqui, yo te aviso 😌")
            elif not hoy and 9 <= ahora.hour <= 18:
                salida.append("Hoy no te queda ningún recordatorio. ¡Día libre! (de recordatorios, eh) 😄")
        if getattr(a, "clima", None) and a.clima.ultimo:
            c = a.clima.ultimo.get("current", {})
            t, codigo = c.get("temperature_2m"), c.get("weather_code", 0)
            if t is not None and t >= 30:
                salida.append(f"Afuera hace {t:.0f}° 🥵 Agua, mucha agua.")
            elif t is not None and t <= 8:
                salida.append(f"Afuera hace {t:.0f}° 🥶 ¿Tenés con qué abrigarte?")
            if codigo in (61, 63, 65, 80, 81, 82, 95, 96, 99):
                salida.append("Está lloviendo afuera 🌧️ Día ideal para algo calentito ☕")
        if 0 <= ahora.hour < 5:
            salida.append({"texto": f"¡Son las {ahora:%H:%M}! ¿Qué hacemos despiertos a esta hora? 😤 "
                                    "Mañana te va a costar...", "animo": "enojado"})
        if ahora.weekday() == 0 and ahora.hour < 11:
            salida.append({"texto": "Lunes a la mañana... mi cerebro todavía está cargando ⏳", "animo": "tonto"})
        if ahora.weekday() == 4 and ahora.hour >= 15:
            salida.append({"texto": "Viernes a la tarde: se siente el finde en el aire 😎", "accion": "caminar"})
        return [x for x in salida if self._clave(x) not in self.recientes]

    # ------------------------------------------------------------- elegir
    def _momento(self) -> list[str]:
        ahora = datetime.now()
        h = ahora.hour
        franja = ("madrugada" if h < 6 else "manana" if h < 12 else "mediodia" if h < 14
                  else "tarde" if h < 19 else "noche")
        opciones = list(contenido.MOMENTOS[franja])
        dia = {0: "lunes", 2: "miercoles", 4: "viernes", 5: "sabado", 6: "domingo"}.get(ahora.weekday())
        if dia:
            opciones += contenido.MOMENTOS[dia]
        return opciones

    def fecha_especial(self) -> str | None:
        hoy = datetime.now()
        if hoy.timetuple().tm_yday == 256:
            return contenido.DIA_DEL_PROGRAMADOR
        return contenido.FECHAS.get(hoy.strftime("%d-%m"))

    def elegir(self, categoria: str | None = None):
        """Devuelve (categoría, item)."""
        if categoria is None:
            # 1) fecha especial, una vez por día
            hoy = datetime.now().strftime("%Y-%m-%d")
            if self.activa("fechas") and (f := self.fecha_especial()) and self.cfg("fecha_dicha") != hoy:
                self.asistente.config["fecha_dicha"] = hoy
                return "fechas", f
            # 2) a veces, un comentario sobre lo que está pasando
            if self.activa("charla") and random.random() < 0.3:
                contexto = self.contextuales()
                if contexto:
                    return "charla", random.choice(contexto)
            # 3) a veces algo según la hora o el día
            if self.activa("momentos") and random.random() < 0.18:
                usables = [m for m in self._momento() if self._usable(m)]
                if usables:
                    return "momentos", random.choice(usables)
            # 3b) algo que recuerda de vos
            memoria = getattr(self.asistente, "memoria", None)
            if self.activa("recuerdos") and memoria and random.random() < 0.12:
                if (r := memoria.recuerdo()) and r not in self.recientes:
                    return "recuerdos", r
            # 4) una categoría al azar, según su peso
            candidatas = [c for c in contenido.PESOS if self.activa(c)]
            if "propias" in candidatas and not self.cfg("frases"):
                candidatas.remove("propias")
            if not candidatas:
                return None, None
            categoria = random.choices(candidatas, weights=[contenido.PESOS[c] for c in candidatas])[0]
        lista = self.cfg("frases") if categoria == "propias" else LISTAS.get(categoria, [])
        usables = [x for x in lista if self._usable(x)] or [x for x in lista if self._clave(x) not in self.recientes] \
            or list(lista)
        if not usables:
            return None, None
        return categoria, random.choice(usables)

    # -------------------------------------------------------------- hablar
    def contar(self, categoria: str | None = None, espontaneo: bool = False, pensando: bool = False):
        """Elige algo y lo dice en un globo (con botones si corresponde)."""
        cat, item = self.elegir(categoria)
        if item is None:
            if not espontaneo:
                self.asistente.error("No tengo nada para contar en esa categoría 🤔 Revisá Ajustes → Charla.")
            return
        self.recientes.append(self._clave(item))
        a = self.asistente
        hablar = a.responder if pensando else a.decir
        shh = [("🤫 Shh", lambda: a.silenciar(60))] if espontaneo else []
        titulo = TITULOS.get(cat, "")

        if cat == "trivia":
            self._trivia(item, espontaneo)
        elif cat == "acertijos":
            pregunta, respuesta = self.completar(item[0]), self.completar(item[1])
            a.decir(pregunta, titulo=titulo, animo="desafiante", duracion_ms=25000, botones=[
                ("Me rindo 🏳️", lambda: self._revelar(respuesta)),
                ("¡Ya sé! 😎", lambda: self._revelar(respuesta, adivino=True)), *shh])
        elif cat == "palabras":
            palabra, significado = item
            a.decir(f"¿Sabés qué significa «{palabra}»? 🤔", titulo=titulo, duracion_ms=15000, botones=[
                ("¿Qué significa?", lambda: a.decir(f"📖 {palabra.capitalize()}: {significado}",
                                                    botones=[(OTRA["palabras"], lambda: self.contar("palabras"))],
                                                    duracion_ms=12000)),
                ("¡Ya sé! 😎", lambda: a.decir(f"¡Bien ahí! 👏 {palabra.capitalize()}: {significado}",
                                               animo="desafiante", duracion_ms=10000)), *shh])
        elif isinstance(item, tuple):                             # chiste: pregunta → remate
            pregunta, remate = self.completar(item[0]), self.completar(item[1])
            hablar(pregunta, titulo=titulo, duracion_ms=15000, botones=[
                ("¿Qué? 🤔", lambda: a.decir(remate, botones=[("😂 Otro", lambda: self.contar("chistes"))],
                                             duracion_ms=9000)), *shh])
        elif isinstance(item, dict):
            botones = [(etiqueta, (lambda r=respuesta, e=etiqueta: self._responder_opcion(r, item, e)))
                       for etiqueta, respuesta in item.get("opciones", [])]
            botones += [(OTRA[cat], lambda: self.contar(cat))] if cat in OTRA and not botones else []
            self.actuar(self.completar(item["texto"]), item, titulo=titulo,
                        botones=(botones + shh) or None, duracion_ms=20000 if item.get("opciones") else None,
                        pensando=pensando)
        else:
            botones = [(OTRA[cat], lambda: self.contar(cat))] if cat in OTRA else []
            hablar(self.completar(item), titulo=titulo, botones=(botones + shh) or None)

    def actuar(self, texto: str, meta: dict, titulo: str = "", botones=None, duracion_ms=None, pensando=False):
        """Dice algo con la animación que pide la frase (pensar, caminar, saltar, bostezo, glitch, ánimo)."""
        a = self.asistente
        accion, animo = meta.get("accion"), meta.get("animo")
        extra = {"titulo": titulo, "botones": botones}
        if duracion_ms:
            extra["duracion_ms"] = duracion_ms
        if accion == "pensar":
            a.pensar()
            QTimer.singleShot(1600, lambda: a.responder(texto, **extra))
        elif accion == "caminar":
            p = a.personaje
            area = p.area_pantalla()
            hacia = p.x() + random.choice([-1, 1]) * random.randint(110, 220)
            if hacia < area.left() + 20 or hacia > area.right() - p.width() - 20:
                hacia = p.x() - (hacia - p.x())
            p.caminar_hacia(hacia)
            QTimer.singleShot(1500, lambda: a.decir(texto, animo=animo, **extra))
        elif accion == "saltar":
            a.decir(texto, estado="alerta", **extra)
        elif accion == "bostezo":
            a.decir(texto, estado="dormir", **extra)
        elif accion == "glitch":
            a.glitch(texto)
        elif pensando:
            a.responder(texto, **extra)
        else:
            a.decir(texto, animo=animo, **extra)

    def _revelar(self, respuesta: str, adivino: bool = False):
        a = self.asistente
        if adivino:
            a.decir(f"¿Seguro? 😏 Era: {respuesta}", animo="desafiante",
                    botones=[("🧩 Otro", lambda: self.contar("acertijos"))], duracion_ms=9000)
        else:
            a.pensar()
            QTimer.singleShot(1000, lambda: a.responder(f"La respuesta es... {respuesta}",
                                                         botones=[("🧩 Otro", lambda: self.contar("acertijos"))],
                                                         duracion_ms=9000))

    def _trivia(self, item, espontaneo: bool):
        a = self.asistente
        pregunta, opciones, correcta, dato = item
        orden = list(range(len(opciones)))
        random.shuffle(orden)
        botones = [(opciones[i], (lambda i=i: self._respuesta_trivia(i == correcta, opciones[correcta], dato)))
                   for i in orden]
        if espontaneo:
            botones.append(("🤫", lambda: a.silenciar(60)))
        a.decir(f"¿A que no sabés esta? 😏\n{pregunta}", titulo="❓ Trivia", animo="desafiante",
                duracion_ms=30000, botones=botones)

    def _respuesta_trivia(self, acerto: bool, correcta: str, dato: str):
        a = self.asistente
        otra = [("❓ Otra", lambda: self.contar("trivia"))]
        if acerto:
            a.exito()
            a.decir(f"¡Correcto! 🎉 Era {correcta}.\n{dato}", estado="alerta", botones=otra, duracion_ms=10000)
        else:
            a.decir(f"¡Nop! 😏 Era {correcta}.\n{dato}", animo="desafiante", botones=otra, duracion_ms=10000)

    def _responder_opcion(self, respuesta: str, item: dict | None = None, etiqueta: str = ""):
        a = self.asistente
        if item and item.get("recordar") and getattr(a, "memoria", None):
            a.memoria.aprender_opcion(item["recordar"], self.completar(item["texto"]), etiqueta)
        if respuesta == "@chiste":
            self.contar("chistes")
        elif respuesta == "@curiosidad":
            self.contar("curiosidades")
        elif respuesta == "@chat":
            a.abrir_chat()
        elif respuesta == "@recordatorios":
            a.ventana_recordatorios().mostrar()
        elif respuesta == "@trivia":
            self.contar("trivia")
        elif respuesta == "@acertijo":
            self.contar("acertijos")
        elif respuesta == "@nombre":
            a.pedir_nombre()
        elif respuesta.strip() == "@nota" or respuesta.endswith("@nota"):
            texto = respuesta.replace("@nota", "").strip()
            a.pizarra.nueva_nota()
            if texto:
                a.decir(self.completar(texto))
        else:
            if m := re.search(r"@recordar(\d+):(.+)$", respuesta):
                a.programador.agregar(m.group(2).strip(), datetime.now() + timedelta(minutes=int(m.group(1))))
                respuesta = respuesta[:m.start()].strip()
            if "@pausa5" in respuesta:
                respuesta = respuesta.replace("@pausa5", "").strip()
                a.programador.agregar("Pausa: estirate un poco 🙆", datetime.now() + timedelta(minutes=5))
            a.decir(self.completar(respuesta))

    def reaccion_clic(self):
        """Una reacción cortita al hacer clic (con animación)."""
        lista = [x for x in contenido.REACCIONES_CLIC if self._usable(x)] or contenido.REACCIONES_CLIC
        item = random.choice(lista)
        self.recientes.append(self._clave(item))
        a = self.asistente
        if isinstance(item, dict):
            botones = [(etiqueta, (lambda r=respuesta, e=etiqueta: self._responder_opcion(r, item, e)))
                       for etiqueta, respuesta in item.get("opciones", [])]
            self.actuar(self.completar(item["texto"]), item, botones=botones or None,
                        duracion_ms=15000 if botones else None)
        else:
            a.decir(self.completar(item))

    def una(self) -> str | None:
        """Una frase simple (para quien necesite solo el texto)."""
        _, item = self.elegir("charla")
        return self.completar(item if isinstance(item, str) else self._clave(item)) if item else None

    def _hablar_solo(self):
        if self.asistente.puede_hablar_solo():
            self.contar(espontaneo=True)
        self.reprogramar()
