"""Charla sin IA: entiende saludos, emociones, cumplidos, pedidos de chistes... y responde con gracia.
Las frases están en app/contenido_extra.py (INTENCIONES). También se usa si la IA falla."""
import random
import re

from .. import contenido_extra as extra
from .busqueda import normalizar

CATEGORIAS_CONTAR = {"charla", "chistes", "curiosidades", "trivia", "acertijos", "atajos", "motivacion", "desafios",
                     "palabras", "dichos", "historias", "cumplidos"}


def _norm(texto: str) -> str:
    n = normalizar(texto)
    n = re.sub(r"[¿?¡!.,;:…]+", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def responder(texto: str, nombre: str = "") -> tuple[str, dict] | None:
    """Devuelve (texto, meta) o None si no es charla. meta puede tener: contar (categoría), animo, estado, accion."""
    n = _norm(texto)
    if not n or len(n) > 160:
        return None
    for patron, respuestas, meta in extra.INTENCIONES:
        m = re.search(patron, n)
        if not m:
            continue
        r = random.choice(respuestas)
        if r.startswith("@"):
            especial = r[1:]
            if especial in CATEGORIAS_CONTAR:
                return "", {"contar": especial}
            if especial == "moneda":
                return random.choice(["🪙 ¡Salió **cara**!", "🪙 ¡Salió **ceca**!"]), {"estado": "alerta"}
            if especial == "dado":
                return f"🎲 ¡Salió un **{random.randint(1, 6)}**!", {"estado": "alerta"}
            if especial == "numero":
                rango = re.search(r"entre (\d+) y (\d+)", n)
                a, b = (int(rango.group(1)), int(rango.group(2))) if rango else (1, 100)
                if a > b:
                    a, b = b, a
                return f"🔢 Elijo el **{random.randint(a, b)}**", {"accion": "pensar"}
            if especial == "elegir":
                opciones = [o.strip() for o in re.split(r",|\bo\b|\by\b", m.group(2)) if o.strip()]
                if len(opciones) < 2:
                    return "Dame al menos dos opciones, separadas con «o» 😄", {}
                return random.choice(extra.ELEGIR).format(x=random.choice(opciones)), {"accion": "pensar"}
            continue
        r = r.replace("{, nombre}", f", {nombre}" if nombre else "")
        return r, dict(meta)
    return None


def no_entiendo() -> str:
    return random.choice(extra.NO_ENTIENDO)
