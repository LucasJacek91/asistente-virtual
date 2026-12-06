"""Modo foco (Pomodoro): bloques de concentración con descansos. Mientras dura, el personaje no habla solo
y muestra cuánto falta arriba de la cabeza."""
import random
import re
import time
from datetime import date

from PySide6.QtCore import QObject, QTimer, Signal

FRASES_INICIO = [
    "🎯 ¡Arrancamos! {m} minutos de foco total. Yo me quedo calladit{o} 🤫",
    "🎯 Modo foco activado: {m} minutos. ¡Vos podés! 💪 No te interrumpo.",
    "🎯 {m} minutos, una sola tarea. Te aviso cuando termine ⏳",
]
FRASES_FIN = [
    "🎉 ¡Terminó el bloque de foco! Te ganaste un descanso.",
    "⏰ ¡{m} minutos de foco cumplidos! Muy bien 👏",
    "🎯 ¡Bloque terminado! ¿Descansamos un ratito?",
]
FRASES_FIN_DESCANSO = [
    "☕ Se terminó el descanso. ¿Otro bloque?",
    "⏰ ¡Fin del recreo! ¿Seguimos?",
    "🔋 Descanso cumplido. ¿Vamos por otro bloque?",
]
IDEAS_DESCANSO = ["Levantate y estirate 🙆", "Tomá agua 💧", "Mirá por la ventana un ratito 👀",
                  "Caminá un poco por la casa 🚶", "Respirá profundo tres veces 🌬️"]


class Foco(QObject):
    cambiado = Signal()

    def __init__(self, asistente):
        super().__init__()
        self.asistente = asistente
        self.estado: str | None = None      # None, "foco" o "descanso"
        self.fin = 0.0
        self.minutos = 0
        self.tarea = ""
        self.seguidos = 0                   # bloques seguidos (cada 4, descanso largo)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tic)

    def cfg(self, clave):
        return self.asistente.config[clave]

    @property
    def activo(self) -> bool:
        return self.estado == "foco"

    def restante(self) -> int:
        return max(0, int(self.fin - time.time()))

    def hechos_hoy(self) -> int:
        registro = self.cfg("foco_hoy") or []
        return int(registro[1]) if len(registro) == 2 and registro[0] == date.today().isoformat() else 0

    def _sumar_hecho(self):
        self.asistente.config["foco_hoy"] = [date.today().isoformat(), self.hechos_hoy() + 1]
        self.asistente.config.guardar()

    # ---------------------------------------------------------------- control
    def iniciar(self, minutos: int | None = None, tarea: str = ""):
        a = self.asistente
        self.minutos = max(1, min(180, int(minutos or self.cfg("foco_minutos") or 25)))
        self.tarea = tarea.strip()
        self.estado = "foco"
        self.fin = time.time() + self.minutos * 60
        self._timer.start(1000)
        self._tic()
        texto = random.choice(FRASES_INICIO).replace("{m}", str(self.minutos))
        if self.minutos == 1:
            texto = texto.replace("1 minutos", "1 minuto")
        if self.tarea:
            texto += f"\nTarea: «{self.tarea}»"
        a.poner_animo("normal")
        a.personaje.fijar_estado_base("pensando")      # cara de concentración mientras dura
        a.decir(texto, titulo="Modo foco", duracion_ms=6000, botones=[("⏹ Cancelar", self.terminar)])
        self.cambiado.emit()

    def descansar(self, minutos: int | None = None):
        a = self.asistente
        if minutos is None:
            largo = self.seguidos and self.seguidos % 4 == 0
            minutos = int(self.cfg("foco_descanso_largo") if largo else self.cfg("foco_descanso")) or 5
        self.estado = "descanso"
        self.minutos = minutos
        self.fin = time.time() + minutos * 60
        self._timer.start(1000)
        self._tic()
        a.personaje.fijar_estado_base("idle")
        a.decir(f"☕ Descanso de {minutos} minutos. {random.choice(IDEAS_DESCANSO)}", duracion_ms=8000)
        self.cambiado.emit()

    def terminar(self, avisar: bool = True):
        estaba = self.estado
        self.estado = None
        self._timer.stop()
        a = self.asistente
        a.personaje.poner_insignia("")
        if a.personaje.estado_base == "pensando":
            a.personaje.fijar_estado_base("idle")
        if avisar and estaba:
            a.decir("Listo, cortamos el modo foco 👍" if estaba == "foco" else "Fin del descanso 👍")
        self.cambiado.emit()

    def _tic(self):
        if not self.estado:
            return
        r = self.restante()
        icono = "🎯" if self.estado == "foco" else "☕"
        self.asistente.personaje.poner_insignia(f"{icono} {r // 60:02d}:{r % 60:02d}")
        if r <= 0:
            self._terminado()

    def _terminado(self):
        a = self.asistente
        self._timer.stop()
        a.personaje.poner_insignia("")
        if self.estado == "foco":
            self.seguidos += 1
            self._sumar_hecho()
            self.estado = None
            a.personaje.fijar_estado_base("idle")
            largo = self.seguidos % 4 == 0
            minutos_descanso = int(self.cfg("foco_descanso_largo") if largo else self.cfg("foco_descanso")) or 5
            n = self.hechos_hoy()
            extra = f"\nHoy llevás {n} bloque{'s' if n > 1 else ''} 💪" if n > 1 else ""
            if largo:
                extra += "\nYa hiciste 4 seguidos: te toca un descanso largo 🛋️"
            a.notificar("🎯 Modo foco", random.choice(FRASES_FIN).replace("{m}", str(self.minutos)) + extra, botones=[
                (f"☕ Descanso {minutos_descanso} min", lambda: self.descansar(minutos_descanso)),
                ("🎯 Otro bloque", lambda: self.iniciar(self.cfg("foco_minutos"), self.tarea)),
                ("✔ Terminé", None)])
            if getattr(a, "telegram", None):
                a.telegram.enviar_si_corresponde("🎯 Terminó tu bloque de foco. ¡Descanso!")
        else:
            self.estado = None
            a.decir(random.choice(FRASES_FIN_DESCANSO), estado="alerta", persistente=True, botones=[
                ("🎯 Otro bloque", lambda: self.iniciar(self.cfg("foco_minutos"), self.tarea)),
                ("Por hoy, listo", lambda: a.decir("¡Buen trabajo hoy! 👏"))])
        self.cambiado.emit()

    def estado_texto(self) -> str:
        if not self.estado:
            n = self.hechos_hoy()
            return ("No hay ningún bloque de foco en marcha. Decime *foco 25* para arrancar 🎯"
                    + (f"\nHoy ya hiciste {n}." if n else ""))
        r = self.restante()
        que = "de foco" if self.estado == "foco" else "de descanso"
        return f"Faltan **{r // 60} min {r % 60:02d} s** {que} ⏳"

    # ---------------------------------------------------------------- chat
    def comando(self, n: str):
        """n: texto normalizado. Devuelve (texto, función a correr en el hilo principal) o None."""
        if re.search(r"\b(terminar|cortar|cancelar|parar|frenar|salir del|basta de|detener)\s+(el\s+)?"
                     r"(modo\s+)?(foco|pomodoro|descanso)\b", n):
            if not self.estado:
                return "No hay ningún modo foco en marcha 🤔", None
            return "Listo, cortamos 👍", lambda: self.terminar(avisar=False)
        if re.search(r"\b(cuanto falta|cuanto queda|cuanto me queda)\b", n) and self.estado:
            return self.estado_texto(), None
        m = re.search(r"\b(?:modo foco|foco|pomodoro|concentrarme|concentracion)\b(?:\s+(?:de|por|durante))?"
                      r"(?:\s+(\d{1,3})\s*(?:min|minutos|m)?)?(?:\s+(?:para|en)\s+(.+))?", n)
        if m and re.match(r"^(?:quiero\s+|arranca(?:r|me)?\s+|empeza(?:r)?\s+|activa(?:r)?\s+|inicia(?:r)?\s+|"
                          r"poneme\s+(?:en\s+)?|pone\s+|un\s+|vamos\s+|dale\s+)*(?:el\s+|un\s+)?"
                          r"(?:modo foco|foco|pomodoro|concentrarme|concentracion)", n):
            minutos = int(m.group(1)) if m.group(1) else None
            tarea = m.group(2) or ""
            return "", lambda: self.iniciar(minutos, tarea)
        if re.search(r"\b(descanso|un descanso|tomarme un descanso)\b", n) and self.estado == "foco":
            return "", lambda: (self.terminar(avisar=False), self.descansar())
        return None
