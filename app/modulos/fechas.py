"""Fechas en castellano e intérprete de frases como "recordame mañana a las 9 llamar al médico"."""
import calendar
import re
from datetime import date, datetime, timedelta

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
REPETICIONES = {
    "no": "Una sola vez",
    "diario": "Todos los días",
    "habiles": "De lunes a viernes",
    "semanal": "Todas las semanas",
    "mensual": "Todos los meses",
    "anual": "Todos los años",
}


def fecha_larga(d: date) -> str:
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]}"


def cuando_amigable(dt: datetime, ahora: datetime | None = None) -> str:
    ahora = ahora or datetime.now()
    hora = dt.strftime("%H:%M")
    dias = (dt.date() - ahora.date()).days
    if dias == 0:
        return f"hoy a las {hora}"
    if dias == 1:
        return f"mañana a las {hora}"
    if dias == -1:
        return f"ayer a las {hora}"
    if 1 < dias < 7:
        return f"el {DIAS[dt.weekday()]} a las {hora}"
    return f"el {fecha_larga(dt.date())} a las {hora}"


def sumar_mes(dt: datetime, dia_original: int | None = None) -> datetime:
    anio, mes = (dt.year + 1, 1) if dt.month == 12 else (dt.year, dt.month + 1)
    dia = min(dia_original or dt.day, calendar.monthrange(anio, mes)[1])
    return dt.replace(year=anio, month=mes, day=dia)


def siguiente(dt: datetime, repetir: str, dia_original: int | None = None) -> datetime:
    if repetir == "diario":
        return dt + timedelta(days=1)
    if repetir == "habiles":
        dt += timedelta(days=1)
        while dt.weekday() >= 5:
            dt += timedelta(days=1)
        return dt
    if repetir == "semanal":
        return dt + timedelta(days=7)
    if repetir == "mensual":
        return sumar_mes(dt, dia_original)
    if repetir == "anual":
        dia = dia_original or dt.day
        try:
            return dt.replace(year=dt.year + 1, day=dia)
        except ValueError:          # 29 de febrero en un año que no es bisiesto
            return dt.replace(year=dt.year + 1, day=28)
    raise ValueError("sin repetición")


# =========================================================================== intérprete
_NUM = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
        "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "quince": 15, "veinte": 20,
        "treinta": 30, "cuarenta": 40, "cuarenta y cinco": 45}
_DIA_RE = r"(lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bados?|domingos?)"
_MES_RE = "(" + "|".join(MESES) + "|setiembre)"
_DISPARADORES = (r"^\s*(?:por favor\s+)?(?:recordame|recu[eé]rdame|record[aá]me|recordarme|avisame|av[ií]same|"
                 r"haceme acordar(?: de)?|hac[eé]me acordar(?: de)?|poneme un recordatorio(?: para)?|"
                 r"pon[eé] un recordatorio(?: para)?|cre[aá] un recordatorio(?: para)?|recordatorio:?)\s*")


def _num(txt: str) -> float:
    txt = txt.strip()
    if txt == "media":
        return 0.5
    if txt.replace(".", "", 1).isdigit():
        return float(txt)
    return float(_NUM.get(txt, 1))


def _dia_semana(nombre: str) -> int:
    n = nombre.lower().replace("é", "e").replace("á", "a")
    for i, prefijo in enumerate(("lun", "mar", "mie", "jue", "vie", "sab", "dom")):
        if n.startswith(prefijo):
            return i
    raise ValueError(nombre)


def es_pedido_de_recordatorio(texto: str) -> bool:
    return bool(re.match(_DISPARADORES, texto.lower()))


def interpretar(texto: str, ahora: datetime | None = None) -> dict | None:
    """'recordame mañana a las 9 llamar al médico' →
    {"texto": "Llamar al médico", "cuando": datetime, "repetir": "no"}.  None si no hay fecha/hora."""
    ahora = (ahora or datetime.now()).replace(second=0, microsecond=0)
    t = " " + re.sub(_DISPARADORES, "", texto, flags=re.I).strip() + " "
    bajo = t.lower()
    usados: list[tuple[int, int]] = []

    def buscar(patron):
        """Busca en lo que queda sin usar y, si encuentra, lo marca como usado."""
        nonlocal bajo
        m = re.search(patron, bajo)
        if m:
            ini, fin = m.span()
            usados.append((ini, fin))
            bajo = bajo[:ini] + " " * (fin - ini) + bajo[fin:]
        return m

    repetir, dia_fijo, hora, minuto, delta, fecha = "no", None, None, None, None, None
    dia_mes = None
    pm, am = False, False
    if re.search(r"\besta (?:tarde|noche)\b", bajo):
        pm = True
    ambiguo7 = False

    # --- repeticiones
    if m := buscar(r"\b(todos los d[ií]as|cada d[ií]a|diariamente|a diario)\b"):
        repetir = "diario"
    elif m := buscar(r"\b(de lunes a viernes|(?:todos los |cada )d[ií]as? h[aá]bil(?:es)?)\b"):
        repetir = "habiles"
    elif m := buscar(r"\b(?:todos los|cada)\s+" + _DIA_RE + r"\b"):
        repetir = "semanal"; dia_fijo = _dia_semana(m.group(1))
    elif m := buscar(r"\b(todas las semanas|cada semana|semanalmente)\b"):
        repetir = "semanal"
    elif m := buscar(r"\b(?:todos los|el|cada)\s+(?:d[ií]a\s+)?(\d{1,2})\s+de\s+(?:todos los meses|cada mes)\b"):
        repetir = "mensual"
        if 1 <= int(m.group(1)) <= 31:
            dia_mes = int(m.group(1))
    elif m := buscar(r"\b(todos los meses|cada mes|mensualmente)\b"):
        repetir = "mensual"
    elif m := buscar(r"\b(todos los a[ñn]os|cada a[ñn]o|anualmente)\b"):
        repetir = "anual"

    # --- relativo: "en 10 minutos", "dentro de una hora", "en media hora", "en una hora y media"
    m = buscar(r"\b(?:en|dentro de)\s+(\d+(?:\.\d+)?|un|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|"
               r"quince|veinte|treinta|cuarenta|media)\s*(minutos?|mins?|horas?|hs|h|d[ií]as?)\b(\s+y\s+media\b)?")
    if m:
        n = _num(m.group(1))
        unidad = m.group(2)
        if n > 100000:
            return None
        if unidad.startswith("m"):
            delta = timedelta(minutes=n)
        elif unidad.startswith("d"):
            delta = timedelta(days=n + (0.5 if m.group(3) else 0))
        else:
            delta = timedelta(hours=n + (0.5 if m.group(3) else 0))
    elif m := buscar(r"\ben un (?:rato|ratito)\b"):
        delta = timedelta(minutes=15)

    # --- franja horaria ("de la tarde") antes que "mañana" (para no confundir "de la mañana")
    if m := buscar(r"\b(de la (?:tarde|noche)|pm|p\.m\.)"):
        pm = True
    elif m := buscar(r"\b(de la ma[ñn]ana|am|a\.m\.)"):
        am = True

    # --- hora
    m = buscar(r"\ba\s+las?\s+(\d{1,2})(?:[:.](\d{2}))?(\s+y\s+media|\s+y\s+cuarto|\s+menos\s+cuarto)?\s*(?:hs|h|horas)?\b")
    if not m:
        m = buscar(r"\b(\d{1,2})[:.](\d{2})\s*(?:hs|h)?\b()")
    if not m:
        m = buscar(r"\b(\d{1,2})\s*(?:hs|h)\b()()")
    if m:
        hora = int(m.group(1))
        minuto = int(m.group(2)) if m.group(2) else 0
        extra = (m.group(3) or "").strip()
        if extra == "y media":
            minuto = 30
        elif extra == "y cuarto":
            minuto = 15
        elif extra == "menos cuarto":
            hora, minuto = hora - 1, 45
    elif m := buscar(r"\bal mediod[ií]a\b"):
        hora, minuto = 12, 0
    elif m := buscar(r"\ba la medianoche\b"):
        hora, minuto = 0, 0
    if hora is not None:
        if pm and hora < 12:
            hora += 12
        elif am and hora == 12:
            hora = 0
        elif not am and not pm and 1 <= hora <= 6:
            hora += 12          # "a las 5" casi siempre es a la tarde
        elif not am and not pm and hora == 7:
            ambiguo7 = True     # "a las 7": de mañana, salvo que hoy ya haya pasado
        if not (0 <= hora <= 23 and 0 <= minuto <= 59):
            return None

    # --- día
    if m := buscar(r"\bpasado ma[ñn]ana\b"):
        fecha = ahora.date() + timedelta(days=2)
    elif m := buscar(r"\bma[ñn]ana\b"):
        fecha = ahora.date() + timedelta(days=1)
    elif m := buscar(r"\b(?:hoy|esta (?:tarde|noche))\b"):
        fecha = ahora.date()
    elif m := buscar(r"\b(?:el\s+)?(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b"):
        d, me = int(m.group(1)), int(m.group(2))
        a = int(m.group(3)) if m.group(3) else ahora.year
        if a < 100:
            a += 2000
        try:
            fecha = date(a, me, d)
        except ValueError:
            return None
        if not m.group(3) and fecha < ahora.date():
            fecha = fecha.replace(year=a + 1)
    elif m := buscar(r"\b(?:el\s+)?(\d{1,2})\s+de\s+" + _MES_RE + r"\b"):
        nombre_mes = m.group(2).replace("setiembre", "septiembre")
        try:
            fecha = date(ahora.year, MESES.index(nombre_mes) + 1, int(m.group(1)))
        except ValueError:
            return None
        if fecha < ahora.date():
            fecha = fecha.replace(year=ahora.year + 1)
    elif m := buscar(r"\b(?:el|este|el pr[oó]ximo|pr[oó]ximo)\s+" + _DIA_RE + r"\b"):
        dia_fijo = _dia_semana(m.group(1))
    elif m := buscar(r"^\s*" + _DIA_RE + r"\b"):            # "viernes 18 hs reunión"
        dia_fijo = _dia_semana(m.group(1))

    if dia_mes is not None and fecha is None:      # "el 31 de cada mes": el próximo mes que tenga ese día
        y, mes = ahora.year, ahora.month
        for _ in range(14):
            try:
                cand = date(y, mes, dia_mes)
                if cand > ahora.date() or (cand == ahora.date() and (hora is None or (hora, minuto) > (ahora.hour, ahora.minute))):
                    fecha = cand
                    break
            except ValueError:
                pass
            y, mes = (y + 1, 1) if mes == 12 else (y, mes + 1)
    if dia_fijo is not None and fecha is None:
        dias = (dia_fijo - ahora.weekday()) % 7
        fecha = ahora.date() + timedelta(days=dias)

    # --- armar fecha y hora final
    if delta is not None:
        cuando = ahora + delta
        if hora is not None:  # "en 2 días a las 10"
            cuando = cuando.replace(hour=hora, minute=minuto)
    elif fecha is not None or hora is not None:
        if hora is None:
            hora, minuto = (21, 0) if re.search(r"\besta noche\b", t.lower()) else \
                           (17, 0) if re.search(r"\besta tarde\b", t.lower()) else (9, 0)
        cuando = datetime.combine(fecha or ahora.date(), datetime.min.time()).replace(hour=hora, minute=minuto)
        if ambiguo7 and cuando <= ahora and (fecha is None or fecha == ahora.date()) and dia_fijo is None:
            cuando += timedelta(hours=12)
        if cuando <= ahora:
            if fecha is None or (dia_fijo is not None and fecha == ahora.date()):
                cuando += timedelta(days=7 if dia_fijo is not None else 1)
            elif repetir != "no":
                cuando = siguiente(cuando, repetir)
    elif repetir != "no":
        cuando = ahora.replace(hour=9, minute=0)
        if cuando <= ahora:
            cuando = siguiente(cuando, repetir)
    else:
        return None
    if repetir == "habiles":
        while cuando.weekday() >= 5:
            cuando += timedelta(days=1)

    # --- el texto del recordatorio es lo que sobra
    resto = list(t)
    for a, b in usados:
        for i in range(a, b):
            resto[i] = " "
    mensaje = re.sub(r"\s+", " ", "".join(resto)).strip(" ,.;:")
    mensaje = re.sub(r"^(?:que|de|para|a|el|la)\s+", "", mensaje, flags=re.I)
    mensaje = re.sub(r"\s+(?:a|el|la|de)$", "", mensaje, flags=re.I).strip(" ,.;:")
    mensaje = (mensaje[:1].upper() + mensaje[1:]) if mensaje else "Recordatorio"
    return {"texto": mensaje, "cuando": cuando, "repetir": repetir}


# ============================================================ recordatorios por situación
EVENTOS = {
    "enchufar": "cuando enchufes la compu",
    "desenchufar": "cuando desenchufes la compu",
    "internet": "cuando vuelva internet",
    "volver": "cuando vuelvas a la compu",
    "iniciar": "la próxima vez que prendas la compu",
}


def describir_evento(evento: str) -> str:
    if evento.startswith("abrir:"):
        return f"cuando abras {evento[6:]}"
    return EVENTOS.get(evento, evento)


def interpretar_situacion(texto: str) -> dict | None:
    """'recordame cuando enchufe la compu que cargue el celu' →
    {"texto": "Que cargue el celu"→"Cargar el celu", "evento": "enchufar", "siempre": False}"""
    t = re.sub(_DISPARADORES, "", texto, flags=re.I).strip()
    bajo = t.lower()
    patrones = [
        (r"(?:cada vez que|siempre que|cuando|la pr[oó]xima vez que)\s+(?:enchufe|conecte|ponga a cargar)\s+"
         r"(?:la |el )?(?:compu|computadora|notebook|cargador|pc|laptop|m[aá]quina)", "enchufar"),
        (r"(?:cada vez que|siempre que|cuando|la pr[oó]xima vez que)\s+(?:desenchufe|desconecte|saque el cargador)"
         r"(?:\s+(?:la |el )?(?:compu|computadora|notebook|cargador|pc|laptop|m[aá]quina))?", "desenchufar"),
        (r"(?:cada vez que|siempre que|cuando)\s+(?:vuelva|haya|tenga|ande|se conecte|regrese)\s+(?:el |la )?"
         r"(?:internet|wifi|wi-fi|conexi[oó]n|red)", "internet"),
        (r"(?:cada vez que|siempre que|cuando|la pr[oó]xima vez que)\s+(?:prenda|encienda|arranque|inicie|abra)\s+"
         r"(?:la |el )?(?:compu|computadora|pc|notebook|m[aá]quina)", "iniciar"),
        (r"(?:cada vez que|siempre que|cuando)\s+(?:vuelva|regrese)(?:\s+a\s+la\s+(?:compu|pc|computadora))?\b", "volver"),
    ]
    evento, span = None, None
    for patron, nombre in patrones:
        if m := re.search(patron, bajo):
            evento, span = nombre, m.span()
            break
    if evento is None:
        m = re.search(r"(?:cada vez que|siempre que|cuando|la pr[oó]xima vez que)\s+(?:abra|abro|use|entre a|entre en|"
                      r"ejecute|inicie)\s+(?:el |la |los |las )?(.+?)(?=\s*(?:,|\s+que\s|\s+para\s|\s+recordame|"
                      r"\s+avisame|$))", bajo)
        if not m:
            return None
        app = m.group(1).strip()
        if not app or len(app) > 40:
            return None
        evento, span = f"abrir:{app}", m.span()
    siempre = bool(re.match(r"\s*(?:cada vez que|siempre que)", bajo[span[0]:]))
    resto = (t[:span[0]] + " " + t[span[1]:]).strip()
    resto = re.sub(_DISPARADORES, "", resto, flags=re.I)
    resto = re.sub(r"^\s*[,.:;]*\s*(?:que\s+|de\s+|para\s+|a\s+)?", "", resto, flags=re.I).strip(" ,.;:")
    resto = (resto[:1].upper() + resto[1:]) if resto else "Recordatorio"
    return {"texto": resto, "evento": evento, "siempre": siempre}
