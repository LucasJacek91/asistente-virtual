"""Portapapeles inteligente: cuando copiás algo, a veces te ofrece una mano.
  • una fecha/hora ("viernes 18 hs reunión") → crear el recordatorio
  • un link (copiado fuera del navegador) → abrirlo
  • un texto en inglés → traducirlo
  • una cuenta ("1250*3+18") → el resultado
Cada ofrecimiento trae "🚫 No me ofrezcas esto" para apagarlo (se reactiva en Ajustes → Útiles)."""
import re
import time

from PySide6.QtCore import QObject, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication

from ..tareas import en_segundo_plano
from . import calculos, traductor
from .fechas import cuando_amigable, interpretar
from .reacciones import NAVEGADORES

ESPERA_ENTRE_OFERTAS_SEG = 40
NOMBRES = {"fecha": "fechas", "link": "links", "ingles": "textos en inglés", "cuenta": "cuentas"}


class Portapapeles(QObject):
    def __init__(self, asistente):
        super().__init__()
        self.asistente = asistente
        self.clip = QApplication.clipboard()
        self._propio = ""
        self._ultimo = ""
        self._ultima_oferta = 0.0
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._analizar)
        self.clip.dataChanged.connect(lambda: self._timer.start(700))   # algunas apps copian varias veces

    def cfg(self, clave):
        return self.asistente.config[clave]

    def copiar(self, texto: str, avisar: bool = True):
        self._propio = texto
        self.clip.setText(texto)
        if avisar:
            self.asistente.decir("📋 ¡Copiado! Pegalo con Ctrl+V.", duracion_ms=2500)

    def _activo(self, tipo: str) -> bool:
        return bool(self.cfg("portapapeles")) and tipo not in (self.cfg("portapapeles_apagados") or [])

    def tipo_de(self, texto: str, proceso: str = "") -> tuple[str, object] | None:
        """Qué es lo que se copió. Devuelve (tipo, dato) o None."""
        t = texto.strip()
        if not t or len(t) > 1500:
            return None
        if re.fullmatch(r"https?://\S+", t):
            if any(proceso.startswith(n) for n in NAVEGADORES):
                return None                                   # lo copiaste del navegador: ya sabés abrirlo
            return "link", t
        if len(t) < 30 and re.fullmatch(r"[\d\s.,+\-*/x×÷()%^]+", t) and re.search(r"\d\s*[+\-*/x×÷^]\s*\(?\d", t):
            try:
                r = calculos.calcular(t)
            except (ValueError, ZeroDivisionError, OverflowError):
                r = None
            if r:
                return "cuenta", r
        if len(t) <= 140 and "\n" not in t.strip():
            datos = interpretar(t)
            tiene_fecha = re.search(r"\d{1,2}[:/]\d{1,2}|\b\d{1,2}\s*(hs|h|am|pm)\b|\b(lunes|martes|mi[eé]rcoles|jueves|"
                                    r"viernes|s[aá]bado|domingo|mañana|pasado mañana|hoy)\b|\b\d{1,2} de [a-z]+", t.lower())
            if datos and tiene_fecha and datos["cuando"].timestamp() > time.time():
                return "fecha", datos
        if 12 <= len(t) <= 600 and traductor.parece_ingles(t):
            return "ingles", t
        return None

    def _analizar(self):
        texto = self.clip.text()
        if not texto or texto == self._propio or texto == self._ultimo:
            return
        self._ultimo = texto
        a = self.asistente
        if time.time() - self._ultima_oferta < ESPERA_ENTRE_OFERTAS_SEG:
            return
        if not a.puede_hablar_solo() or (a.globo.isVisible() and a.globo.modo_entrada):
            return
        proceso = a.vigia.proceso if getattr(a, "vigia", None) else ""
        res = self.tipo_de(texto, proceso)
        if not res or not self._activo(res[0]):
            return
        tipo, dato = res
        self._ultima_oferta = time.time()
        no = ("🚫 No me ofrezcas esto", lambda: self._apagar(tipo))
        a.poner_animo("normal")
        if tipo == "link":
            corto = dato if len(dato) < 60 else dato[:57] + "..."
            a.decir(f"Copiaste un link 🔗\n{corto}", titulo="📋 Portapapeles", duracion_ms=9000, botones=[
                ("🌐 Abrirlo", lambda: QDesktopServices.openUrl(QUrl(dato))), no])
        elif tipo == "cuenta":
            a.decir(f"Esa cuenta da **{dato}** 🧮", titulo="📋 Portapapeles", duracion_ms=9000, botones=[
                ("📋 Copiar resultado", lambda: self.copiar(re.sub(r"[*_]", "", str(dato)))), no])
        elif tipo == "fecha":
            texto_r = dato["texto"] if dato["texto"] != "Recordatorio" else texto.strip()[:80]
            a.decir(f"¿Querés que te lo recuerde? ⏰\n«{texto_r}» — {cuando_amigable(dato['cuando'])}",
                    titulo="📋 Copiaste una fecha", duracion_ms=12000, botones=[
                        ("⏰ Sí, recordámelo", lambda: self._crear_recordatorio(texto_r, dato)), no])
        elif tipo == "ingles":
            a.decir("Eso parece estar en inglés 🇬🇧 ¿Te lo traduzco?", titulo="📋 Portapapeles", duracion_ms=9000,
                    botones=[("🌐 Traducir", lambda: self.traducir(dato)), no])

    def _crear_recordatorio(self, texto: str, datos: dict):
        r = self.asistente.programador.agregar(texto, datos["cuando"], datos["repetir"])
        self.asistente.exito()
        self.asistente.decir(f"¡Anotado! Te aviso {r.descripcion()} ✍️")

    def traducir(self, texto: str):
        a = self.asistente
        a.pensar()
        en_segundo_plano(traductor.traducir, texto, a.cerebro, "es",
                         al_terminar=lambda r: self._traducido(r),
                         al_fallar=lambda e: a.error(f"No pude traducir 😵\n{e}"))

    def _traducido(self, traduccion: str):
        a = self.asistente
        a.exito()
        a.responder(f"🌐 {traduccion}", titulo="Traducción", duracion_ms=25000, botones=[
            ("📋 Copiar", lambda: self.copiar(traduccion)), ("👍 Gracias", None)])

    def _apagar(self, tipo: str):
        apagados = list(self.cfg("portapapeles_apagados") or [])
        if tipo not in apagados:
            apagados.append(tipo)
        self.asistente.config["portapapeles_apagados"] = apagados
        self.asistente.config.guardar()
        self.asistente.decir(f"Listo, no te ofrezco más nada con {NOMBRES.get(tipo, tipo)} 🤐\n"
                             "(Se vuelve a activar en Ajustes → Útiles)")
