"""Memoria: lo que el asistente sabe de vos y lo último que charlaron.

Todo queda en tu PC, en memoria.json (carpeta de datos). Se ve y se borra en Ajustes → Memoria,
o escribiendo en el chat "¿qué sabés de mí?" / "olvidate de ..." / "olvidá todo".

Aprende de dos formas:
  • de lo que escribís en el chat ("me llamo...", "mi cumple es el 3 de mayo", "me gusta el mate"...)
  • de las preguntas con botones que hace al charlar ("¿playa o montaña?")
"""
import json
import random
import re
import unicodedata
from datetime import date, datetime

from PySide6.QtCore import QObject, Signal

from ..rutas import carpeta_datos
from .fechas import MESES

MAX_CHARLA = 40

# (clave, regex sobre el texto original, plantilla para mostrar). El grupo 1 es el valor.
_V = r"([^.!?\n]{2,60}?)"          # un valor corto
_FIN = r"\s*(?:[.!?]|,|\s+y\s+(?:vos|tu|a vos)\b|$)"
PATRONES = [
    ("nombre", r"\b(?:me llamo|mi nombre es|llamame)\s+([A-Za-zÁÉÍÓÚÑáéíóúñü]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+)?)\b",
     "Te llamás {v}"),
    ("ciudad", r"\bvivo en\s+" + _V + _FIN, "Vivís en {v}"),
    ("trabajo", r"\btrabajo\s+(?:de|como|en)\s+" + _V + _FIN, "Trabajás {p} {v}"),
    ("estudio", r"\bestudio\s+" + _V + _FIN, "Estudiás {v}"),
    ("equipo", r"\b(?:soy (?:hincha )?de|hincha de|banco a|simpatizo con)\s+(boca|river|racing|independiente|san lorenzo|"
               r"hurac[aá]n|v[eé]lez|estudiantes|gimnasia|newell'?s|rosario central|central|talleres|belgrano|lan[uú]s|"
               r"banfield|argentinos|platense|tigre|col[oó]n|uni[oó]n|godoy cruz|instituto|defensa|barracas|"
               r"atl[eé]tico tucum[aá]n|sarmiento|chacarita|nueva chicago|all boys|atlanta|quilmes|"
               r"el rojo|el xeneize|la academia|el cicl[oó]n|el millo)\b", "Sos de {v} ⚽"),
    ("mascota", r"\b(?:tengo un[ao]?|mi)\s+(perr[oa]|gat[oa]|conejo|loro|tortuga|hamster|h[aá]mster|pez|pececito|"
                r"canario|cobayo|hur[oó]n)\s+(?:que se llama|llamad[oa]|se llama|de nombre)\s+([A-Za-zÁÉÍÓÚÑáéíóúñ]+)",
     "Tenés {art} {g1} que se llama {v}"),
    ("familia", r"\bmi\s+(mam[aá]|pap[aá]|vieja|viejo|herman[oa]|novi[oa]|espos[oa]|mujer|marido|pareja|hij[oa]|"
                r"abuel[oa]|ti[oa]|prim[oa]|mejor amig[oa]|amig[oa]|compa[ñn]er[oa] de trabajo|jefe|jefa)\s+"
                r"se llama\s+([A-Za-zÁÉÍÓÚÑáéíóúñ]+)", "Tu {g1} se llama {v}"),
    ("favorito", r"\bmi\s+(color|comida|banda|cantante|m[uú]sica|pel[ií]cula|peli|serie|juego|videojuego|deporte|libro|"
                 r"animal|bebida|fruta|postre|estaci[oó]n|n[uú]mero|personaje|anime|lugar)\s+(?:favorit[oa]|preferid[oa])"
                 r"\s+(?:es|son)\s+" + _V + _FIN, "Tu {g1} favorit{a} es {v}"),
    ("no_gusta", r"\b(?:no me gusta(?:n)?|odio|detesto|no soporto|no banco)\s+" + _V + _FIN, "No te gusta{n} {v}"),
    ("gusta", r"(?<!no )\b(?:me gusta(?:n)?(?: mucho)?|me encanta(?:n)?|amo|soy fan de|me copa(?:n)?|me fascina(?:n)?)\s+"
              + _V + _FIN, "Te gusta{n} {v}"),
]
# valores que no son datos ("me gusta que me hables", "me encanta esto")
_IGNORAR = re.compile(r"^(?:que |cuando |como |esto|eso|esa|ese|tu |vos|hablar con vos|tu forma|lo que|mucho|"
                      r"poco|nada|todo|la idea|ayudarte|charlar con vos)", re.I)
_PALABRAS_NO_NOMBRE = {"un", "una", "algo", "que", "el", "la", "lo", "como", "cuando", "si", "no", "otra", "otro",
                       "mas", "más", "chiste", "curiosidad", "hola", "porque", "a", "de"}


def _sin_tildes(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def _limpiar(v: str) -> str:
    v = re.sub(r"\s+", " ", v).strip(" ,.;:!?¡¿\"'")
    v = re.sub(r"\s+(?:jaja\w*|jeje\w*|xd|lol)$", "", v, flags=re.I)
    return v


def interpretar_cumple(texto: str) -> tuple[int, int] | None:
    t = _sin_tildes(texto)
    if not re.search(r"\b(mi cumple|cumplo anos|naci el|mi cumpleanos)\b", t):
        return None
    m = re.search(r"\b(\d{1,2})\s*(?:de\s+)?(" + "|".join(MESES) + r")\b", t)
    if m:
        return int(m.group(1)), MESES.index(m.group(2)) + 1
    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})\b", t)
    if m:
        return int(m.group(1)), int(m.group(2))
    return None


class Memoria(QObject):
    cambiada = Signal()

    def __init__(self, asistente):
        super().__init__()
        self.asistente = asistente
        self.ruta = carpeta_datos() / "memoria.json"
        self.datos: dict[str, dict] = {}       # clave → {"valor", "texto", "fecha"}
        self.charla: list[dict] = []           # [{"role", "content"}] últimos mensajes
        self.cargar()

    # ------------------------------------------------------------------ archivo
    def cargar(self):
        try:
            d = json.loads(self.ruta.read_text(encoding="utf-8"))
            self.datos = dict(d.get("datos", {}))
            self.charla = list(d.get("charla", []))[-MAX_CHARLA:]
        except (OSError, json.JSONDecodeError, AttributeError):
            pass

    def guardar(self):
        guardar_charla = bool(self.asistente.config["memoria_charlas"])
        datos = {"datos": self.datos, "charla": self.charla[-MAX_CHARLA:] if guardar_charla else []}
        tmp = self.ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(datos, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.ruta)
        self.cambiada.emit()

    @property
    def activa(self) -> bool:
        return bool(self.asistente.config["memoria_activa"])

    # ------------------------------------------------------------------ datos
    def recordar(self, clave: str, valor: str, texto: str):
        if not self.activa:
            return
        self.datos[clave] = {"valor": valor, "texto": texto, "fecha": date.today().isoformat()}
        self.guardar()

    def dato(self, clave: str) -> str | None:
        d = self.datos.get(clave)
        return d["valor"] if d else None

    def olvidar(self, clave: str):
        if self.datos.pop(clave, None) is not None:
            self.guardar()

    def olvidar_todo(self):
        self.datos.clear()
        self.charla.clear()
        self.guardar()

    def olvidar_texto(self, texto: str) -> list[str]:
        """'olvidate de que me gusta el mate' → borra lo que coincida. Devuelve lo borrado."""
        t = _sin_tildes(texto)
        borrados = []
        for clave, d in list(self.datos.items()):
            detalle = _sin_tildes(clave.split(":", 1)[-1].replace("_", " "))
            if (_sin_tildes(d["valor"]) in t or (len(t) > 3 and t in _sin_tildes(d["texto"]))
                    or (len(detalle) > 3 and re.search(r"\b" + re.escape(detalle) + r"\b", t))):
                borrados.append(d["texto"])
                del self.datos[clave]
        if borrados:
            self.guardar()
        return borrados

    def cumple(self) -> tuple[int, int] | None:
        v = self.dato("cumple")
        if v and re.fullmatch(r"\d{1,2}/\d{1,2}", v):
            d, m = v.split("/")
            return int(d), int(m)
        return None

    def es_mi_cumple(self) -> bool:
        c = self.cumple()
        return bool(c) and (date.today().day, date.today().month) == c

    def lista(self) -> list[tuple[str, str]]:
        """[(clave, texto)] ordenado por fecha (lo más nuevo primero)."""
        return [(k, d["texto"]) for k, d in sorted(self.datos.items(), key=lambda x: x[1].get("fecha", ""),
                                                    reverse=True)]

    # ------------------------------------------------------------------ chat
    def guardar_mensajes(self, historial: list[dict]):
        if not self.activa or not self.asistente.config["memoria_charlas"]:
            return
        self.charla = [m for m in historial if m.get("role") in ("user", "assistant")][-MAX_CHARLA:]
        self.guardar()

    # ------------------------------------------------------------------ aprender
    def aprender(self, texto: str) -> list[str]:
        """Busca datos sobre vos en lo que escribiste. Devuelve lo que aprendió (para contarlo)."""
        texto = re.sub(r"[,.]?\s*y\s+(?:vos|tu|a vos|a ti)\s*\??\s*$", "", texto.strip(), flags=re.I)
        if not self.activa or len(texto) > 400 or texto.endswith("?"):
            return []
        aprendido = []
        if c := interpretar_cumple(texto):
            dia, mes = c
            if 1 <= dia <= 31 and 1 <= mes <= 12:
                self.recordar("cumple", f"{dia}/{mes}", f"Tu cumple es el {dia} de {MESES[mes - 1]} 🎂")
                aprendido.append(f"tu cumple es el {dia} de {MESES[mes - 1]} 🎂")
        for clave, patron, plantilla in PATRONES:
            for m in re.finditer(patron, texto, re.I):
                g = m.groups()
                if len(g) == 2:
                    detalle, valor = _limpiar(g[0]).lower(), _limpiar(g[1])
                else:
                    detalle, valor = "", _limpiar(g[0])
                if not valor or _IGNORAR.match(valor):
                    continue
                if clave == "nombre":
                    if valor.lower() in _PALABRAS_NO_NOMBRE or len(valor) < 2:
                        continue
                    valor = valor[:1].upper() + valor[1:]
                if clave in ("mascota", "familia"):
                    valor = valor[:1].upper() + valor[1:]
                prep = ""
                if clave == "trabajo":
                    prep = re.search(r"trabajo\s+(de|como|en)", texto, re.I).group(1).lower()
                plural = valor.split()[0].lower() in ("los", "las", "unos", "unas") if valor.split() else False
                texto_dato = plantilla.format(v=valor, g1=detalle, p=prep, n="n" if plural else "",
                                              art="una" if detalle.endswith("a") else "un",
                                              a="a" if detalle.endswith(("a", "ión", "ion")) or detalle in (
                                                  "comida", "banda", "música", "musica", "película", "pelicula",
                                                  "peli", "serie", "bebida", "fruta", "estación") else "o")
                clave_final = clave
                if clave in ("gusta", "no_gusta"):
                    clave_final = f"{clave}:{_sin_tildes(valor)[:30]}"
                    # si antes le gustaba y ahora no (o al revés), lo dejamos al día
                    opuesto = ("no_gusta" if clave == "gusta" else "gusta") + ":" + _sin_tildes(valor)[:30]
                    self.datos.pop(opuesto, None)
                elif clave in ("mascota", "familia", "favorito"):
                    clave_final = f"{clave}:{_sin_tildes(detalle)}"
                anterior = self.dato(clave_final)
                if anterior and _sin_tildes(anterior) == _sin_tildes(valor):
                    continue
                self.recordar(clave_final, valor, texto_dato)
                aprendido.append(texto_dato[:1].lower() + texto_dato[1:])
                if clave == "nombre":
                    self._poner_nombre(valor)
        return aprendido

    def _poner_nombre(self, nombre: str):
        from ..tareas import en_hilo_principal

        def poner():
            self.asistente.config["nombre_usuario"] = nombre
            self.asistente.config.guardar()
        en_hilo_principal(poner)

    def aprender_opcion(self, clave: str, pregunta: str, eleccion: str):
        """Respuesta a una pregunta con botones ('¿Playa o montaña?' → 'Montaña')."""
        eleccion = re.sub(r"^[^\wÁÉÍÓÚÑáéíóúñ¿¡]+", "", eleccion).strip()
        pregunta = re.sub(r"\s+", " ", pregunta).strip()
        if len(pregunta) > 70:
            pregunta = pregunta[:67] + "..."
        self.recordar(f"pref:{clave}", eleccion, f"{pregunta} → {eleccion}")

    # ------------------------------------------------------------------ usar
    def resumen_para_ia(self) -> str:
        if not self.activa or not self.datos:
            return ""
        lineas = [d["texto"] for _, d in sorted(self.datos.items())][:40]
        return ("Lo que sabés del usuario (usalo con naturalidad, sin recitarlo; si te cuenta algo nuevo de sí "
                "mismo, guardalo con la herramienta recordar_dato):\n- " + "\n- ".join(lineas))

    def que_se(self) -> str:
        if not self.datos:
            return ("Todavía no sé casi nada de vos 🙈 Contame cosas: *me gusta el mate*, *mi cumple es el 3 de mayo*, "
                    "*tengo un perro que se llama Toby*, *soy de Racing*...")
        items = self.lista()
        lineas = [f"- {t}" for _, t in items[:25]]
        mas = f"\n...y {len(items) - 25} cosas más (están en Ajustes → Memoria)." if len(items) > 25 else ""
        return ("Esto es lo que sé de vos 🧠:\n" + "\n".join(lineas) + mas +
                "\n\nSi querés que me olvide algo decime *olvidate de ...* o *olvidá todo*.")

    def recuerdo(self) -> str | None:
        """Una frase espontánea usando lo que sabe ('¿Cómo anda Toby?')."""
        if not self.activa or not self.datos:
            return None
        opciones = []
        for clave, d in self.datos.items():
            v = d["valor"]
            if clave.startswith("mascota:"):
                opciones += [f"¿Cómo anda {v}? 🐾 Mandale saludos de mi parte.",
                             f"Me acordé de {v}... ¿ya le diste de comer hoy? 🐾"]
            elif clave.startswith("familia:"):
                rel = clave.split(":", 1)[1]
                opciones.append(f"¿Cómo anda {v}, tu {rel}? 😊")
            elif clave.startswith("gusta:"):
                opciones += [f"Me acuerdo que te gusta {v}. ¿Hace cuánto que no te das ese gusto? 😋",
                             f"Pensaba en vos y en {v}... ¿sigue siendo de tus cosas favoritas? 😄"]
            elif clave.startswith("favorito:"):
                cat = clave.split(":", 1)[1]
                opciones.append(f"Tengo anotado que tu {cat} favorit{'a' if cat.endswith('a') else 'o'} es {v}. "
                                "¿Sigue firme o hubo cambios? 🤔")
            elif clave == "equipo":
                opciones += [f"¿Cómo viene {v}? ⚽ Yo hincho en silencio, para no molestar.",
                             f"Si juega {v} esta semana avisame y te armo un recordatorio ⚽"]
            elif clave == "trabajo":
                opciones.append("¿Cómo viene el laburo hoy? 💼")
            elif clave == "estudio":
                opciones.append(f"¿Cómo vas con {v}? 📚 Si tenés que estudiar, te armo un modo foco.")
            elif clave == "ciudad":
                opciones.append(f"¿Qué tal está el día por {v}? 🌤")
            elif clave.startswith("pref:"):
                opciones.append(f"Me acuerdo que una vez elegiste «{v}» 😄 Lo tengo anotado.")
        dias = self.dias_para_cumple()
        if dias is not None and 0 < dias <= 30:
            opciones.append(f"Faltan {dias} días para tu cumple 🎂 ¿Ya pensaste qué vas a hacer?")
        return random.choice(opciones) if opciones else None

    def dias_para_cumple(self) -> int | None:
        c = self.cumple()
        if not c:
            return None
        hoy = date.today()
        try:
            prox = date(hoy.year, c[1], c[0])
            if prox < hoy:
                prox = date(hoy.year + 1, c[1], c[0])
        except ValueError:
            return None
        return (prox - hoy).days

    # ------------------------------------------------------------------ chat: comandos
    def comando(self, texto: str) -> str | None:
        n = _sin_tildes(texto).strip(" ¿?¡!.")
        if re.search(r"\b(que (?:sabes|sabe|recordas|te acordas) de mi|que sabes sobre mi|que te acordas de mi|"
                     r"que conoces de mi|quien soy yo|que sabes de mi vida)\b", n):
            return self.que_se()
        if re.fullmatch(r"(?:olvida|olvidate de|borra|borrá) (?:todo|todo lo que sabes(?: de mi)?|tu memoria|"
                        r"todo de mi)", n):
            self.olvidar_todo()
            return "Listo... 🫥 ¿Quién sos? ¿Dónde estoy? 😅 Borré todo lo que sabía de vos y nuestras charlas."
        m = re.match(r"^(?:olvida|olvidate|olvidá|olvídate|borra de tu memoria|no te acuerdes)\s+(?:de\s+)?(?:que\s+)?(.+)$",
                     n)
        if m:
            borrados = self.olvidar_texto(m.group(1))
            if borrados:
                return "Listo, me olvidé de esto 🫥:\n" + "\n".join(f"- {b}" for b in borrados)
            return "No tenía nada anotado sobre eso 🤔 Escribí *¿qué sabés de mí?* para ver lo que sé."
        if re.search(r"\b(cuanto falta para mi cumple|cuando es mi cumple|cuantos dias faltan para mi cumple)\b", n):
            dias = self.dias_para_cumple()
            if dias is None:
                return "¡No sé cuándo es tu cumple! 🙈 Decime algo como *mi cumple es el 3 de mayo*."
            if dias == 0:
                return "¡¡ES HOY!! 🎂🎉 ¡Feliz cumple!"
            c = self.cumple()
            return f"Tu cumple es el {c[0]} de {MESES[c[1] - 1]}: faltan **{dias} días** 🎂"
        return None


def saludo_cumple(nombre: str) -> str:
    return random.choice([
        f"🎂🎉 ¡¡FELIZ CUMPLE{', ' + nombre.upper() if nombre else ''}!! 🎉🎂\nQue sea un día buenísimo. Hoy no te reto por nada, lo prometo.",
        f"¡Hoy es tu cumple{', ' + nombre if nombre else ''}! 🥳 Te preparé una torta de píxeles: 🎂 (no se come, pero es con cariño).",
        f"🎈 ¡Feliz cumpleaños{', ' + nombre if nombre else ''}! Un año más de experiencia. Como los quesos y los vinos 🧀🍷",
    ])


def fecha_hoy_iso() -> str:
    return datetime.now().date().isoformat()
