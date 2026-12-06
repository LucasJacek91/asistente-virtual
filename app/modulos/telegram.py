"""El asistente en tu celular, con un bot de Telegram (gratis).

Cómo se configura (Ajustes → Celular):
  1. En Telegram, hablale a @BotFather, mandale /newbot y seguí los pasos. Te da un "token".
  2. Pegá el token en Ajustes → Celular y tocá "Vincular". Te muestra un código.
  3. Mandale ese código a tu bot desde el celular. ¡Listo!

Después:
  • te manda los recordatorios y avisos al celu (siempre, o solo cuando no estás en la compu)
  • le podés escribir como en el chat: "recordame a las 18 sacar la ropa", "anotá comprar pan", "¿cómo anda la PC?"
Solo responde al chat vinculado: si otra persona encuentra tu bot, la ignora.
"""
import random
import re
import threading

from PySide6.QtCore import QObject, Qt, Signal

from ..red import ErrorRed, get_json, post_json
from ..tareas import en_segundo_plano
from ..texto import sin_formato
from .charla import responder as charla_responder


class Telegram(QObject):
    _llego = Signal(int, str, str)         # chat_id, texto, nombre (llega desde el hilo de escucha)
    estado_cambiado = Signal(str)

    def __init__(self, asistente):
        super().__init__()
        self.asistente = asistente
        self._hilo: threading.Thread | None = None
        self._parar = threading.Event()
        self._offset = 0
        self.codigo = ""                    # código para vincular (se genera en Ajustes)
        self.estado = "apagado"
        self._llego.connect(self._mensaje, Qt.QueuedConnection)
        if self.token:
            self.iniciar()

    # -------------------------------------------------------------- config
    def cfg(self, clave):
        return self.asistente.config[clave]

    @property
    def token(self) -> str:
        return (self.cfg("telegram_token") or "").strip()

    @property
    def vinculado(self) -> bool:
        return bool(self.cfg("telegram_chat"))

    def _url(self, metodo: str) -> str:
        return f"{(self.cfg('telegram_api') or 'https://api.telegram.org').rstrip('/')}/bot{self.token}/{metodo}"

    def _poner_estado(self, estado: str):
        self.estado = estado
        self.estado_cambiado.emit(estado)

    # -------------------------------------------------------------- escuchar
    def iniciar(self):
        if not self.token or (self._hilo and self._hilo.is_alive()):
            return
        self._parar.clear()
        self._hilo = threading.Thread(target=self._bucle, name="telegram", daemon=True)
        self._hilo.start()

    def detener(self):
        self._parar.set()
        self._poner_estado("apagado")

    def reiniciar(self):
        self.detener()
        if self._hilo:
            self._hilo.join(timeout=0.2)
        self._hilo = None
        self.iniciar()

    def nuevo_codigo(self) -> str:
        self.codigo = f"{random.randint(1000, 9999)}"
        self.iniciar()
        return self.codigo

    def desvincular(self):
        self.asistente.config["telegram_chat"] = 0
        self.asistente.config.guardar()

    def _bucle(self):
        errores = 0
        self._poner_estado("conectando")
        while not self._parar.is_set():
            try:
                r = get_json(self._url("getUpdates"), {"timeout": 25, "offset": self._offset,
                                                       "allowed_updates": '["message"]'}, timeout=35)
                errores = 0
                if self.estado != "conectado":
                    self._poner_estado("conectado")
                for upd in r.get("result", []):
                    self._offset = upd["update_id"] + 1
                    msg = upd.get("message") or {}
                    texto = msg.get("text") or ""
                    chat = (msg.get("chat") or {}).get("id")
                    nombre = (msg.get("from") or {}).get("first_name", "")
                    if chat and texto:
                        self._llego.emit(int(chat), texto, nombre)
            except ErrorRed as e:
                if "401" in str(e) or "404" in str(e):
                    self._poner_estado("token inválido")
                    return
                errores += 1
                self._poner_estado("sin conexión")
                self._parar.wait(min(60, 5 * errores))
            except Exception:  # noqa: BLE001 - el hilo no se puede morir por un mensaje raro
                self._parar.wait(10)

    # -------------------------------------------------------------- mensajes
    def _mensaje(self, chat: int, texto: str, nombre: str):
        a = self.asistente
        vinculado = int(self.cfg("telegram_chat") or 0)
        if not vinculado:
            if self.codigo and texto.strip() == self.codigo:
                a.config["telegram_chat"] = chat
                a.config.guardar()
                self.codigo = ""
                self.enviar(f"¡Listo{', ' + nombre if nombre else ''}! 🎉 Ya estamos vinculados. Te voy a mandar los "
                            "recordatorios por acá, y podés escribirme como en la compu.\nProbá: «¿qué tengo hoy?»",
                            chat=chat)
                a.exito()
                a.decir("¡Vinculé tu celular! 📱🎉 Ahora te puedo escribir por Telegram.", estado="alerta")
                self.estado_cambiado.emit(self.estado)
            else:
                self.enviar("Hola 👋 Para vincularme, mandame el código que aparece en Ajustes → Celular "
                            "del asistente en tu compu.", chat=chat)
            return
        if chat != vinculado:
            return                     # no es tu chat: no respondemos nada
        t = texto.strip()
        if t in ("/start", "/ayuda", "/help"):
            self.enviar("Puedo hacer lo mismo que en la compu 😊\n• recordame a las 18 sacar la ropa\n"
                        "• anotá comprar pan\n• ¿qué tengo hoy?\n• ¿cómo anda la PC?\n• ¿a cuánto está el dólar?\n"
                        "• contame un chiste")
            return
        # chistes, curiosidades...: se los mandamos en texto
        charlita = charla_responder(t, (self.cfg("nombre_usuario") or "").strip())
        if charlita and charlita[1].get("contar"):
            self.enviar(self._texto_de_categoria(charlita[1]["contar"]))
            return
        en_segundo_plano(a.cerebro.procesar, t, al_terminar=self._respondido,
                         al_fallar=lambda e: self.enviar(f"Uy, no pude responder 😵 {e}"))

    def _texto_de_categoria(self, cat: str) -> str:
        frases = self.asistente.frases
        _, item = frases.elegir(cat)
        if item is None:
            return "No se me ocurre nada ahora 😅"
        if cat == "trivia":
            pregunta, opciones, correcta, dato = item
            return f"❓ {pregunta}\n" + "\n".join(f"• {o}" for o in opciones) + f"\n\n(Respuesta: {opciones[correcta]}. {dato})"
        if isinstance(item, tuple):
            return f"{frases.completar(item[0])}\n\n...{frases.completar(item[1])}"
        if isinstance(item, dict):
            return frases.completar(item["texto"])
        return frases.completar(item)

    def _respondido(self, r):
        from .. import voz
        if r.texto:
            self.enviar(sin_formato(voz.aplicar(r.texto, self.asistente.config)))
        elif r.despues:
            self.enviar("Eso te lo muestro en la compu 😉")
            r.despues()

    # -------------------------------------------------------------- enviar
    def enviar(self, texto: str, chat: int | None = None):
        chat = chat or int(self.cfg("telegram_chat") or 0)
        if not self.token or not chat or not texto:
            return
        texto = re.sub(r"\n{3,}", "\n\n", texto)[:4000]
        en_segundo_plano(post_json, self._url("sendMessage"), {"chat_id": chat, "text": texto}, None, 15,
                         al_terminar=lambda _r: None, al_fallar=lambda e: print(f"[telegram] {e}"))

    def enviar_si_corresponde(self, texto: str) -> bool:
        """Para recordatorios y avisos: según Ajustes (siempre / si no estás / nunca)."""
        modo = self.cfg("telegram_enviar") or "ausente"
        if not self.vinculado or modo == "nunca":
            return False
        a = self.asistente
        lejos = getattr(a, "_ausente", False) or getattr(a, "no_molestar", False)
        if modo == "siempre" or lejos:
            nombre = (self.cfg("asistente_nombre") or "Bit").strip()
            self.enviar(f"🤖 {nombre}: {sin_formato(texto)}")
            return True
        return False

    def probar(self, al_terminar, al_fallar):
        """Para el botón de Ajustes: valida el token."""
        def pedir():
            info = get_json(self._url("getMe"), timeout=10)
            return (info.get("result") or {}).get("username", "?")
        en_segundo_plano(pedir, al_terminar=al_terminar, al_fallar=al_fallar)


