"""Traducciones inglés ↔ español. Usa MyMemory (gratis, sin cuenta) y si falla, la IA configurada."""
import re

from ..red import ErrorRed, get_json

PALABRAS_INGLES = set("""the and you that was for are with his they this have from one had word but not what all
were when your can said there use each which she how their will other about out many then them these some her
would make like him into time has look two more write see number could people than first been call who its now
find long down day did get come made may part is it of to in be on at by an or we my do if so up are
please thanks thank hello error file not found failed warning click here update download free sale buy new
should does don't can't won't i'm it's you're let's what's there's hello hi world good morning night love
yes where why because just know think want need help""".split())
PALABRAS_ESPANOL = set("""que el la los las de del es en por con para una uno un mi tu me te se lo le y o pero
como cuando donde gusta esta este esto muy mas hola gracias si no yo vos""".split())


def parece_ingles(texto: str, minimo: int = 3) -> bool:
    palabras = re.findall(r"[a-zA-Z']+", texto.lower())
    if len(palabras) < minimo or re.search(r"[áéíóúñ¿¡]", texto.lower()):
        return False
    comunes = sum(1 for p in palabras if p in PALABRAS_INGLES)
    espanol = sum(1 for p in palabras if p in PALABRAS_ESPANOL)
    return comunes > espanol and comunes / len(palabras) >= 0.25


def _mymemory(texto: str, de: str, a: str) -> str:
    r = get_json("https://api.mymemory.translated.net/get", {"q": texto[:480], "langpair": f"{de}|{a}"}, timeout=12)
    traducido = (r.get("responseData") or {}).get("translatedText") or ""
    if not traducido or "MYMEMORY WARNING" in traducido.upper():
        raise ErrorRed("El traductor gratuito no respondió (¿límite diario?).")
    return traducido


NOMBRES = {"es": "español rioplatense", "en": "inglés", "ja": "japonés (natural, en kanji y kana)"}


def traducir(texto: str, cerebro=None, a: str | None = None, de: str | None = None) -> str:
    """Traduce (bloqueante). Si 'a' es None, adivina: inglés → español, cualquier otra cosa → inglés."""
    texto = texto.strip()
    if a is None:
        a = "es" if parece_ingles(texto, minimo=1) else "en"
    if de is None:
        de = "en" if a == "es" else "es"
    hay_ia = cerebro is not None and cerebro.proveedor != "ninguno"
    pedido_ia = (f"Traducí al {NOMBRES.get(a, a)} este texto. Respondé SOLO con la traducción"
                 f"{' (en japonés natural, con kanji y kana, sin romaji)' if a == 'ja' else ''}:\n\n{texto}")
    if a == "ja" and hay_ia:               # MyMemory recorta y traduce mal al japonés: preferimos la IA
        try:
            return cerebro.completar_simple(pedido_ia)
        except ErrorRed:
            pass
    try:
        return _mymemory(texto, de, a)
    except ErrorRed:
        if not hay_ia:
            raise
    return cerebro.completar_simple(pedido_ia)


_IDIOMAS = {"ingles": "en", "inglés": "en", "english": "en", "espanol": "es", "español": "es", "castellano": "es",
            "spanish": "es", "japones": "ja", "japonés": "ja", "japanese": "ja", "japo": "ja"}
_IDI_RE = r"(ingl[eé]s|english|espa[ñn]ol|castellano|spanish|japon[eé]s|japanese)"


def _codigo_idioma(nombre: str | None) -> str | None:
    return _IDIOMAS.get((nombre or "").lower().strip()) if nombre else None


def pedido_de_traduccion(texto: str) -> tuple[str, str | None] | None:
    """'traducí hello world' → ('hello world', None); '¿cómo se dice mariposa en japonés?' → ('mariposa', 'ja').
    Entiende: 'traducí al japonés: hola', 'traducí hola al inglés', 'translate hello to spanish'."""
    t = texto.strip()
    m = re.match(r"^(?:traducir|traduce|traduc[ií](?:me|lo)?|translate)\b\s*(?:(?:al|a|to|into)\s+" + _IDI_RE + r")?"
                 r"\s*[:\-]?\s*[\"«“']?(.+?)[\"»”']?\s*(?:(?:al|a|to|into)\s+" + _IDI_RE + r")?\s*[.!?]*\s*$", t, re.I | re.S)
    if m and m.group(2).strip() and not re.fullmatch(r"(?:al|a|to|into)\s+" + _IDI_RE, m.group(2).strip(), re.I):
        destino = _codigo_idioma(m.group(1)) or _codigo_idioma(m.group(3))
        return m.group(2).strip(), destino
    m = re.match(r"^¿?\s*c[oó]mo se dice\s+[\"«“']?(.+?)[\"»”']?\s+en\s+" + _IDI_RE + r"\s*\??$", t, re.I)
    if m:
        return m.group(1).strip(), _codigo_idioma(m.group(2))
    m = re.match(r"^¿?\s*qu[eé] (?:significa|quiere decir)\s+[\"«“']?([a-zA-Z' -]+?)[\"»”']?(?:\s+en\s+ingl[eé]s)?\s*\??$",
                 t, re.I)
    if m and not re.search(r"\b(?:que|el|la|los|las|de|un|una)\b", m.group(1).lower()) and not re.search(r"[áéíóúñ]", m.group(1)):
        return m.group(1), "es"
    return None
