"""Pedidos HTTP simples con la biblioteca estándar (sin dependencias extra)."""
import json
import urllib.error
import urllib.parse
import urllib.request

AGENTE = "AsistenteVirtual/0.3 (asistente de escritorio)"


class ErrorRed(Exception):
    pass


def _pedir(url: str, datos: bytes | None = None, headers: dict | None = None, timeout: float = 15,
           metodo: str | None = None) -> bytes:
    cab = {"User-Agent": AGENTE, "Accept": "application/json"}
    cab.update(headers or {})
    req = urllib.request.Request(url, data=datos, headers=cab, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        cuerpo = e.read().decode("utf-8", "replace")[:300]
        raise ErrorRed(f"El servidor respondió {e.code}: {cuerpo}") from e
    except urllib.error.URLError as e:
        raise ErrorRed(f"No pude conectarme ({e.reason})") from e
    except TimeoutError as e:
        raise ErrorRed("La conexión tardó demasiado") from e


def get_json(url: str, params: dict | None = None, headers: dict | None = None, timeout: float = 15):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    return json.loads(_pedir(url, headers=headers, timeout=timeout))


def post_json(url: str, cuerpo: dict, headers: dict | None = None, timeout: float = 120):
    cab = {"Content-Type": "application/json"}
    cab.update(headers or {})
    return json.loads(_pedir(url, json.dumps(cuerpo).encode("utf-8"), cab, timeout, "POST"))


def get_texto(url: str, params: dict | None = None, timeout: float = 15, headers: dict | None = None) -> str:
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    cab = {"Accept": "text/html,*/*"}
    cab.update(headers or {})
    return _pedir(url, headers=cab, timeout=timeout).decode("utf-8", "replace")
