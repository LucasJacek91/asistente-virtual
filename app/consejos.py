"""Consejos sobre funciones del asistente que el usuario quizás no conoce.

El personaje los cuenta con actitud "desafiante" (en plan "¿a que no sabías esto?").
Cada consejo se muestra una sola vez: los ya vistos se guardan en config.json
("consejos_vistos"). Cuando agreguemos funciones nuevas, se suman acá.
"""

CONSEJOS = [
    ("arrastrar", "¿A que no sabías que me podés arrastrar a cualquier parte de la pantalla? "
                  "Y me acuerdo de dónde me dejaste 😏"),
    ("menu", "Hacé clic derecho sobre mí y te muestro todo lo que sé hacer. "
             "También desde mi ícono, al lado del reloj."),
    ("tamano", "¿Me ves muy chiquito? Clic derecho → Tamaño. Puedo crecer hasta el doble 💪"),
    ("apariencia", "Me podés cambiar la apariencia con tus propios GIFs: "
                   "clic derecho → Apariencia → ¿Cómo agrego una?"),
    ("dormir", "Si no me tocás por un rato, me duermo. Con un clic me despertás... "
               "pero no abuses, eh."),
    ("cerrar_globo", "Si hacés clic en un globo como este, se cierra. Así de fácil."),
    ("ocultar", "Si necesitás concentrarte, hacé clic en mi ícono junto al reloj y me escondo. "
                "Otro clic y vuelvo."),
    ("config", "En la carpeta de datos está config.json: ahí podés poner tu nombre "
               "y cambiar las frases que digo."),
    ("paseo", "A veces salgo a caminar por la pantalla. Si te molesta, "
              "desactivá 'Paseo automático' en mi menú."),
    ("sacudir", "Un consejo gratis: si me arrastrás sacudiéndome de un lado a otro... "
                "mejor no lo hagas 😤"),
    ("ensename", "Cuando quieras aprender algo nuevo, clic derecho → 'Enseñame algo'."),
    ("chat", "¿Sabías que si me hacés doble clic se abre el chat? Ahí podés pedirme cosas como "
             "\"abrime firefox\" 😏"),
    ("recordame", "No hace falta abrir el calendario: en el chat escribí \"recordame mañana a las 9 "
                  "llamar al médico\" y listo ⏰"),
    ("atajo_busqueda", "Apretá Ctrl+Shift+Espacio desde cualquier programa y te abro el buscador de "
                       "archivos al toque 🔍"),
    ("pizarra", "¿Cosas para no olvidar pero sin fecha? Pegalas en la pizarra: clic derecho → Nueva nota 📌. "
                "Las notas se arrastran y con clic derecho les cambiás el color."),
    ("anota", "En el chat también podés decirme \"anotá comprar yerba\" y lo pego en la pizarra 📌"),
    ("posponer", "Cuando te aviso un recordatorio, el botón \"10 min más\" te lo vuelve a recordar después 😌"),
    ("sistema", "Vigilo la compu por vos: si queda poca batería, poco disco o se cae internet, te aviso. "
                "Mirá todo en clic derecho → Estado de la PC 📊"),
    ("frases", "Mis frases las elegís vos: Ajustes → Frases. Hasta podés usar {clima} o {proximo} adentro 😎"),
    ("ia", "Si instalás Ollama (es gratis) puedo charlar de cualquier cosa y buscar en internet. "
           "Mirá Ajustes → IA / Chat 🤖"),
    ("silencio", "¿Hablo mucho? Clic derecho → 🤫 Silenciar, y me quedo callad{o} el tiempo que quieras. "
                 "Los recordatorios te los sigo avisando igual 😌"),
    ("temas", "Me podés cambiar todos los colores, como en Windows 98: Ajustes → Apariencia. "
              "Hay tema oscuro, Windows 98 y más 🎨"),
    ("contame", "Clic derecho → 💭 Contame algo: chistes, curiosidades, acertijos, trivia y atajos de Windows 😏"),
    ("pizarra_tamano", "La pizarra se agranda desde cualquier borde, y cada nota desde su esquinita de abajo 📐"),
    ("estado_globo", "Preguntame «¿cómo anda la PC?» y te muestro todo con barritas, sin abrir ventanas 📊"),
    ("genero", "En Ajustes → General podés elegir si soy varón o mujer 😊"),
    ("nombre", "¿Sabías que me podés cambiar el nombre? Decime en el chat «te voy a llamar...» o clic derecho → "
               "Personaje → ✏️ Cambiar mi nombre. Ahora me llamo {yo} 😏"),
    ("juegos", "¿Te animás a una trivia o a un acertijo? Clic derecho → 💭 Contame algo 🧩"),
    ("calculos", "Soy re bueno con los números: preguntame «el 21% de 15000», «10 km a millas» o "
                 "«¿cuánto falta para Navidad?» 🧮"),
    ("dolar", "¿A cuánto está el dólar? Preguntame en el chat y te paso oficial, blue, MEP y tarjeta 💵 "
              "También convierto: «100 dólares a pesos»."),
    ("situacion", "Te puedo recordar cosas cuando pase algo: «cuando enchufe la compu recordame cargar el celu», "
                  "«cuando vuelva internet...», «cuando abra Excel...» 🔔"),
    ("resumen", "Pedime «resumen del día» y te cuento el clima, tus recordatorios, la pizarra y el dólar de una 📋"),
    ("foco", "¿Tenés que concentrarte? Decime «foco 25» y no hablo por 25 minutos. Te aviso cuando toca descanso 🎯"),
    ("portapapeles", "Si copiás una fecha, un link, una cuenta o algo en inglés, te ofrezco una mano 📋 "
                     "(se apaga en Ajustes → Útiles)."),
    ("ocr", "¿Un texto en una imagen o un video que no se puede copiar? Clic derecho → 🧰 Útiles → Copiar texto "
            "de la pantalla, marcalo y te lo copio 🔠"),
    ("descargas", "Tu carpeta Descargas debe estar explotada 😏 Clic derecho → 🧰 Útiles → Limpiar Descargas 🧹"),
    ("pantalla_completa", "Cuando jugás o mirás algo en pantalla completa me escondo solo, y después te cuento "
                          "lo que te perdiste 🤫"),
    ("memoria", "Contame cosas de vos («me gusta el mate», «mi cumple es el 3 de mayo», «tengo un gato que se "
                "llama Mora») y me las acuerdo 🧠 Preguntame «¿qué sabés de mí?»."),
    ("microfono", "¡Me podés hablar! Tocá el 🎤 en el chat o apretá Ctrl+Alt+Espacio. Te escucho sin internet 🎙️"),
    ("celular", "Te puedo mandar los recordatorios al celu por Telegram, y me podés escribir desde ahí 📱 "
                "Mirá Ajustes → Celular."),
    ("traducir", "Escribime «traducí ...» y te lo paso al inglés o al español 🌐"),
    ("habla", "¿Querés que te hable en voz alta? Clic derecho → 🔊 Hablar en voz alta. Hay voces en español, "
              "inglés y japonés: Ajustes → Voz del asistente 🔊"),
    ("animaciones", "¿Querés cambiarme las caras? Ajustes → 🎭 Animaciones: arrastrás un GIF a cada casillero y listo 🎭"),
]


def siguiente_no_visto(vistos: list[str]):
    for id_, texto in CONSEJOS:
        if id_ not in vistos:
            return id_, texto
    return None
