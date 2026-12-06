"""Cómo habla el personaje de sí mismo según sea varón o mujer.

En los textos se escriben marcas que se reemplazan al hablar:
    {o}      → "o" / "a"        "Me quedé dormid{o}"      → dormido / dormida
    {el}     → "el" / "la"      "{el} asistente"
    {un}     → "un" / "una"
    {yo}     → nombre del asistente
"""

MARCAS = ("{o}", "{el}", "{un}", "{yo}", "{os}")


def aplicar(texto: str, config) -> str:
    if "{" not in texto:
        return texto
    mujer = config["asistente_genero"] == "mujer"
    nombre = (config["asistente_nombre"] or "Bit").strip() or "Bit"
    return (texto.replace("{o}", "a" if mujer else "o").replace("{os}", "as" if mujer else "os")
            .replace("{el}", "la" if mujer else "el").replace("{un}", "una" if mujer else "un")
            .replace("{yo}", nombre))


def presentacion(config) -> str:
    """Para la IA: cómo tiene que hablar de sí misma."""
    nombre = (config["asistente_nombre"] or "Bit").strip() or "Bit"
    if config["asistente_genero"] == "mujer":
        return (f"Te llamás {nombre} y sos una asistente de escritorio (mujer): hablá de vos misma en femenino "
                "(\"estoy lista\", \"me quedé pensativa\").")
    return (f"Te llamás {nombre} y sos un asistente de escritorio (varón): hablá de vos mismo en masculino "
            "(\"estoy listo\", \"me quedé pensativo\").")
