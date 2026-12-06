"""El "cerebro" del chat: comandos directos (sin IA) + charla con IA libre que usa herramientas.

Proveedores de IA (Ajustes → IA):
  • "ollama": modelos que corren en tu PC, gratis y sin internet. https://ollama.com
              Instalás Ollama y bajás un modelo:  ollama pull qwen2.5:3b
  • "openai": cualquier API compatible con OpenAI (Groq, Google Gemini, OpenRouter, LM Studio...),
              con su URL, modelo y clave.
  • "ninguno": solo comandos directos.

Todo esto corre en un hilo aparte; lo que toca ventanas se hace con en_hilo_principal().
"""
import html
import json
import random
import re
from datetime import datetime
from urllib.parse import parse_qs, quote, unquote, urlparse

from ..red import ErrorRed, get_json, get_texto, post_json
from .. import voz
from ..tareas import en_hilo_principal
from . import calculos, charla, traductor
from .busqueda import normalizar
from .fechas import (DIAS, REPETICIONES, cuando_amigable, es_pedido_de_recordatorio, fecha_larga, interpretar,
                     interpretar_situacion)

MAX_HISTORIAL = 20
PREFERIDOS_OLLAMA = ("qwen3", "qwen2.5", "llama3.2", "llama3.1", "gemma3", "mistral", "phi4", "llama3")

HERRAMIENTAS = [
    {"type": "function", "function": {
        "name": "recordar_dato",
        "description": "Guarda en la memoria un dato importante que el usuario contó sobre sí mismo "
                       "(gustos, familia, mascotas, trabajo, fechas). Escribilo en segunda persona: 'Te gusta el mate'.",
        "parameters": {"type": "object", "properties": {"dato": {"type": "string"}}, "required": ["dato"]}}},
    {"type": "function", "function": {
        "name": "recordatorio_por_situacion",
        "description": "Crea un recordatorio que suena cuando pasa algo: al enchufar la compu, al volver internet, "
                       "al volver a la PC, al prenderla o al abrir un programa.",
        "parameters": {"type": "object", "properties": {
            "texto": {"type": "string"},
            "evento": {"type": "string", "description": "enchufar, desenchufar, internet, volver, iniciar o abrir:<programa>"},
            "siempre": {"type": "boolean", "description": "true si es 'cada vez que'"}},
            "required": ["texto", "evento"]}}},
    {"type": "function", "function": {
        "name": "abrir_aplicacion",
        "description": "Abre un programa instalado, una carpeta (descargas, documentos...) o un sitio web conocido.",
        "parameters": {"type": "object", "properties": {
            "nombre": {"type": "string", "description": "Nombre del programa, carpeta o sitio. Ej: firefox, spotify, descargas, youtube"}},
            "required": ["nombre"]}}},
    {"type": "function", "function": {
        "name": "buscar_en_web",
        "description": "Busca información actual en internet. Usala para noticias, datos recientes, precios o cosas que no sepas.",
        "parameters": {"type": "object", "properties": {"consulta": {"type": "string"}}, "required": ["consulta"]}}},
    {"type": "function", "function": {
        "name": "buscar_archivos",
        "description": "Busca archivos o carpetas en la computadora del usuario por parte del nombre.",
        "parameters": {"type": "object", "properties": {"texto": {"type": "string"}}, "required": ["texto"]}}},
    {"type": "function", "function": {
        "name": "crear_recordatorio",
        "description": "Crea un recordatorio que le va a aparecer al usuario como notificación en la fecha y hora indicadas.",
        "parameters": {"type": "object", "properties": {
            "texto": {"type": "string", "description": "Qué hay que recordar"},
            "fecha_hora": {"type": "string", "description": "Formato AAAA-MM-DDTHH:MM, hora local"},
            "repetir": {"type": "string", "enum": list(REPETICIONES), "description": "no, diario, habiles, semanal, mensual o anual"}},
            "required": ["texto", "fecha_hora"]}}},
    {"type": "function", "function": {
        "name": "crear_nota",
        "description": "Pega un post-it con una nota en la pizarra de corcho del usuario (cosas para no olvidar, sin fecha).",
        "parameters": {"type": "object", "properties": {"texto": {"type": "string"}}, "required": ["texto"]}}},
    {"type": "function", "function": {
        "name": "ver_recordatorios",
        "description": "Lista los próximos recordatorios del usuario.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "estado_computadora",
        "description": "Uso de CPU, RAM, discos, batería, temperatura y estado de internet de la computadora.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "clima",
        "description": "Clima actual y pronóstico de hoy y mañana en la ciudad del usuario.",
        "parameters": {"type": "object", "properties": {}}}},
]


class Respuesta:
    def __init__(self, texto: str, animo: str = "normal", herramientas: list[str] | None = None,
                 html: bool = False, estado: str | None = None, despues=None, fallo: bool | None = None,
                 accion: str | None = None):
        self.texto = texto
        self.animo = animo                     # "normal", "tonto", "enojado", "desafiante"
        self.herramientas = herramientas or []
        self.html = html                       # el texto ya viene en HTML (ej. barras del estado de la PC)
        self.estado = estado                   # animación para decirlo ("alerta" = salta de alegría, "dormir"...)
        self.accion = accion                   # "pensar", "caminar"...
        self.despues = despues                 # función para correr en el hilo principal (abre algo, etc.)
        self.fallo = (animo == "tonto") if fallo is None else fallo   # cuenta como error


# ================================================================================ web
def buscar_web(consulta: str, cantidad: int = 5) -> list[dict]:
    """[{titulo, url, resumen}]. Prueba con la librería ddgs, después DuckDuckGo HTML y Wikipedia."""
    try:
        from ddgs import DDGS  # opcional: pip install ddgs
        with DDGS() as d:
            res = list(d.text(consulta, region="ar-es", max_results=cantidad))
        if res:
            return [{"titulo": r.get("title", ""), "url": r.get("href", ""), "resumen": r.get("body", "")} for r in res]
    except Exception:  # noqa: BLE001 - no instalada o falló: seguimos con otra fuente
        pass
    try:
        pagina = get_texto("https://html.duckduckgo.com/html/", {"q": consulta, "kl": "ar-es"}, timeout=10)
        enlaces = re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', pagina, re.S)
        resumenes = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', pagina, re.S)
        salida = []
        for i, (href, titulo) in enumerate(enlaces[:cantidad]):
            if "uddg=" in href:
                href = unquote(parse_qs(urlparse(href).query).get("uddg", [href])[0])
            limpiar = lambda t: html.unescape(re.sub(r"<[^>]+>", "", t)).strip()  # noqa: E731
            salida.append({"titulo": limpiar(titulo), "url": href,
                           "resumen": limpiar(resumenes[i]) if i < len(resumenes) else ""})
        if salida:
            return salida
    except ErrorRed:
        pass
    r = get_json("https://es.wikipedia.org/w/api.php", {"action": "query", "list": "search", "srsearch": consulta,
                                                        "format": "json", "srlimit": cantidad})
    return [{"titulo": x["title"], "url": "https://es.wikipedia.org/wiki/" + x["title"].replace(" ", "_"),
             "resumen": html.unescape(re.sub(r"<[^>]+>", "", x.get("snippet", "")))}
            for x in r.get("query", {}).get("search", [])]


def formatear_resultados_web(resultados: list[dict]) -> str:
    return "\n".join(f"{i}. [{r['titulo']}]({r['url']})\n   {r['resumen'][:220]}"
                     for i, r in enumerate(resultados, 1))


# ============================================================================= cerebro
class Cerebro:
    def __init__(self, asistente):
        self.asistente = asistente
        self.historial: list[dict] = []
        self._sin_herramientas = False   # el modelo no soporta tools: charlamos sin ellas

    def cfg(self, clave):
        return self.asistente.config[clave]

    @property
    def proveedor(self) -> str:
        return self.cfg("ia_proveedor") or "ninguno"

    def reiniciar(self):
        self.historial.clear()

    def descripcion_ia(self) -> str:
        if self.proveedor == "ollama":
            return f"IA local: Ollama · {self.cfg('ia_modelo') or 'modelo automático'}"
        if self.proveedor == "openai":
            return f"IA: {urlparse(self.cfg('ia_url') or '').netloc or 'API'} · {self.cfg('ia_modelo') or '?'}"
        return "Sin IA: entiendo comandos (abrir, recordar, anotar, buscar, clima, estado de la PC)"

    # ---------------------------------------------------------------- entrada
    def procesar(self, texto: str) -> Respuesta:
        """Punto de entrada (bloqueante: llamar en segundo plano)."""
        memoria = getattr(self.asistente, "memoria", None)
        aprendido = memoria.aprender(texto) if memoria else []
        directa = self._comando_directo(texto)
        if directa is not None:
            self._recordar(texto, directa.texto)
            return directa
        nombre = (self.cfg("nombre_usuario") or "").strip()
        sin_ia = self.proveedor == "ninguno"
        charlita = charla.responder(texto, nombre)
        if charlita and charlita[1].get("contar"):              # "contame un chiste": con botones y todo
            cat = charlita[1]["contar"]
            return Respuesta("", despues=lambda: self.asistente.frases.contar(cat, pensando=True))
        if sin_ia:
            if aprendido:
                return self._respuesta_aprendido(aprendido, charlita)
            if charlita:
                r = self._desde_charla(charlita)
                self._recordar(texto, r.texto)
                return r
            return Respuesta(charla.no_entiendo(), "tonto", fallo=False)
        try:
            return self._charlar(texto)
        except ErrorRed:
            if aprendido:
                return self._respuesta_aprendido(aprendido, charlita)
            if charlita:                                         # la IA no anda: igual charlamos
                return self._desde_charla(charlita)
            raise

    def _desde_charla(self, charlita) -> Respuesta:
        texto, meta = charlita
        return Respuesta(texto, meta.get("animo", "normal"), estado=meta.get("estado"), accion=meta.get("accion"),
                         fallo=False)

    def _respuesta_aprendido(self, aprendido: list[str], charlita=None) -> Respuesta:
        intro = random.choice(["¡Anotado! 🧠 Ahora sé que", "Me lo guardo 🧠:", "¡Buenísimo saberlo! 🧠 Me acuerdo que"])
        texto = f"{intro} {' y '.join(aprendido)}."
        if charlita and charlita[0]:
            texto = charlita[0] + "\n\n" + texto
        return Respuesta(texto, estado="alerta")

    def _recordar(self, pregunta: str, respuesta: str):
        self.historial += [{"role": "user", "content": pregunta}, {"role": "assistant", "content": respuesta}]
        self.historial = self.historial[-MAX_HISTORIAL:]
        memoria = getattr(self.asistente, "memoria", None)
        if memoria:
            memoria.guardar_mensajes(self.historial)

    # ------------------------------------------------------- comandos directos
    def _comando_directo(self, texto: str) -> Respuesta | None:
        t = texto.strip()
        n = normalizar(t).strip(" ¿?¡!.")
        a = self.asistente

        # --- nombre del asistente
        m = re.match(r"^(?:che\s+)?(?:te voy a llamar|te vamos a llamar|llamate|llámate|tu nombre (?:es|va a ser|ser[aá])|"
                     r"(?:desde )?ahora te llam[aá]s|te llam[aá]s|quiero llamarte|te pongo de nombre|"
                     r"tu nuevo nombre es)\s+(.+?)[.!]*$", t, re.I)
        if m and not re.match(r"^(?:c[oó]mo|qu[eé])\b", m.group(1), re.I):
            mensaje = en_hilo_principal(lambda: a.cambiar_nombre(m.group(1), hablar=False))
            return Respuesta(mensaje)
        if re.search(r"\b(como te llamas|cual es tu nombre|quien sos|quien eres|tu nombre)\b", n):
            nombre = (self.cfg("asistente_nombre") or "Bit").strip()
            return Respuesta(voz.aplicar(f"Me llamo **{nombre}** 😊 Soy {{un}} asistente de escritorio y vivo acá, en tu "
                                         "pantalla. Si querés ponerme otro nombre, decime «te voy a llamar...».",
                                         self.asistente.config))

        extra = self._comandos_utiles(t, n)
        if extra is not None:
            return extra

        m = re.match(r"^(?:anot[aá](?:me)?(?: en la pizarra)?|agreg[aá](?:me)? una nota|cre[aá](?:me)? una nota|"
                     r"pon[eé](?:me)? en la pizarra|nota|post-?it)\s*(?:que\s+|:\s*)?(.+)$", t, re.I)
        if m:
            texto_nota = m.group(1).strip()
            en_hilo_principal(lambda: a.pizarra.nueva_nota(texto_nota, enfocar=False))
            return Respuesta(f"Listo, lo pegué en la pizarra 📌: \"{texto_nota}\"", herramientas=["crear_nota"])

        m = re.match(r"^(?:che\s+|bit\s+)?(?:por favor\s+)?(?:abri|abrime|abre|abrir|abrinos|ejecuta|ejecutame|"
                     r"inicia|iniciame|arranca|arrancame|lanza|lanzame|podes abrir|podrias abrir|"
                     r"quiero abrir)\s+(.+?)(?:\s+por favor)?$", n)
        if m and not re.match(r"^(un|una)\s+(recordatorio|nota)", m.group(1)):
            ok, mensaje = en_hilo_principal(lambda: a.apps.abrir(m.group(1)))
            return Respuesta(mensaje, "normal" if ok else "tonto", ["abrir_aplicacion"])

        if (es_pedido_de_recordatorio(t) or re.search(r"\b(cada vez que|siempre que)\b", n)) and \
                (sit := interpretar_situacion(t)):
            r = en_hilo_principal(lambda: a.programador.agregar_situacion(sit["texto"], sit["evento"], sit["siempre"]))
            return Respuesta(f"🔔 ¡Anotado! \"{r.texto}\" — te aviso {r.descripcion()}.",
                             herramientas=["crear_recordatorio"])

        if es_pedido_de_recordatorio(t):
            datos = interpretar(t)
            if datos:
                return Respuesta(self._crear_recordatorio(datos["texto"], datos["cuando"], datos["repetir"]),
                                 herramientas=["crear_recordatorio"])
            if self.proveedor == "ninguno":
                return Respuesta("No entendí para cuándo 🤔 Probá así: *recordame mañana a las 9 llamar al médico* "
                                 "o *recordame en 20 minutos sacar la pizza*.", "tonto")
            return None   # que la IA lo interprete

        m = (re.match(r"^(?:busca(?:me)?|buscar|googlea(?:me)?)\s+(?:en\s+)?(?:internet|google|la web|la red)\s+(.+)$", n)
             or re.match(r"^(?:busca(?:me)?|buscar|googlea(?:me)?)\s+(.+?)\s+en\s+(?:internet|google|la web)$", n))
        if m:
            return self._web(m.group(1))

        m = (re.match(r"^(?:busca(?:me)?|buscar|encontra(?:me)?)\s+(?:el |los |la |las |mis? )?(?:archivos?|documentos?|"
                      r"carpetas?|fotos?)\s+(?:de |que se llaman? |llamados? |con )?(.+)$", n)
             or re.match(r"^(?:busca(?:me)?|buscar)\s+en\s+(?:la |mi )?(?:pc|compu|computadora)\s+(.+)$", n)
             or re.match(r"^donde (?:esta|estan|guarde) (?:el |los |la |las |mis? )?(?:archivos? )?(.+)$", n))
        if m:
            return self._archivos(m.group(1))

        if re.search(r"\b(mis recordatorios|que recordatorios|proximos recordatorios|que tengo (?:hoy|pendiente))\b", n):
            return Respuesta(self._listar_recordatorios(), herramientas=["ver_recordatorios"])

        if re.search(r"\b(cpu|ram|memoria|bateria|disco|espacio libre|procesador)\b", n) or \
                re.search(r"\b(como anda|estado de) (?:la |mi )?(?:pc|compu|computadora|maquina)\b", n) or \
                re.search(r"\b(anda internet|internet anda|hay internet)\b", n):
            return Respuesta(a.monitor.resumen_html(), herramientas=["estado_computadora"], html=True)

        if re.search(r"\b(clima|pronostico|va a llover|llueve|lluvia hoy|hace frio|hace calor|temperatura afuera)\b", n):
            return self._clima()

        if re.fullmatch(r"(que hora es|hora)", n):
            return Respuesta(f"Son las {datetime.now():%H:%M} 🕐")
        if re.fullmatch(r"(que dia es hoy|que fecha es hoy|que dia es|fecha)", n):
            return Respuesta(f"Hoy es {fecha_larga(datetime.now().date())} de {datetime.now().year} 📆")

        # cuentas, porcentajes, conversiones, días que faltan (sin internet)
        memoria = getattr(a, "memoria", None)
        cumple = memoria.cumple() if memoria else None
        if (calculo := calculos.resolver(t, cumple)):
            return Respuesta(calculo, estado="alerta" if random.random() < 0.3 else None)
        return None

    # ------------------------------------------------------ útiles del día a día
    def _comandos_utiles(self, t: str, n: str) -> Respuesta | None:
        a = self.asistente
        memoria = getattr(a, "memoria", None)
        if memoria and (r := memoria.comando(t)):
            return Respuesta(r)

        foco = getattr(a, "foco", None)
        if foco and (r := foco.comando(n)):
            texto, funcion = r
            return Respuesta(texto, despues=funcion)

        if re.search(r"\b(resumen del dia|resumen de hoy|resumime el dia|que tengo hoy|como viene el dia|"
                     r"que hay para hoy|mi dia|^resumen)\b", n) and len(n) < 40:
            from .resumen import armar
            return Respuesta(armar(a), herramientas=["resumen"])

        if re.search(r"\b(limpia(?:r|me)?|ordena(?:r|me)?|revisa(?:r|me)?)\s+(?:la\s+)?(?:carpeta\s+(?:de\s+)?)?"
                     r"(descargas|downloads)\b", n):
            return Respuesta("", despues=lambda: a.descargas.revisar(pedido=True))

        if re.search(r"\b(lee(?:r|me)?|captura(?:r)?|copia(?:r|me)?|saca(?:r|me)?)\s+(?:el\s+)?texto\s+(?:de\s+)?"
                     r"(?:la\s+)?(pantalla|imagen|captura)\b|\bocr\b", n):
            return Respuesta("", despues=lambda: a.ocr.capturar())

        if re.search(r"\b(vincular|conectar|configurar)\s+(el\s+)?(celular|celu|telefono|telegram)\b", n):
            return Respuesta("", despues=lambda: a.abrir_ajustes("Celular"))

        if (pedido := traductor.pedido_de_traduccion(t)):
            texto, destino = pedido
            try:
                traducido = traductor.traducir(texto, self, destino)
            except ErrorRed as e:
                return Respuesta(f"No pude traducir 😵 {e}", "tonto")
            return Respuesta(f"🌐 {traducido}", herramientas=["traducir"])

        if re.search(r"\b(dolar|dolares|euro|euros|reales|cotizacion|blue|mep)\b", n) and \
                not re.search(r"\b(busca|buscar|googlea)\b", n):
            try:
                if (r := calculos.cotizacion(t)):
                    return Respuesta(r, herramientas=["cotizacion"])
            except ErrorRed as e:
                return Respuesta(f"No pude ver la cotización 😵 {e}", "tonto")
        return None

    # --------------------------------------------------------------- acciones
    def _crear_recordatorio(self, texto: str, cuando: datetime, repetir: str = "no") -> str:
        if cuando <= datetime.now() and repetir == "no":
            return f"Esa hora ({cuando_amigable(cuando)}) ya pasó 🤔 Decime otra."
        r = en_hilo_principal(lambda: self.asistente.programador.agregar(texto, cuando, repetir))
        return f"⏰ ¡Anotado! \"{r.texto}\" — te aviso {r.descripcion()}."

    def _listar_recordatorios(self) -> str:
        prox = self.asistente.programador.proximos()[:8]
        if not prox:
            return "No tenés recordatorios pendientes 🙌"
        return "Tus próximos recordatorios:\n" + "\n".join(f"- **{r.texto}** — {r.descripcion()}" for r in prox)

    def _archivos(self, consulta: str) -> Respuesta:
        indice = self.asistente.indice
        if not indice.existe():
            en_hilo_principal(indice.reindexar)
            return Respuesta("Todavía estoy armando el índice de tus archivos 🗂️ Probá de nuevo en un ratito.", "tonto")
        res = indice.buscar(consulta, limite=7)
        if not res:
            return Respuesta(f"No encontré archivos con \"{consulta}\" 🤔", "tonto", ["buscar_archivos"])
        lineas = []
        for r in res:
            nombre = r["nombre"].replace("[", "(").replace("]", ")")
            url = "file:///" + quote(r["ruta"].replace("\\", "/").lstrip("/"), safe="/:")
            lineas.append(f"- {'📁' if r['es_dir'] else '📄'} [{nombre}]({url}) · [📂](accion:carpeta:{quote(r['ruta'], safe='')})")
        mas = f"\n[🔍 Ver todos en el buscador](accion:buscar:{quote(consulta, safe='')})"
        return Respuesta("Encontré esto (tocá un nombre para abrirlo, o 📂 para ver la carpeta):\n"
                         + "\n".join(lineas) + mas, herramientas=["buscar_archivos"])

    def _web(self, consulta: str) -> Respuesta:
        try:
            resultados = buscar_web(consulta)
        except ErrorRed as e:
            return Respuesta(f"No pude buscar en internet: {e}", "tonto")
        if not resultados:
            return Respuesta(f"No encontré nada sobre \"{consulta}\" 🤔", "tonto")
        if self.proveedor != "ninguno":
            pedido = (f"Busqué en internet \"{consulta}\". Resultados:\n{formatear_resultados_web(resultados)}\n\n"
                      "Respondé en base a esto, breve, y citá las fuentes con links en markdown.")
            try:
                return self._charlar(pedido, mostrar_como=consulta, usar_herramientas=False)
            except Exception:  # noqa: BLE001 - si la IA falla, mostramos los resultados crudos
                pass
        return Respuesta(f"🌐 Resultados para \"{consulta}\":\n" + formatear_resultados_web(resultados),
                         herramientas=["buscar_en_web"])

    def _clima(self) -> Respuesta:
        try:
            datos = self.asistente.clima.obtener()
        except Exception as e:  # noqa: BLE001
            return Respuesta(f"No pude ver el clima: {e}", "tonto")
        from .clima import ATRIBUCION, Clima
        return Respuesta(Clima.texto(datos) + f"\n<small>{ATRIBUCION}</small>", herramientas=["clima"])

    def _ejecutar_herramienta(self, nombre: str, args: dict) -> str:
        a = self.asistente
        try:
            if nombre == "abrir_aplicacion":
                ok, msg = en_hilo_principal(lambda: a.apps.abrir(str(args.get("nombre", ""))))
                return msg
            if nombre == "buscar_en_web":
                res = buscar_web(str(args.get("consulta", "")))
                return formatear_resultados_web(res) if res else "Sin resultados."
            if nombre == "buscar_archivos":
                res = a.indice.buscar(str(args.get("texto", "")), limite=10)
                return "\n".join(r["ruta"] for r in res) if res else "No encontré archivos con ese nombre."
            if nombre == "crear_recordatorio":
                cuando = datetime.fromisoformat(str(args["fecha_hora"]).replace("Z", "")[:16])
                repetir = args.get("repetir") or "no"
                return self._crear_recordatorio(str(args.get("texto", "Recordatorio")), cuando,
                                                repetir if repetir in REPETICIONES else "no")
            if nombre == "crear_nota":
                texto = str(args.get("texto", ""))
                en_hilo_principal(lambda: a.pizarra.nueva_nota(texto, enfocar=False))
                return f"Nota pegada en la pizarra: {texto}"
            if nombre == "ver_recordatorios":
                return self._listar_recordatorios()
            if nombre == "estado_computadora":
                return a.monitor.resumen()
            if nombre == "recordar_dato" and getattr(a, "memoria", None):
                dato = str(args.get("dato", "")).strip()
                if dato:
                    a.memoria.recordar("nota:" + normalizar(dato)[:40], dato, dato)
                return "Guardado en la memoria."
            if nombre == "recordatorio_por_situacion":
                evento = str(args.get("evento", "")).strip().lower()
                if not (evento in ("enchufar", "desenchufar", "internet", "volver", "iniciar") or
                        evento.startswith("abrir:")):
                    return "Evento no válido."
                r = en_hilo_principal(lambda: a.programador.agregar_situacion(
                    str(args.get("texto", "Recordatorio")), evento, bool(args.get("siempre"))))
                return f"Listo: te aviso {r.descripcion()}."
            if nombre == "clima":
                return self._clima().texto
        except Exception as e:  # noqa: BLE001 - el error se lo contamos a la IA
            return f"Error: {e}"
        return f"No conozco la herramienta {nombre}."

    # ------------------------------------------------------------------- IA
    def _sistema(self) -> str:
        nombre = (self.cfg("nombre_usuario") or "").strip()
        ahora = datetime.now()
        ciudad = self.cfg("clima_ciudad") or "desconocida"
        return (f"{voz.presentacion(self.asistente.config)} Vivís en la computadora de "
                f"{nombre or 'el usuario'} y sos simpátic{'a' if self.cfg('asistente_genero') == 'mujer' else 'o'}. "
                "Hablás en español rioplatense (voseo), con respuestas cortas y claras: "
                "2 a 5 oraciones salvo que te pidan más detalle. "
                f"Hoy es {DIAS[ahora.weekday()]} {ahora:%Y-%m-%d} y son las {ahora:%H:%M}. Ciudad del usuario: {ciudad}. "
                "Tenés herramientas para abrir aplicaciones, buscar en internet, buscar archivos en la PC, crear "
                "recordatorios y notas, ver el estado de la computadora y el clima: usalas cuando el usuario lo pida "
                "o cuando necesites datos actuales. Si usás la web, basate en los resultados y citá la fuente. "
                "Si no sabés algo, decilo: no inventes. Usá markdown simple (negritas, listas, links)."
                + ("\n\n" + self.asistente.memoria.resumen_para_ia() if getattr(self.asistente, "memoria", None)
                   and self.asistente.memoria.resumen_para_ia() else ""))

    def _modelo_ollama(self, url: str) -> str:
        modelo = (self.cfg("ia_modelo") or "").strip()
        disponibles = [m["name"] for m in get_json(f"{url}/api/tags", timeout=5).get("models", [])]
        if not disponibles:
            raise ErrorRed("Ollama está abierto pero no tiene modelos. Abrí una terminal y escribí: ollama pull qwen2.5:3b")
        if modelo and (modelo in disponibles or f"{modelo}:latest" in disponibles):
            return modelo
        for pref in PREFERIDOS_OLLAMA:
            for d in disponibles:
                if d.startswith(pref):
                    return d
        return disponibles[0]

    def probar_conexion(self) -> str:
        """Para el botón 'Probar' de Ajustes."""
        if self.proveedor == "ollama":
            url = (self.cfg("ia_url") or "http://localhost:11434").rstrip("/")
            try:
                modelo = self._modelo_ollama(url)
            except ErrorRed as e:
                if "conectarme" in str(e):
                    raise ErrorRed("No encuentro Ollama. ¿Está instalado y abierto? (ollama.com/download)") from e
                raise
            return f"¡Conectado a Ollama! Uso el modelo {modelo}."
        if self.proveedor == "openai":
            r = self._llamar_openai([{"role": "user", "content": "Decí 'ok'."}], usar_herramientas=False)
            return f"¡Conectado! Respuesta de prueba: {(r.get('content') or '').strip()[:60]}"
        return "No hay IA configurada."

    def completar_simple(self, pedido: str) -> str:
        """Una consulta suelta a la IA, sin historial ni herramientas (para traducir, resumir...)."""
        mensajes = [{"role": "user", "content": pedido}]
        msg = self._llamar_ollama(mensajes, False) if self.proveedor == "ollama" else self._llamar_openai(mensajes, False)
        contenido = re.sub(r"<think>.*?</think>", "", msg.get("content") or "", flags=re.S).strip()
        if not contenido:
            raise ErrorRed("La IA no respondió nada.")
        return contenido

    def _charlar(self, texto: str, mostrar_como: str | None = None, usar_herramientas: bool = True) -> Respuesta:
        mensajes = [{"role": "system", "content": self._sistema()}] + self.historial + [{"role": "user", "content": texto}]
        usadas: list[str] = []
        usar = usar_herramientas and not self._sin_herramientas
        for _ in range(5):   # como mucho 5 rondas de herramientas
            if self.proveedor == "ollama":
                msg = self._llamar_ollama(mensajes, usar)
            else:
                msg = self._llamar_openai(mensajes, usar)
            llamadas = msg.get("tool_calls") or []
            if not llamadas:
                contenido = (msg.get("content") or "").strip()
                contenido = re.sub(r"<think>.*?</think>", "", contenido, flags=re.S).strip()  # modelos que "piensan"
                self._recordar(mostrar_como or texto, contenido)
                return Respuesta(contenido or "Mmm... me quedé sin palabras 😅", herramientas=usadas)
            mensajes.append(msg)
            for llamada in llamadas:
                f = llamada.get("function", {})
                args = f.get("arguments") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args or "{}")
                    except json.JSONDecodeError:
                        args = {}
                usadas.append(f.get("name", "?"))
                resultado = self._ejecutar_herramienta(f.get("name", ""), args)
                respuesta_tool = {"role": "tool", "content": resultado}
                if llamada.get("id"):
                    respuesta_tool["tool_call_id"] = llamada["id"]
                else:
                    respuesta_tool["tool_name"] = f.get("name", "")
                mensajes.append(respuesta_tool)
        return Respuesta("Me enredé usando herramientas 😵 ¿Me lo pedís de otra forma?", "tonto", usadas)

    def _llamar_ollama(self, mensajes: list, usar_herramientas: bool) -> dict:
        url = (self.cfg("ia_url") or "http://localhost:11434").rstrip("/")
        try:
            modelo = self._modelo_ollama(url)
        except ErrorRed as e:
            if "conectarme" in str(e):
                raise ErrorRed("No encuentro Ollama. ¿Está instalado y abierto? (ollama.com/download)") from e
            raise
        cuerpo = {"model": modelo, "messages": mensajes, "stream": False, "options": {"temperature": 0.6}}
        if usar_herramientas:
            cuerpo["tools"] = HERRAMIENTAS
        try:
            return post_json(f"{url}/api/chat", cuerpo, timeout=180)["message"]
        except ErrorRed as e:
            if usar_herramientas and "does not support tools" in str(e):
                self._sin_herramientas = True       # modelo viejo: seguimos sin herramientas
                cuerpo.pop("tools")
                return post_json(f"{url}/api/chat", cuerpo, timeout=180)["message"]
            raise

    def _llamar_openai(self, mensajes: list, usar_herramientas: bool) -> dict:
        url = (self.cfg("ia_url") or "").rstrip("/")
        if not url or not self.cfg("ia_modelo"):
            raise ErrorRed("Falta configurar la URL y el modelo de la API en Ajustes → IA.")
        cuerpo = {"model": self.cfg("ia_modelo"), "messages": mensajes, "temperature": 0.6}
        if usar_herramientas:
            cuerpo["tools"] = HERRAMIENTAS
        cab = {"Authorization": f"Bearer {self.cfg('ia_clave')}"} if self.cfg("ia_clave") else {}
        r = post_json(f"{url}/chat/completions", cuerpo, headers=cab, timeout=120)
        return r["choices"][0]["message"]
