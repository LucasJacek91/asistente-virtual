"""Configuración persistente en un JSON dentro de la carpeta de datos del usuario.
Casi todo se cambia desde Ajustes; también se puede editar config.json a mano (con el asistente cerrado)."""
import copy
import json
import os
import shutil
import time

from .rutas import carpeta_datos

POR_DEFECTO = {
    # --- general
    "nombre_usuario": "",
    "skin": "default",
    "escala": 1.0,
    "posicion": None,             # [x, y] en pantalla; None = abajo a la derecha
    "paseo_automatico": True,     # camina solo de vez en cuando
    "dormir_tras_minutos": 10,    # se duerme si no lo tocás en este tiempo (0 = nunca)
    "duracion_globo_min_seg": 3,
    "duracion_globo_max_seg": 15,
    "minutos_aviso_ignorado": 5,  # si no cerrás un aviso en este tiempo, se enoja y te lo repite (0 = nunca)
    "consejos_vistos": [],        # consejos que ya te enseñó (borrá la lista para volver a verlos)
    "iniciar_con_windows": False,
    "primer_arranque_hecho": False,   # la bienvenida guiada se muestra una sola vez
    "ultimo_saludo": "",
    # --- personalidad
    "asistente_nombre": "Bit",
    "asistente_genero": "varon",  # "varon" o "mujer": cambia cómo habla de sí mismo/a
    "silencio_hasta": 0,          # 0 = habla normal; -1 = silencio hasta que lo actives; si no, hora (epoch)
    # --- apariencia (ver app/temas.py)
    "tema": "Menta (claro)",
    "tema_retoques": {},          # colores cambiados a mano sobre el tema elegido
    "temas_guardados": {},        # temas propios guardados con nombre
    # --- frases que dice solo (ver app/modulos/frases.py para las variables)
    "frases": [],                 # tus propias frases (las que vienen incluidas están en app/contenido.py)
    "fecha_dicha": "",
    "frases_cada_minutos": 20,
    "frases_categorias": {        # qué tipo de cosas cuenta solo (se cambia en Ajustes → Charla)
        "charla": True, "chistes": True, "curiosidades": True, "bienestar": True, "productividad": True,
        "atajos": True, "motivacion": True, "acertijos": True, "trivia": True, "cumplidos": True, "dichos": True,
        "palabras": True, "desafios": True, "historias": True, "recuerdos": True, "momentos": True, "fechas": True,
        "propias": True},
    # --- recordatorios y pizarra
    "pizarra_geom": None,
    "pizarra_visible": True,
    # --- clima (Open-Meteo)
    "clima_ciudad": "",             # se pregunta en la bienvenida
    "clima_ubicacion": {},
    "clima_aviso_lluvia": True,
    "clima_en_saludo": True,
    "clima_ultimo_aviso_lluvia": "",
    # --- búsqueda de archivos
    "busqueda_carpetas": [],      # vacío = carpeta personal
    "busqueda_exclusiones": ["AppData", "node_modules", ".git", "__pycache__", "$Recycle.Bin",
                             "System Volume Information", "Windows", ".venv", "venv", ".cache", "$WinREAgent",
                             "ProgramData", ".gradle", ".m2", ".nuget"],
    "busqueda_reindexar_horas": 6,
    "busqueda_atajo": "Ctrl+Shift+Space",
    # --- alertas del sistema
    "alertas_sistema": True,
    "alerta_bateria": 20,
    "alerta_bateria_critica": 10,
    "alerta_disco_pct": 10,
    "alerta_disco_gb": 5,
    "alerta_cpu": 90,
    "alerta_ram": 90,
    "alerta_temp": 85,
    "alerta_red": True,
    # --- IA / chat
    "ia_proveedor": "ollama",     # "ollama", "openai" (cualquier API compatible) o "ninguno"
    "ia_url": "http://localhost:11434",
    "ia_modelo": "",              # vacío = elegir el mejor instalado
    "ia_clave": "",
    "apps_personalizadas": {},    # {"juego": "C:\\Juegos\\juego.exe"}
    # --- memoria (lo que sabe de vos)
    "memoria_activa": True,       # aprende datos tuyos de lo que le contás
    "memoria_charlas": True,      # guarda las últimas charlas para retomarlas al día siguiente
    # --- útiles del día a día
    "resumen_al_iniciar": True,   # el primer saludo del día trae el resumen
    "ultimo_resumen": "",
    "resumen_dolar": True,
    "no_molestar_pantalla_completa": True,   # se esconde en juegos/pelis/presentaciones
    "reacciones": False,          # comenta lo que estás haciendo (apps, sitios, juegos...)
    "reacciones_cada_minutos": 8, # como mucho un comentario cada tantos minutos
    "reacciones_apagadas": [],    # reglas que no querés ("youtube", "juegos"...)
    "aviso_sesion_larga_horas": 2,
    "foco_minutos": 25,
    "foco_descanso": 5,
    "foco_descanso_largo": 15,
    "foco_hoy": [],               # ["2026-12-02", cantidad]
    "portapapeles": False,         # te ofrece cosas cuando copiás (fechas, links, inglés, cuentas)
    "portapapeles_apagados": [],  # "fecha", "link", "ingles", "cuenta"
    "descargas_revisar_dias": 14, # cada cuántos días te sugiere limpiar Descargas (0 = nunca)
    "descargas_ultima_revision": "",
    "ocr_atajo": "Ctrl+Alt+T",
    # --- celular (Telegram)
    "telegram_token": "",
    "telegram_chat": 0,           # el chat vinculado (se completa solo)
    "telegram_enviar": "ausente", # "siempre", "ausente" (si no estás en la PC) o "nunca"
    "telegram_api": "https://api.telegram.org",
    # --- micrófono (Vosk, sin internet)
    "microfono": True,
    "microfono_atajo": "Ctrl+Alt+Space",
    "microfono_dispositivo": None,
    # --- voz del asistente (leer en voz alta)
    "habla_activa": False,
    "habla_voz": "edge:es-AR-ElenaNeural",
    "habla_que": "todo",          # "todo", "chat" (respuestas y avisos) o "avisos"
    "habla_velocidad": 100,       # %
    "habla_tono": 0,              # semitonos (-12 a +12)
    "habla_volumen": 85,          # %
    "habla_expresividad": 60,     # % (solo Piper)
}


SECRETOS = ("ia_clave", "telegram_token")   # se guardan cifrados en Windows (ver secretos.py)


class Config:
    def __init__(self):
        self.ruta = carpeta_datos() / "config.json"
        self.datos = copy.deepcopy(POR_DEFECTO)
        self._ilegibles: dict[str, str] = {}     # secretos cifrados que no pude abrir: se conservan tal cual
        self.cargar()

    def cargar(self):
        existia = self.ruta.exists()
        if existia:
            try:
                guardados = json.loads(self.ruta.read_text(encoding="utf-8"))
                if isinstance(guardados, dict):
                    # versiones anteriores usaban "frases_click"
                    if "frases_click" in guardados and "frases" not in guardados:
                        guardados["frases"] = guardados["frases_click"]
                    guardados.pop("frases_click", None)
                    guardados.pop("animaciones_vistas", None)       # el álbum de figuritas ya no existe
                    if isinstance(guardados.get("frases_categorias"), dict):
                        guardados["frases_categorias"].pop("cobol", None)
                        for nueva in ("acertijos", "trivia", "cumplidos", "dichos", "palabras", "desafios",
                                      "historias", "recuerdos"):
                            guardados["frases_categorias"].setdefault(nueva, True)
                    # las frases de ejemplo de la v0.3 ahora vienen incluidas: no las duplicamos como "propias"
                    viejas = {"¿Tomaste agua hoy, {nombre}? 💧", "Feliz {dia} 😄", "Afuera: {clima}",
                              "Tu próximo recordatorio: {proximo}", "Acordate de parpadear y mirar lejos un ratito 👀",
                              "Son las {hora}. ¿Una pausa para estirar las piernas? 🧘",
                              "Tenés {notas} notas en la pizarra. ¿Alguna ya está hecha? 📌",
                              "Si me necesitás para algo, doble clic y charlamos 💬"}
                    if isinstance(guardados.get("frases"), list):
                        guardados["frases"] = [f for f in guardados["frases"] if f not in viejas]
                    if "primer_arranque_hecho" not in guardados:
                        guardados["primer_arranque_hecho"] = True    # quien ya usaba la app no vuelve a ver la bienvenida
                    self.datos.update(guardados)
            except (json.JSONDecodeError, UnicodeDecodeError, OSError) as e:
                print(f"[config] No pude leer {self.ruta}: {e}. Uso valores por defecto.")
                self._guardar_copia_del_roto()
        self._abrir_secretos()
        self._sanear()
        self.guardar()

    def _abrir_secretos(self):
        from . import secretos
        for clave in SECRETOS:
            valor = self.datos.get(clave)
            if isinstance(valor, str) and valor.startswith(secretos.PREFIJO):
                abierto = secretos.descifrar(valor)
                if abierto is None:
                    self._ilegibles[clave] = valor
                    abierto = ""
                self.datos[clave] = abierto

    def _guardar_copia_del_roto(self):
        """Si el archivo está roto, lo guardamos aparte antes de que se pise con los valores por defecto."""
        try:
            if self.ruta.exists() and self.ruta.stat().st_size > 0:
                shutil.copy2(self.ruta, self.ruta.with_name(f"config.roto-{time.strftime('%Y%m%d-%H%M%S')}.json"))
        except OSError:
            pass

    def _sanear(self):
        """Si un valor guardado tiene un tipo imposible (por ejemplo texto donde va un número),
        vuelve al valor por defecto en vez de romper los Ajustes."""
        for clave, por_defecto in POR_DEFECTO.items():
            valor = self.datos.get(clave, por_defecto)
            if por_defecto is None:
                continue
            ok = True
            if isinstance(por_defecto, bool):
                if isinstance(valor, str) and valor.lower() in ("true", "false", "si", "sí", "no"):
                    valor = valor.lower() in ("true", "si", "sí")
                ok = isinstance(valor, bool)
            elif isinstance(por_defecto, (int, float)):
                if isinstance(valor, str):
                    try:
                        valor = float(valor.replace(",", "."))
                        valor = int(valor) if isinstance(por_defecto, int) and valor == int(valor) else valor
                    except ValueError:
                        ok = False
                ok = ok and isinstance(valor, (int, float)) and not isinstance(valor, bool) \
                    and valor == valor and abs(valor) < 1e12
                if ok and isinstance(por_defecto, int) and not isinstance(valor, int):
                    valor = int(valor)
            elif isinstance(por_defecto, str):
                ok = isinstance(valor, str)
            elif isinstance(por_defecto, list):
                ok = isinstance(valor, list)
            elif isinstance(por_defecto, dict):
                ok = isinstance(valor, dict)
            self.datos[clave] = valor if ok else copy.deepcopy(por_defecto)  # así el archivo siempre tiene todas las claves y se puede editar a mano

    def guardar(self):
        try:
            temporal = self.ruta.with_suffix(".tmp")
            from . import secretos
            a_disco = dict(self.datos)
            for clave in SECRETOS:
                if a_disco.get(clave):
                    self._ilegibles.pop(clave, None)
                    a_disco[clave] = secretos.cifrar(a_disco[clave])
                elif clave in self._ilegibles:
                    a_disco[clave] = self._ilegibles[clave]      # no pisamos algo que no pude leer
            temporal.write_text(json.dumps(a_disco, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(temporal, self.ruta)   # nunca queda un config.json a medio escribir
        except OSError as e:
            print(f"[config] No pude guardar {self.ruta}: {e}")

    def __getitem__(self, clave):
        return self.datos.get(clave, POR_DEFECTO.get(clave))

    def __setitem__(self, clave, valor):
        self.datos[clave] = valor
