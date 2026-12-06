"""Convertir texto con un markdown chiquito a HTML (para el globo y el historial del chat)."""
import html
import re


def markdown_simple(texto: str) -> str:
    """Negritas, cursivas, código, links, listas y saltos de línea. El resto se escapa.
    Deja pasar algunas etiquetas propias: <small>, <span style='...'>, <b>."""
    guardado = []

    def proteger(m):
        guardado.append(m.group(0))
        return f"\x00{len(guardado) - 1}\x00"

    t = re.sub(r"</?small>|<span style='[^']*'>|</span>|</?b>", proteger, texto)
    t = html.escape(t, quote=False)
    t = re.sub(r"\x00(\d+)\x00", lambda m: guardado[int(m.group(1))], t)
    t = re.sub(r"```(.*?)```", lambda m: "<pre>" + m.group(1).strip() + "</pre>", t, flags=re.S)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r"<a href='\2'>\1</a>", t)
    t = re.sub(r"(?<!['\">=])(https?://[^\s<]+)", r"<a href='\1'>\1</a>", t)
    lineas = []
    for linea in t.split("\n"):
        if re.match(r"^\s*[-•]\s+", linea):
            linea = "&nbsp;• " + re.sub(r"^\s*[-•]\s+", "", linea)
        elif re.match(r"^\s*#{1,4}\s+", linea):
            linea = "<b>" + re.sub(r"^\s*#{1,4}\s+", "", linea) + "</b>"
        lineas.append(linea)
    return "<br>".join(lineas)


def sin_formato(texto: str) -> str:
    t = html.unescape(re.sub(r"<br\s*/?>", "\n", re.sub(r"</tr>", "\n", texto)))
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    return t.replace("**", "").replace("`", "")
