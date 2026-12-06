"""Resumen del día: clima, recordatorios de hoy, notas, dólar, cómo anda la PC y alguna fecha especial.
armar() es bloqueante (usa internet): llamarlo en segundo plano."""
import random
from datetime import datetime

from .calculos import NOMBRES_CASA, dolares, lindo
from .fechas import fecha_larga


def _saludo(nombre: str) -> str:
    h = datetime.now().hour
    base = "¡Buen día" if 5 <= h < 13 else "¡Buenas tardes" if 13 <= h < 20 else "¡Buenas noches"
    return f"{base}{', ' + nombre if nombre else ''}!"


def armar(asistente) -> str:
    a = asistente
    cfg = a.config
    ahora = datetime.now()
    nombre = (cfg["nombre_usuario"] or "").strip()
    partes = [f"{_saludo(nombre)} Hoy es **{fecha_larga(ahora.date())}** y son las "
              f"{ahora:%H:%M}."]

    memoria = getattr(a, "memoria", None)
    if memoria and memoria.es_mi_cumple():
        partes.append("🎂 **¡Hoy es tu cumple!** ¡Feliz cumpleaños! 🎉")
    elif memoria and (dias := memoria.dias_para_cumple()) is not None and 0 < dias <= 14:
        partes.append(f"🎂 Faltan {dias} días para tu cumple.")

    # clima
    try:
        from .clima import Clima
        datos = a.clima.obtener()
        d = datos["daily"]
        partes.append(f"🌤 Ahora {Clima.texto(datos, corto=True)} · hoy máx {d['temperature_2m_max'][0]:.0f}° / "
                      f"mín {d['temperature_2m_min'][0]:.0f}°")
        prob = d["precipitation_probability_max"][0] or 0
        if prob >= 60:
            partes.append(f"☔ {prob:.0f}% de probabilidad de lluvia hoy: llevá paraguas.")
    except Exception:  # noqa: BLE001 - sin internet no hay clima, seguimos igual
        pass

    # recordatorios
    hoy = a.programador.de_hoy()
    if hoy:
        lineas = "\n".join(f"- {dt:%H:%M} — {r.texto}" for dt, r in hoy[:8])
        mas = f"\n- ...y {len(hoy) - 8} más" if len(hoy) > 8 else ""
        partes.append(f"⏰ **Recordatorios de hoy:**\n{lineas}{mas}")
    else:
        partes.append("⏰ No tenés recordatorios para lo que queda de hoy.")
    situ = a.programador.situacionales()
    if situ:
        partes.append(f"🔔 Además tengo {len(situ)} aviso{'s' if len(situ) > 1 else ''} esperando que pase algo "
                      f"(por ejemplo: «{situ[0].texto}», {situ[0].descripcion()}).")

    # notas
    textos = a.pizarra.textos()
    if textos:
        muestra = "\n".join(f"- {t.splitlines()[0][:60]}" for t in textos[:4])
        partes.append(f"📌 **En la pizarra** ({len(textos)}):\n{muestra}")

    # dólar
    if cfg["resumen_dolar"]:
        try:
            ds = dolares()
            valores = [f"{NOMBRES_CASA[c]} ${lindo(ds[c]['venta'])}" for c in ("oficial", "blue") if c in ds]
            if valores:
                partes.append("💵 Dólar: " + " · ".join(valores))
        except Exception:  # noqa: BLE001
            pass

    # la PC
    d = a.monitor.datos
    avisos = []
    for disco in d.get("discos", []):
        if disco.get("interno", True) and 100 - disco.get("porcentaje", 0) < 10:
            avisos.append(f"el disco {disco.get('nombre', '')} está casi lleno")
    bat = d.get("bateria")
    if bat and not bat["enchufada"] and bat["porcentaje"] < 30:
        avisos.append(f"queda {bat['porcentaje']:.0f}% de batería")
    if d.get("encendida_hace", 0) > 5 * 86400:
        avisos.append(f"la compu está prendida hace {int(d['encendida_hace'] // 86400)} días (un reinicio le vendría bien)")
    if avisos:
        partes.append("💻 Ojo: " + "; ".join(avisos) + ".")

    # foco de ayer/hoy
    foco = getattr(a, "foco", None)
    if foco and foco.hechos_hoy():
        partes.append(f"🎯 Hoy ya hiciste {foco.hechos_hoy()} bloque{'s' if foco.hechos_hoy() > 1 else ''} de foco.")

    # fecha especial
    if (f := a.frases.fecha_especial()):
        texto = f if isinstance(f, str) else f.get("texto", "")
        if texto:
            partes.append("📅 " + a.frases.completar(texto))

    partes.append(random.choice(["¡Que tengas un gran día! ✨", "¡A darle! 💪", "Acá estoy para lo que necesites 😊",
                                 "Paso a paso, que sale 🚶"]))
    return "\n\n".join(partes)
