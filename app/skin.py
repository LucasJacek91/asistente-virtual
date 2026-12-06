"""Carga de skins (apariencias del personaje).

FORMA FÁCIL (GIFs, sin configurar nada)
---------------------------------------
Creá una carpeta dentro de  %APPDATA%\\AsistenteVirtual\\skins\\  (ej. "gato") y poné
adentro un GIF por animación. El nombre del archivo dice qué animación es:

  Básicas                        Ánimos (cada uno con su versión "hablar")
  -------                        -----------------------------------------
  idle.gif  (o quieto.gif) *     pensando.gif     pensandohablar.gif
  hablar.gif                     tonto.gif        tontohablar.gif
  caminar.gif                    desafiante.gif   desafiantehablar.gif
  caminar_izquierda.gif          errorgrave.gif   errorgravehablar.gif
  alerta.gif                     enojado.gif      enojadohablar.gif
  dormir.gif
  arrastrar.gif                  * la única obligatoria

Si falta alguna, se usa la más parecida (ver CAIDA más abajo): por ejemplo, sin
"tontohablar" se usa "hablar" (o "tonto" si tampoco hay "hablar"), y sin "errorgrave" se usa "tonto".
Los nombres son flexibles: "Gato Pensando Hablar.gif", "pensando_hablar.gif" o
"gato-enojado-hablando.gif" también sirven. Se respetan los tiempos de cada cuadro.

FORMA AVANZADA (skin.json, opcional)
------------------------------------
Para tiras de PNG (todos los cuadros uno al lado del otro) o para ajustar detalles:
{
  "nombre": "Mi personaje",
  "ancho_cuadro": 128, "alto_cuadro": 128,      # solo para tiras PNG
  "mira_a_la_derecha": true,
  "tamano": 150,                                # alto/ancho máximo en píxeles al 100%
  "velocidad": 1.0,                             # >1 más rápido, <1 más lento
  "icono": "icono.png",
  "animaciones": {
    "idle": {"archivo": "idle.png", "cuadros": 6, "fps": 4},
    "caminar": {"archivo": "caminar.gif"}       # también puede apuntar a un GIF
  }
}
"""
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QImageReader, QPixmap, QTransform

from .rutas import carpetas_skins

EXTENSIONES = {".gif", ".webp", ".png", ".apng", ".jpg", ".jpeg", ".bmp"}
TAMANO_AUTO = 160          # si un GIF es más grande que esto, se achica a este tamaño
DEMORA_MINIMA_MS = 20      # algunos GIFs dicen "0 ms"; los navegadores usan ~100 en ese caso
DEMORA_POR_DEFECTO_MS = 100

ANIMOS = ["pensando", "tonto", "desafiante", "errorgrave", "enojado"]

# Si una animación no está en la skin, se prueban estas en orden (y al final "idle").
# Las de hablar de cada ánimo prefieren "hablar" (que mueva la boca) y si no existe,
# la cara del ánimo en reposo.
CAIDA = {
    "hablar": [],
    "caminar": [],
    "caminar_izquierda": ["caminar"],
    "alerta": [],
    "dormir": [],
    "arrastrar": ["alerta"],
    "pensando": [],
    "pensandohablar": ["hablar", "pensando"],
    "tonto": [],
    "tontohablar": ["hablar", "tonto"],
    "desafiante": [],
    "desafiantehablar": ["hablar", "desafiante"],
    "errorgrave": ["tonto"],
    "errorgravehablar": ["tontohablar", "hablar", "errorgrave", "tonto"],
    "enojado": [],
    "enojadohablar": ["hablar", "enojado"],
}

# palabras clave en el nombre del archivo
CLAVES_ANIMO = {
    "errorgrave": {"errorgrave", "error", "grave", "fatal", "crash", "roto", "rota", "averiado"},
    "enojado": {"enojado", "enojada", "enojo", "angry", "furioso", "furiosa", "bronca", "mad"},
    "desafiante": {"desafiante", "desafio", "canchero", "canchera", "sabelotodo", "smug", "challenge"},
    "tonto": {"tonto", "tonta", "confundido", "confundida", "confused", "perdido", "perdida", "dumb"},
    "pensando": {"pensando", "pensar", "piensa", "pensativo", "pensativa", "think", "thinking"},
}
CLAVES_HABLAR = {"hablar", "hablando", "habla", "talk", "talking", "charla", "charlar", "charlando",
                 "decir", "diciendo", "speak", "speaking"}
CLAVES_BASICAS = {
    "caminar": {"caminar", "caminando", "camina", "walk", "walking", "andar", "andando"},
    "arrastrar": {"arrastrar", "arrastrando", "arrastrado", "agarrado", "colgado", "drag", "dragging"},
    "dormir": {"dormir", "durmiendo", "duerme", "dormido", "dormida", "sleep", "sleeping", "zzz"},
    "alerta": {"alerta", "alert", "aviso", "avisar", "sorpresa", "sorprendido", "notificacion", "jump", "saltar"},
    "idle": {"idle", "quieto", "quieta", "parado", "parada", "reposo", "normal", "default", "espera",
             "esperando", "stand"},
}
CLAVES_IZQUIERDA = {"left", "izquierda", "izq"}
TODAS_LAS_CLAVES = (set().union(*CLAVES_ANIMO.values(), *CLAVES_BASICAS.values())
                    | CLAVES_HABLAR | CLAVES_IZQUIERDA)


@dataclass
class Animacion:
    nombre: str
    cuadros: list[QPixmap]
    cuadros_espejo: list[QPixmap]
    duraciones: list[int]          # ms de cada cuadro
    loop: bool = True

    def cuadro(self, indice: int, espejado: bool = False) -> QPixmap:
        lista = self.cuadros_espejo if espejado else self.cuadros
        return lista[indice % len(lista)]

    def duracion(self, indice: int) -> int:
        return self.duraciones[indice % len(self.duraciones)]


@dataclass
class Skin:
    nombre: str
    carpeta: Path
    ancho: int
    alto: int
    mira_a_la_derecha: bool
    animaciones: dict[str, Animacion] = field(default_factory=dict)
    icono: QIcon | None = None

    def animacion(self, nombre: str) -> Animacion:
        """Devuelve la animación pedida o, si la skin no la tiene, la más parecida."""
        for candidata in [nombre, *CAIDA.get(nombre, []), "idle"]:
            if candidata in self.animaciones:
                return self.animaciones[candidata]
        return self.animaciones["idle"]

    def tiene(self, nombre: str) -> bool:
        return nombre in self.animaciones


# ======================================================================= búsqueda
def _normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _separar_pegadas(palabra: str) -> set[str]:
    """'pensandohablar' → {'pensando', 'hablar'}; 'errorgravehablar' → {'errorgrave', 'hablar'}."""
    if palabra in TODAS_LAS_CLAVES:
        return {palabra}
    for i in range(3, len(palabra) - 2):
        izq, der = palabra[:i], palabra[i:]
        if izq in TODAS_LAS_CLAVES:
            resto = _separar_pegadas(der)
            if resto:
                return {izq} | resto
    return set()


def animacion_por_nombre(texto: str) -> str | None:
    """'Gato Pensando Hablar' → 'pensandohablar'. None si no reconoce ninguna palabra."""
    palabras = set()
    for p in re.split(r"[^a-z0-9]+", _normalizar(texto)):
        if p:
            palabras |= _separar_pegadas(p) or {p}
    habla = bool(palabras & CLAVES_HABLAR)
    for animo, claves in CLAVES_ANIMO.items():
        if palabras & claves:
            return animo + ("hablar" if habla else "")
    if palabras & CLAVES_BASICAS["caminar"]:
        return "caminar_izquierda" if palabras & CLAVES_IZQUIERDA else "caminar"
    for nombre in ("arrastrar", "dormir", "alerta"):
        if palabras & CLAVES_BASICAS[nombre]:
            return nombre
    if habla:
        return "hablar"
    if palabras & CLAVES_BASICAS["idle"]:
        return "idle"
    return None


def animacion_por_nombre_de_archivo(ruta: Path) -> str | None:
    return animacion_por_nombre(ruta.stem)


def _imagenes_en(carpeta: Path) -> list[Path]:
    if not carpeta.is_dir():
        return []
    return sorted(p for p in carpeta.iterdir()
                  if p.is_file() and p.suffix.lower() in EXTENSIONES and p.stem.lower() != "icono")


def _es_skin(carpeta: Path) -> bool:
    return (carpeta / "skin.json").exists() or bool(_imagenes_en(carpeta))


def buscar_skin(nombre: str) -> Path | None:
    for base in carpetas_skins():
        candidata = base / nombre
        if _es_skin(candidata):
            return candidata
    return None


def listar_skins() -> list[str]:
    nombres = []
    for base in carpetas_skins():
        if base.exists():
            for sub in sorted(base.iterdir()):
                if sub.is_dir() and _es_skin(sub) and sub.name not in nombres:
                    nombres.append(sub.name)
    return nombres


def archivos_sueltos_en_skins() -> list[str]:
    """Imágenes puestas directo en la carpeta skins (sin subcarpeta): error común."""
    return [p.name for p in _imagenes_en(carpetas_skins()[0])]


# ========================================================================= lectura
def _leer_animado(ruta: Path) -> tuple[list[QPixmap], list[int]]:
    """Lee todos los cuadros de un GIF/WEBP/PNG con sus demoras."""
    lector = QImageReader(str(ruta))
    cuadros, demoras = [], []
    while True:
        imagen = lector.read()
        if imagen.isNull():
            break
        demora = lector.nextImageDelay()
        cuadros.append(QPixmap.fromImage(imagen))
        demoras.append(demora if demora >= DEMORA_MINIMA_MS else DEMORA_POR_DEFECTO_MS)
        if not lector.supportsAnimation() or not lector.canRead():
            break
    if not cuadros:
        raise ValueError(f"No pude leer '{ruta.name}': {lector.errorString()}")
    return cuadros, demoras


def _leer_tira(ruta: Path, ancho: int, alto: int, n: int | None) -> list[QPixmap]:
    hoja = QPixmap(str(ruta))
    if hoja.isNull():
        raise ValueError(f"No pude abrir '{ruta.name}'")
    n = n or max(1, hoja.width() // ancho)
    return [hoja.copy(i * ancho, 0, ancho, alto) for i in range(n)]


def _cargar_desde_json(carpeta: Path, info: dict) -> dict[str, tuple[list[QPixmap], list[int], bool]]:
    crudas = {}
    ancho = int(info.get("ancho_cuadro", 128))
    alto = int(info.get("alto_cuadro", 128))
    for clave, datos in info.get("animaciones", {}).items():
        nombre = clave if clave in CAIDA or clave == "idle" else (animacion_por_nombre(clave) or clave)
        ruta = carpeta / datos["archivo"]
        try:
            n = datos.get("cuadros")
            es_tira = ruta.suffix.lower() == ".png" and (n is None or int(n) > 1) and "fps" in datos
            if es_tira:
                cuadros = _leer_tira(ruta, ancho, alto, int(n) if n else None)
                demoras = [int(1000 / max(float(datos.get("fps", 6)), 0.1))] * len(cuadros)
            else:
                cuadros, demoras = _leer_animado(ruta)
                if "fps" in datos:
                    demoras = [int(1000 / max(float(datos["fps"]), 0.1))] * len(cuadros)
            crudas[nombre] = (cuadros, demoras, bool(datos.get("loop", True)))
        except (ValueError, OSError) as e:
            print(f"[skin] {e}")
    return crudas


def _cargar_desde_archivos(carpeta: Path) -> dict[str, tuple[list[QPixmap], list[int], bool]]:
    crudas = {}
    imagenes = _imagenes_en(carpeta)
    sin_reconocer = []
    for ruta in imagenes:
        anim = animacion_por_nombre_de_archivo(ruta)
        if anim is None:
            sin_reconocer.append(ruta)
            continue
        if anim in crudas:
            continue  # ya hay una para esa animación
        try:
            cuadros, demoras = _leer_animado(ruta)
            crudas[anim] = (cuadros, demoras, True)
        except (ValueError, OSError) as e:
            print(f"[skin] {e}")
    # sin "quieto": usamos el primer archivo sin nombre reconocido, o cualquiera
    if "idle" not in crudas:
        for ruta in sin_reconocer + imagenes:
            try:
                cuadros, demoras = _leer_animado(ruta)
                crudas["idle"] = (cuadros, demoras, True)
                if ruta in sin_reconocer:
                    sin_reconocer.remove(ruta)
                break
            except (ValueError, OSError):
                continue
    # los no reconocidos quedan como animaciones extra con su propio nombre
    for ruta in sin_reconocer:
        clave = _normalizar(ruta.stem)
        if clave not in crudas:
            try:
                cuadros, demoras = _leer_animado(ruta)
                crudas[clave] = (cuadros, demoras, True)
            except (ValueError, OSError):
                pass
    return crudas


def cargar_skin(nombre: str, escala: float = 1.0) -> Skin:
    carpeta = buscar_skin(nombre) or buscar_skin("default")
    if carpeta is None:
        raise FileNotFoundError("No encontré ninguna apariencia (ni siquiera la 'default').")

    ruta_json = carpeta / "skin.json"
    info = {}
    if ruta_json.exists():
        info = json.loads(ruta_json.read_text(encoding="utf-8"))
        crudas = _cargar_desde_json(carpeta, info)
        if "idle" not in crudas:          # json incompleto: completamos con los archivos sueltos
            for k, v in _cargar_desde_archivos(carpeta).items():
                crudas.setdefault(k, v)
    else:
        crudas = _cargar_desde_archivos(carpeta)

    if "idle" not in crudas:
        raise ValueError(f"En '{carpeta.name}' no encontré ninguna imagen que pueda usar "
                         "(poné al menos un GIF llamado idle.gif o quieto.gif).")

    # tamaño: el cuadro más grande de todas las animaciones manda
    ancho_nat = max(c.width() for cuadros, _, _ in crudas.values() for c in cuadros)
    alto_nat = max(c.height() for cuadros, _, _ in crudas.values() for c in cuadros)
    tamano = info.get("tamano")
    if tamano:
        base = float(tamano) / max(ancho_nat, alto_nat)
    elif max(ancho_nat, alto_nat) > TAMANO_AUTO * 1.25:
        base = TAMANO_AUTO / max(ancho_nat, alto_nat)   # GIF gigante: lo achicamos
    else:
        base = 1.0
    factor = base * escala
    velocidad = max(0.1, float(info.get("velocidad", 1.0)))

    skin = Skin(
        nombre=info.get("nombre", carpeta.name),
        carpeta=carpeta,
        ancho=max(16, round(ancho_nat * factor)),
        alto=max(16, round(alto_nat * factor)),
        mira_a_la_derecha=bool(info.get("mira_a_la_derecha", True)),
    )

    espejo = QTransform().scale(-1, 1)
    for nombre_anim, (cuadros, demoras, loop) in crudas.items():
        if abs(factor - 1.0) > 0.01:
            cuadros = [c.scaled(max(1, round(c.width() * factor)), max(1, round(c.height() * factor)),
                                Qt.KeepAspectRatio, Qt.SmoothTransformation) for c in cuadros]
        skin.animaciones[nombre_anim] = Animacion(
            nombre=nombre_anim,
            cuadros=cuadros,
            cuadros_espejo=[c.transformed(espejo) for c in cuadros],
            duraciones=[max(DEMORA_MINIMA_MS, int(d / velocidad)) for d in demoras],
            loop=loop,
        )

    icono = info.get("icono", "icono.png")
    if (carpeta / icono).exists():
        skin.icono = QIcon(str(carpeta / icono))
    else:
        skin.icono = QIcon(skin.animaciones["idle"].cuadros[0])
    return skin
