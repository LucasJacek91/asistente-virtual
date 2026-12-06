"""Clima con Open-Meteo (gratis, sin registro ni API key). Datos: Open-Meteo.com (CC BY 4.0)."""
import time
from datetime import datetime

from PySide6.QtCore import QObject, QTimer

from ..red import get_json
from ..tareas import en_segundo_plano

ATRIBUCION = "Datos: Open-Meteo.com"

# Códigos WMO → (descripción, emoji)
CODIGOS = {
    0: ("despejado", "☀️"), 1: ("mayormente despejado", "🌤"), 2: ("parcialmente nublado", "⛅"),
    3: ("nublado", "☁️"), 45: ("con niebla", "🌫"), 48: ("con niebla helada", "🌫"),
    51: ("con llovizna débil", "🌦"), 53: ("con llovizna", "🌦"), 55: ("con llovizna intensa", "🌧"),
    56: ("con llovizna helada", "🌧"), 57: ("con llovizna helada intensa", "🌧"),
    61: ("con lluvia débil", "🌦"), 63: ("con lluvia", "🌧"), 65: ("con lluvia fuerte", "🌧"),
    66: ("con lluvia helada", "🌧"), 67: ("con lluvia helada fuerte", "🌧"),
    71: ("con nevadas débiles", "🌨"), 73: ("con nieve", "🌨"), 75: ("con nevadas fuertes", "❄️"),
    77: ("con granizo fino", "🌨"), 80: ("con chaparrones", "🌦"), 81: ("con chaparrones fuertes", "🌧"),
    82: ("con chaparrones violentos", "⛈"), 85: ("con chaparrones de nieve", "🌨"), 86: ("con mucha nieve", "❄️"),
    95: ("con tormenta", "⛈"), 96: ("con tormenta y granizo", "⛈"), 99: ("con tormenta fuerte y granizo", "⛈"),
}


def describir(codigo: int, es_de_dia: bool = True) -> tuple[str, str]:
    texto, emoji = CODIGOS.get(int(codigo), ("raro", "🌡"))
    if not es_de_dia and codigo in (0, 1):
        emoji = "🌙"
    return texto, emoji


def geocodificar(lugar: str) -> dict:
    """'Rosario, Santa Fe' → {nombre, lat, lon, detalle}. Usa el buscador de Open-Meteo."""
    partes = [p.strip() for p in lugar.split(",") if p.strip()]
    if not partes:
        raise ValueError("Escribí una ciudad.")
    r = get_json("https://geocoding-api.open-meteo.com/v1/search",
                 {"name": partes[0], "count": 10, "language": "es", "format": "json"})
    resultados = r.get("results") or []
    if not resultados:
        raise ValueError(f"No encontré '{partes[0]}'.")
    pistas = [p.lower() for p in partes[1:]]

    def coincide(res):
        texto = " ".join(str(res.get(k, "")) for k in ("admin1", "admin2", "country", "country_code")).lower()
        return sum(1 for p in pistas if p in texto)

    mejor = max(resultados, key=lambda res: (coincide(res), res.get("population") or 0))
    detalle = ", ".join(x for x in (mejor.get("admin1"), mejor.get("country")) if x)
    return {"nombre": mejor["name"], "lat": mejor["latitude"], "lon": mejor["longitude"], "detalle": detalle}


def pronostico(lat: float, lon: float) -> dict:
    return get_json("https://api.open-meteo.com/v1/forecast", {
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 2,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day",
        "hourly": "precipitation_probability,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
    })


class Clima(QObject):
    def __init__(self, asistente):
        super().__init__()
        self.asistente = asistente
        self.ultimo: dict | None = None
        self.hora_ultimo = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._chequeo_periodico)
        self._timer.start(60 * 60_000)
        QTimer.singleShot(20_000, self._chequeo_periodico)

    def cfg(self, clave):
        return self.asistente.config[clave]

    # -------------------------------------------------------------- datos
    def _ubicacion(self) -> dict:
        """Lugar configurado (con las coordenadas guardadas para no buscarlas cada vez)."""
        lugar = (self.cfg("clima_ciudad") or "").strip()
        if not lugar:
            raise ValueError("No tengo configurada tu ciudad. Ponela en Ajustes → Clima.")
        guardado = self.cfg("clima_ubicacion") or {}
        if guardado.get("busqueda") == lugar:
            return guardado
        datos = geocodificar(lugar)
        datos["busqueda"] = lugar
        self.asistente.config["clima_ubicacion"] = datos   # se guarda en el hilo principal después
        return datos

    def obtener(self) -> dict:
        """Bloqueante (llamar en segundo plano). Usa caché de 15 minutos."""
        if self.ultimo and time.time() - self.hora_ultimo < 15 * 60:
            return self.ultimo
        ubic = self._ubicacion()
        datos = pronostico(ubic["lat"], ubic["lon"])
        datos["_lugar"] = ubic["nombre"]
        self.ultimo, self.hora_ultimo = datos, time.time()
        return datos

    @staticmethod
    def texto(datos: dict, corto: bool = False) -> str:
        c, d = datos["current"], datos["daily"]
        desc, emoji = describir(c["weather_code"], bool(c.get("is_day", 1)))
        lugar = datos.get("_lugar", "")
        if corto:
            return f"{c['temperature_2m']:.0f}° {emoji} {desc}"
        lluvia = d["precipitation_probability_max"][0]
        lineas = [f"{emoji} En {lugar}: {c['temperature_2m']:.0f}° (sensación {c['apparent_temperature']:.0f}°), {desc}.",
                  f"Hoy: máx {d['temperature_2m_max'][0]:.0f}° / mín {d['temperature_2m_min'][0]:.0f}° · "
                  f"lluvia {lluvia or 0:.0f}% · viento {c['wind_speed_10m']:.0f} km/h · humedad "
                  f"{c['relative_humidity_2m']:.0f}%"]
        man_desc, man_emoji = describir(d["weather_code"][1])
        lineas.append(f"Mañana: {man_emoji} {d['temperature_2m_min'][1]:.0f}° a {d['temperature_2m_max'][1]:.0f}°, "
                      f"{man_desc}.")
        if c["temperature_2m"] >= 32:
            lineas.append("¡Hace mucho calor! Tomá agua 💧")
        elif c["temperature_2m"] <= 5:
            lineas.append("¡Abrigate bien! 🧣")
        return "\n".join(lineas)

    def lluvia_proximas_horas(self, datos: dict, horas: int = 3) -> int:
        ahora = datetime.now().strftime("%Y-%m-%dT%H:00")
        tiempos = datos["hourly"]["time"]
        probs = datos["hourly"]["precipitation_probability"]
        try:
            i = tiempos.index(ahora)
        except ValueError:
            i = 0
        valores = [p for p in probs[i:i + horas + 1] if p is not None]
        return max(valores) if valores else 0

    # ------------------------------------------------------------- acciones
    def contar(self):
        """El personaje piensa, consulta y te cuenta el clima."""
        self.asistente.pensar()
        en_segundo_plano(self.obtener, al_terminar=self._contar_ok, al_fallar=self._fallo)

    def _contar_ok(self, datos):
        self.asistente.config.guardar()
        self.asistente.exito()
        self.asistente.responder(self.texto(datos) + f"\n({ATRIBUCION})", titulo="El clima")

    def _fallo(self, e):
        self.asistente.error(f"No pude ver el clima 🤔\n{e}")

    def _chequeo_periodico(self):
        if not self.cfg("clima_ciudad"):
            return
        en_segundo_plano(self.obtener, al_terminar=self._revisar_lluvia, al_fallar=lambda e: None)

    def _revisar_lluvia(self, datos):
        self.asistente.config.guardar()
        if not self.cfg("clima_aviso_lluvia") or not self.asistente.puede_hablar_solo():
            return
        prob = self.lluvia_proximas_horas(datos)
        hoy = datetime.now().strftime("%Y-%m-%d")
        if prob >= 70 and self.cfg("clima_ultimo_aviso_lluvia") != hoy:
            self.asistente.config["clima_ultimo_aviso_lluvia"] = hoy
            self.asistente.config.guardar()
            self.asistente.decir(f"Ojo: hay {prob}% de probabilidad de lluvia en las próximas horas ☔\n"
                                 "Si salís, llevá paraguas.", titulo="Se viene lluvia", estado="alerta")
