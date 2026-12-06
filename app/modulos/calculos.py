"""Calculadora, porcentajes, días que faltan, conversor de unidades y cotizaciones (dólar, euro, real).

Todo se usa desde el chat:
    "¿cuánto es 15*3+20?"   "el 21% de 32.000"   "1500 más el 21%"   "¿cuántos días faltan para navidad?"
    "10 km a millas"         "cuántas libras son 5 kg"                 "¿cuánto está el dólar?"   "100 dólares a pesos"
Cotizaciones: https://dolarapi.com (gratis, sin clave).
"""
import ast
import math
import operator
import re
import time
import unicodedata
from datetime import date, datetime

from ..red import get_json
from .fechas import MESES, fecha_larga


def _n(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def numero(texto: str) -> float:
    """'32.000' → 32000 ; '3,5' → 3.5 ; '1.234,56' → 1234.56 ; '2.5' → 2.5"""
    t = texto.strip().replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", t):
        t = t.replace(".", "").replace(",", ".")
    elif "," in t:
        t = t.replace(".", "").replace(",", ".")
    return float(t)


def lindo(x: float, decimales: int = 2) -> str:
    """Número en formato argentino: 1.234,56"""
    if abs(x - round(x)) < 1e-9 and abs(x) < 1e15:
        s = f"{int(round(x)):,}"
    else:
        s = f"{x:,.{decimales}f}".rstrip("0").rstrip(".")
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


# ============================================================================ calculadora
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv,
        ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCIONES = {"raiz": math.sqrt, "sqrt": math.sqrt, "sen": math.sin, "sin": math.sin, "cos": math.cos,
              "tan": math.tan, "log": math.log10, "ln": math.log, "abs": abs, "redondear": round}
_CONSTANTES = {"pi": math.pi, "e": math.e}


def _evaluar(nodo):
    if isinstance(nodo, ast.Expression):
        return _evaluar(nodo.body)
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)):
        return nodo.value
    if isinstance(nodo, ast.BinOp) and type(nodo.op) in _OPS:
        izq, der = _evaluar(nodo.left), _evaluar(nodo.right)
        if isinstance(nodo.op, ast.Pow) and abs(der) > 1000:
            raise ValueError("exponente demasiado grande")
        return _OPS[type(nodo.op)](izq, der)
    if isinstance(nodo, ast.UnaryOp) and type(nodo.op) in _OPS:
        return _OPS[type(nodo.op)](_evaluar(nodo.operand))
    if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id in _FUNCIONES:
        return _FUNCIONES[nodo.func.id](*[_evaluar(a) for a in nodo.args])
    if isinstance(nodo, ast.Name) and nodo.id in _CONSTANTES:
        return _CONSTANTES[nodo.id]
    raise ValueError("expresión no permitida")


def expresion_a_python(texto: str) -> str | None:
    t = _n(texto).strip(" ?¿!=")
    t = re.sub(r"^(cuanto es|cuanto da|calcula(me)?|calcular|resolve|resolveme|hace la cuenta|la cuenta)\s*:?\s*", "", t)
    t = re.sub(r"\s+(cuanto es|cuanto da)$", "", t)
    if not t or not re.search(r"\d", t):
        return None
    reemplazos = [(r"\bal cuadrado\b", "**2"), (r"\bal cubo\b", "**3"), (r"\braiz (cuadrada )?de\s*", "raiz "),
                  (r"\bmas\b", "+"), (r"\bmenos\b", "-"), (r"\bpor\b", "*"), (r"\bdividido (por|en)\b", "/"),
                  (r"\belevado a( la)?\b", "**"), (r"×|x(?=\s*[\d(])", "*"), (r"÷", "/"), (r"\^", "**")]
    for patron, valor in reemplazos:
        t = re.sub(patron, valor, t)
    # números en formato argentino → python
    t = re.sub(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+,\d+", lambda m: repr(numero(m.group(0))), t)
    t = re.sub(r"raiz\s+([\d.]+|\([^)]*\))", r"raiz(\1)", t)
    if not re.fullmatch(r"[\d\s+\-*/().%a-z]+", t) or not re.search(r"[+\-*/%]|raiz|sqrt|sen|cos|tan|log|ln", t):
        return None
    if re.search(r"[a-z]{2,}", re.sub(r"raiz|sqrt|sen|sin|cos|tan|log|ln|abs|redondear|pi", "", t)):
        return None
    return t


def calcular(texto: str) -> str | None:
    expr = expresion_a_python(texto)
    if expr is None:
        return None
    if len(expr) > 400:
        return None
    try:
        resultado = _evaluar(ast.parse(expr, mode="eval"))
        return f"🧮 **{lindo(resultado, 6)}**"
    except ZeroDivisionError:
        return "Dividir por cero no se puede... ni siquiera yo 🤯"
    except (ValueError, SyntaxError, TypeError, OverflowError, RecursionError, MemoryError):
        return None


def porcentaje(texto: str) -> str | None:
    t = _n(texto)
    num = r"(\d[\d.,]*)"
    if m := re.search(num + r"\s*%\s*(?:de|del)\s*" + num, t):
        p, base = numero(m.group(1)), numero(m.group(2))
        return f"🧮 El {lindo(p)}% de {lindo(base)} es **{lindo(base * p / 100)}**"
    if m := re.search(num + r"\s*(?:\+|mas)\s*(?:el\s*)?" + num + r"\s*%", t):
        base, p = numero(m.group(1)), numero(m.group(2))
        return f"🧮 {lindo(base)} + {lindo(p)}% = **{lindo(base * (1 + p / 100))}** (son {lindo(base * p / 100)} más)"
    if m := re.search(num + r"\s*(?:-|menos)\s*(?:el\s*)?" + num + r"\s*%", t):
        base, p = numero(m.group(1)), numero(m.group(2))
        return f"🧮 {lindo(base)} − {lindo(p)}% = **{lindo(base * (1 - p / 100))}** (un descuento de {lindo(base * p / 100)})"
    if m := re.search(r"que (?:porcentaje|%) (?:es|representa)\s*" + num + r"\s*(?:de|del)\s*" + num, t):
        parte, total = numero(m.group(1)), numero(m.group(2))
        if total:
            return f"🧮 {lindo(parte)} es el **{lindo(parte / total * 100)}%** de {lindo(total)}"
    return None


# ============================================================================ días que faltan
FECHAS_FIJAS = {"navidad": (12, 25), "nochebuena": (12, 24), "ano nuevo": (1, 1), "fin de ano": (12, 31),
                "reyes": (1, 6), "san valentin": (2, 14), "dia del amigo": (7, 20), "halloween": (10, 31),
                "la primavera": (9, 21), "primavera": (9, 21), "el 25 de mayo": (5, 25), "9 de julio": (7, 9)}


def _proxima(mes: int, dia: int, hoy: date) -> date:
    """Próxima vez que cae ese día (el 29 de febrero busca el próximo año bisiesto). ValueError si no existe."""
    for anio in range(hoy.year, hoy.year + 9):
        try:
            f = date(anio, mes, dia)
        except ValueError:
            continue
        if f >= hoy:
            return f
    raise ValueError("fecha inexistente")


def dias_hasta(texto: str, cumple: tuple[int, int] | None = None, hoy: date | None = None) -> str | None:
    t = _n(texto)
    if not re.search(r"(cuantos dias|cuanto falta|faltan? para|cuanto queda)", t):
        return None
    hoy = hoy or datetime.now().date()
    objetivo, nombre = None, ""
    if "cumple" in t and cumple:
        objetivo, nombre = _proxima(cumple[1], cumple[0], hoy), "tu cumple 🎂"
    if objetivo is None:
        for clave, (mes, dia) in FECHAS_FIJAS.items():
            if clave in t:
                objetivo, nombre = _proxima(mes, dia, hoy), clave.replace("ano", "año").capitalize()
                break
    if objetivo is None and (m := re.search(r"(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?", t)):
        try:
            anio = int(m.group(3)) if m.group(3) else None
            if anio and anio < 100:
                anio += 2000
            objetivo = date(anio, int(m.group(2)), int(m.group(1))) if anio else _proxima(int(m.group(2)), int(m.group(1)), hoy)
        except ValueError:
            return None
    if objetivo is None and (m := re.search(r"(\d{1,2}) de (" + "|".join(MESES) + ")", t)):
        try:
            objetivo = _proxima(MESES.index(m.group(2)) + 1, int(m.group(1)), hoy)
        except ValueError:
            return None
    if objetivo is None and "fin de mes" in t:
        siguiente = date(hoy.year + (hoy.month == 12), hoy.month % 12 + 1, 1)
        objetivo, nombre = date.fromordinal(siguiente.toordinal() - 1), "fin de mes"
    if objetivo is None and ("fin de semana" in t or "finde" in t):
        objetivo, nombre = date.fromordinal(hoy.toordinal() + (5 - hoy.weekday()) % 7), "el finde"
    if objetivo is None:
        return None
    dias = (objetivo - hoy).days
    destino = nombre or f"el {fecha_larga(objetivo)}"
    if dias == 0:
        return f"📅 ¡Es hoy! {destino} 🎉"
    if dias == 1:
        return f"📅 ¡Falta solo 1 día para {destino}!"
    semanas = f" (unas {dias // 7} semanas)" if dias >= 14 else ""
    return f"📅 Faltan **{dias} días** para {destino}{semanas}"


# ============================================================================ unidades
# unidad → (magnitud, factor a la unidad base)
UNIDADES = {
    "km": ("long", 1000), "kilometro": ("long", 1000), "kilometros": ("long", 1000),
    "m": ("long", 1), "metro": ("long", 1), "metros": ("long", 1),
    "cm": ("long", 0.01), "centimetro": ("long", 0.01), "centimetros": ("long", 0.01),
    "mm": ("long", 0.001), "milimetro": ("long", 0.001), "milimetros": ("long", 0.001),
    "milla": ("long", 1609.344), "millas": ("long", 1609.344), "mi": ("long", 1609.344),
    "pie": ("long", 0.3048), "pies": ("long", 0.3048), "ft": ("long", 0.3048),
    "pulgada": ("long", 0.0254), "pulgadas": ("long", 0.0254), "in": ("long", 0.0254),
    "yarda": ("long", 0.9144), "yardas": ("long", 0.9144),
    "kg": ("masa", 1), "kilo": ("masa", 1), "kilos": ("masa", 1), "kilogramo": ("masa", 1), "kilogramos": ("masa", 1),
    "g": ("masa", 0.001), "gr": ("masa", 0.001), "gramo": ("masa", 0.001), "gramos": ("masa", 0.001),
    "lb": ("masa", 0.45359237), "libra": ("masa", 0.45359237), "libras": ("masa", 0.45359237),
    "oz": ("masa", 0.028349523), "onza": ("masa", 0.028349523), "onzas": ("masa", 0.028349523),
    "tonelada": ("masa", 1000), "toneladas": ("masa", 1000),
    "l": ("vol", 1), "litro": ("vol", 1), "litros": ("vol", 1),
    "ml": ("vol", 0.001), "mililitro": ("vol", 0.001), "mililitros": ("vol", 0.001),
    "galon": ("vol", 3.785411784), "galones": ("vol", 3.785411784), "taza": ("vol", 0.25), "tazas": ("vol", 0.25),
    "b": ("datos", 1), "byte": ("datos", 1), "bytes": ("datos", 1),
    "kb": ("datos", 1024), "mb": ("datos", 1024 ** 2), "gb": ("datos", 1024 ** 3), "tb": ("datos", 1024 ** 4),
    "segundo": ("tiempo", 1), "segundos": ("tiempo", 1), "seg": ("tiempo", 1),
    "minuto": ("tiempo", 60), "minutos": ("tiempo", 60), "min": ("tiempo", 60),
    "hora": ("tiempo", 3600), "horas": ("tiempo", 3600), "h": ("tiempo", 3600),
    "dia": ("tiempo", 86400), "dias": ("tiempo", 86400), "semana": ("tiempo", 604800), "semanas": ("tiempo", 604800),
    "ano": ("tiempo", 31557600), "anos": ("tiempo", 31557600),
    "km/h": ("vel", 1 / 3.6), "kmh": ("vel", 1 / 3.6), "mph": ("vel", 0.44704), "m/s": ("vel", 1),
    "c": ("temp", None), "°c": ("temp", None), "celsius": ("temp", None), "grados": ("temp", None),
    "f": ("temp", None), "°f": ("temp", None), "fahrenheit": ("temp", None),
    "k": ("temp", None), "kelvin": ("temp", None),
}
_UNI = "|".join(sorted((re.escape(u) for u in UNIDADES), key=len, reverse=True))


_ESCALAS = {"c": "c", "°c": "c", "celsius": "c", "grados": "c", "f": "f", "°f": "f", "fahrenheit": "f",
            "k": "k", "kelvin": "k"}


def _temp(valor: float, desde: str, hacia: str) -> float:
    d, h = _ESCALAS[desde], _ESCALAS[hacia]
    c = valor if d == "c" else (valor - 32) * 5 / 9 if d == "f" else valor - 273.15
    return c if h == "c" else c * 9 / 5 + 32 if h == "f" else c + 273.15


def convertir(texto: str) -> str | None:
    t = _n(texto).replace("º", "°")
    m = re.search(r"(-?\d[\d.,]*)\s*(" + _UNI + r")\b\.?\s*(?:a|en|son|=|->|pasados? a)\s*(?:cuant[oa]s\s*)?(" + _UNI + r")\b", t)
    if m:
        valor, desde, hacia = numero(m.group(1)), m.group(2), m.group(3)
    elif m := re.search(r"cuant[oa]s\s+(" + _UNI + r")\s+(?:son|hay en|tiene|equivalen a)\s+(-?\d[\d.,]*)\s*(" + _UNI + r")\b", t):
        hacia, valor, desde = m.group(1), numero(m.group(2)), m.group(3)
    else:
        return None
    (mag1, f1), (mag2, f2) = UNIDADES[desde], UNIDADES[hacia]
    if mag1 != mag2:
        return f"No puedo pasar {desde} a {hacia}: son cosas distintas 🤔"
    resultado = _temp(valor, desde, hacia) if mag1 == "temp" else valor * f1 / f2
    return f"📏 {lindo(valor)} {desde} = **{lindo(resultado, 4)} {hacia}**"


# ============================================================================ cotizaciones
_cache: dict = {}
NOMBRES_CASA = {"oficial": "Oficial", "blue": "Blue", "bolsa": "MEP (bolsa)", "contadoconliqui": "CCL",
                "tarjeta": "Tarjeta", "mayorista": "Mayorista", "cripto": "Cripto"}


def _obtener(clave: str, url: str):
    if clave in _cache and time.time() - _cache[clave][0] < 600:
        return _cache[clave][1]
    datos = get_json(url, timeout=10)
    _cache[clave] = (time.time(), datos)
    return datos


def dolares() -> dict:
    """{'oficial': {'compra':..., 'venta':...}, 'blue': {...}, ...}"""
    return {d["casa"]: d for d in _obtener("dolares", "https://dolarapi.com/v1/dolares")}


def moneda(codigo: str) -> dict:
    return _obtener(codigo, f"https://dolarapi.com/v1/cotizaciones/{codigo}")


def _fecha_cotizacion(d: dict) -> str:
    try:
        f = datetime.fromisoformat(d["fechaActualizacion"].replace("Z", "+00:00")).astimezone()
        return f"{f:%d/%m %H:%M}"
    except (KeyError, ValueError):
        return ""


def cotizacion(texto: str) -> str | None:
    """Responde preguntas de dólar/euro/real. Bloqueante (usa internet)."""
    t = _n(texto)
    es_euro = bool(re.search(r"\beuros?\b", t))
    es_real = bool(re.search(r"\breal(es)?\b", t)) and not es_euro
    es_dolar = bool(re.search(r"\b(dolar|dolares|usd|blue|mep|verdes?)\b", t))
    if not (es_dolar or es_euro or es_real):
        return None
    num = r"(\d[\d.,]*)"
    # conversión: "100 dólares a pesos" / "5000 pesos a dólares"
    a_pesos = re.search(num + r"\s*(?:dolares|dolar|usd|euros?|reales?)\b.*\b(?:a|en)\s*pesos", t) or \
        re.search(num + r"\s*(?:dolares|dolar|usd|euros?|reales?)\s*(?:cuanto es|son)", t)
    desde_pesos = re.search(num + r"\s*(?:pesos|ars|\$)\s*(?:a|en)\s*(?:dolares|dolar|usd|euros?|reales?)", t)
    if es_euro or es_real:
        codigo = "eur" if es_euro else "brl"
        nombre = "euro" if es_euro else "real"
        d = moneda(codigo)
        if a_pesos:
            n = numero(a_pesos.group(1))
            return f"💶 {lindo(n)} {nombre}s ≈ **${lindo(n * d['venta'])}** (a ${lindo(d['venta'])} venta)"
        if desde_pesos:
            n = numero(desde_pesos.group(1))
            return f"💶 ${lindo(n)} ≈ **{lindo(n / d['venta'])} {nombre}s** (a ${lindo(d['venta'])} venta)"
        return (f"💶 {nombre.capitalize()} oficial: compra ${lindo(d['compra'])} · venta **${lindo(d['venta'])}**"
                f"\n<small>Actualizado {_fecha_cotizacion(d)} · dolarapi.com</small>")
    ds = dolares()
    oficial, blue = ds.get("oficial"), ds.get("blue")
    if a_pesos:
        n = numero(a_pesos.group(1))
        lineas = [f"💵 {lindo(n)} dólares son:"]
        for casa in ("oficial", "blue", "tarjeta", "bolsa"):
            if casa in ds:
                lineas.append(f"- {NOMBRES_CASA[casa]}: **${lindo(n * ds[casa]['venta'])}**")
        return "\n".join(lineas)
    if desde_pesos:
        n = numero(desde_pesos.group(1))
        lineas = [f"💵 ${lindo(n)} pesos son:"]
        for casa in ("oficial", "blue", "bolsa"):
            if casa in ds:
                lineas.append(f"- {NOMBRES_CASA[casa]}: **US$ {lindo(n / ds[casa]['venta'])}**")
        return "\n".join(lineas)
    lineas = ["💵 **Dólar hoy** (compra / venta):"]
    for casa in ("oficial", "blue", "bolsa", "contadoconliqui", "tarjeta", "cripto"):
        if casa in ds and ds[casa].get("venta"):
            compra = f"${lindo(ds[casa]['compra'])}" if ds[casa].get("compra") else "—"
            lineas.append(f"- {NOMBRES_CASA[casa]}: {compra} / **${lindo(ds[casa]['venta'])}**")
    if oficial and blue and oficial.get("venta"):
        brecha = (blue["venta"] / oficial["venta"] - 1) * 100
        lineas.append(f"Brecha oficial–blue: {lindo(brecha, 1)}%")
    ref = blue or oficial or next(iter(ds.values()))
    lineas.append(f"<small>Actualizado {_fecha_cotizacion(ref)} · dolarapi.com</small>")
    return "\n".join(lineas)


def resolver(texto: str, cumple: tuple[int, int] | None = None) -> str | None:
    """Prueba todo lo que no necesita internet. Devuelve la respuesta o None."""
    for funcion in (porcentaje, convertir, calcular):
        try:
            r = funcion(texto)
        except (ValueError, ZeroDivisionError, OverflowError):
            r = None
        if r:
            return r
    return dias_hasta(texto, cumple)
