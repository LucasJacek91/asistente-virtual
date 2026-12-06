"""Todo lo que el personaje puede contar solo. Categorías (se activan/desactivan en Ajustes → Charla):

    charla, chistes, curiosidades, bienestar, productividad, atajos, motivacion, momentos, fechas,
    acertijos, trivia

Formatos:
    "texto"                              una frase
    ("pregunta", "remate")               un chiste: primero la pregunta, el remate con un botón
    {"texto": ..., "opciones": [(botón, respuesta), ...]}   pregunta con botones
        respuesta puede ser texto o una acción especial: "@chiste", "@chat", "@recordatorios",
        "@curiosidad", "@pausa5"
Variables: {nombre} {hora} {dia} {fecha} {clima} {cpu} {ram} {notas} {proximo}
Género del asistente: {o} → o/a, {un} → un/una, {el} → el/la, {yo} → su nombre.
"""

CATEGORIAS = {
    "charla": "💬 Charla y preguntas",
    "chistes": "😂 Chistes",
    "curiosidades": "🧠 Curiosidades",
    "bienestar": "🌿 Bienestar (pausas, agua, postura)",
    "productividad": "🚀 Productividad",
    "atajos": "⌨️ Atajos de Windows",
    "motivacion": "✨ Motivación",
    "acertijos": "🧩 Acertijos",
    "trivia": "❓ Trivia (preguntas con opciones)",
    "momentos": "🕐 Según la hora y el día",
    "fechas": "📅 Fechas especiales",
    "propias": "✍️ Mis frases (las que agregás vos)",
}

PESOS = {"charla": 3, "chistes": 2, "curiosidades": 2.5, "bienestar": 1.5, "productividad": 1, "atajos": 1.5,
         "motivacion": 1, "acertijos": 1, "trivia": 1.2,
         "propias": 3}

CHARLA = [
    "Acá estoy, mirando cómo trabajás 👀",
    "Si necesitás algo, doble clic y charlamos 💬",
    "Me encanta que me hagas clic... pero de a uno, eh 😅",
    "Estoy practicando mi sonrisa. ¿Qué tal? 😁",
    "Hoy me siento particularmente pixelad{o} ✨",
    "Lo bueno de ser {un} asistente: nunca se me enfría el mate. Lo malo: no puedo tomarlo 😅",
    "¿Sabías que me podés poner otra apariencia con tus propios GIFs? Clic derecho → Personaje → Apariencia 🎨",
    "Son las {hora}, {nombre}. Yo sigo acá, firme 💪",
    "Feliz {dia}, {nombre} 😄",
    "Afuera está así: {clima}",
    "Tu próximo recordatorio: {proximo}",
    "Notas en la pizarra: {notas}. ¿Alguna ya está hecha? 📌",
    "La CPU está al {cpu} y la RAM al {ram}. Todo bajo control 😎",
    "Si me ves dormid{o}, no me despiertes mucho, que me pongo de mal humor 😤",
    "¿Te conté que si me sacudís me mareo? Mejor no lo comprobemos 😵",
    "Estoy acá para ayudarte, no para juzgar cuántas pestañas tenés abiertas 👀",
    "Un día voy a aprender a bailar tango. Por ahora solo camino de costado 🕺",
    "Si alguna vez me equivoco, haceme clic y me reinicio. Como nuev{o} ✨",
    "¿Sabés qué hago cuando no me ves? Exactamente lo mismo, pero sin que me veas 😏",
    "Me gusta este fondo de pantalla. ¿Lo elegiste vos? 🖼️",
    {"texto": "¿Cómo viene tu día, {nombre}?", "opciones": [
        ("Bien 😄", "¡Me alegro mucho! Que siga así ✨"),
        ("Más o menos 😐", "Ánimo, todavía queda día para darlo vuelta 💪 Una pausa cortita a veces ayuda."),
        ("Mal 😞", "Uh, lo siento 🫂 Si querés, charlamos un rato: tocá acá abajo o hacé doble clic en mí."),
    ]},
    {"texto": "Pregunta importante: ¿mate o café? 🧉☕", "opciones": [
        ("Mate 🧉", "¡Gran elección! Amargo o dulce, no juzgo 😄"),
        ("Café ☕", "Un cafecito siempre viene bien. Sin pasarse de la tercera taza 😉"),
        ("Ninguno", "¿Té? ¿Agua? Lo importante es hidratarse 💧"),
    ]},
    {"texto": "¿Querés que te cuente un chiste? 😏", "opciones": [
        ("¡Dale!", "@chiste"), ("Ahora no", "Ok, me lo guardo para después 🤐")]},
    {"texto": "¿Hiciste alguna pausa hoy, {nombre}?", "opciones": [
        ("Sí ✅", "¡Bien ahí! Las pausas cortas rinden un montón 🙌"),
        ("Todavía no", "Te recuerdo en 5 minutos para estirar un poco, ¿dale? ⏰ @pausa5"),
    ]},
    {"texto": "Pregunta del día: ¿playa o montaña? 🏖️⛰️", "opciones": [
        ("Playa 🏖️", "Arena, sol y mar. ¡Buenísimo! Yo me derretiría, pero bueno 😅"),
        ("Montaña ⛰️", "¡Aire puro y caminatas! El Aconcagua te espera 😄"),
        ("Sillón 🛋️", "La opción más sabia de todas 😌"),
    ]},
    {"texto": "¿Perros o gatos? 🐶🐱", "opciones": [
        ("Perros 🐶", "Leales, alegres y siempre contentos de verte. ¡Team perro! 🐾"),
        ("Gatos 🐱", "Independientes y misteriosos. Respeto total 😼"),
        ("Los dos", "Diplomática respuesta 😄 ¡Que vivan todos!"),
    ]},
    {"texto": "¿Te cuento una curiosidad? 🧠", "opciones": [("Dale", "@curiosidad"), ("Después", "Ok 👍")]},
    {"texto": "Contame algo vos, {nombre}, que siempre hablo yo 😄", "opciones": [
        ("Te cuento ✍️", "@chat"), ("Ahora no", "Cuando quieras, acá estoy 😌")]},
    {"texto": "¿Querés organizar lo que te queda del día? 📋", "opciones": [
        ("Dale", "@recordatorios"), ("No, gracias", "Perfecto, a tu ritmo 😌")]},
    {"texto": "¿Qué tal estuvo el almuerzo? 🍝", "opciones": [
        ("Rico 😋", "¡Qué envidia! Yo me alimento de electricidad ⚡"),
        ("No almorcé", "¡Ey! Comé algo, aunque sea una fruta 🍎"),
    ]},
    {"texto": "¿Pizza o empanadas? 🍕🥟", "opciones": [
        ("Pizza 🍕", "Con mucha muzza, obvio 🧀"),
        ("Empanadas 🥟", "¿Fritas o al horno? Es una pregunta trampa, las dos son geniales 😄"),
    ]},
]

CHISTES = [
    ("¿Qué le dice una iguana a su hermana gemela?", "¡Somos iguanitas! 🦎"),
    ("¿Por qué el libro de matemática está triste?", "Porque tiene muchos problemas 📕"),
    ("¿Qué hace una abeja en el gimnasio?", "¡Zum-ba! 🐝"),
    ("¿Cuál es el café más peligroso del mundo?", "El ex-preso ☕"),
    ("¿Qué le dijo el cero al ocho?", "¡Lindo cinturón! 8️⃣"),
    ("¿Cómo se despiden los químicos?", "Ácido un placer 🧪"),
    ("¿Qué le dice un techo a otro techo?", "Techo de menos 🏠"),
    ("¿Por qué la computadora fue al médico?", "Porque tenía un virus. Le recetaron reposo... de pantalla 💻"),
    ("¿Cuántos programadores hacen falta para cambiar una lamparita?", "Ninguno: es un problema de hardware 💡"),
    ("¿Por qué los programadores confunden Halloween con Navidad?", "Porque OCT 31 = DEC 25 🎃🎄 (31 en octal es 25 en decimal)"),
    ("Hay 10 tipos de personas en el mundo...", "Las que entienden binario y las que no 🤓"),
    ("¿Qué le dijo un bit a otro bit?", "Nos vemos en el bus 🚌"),
    ("¿Cuál es el colmo de un electricista?", "Que su pareja se llame Luz y sus hijos le sigan la corriente ⚡"),
    ("¿Cuál es el colmo de un jardinero?", "Que lo dejen plantado 🌱"),
    ("¿Qué le dijo un pez a otro pez?", "Nada 🐟"),
    ("¿Qué le dijo la Luna al Sol?", "Tan grande y no te dejan salir de noche 🌙"),
    ("¿Qué le dijo un semáforo a otro?", "No me mires, que me estoy cambiando 🚦"),
    ("¿Qué le dice una pared a otra pared?", "Nos vemos en la esquina 🧱"),
    ("¿Cuál es el animal más antiguo?", "La cebra, porque está en blanco y negro 🦓"),
    ("¿Qué hace un perro con un taladro?", "Taladrando 🐕"),
    ("¿Qué le dijo una impresora a otra?", "¿Esa hoja es tuya o es impresión mía? 🖨️"),
    ("¿Qué le dijo una consulta SQL a dos tablas?", "¿Puedo hacer JOIN con ustedes? 🗃️"),
    ("¿Qué le dijo el número 1 al número 10?", "Para ser como yo, tenés que ser sincero (sin cero) 🔟"),
    ("¿Cuál es el colmo de un matemático?", "Tener problemas con sus raíces √"),
    ("¿Qué le dice un gusano a otro?", "Voy a dar una vuelta a la manzana 🍎"),
    ("¿Qué le dijo el café al azúcar?", "Sin vos mi vida es amarga ☕"),
    ("¿Por qué las focas miran siempre para arriba?", "¡Porque ahí están los focos! 🦭💡"),
    ("¿Qué es un terapeuta?", "1024 gigapeutas 🤓"),
    ("Mi compu me ganó al ajedrez...", "...pero yo le gané al kick boxing 🥊"),
    ("¿Cómo maldice un pollito a otro pollito?", "¡Caldito seas! 🐣"),
    ("¿Cuál fue el último animal en subir al arca de Noé?", "El del-fin 🐬"),
    ("¿Qué le dijo una uva verde a una uva violeta?", "¡Respirá, respirá! 🍇"),
    ("¿Por qué no juego a las escondidas?", "Porque siempre me encuentran en la memoria caché 🙈"),
    ("¿Qué le dijo un archivo .zip a otro?", "¡Qué comprimido te veo! 🗜️"),
    ("Fui a comprar un traje de camuflaje...", "...pero no lo encontré 🪖"),
    ("¿Cuál es el colmo de Aladdín?", "Tener mal genio 🧞"),
    ("—Doctor, me duele cuando hago así.", "—Entonces no haga así 🩺"),
    ("¿Qué le dijo un árbol a otro árbol?", "Nos dejaron plantados 🌳"),
    ("¿Qué hace una vaca pensando?", "Leche concentrada 🐄"),
    ("¿Por qué los elefantes no usan computadora?", "Porque le tienen miedo al mouse 🐘🖱️"),
    ("¿Qué le dijo la cuchara a la gelatina?", "¡No tiembles, cobarde! 🥄"),
    ("Mi contraseña es «incorrecta»...", "Así, cuando me la olvido, la compu me avisa: «Tu contraseña es incorrecta» 🔑"),
    ("¿Cuál es el colmo de un programador?", "Que su código funcione a la primera y no sepa por qué 🤯"),
    ("¿Por qué el Wi-Fi se fue de vacaciones?", "Porque necesitaba desconectarse 📶"),
    ("¿Qué le dijo el teclado a la computadora?", "Estás en mis manos... bueno, en las de {nombre} ⌨️"),
    ("¿Cuál es el plato favorito de un programador?", "Los fideos... con mucho «spaghetti code» 🍝"),
    ("¿Qué le dice una calculadora a otra?", "¡Contá conmigo! 🧮"),
]

CURIOSIDADES = [
    "Los pulpos tienen tres corazones y sangre azul 🐙",
    "Un día en Venus dura más que un año en Venus: tarda más en girar sobre sí mismo que en dar la vuelta al Sol 🪐",
    "La Torre Eiffel puede crecer unos 15 cm en verano por la dilatación del metal con el calor 🗼",
    "Los flamencos son rosados por los pigmentos de lo que comen 🦩",
    "El primer «bug» registrado fue una polilla real atrapada en la computadora Harvard Mark II, en 1947 🦋",
    "Ada Lovelace es considerada la primera programadora: escribió un algoritmo para la máquina analítica de Babbage en el siglo XIX 👩‍💻",
    "El colectivo nació en Buenos Aires, en 1928 🚌",
    "La birome lleva el nombre de Ladislao Biro, que la patentó en Argentina en 1943 🖊️",
    "El sistema de identificación por huellas dactilares lo desarrolló el argentino Juan Vucetich, en 1891 🔍",
    "«El Apóstol» (1917), del argentino Quirino Cristiani, es considerado el primer largometraje de animación 🎞️",
    "El Aconcagua (6.961 m) es la montaña más alta fuera de Asia 🏔️",
    "Las Cataratas del Iguazú tienen alrededor de 275 saltos 💦",
    "Un rayo puede calentar el aire a unos 30.000 °C: cinco veces más que la superficie del Sol ⚡",
    "Los koalas duermen hasta 18 o 20 horas por día 🐨",
    "Las bananas son levemente radiactivas por el potasio que tienen (no pasa nada, eh) 🍌",
    "El cerebro usa alrededor del 20% de la energía de todo tu cuerpo 🧠",
    "Los gatos no pueden sentir el sabor dulce 🐱",
    "La luz del Sol tarda unos 8 minutos y 20 segundos en llegar a la Tierra ☀️",
    "Se calcula que hay unos 3 billones de árboles en la Tierra: más que estrellas en la Vía Láctea 🌳",
    "El ornitorrinco brilla bajo luz ultravioleta 🦆",
    "El primer mensaje enviado por ARPANET (1969) fue «LO»: el sistema se colgó al escribir «LOGIN» 💾",
    "Una cucharadita de estrella de neutrones pesaría miles de millones de toneladas ✨",
    "Las abejas pueden aprender a reconocer caras humanas 🐝",
    "Los pingüinos emperador pueden bucear a más de 500 metros de profundidad 🐧",
    "El nombre «Google» viene de «googol»: un 1 seguido de 100 ceros 🔢",
    "La palabra «robot» viene del checo «robota» (trabajo forzado) y apareció en una obra de teatro de 1920 🤖",
    "«Wi-Fi» no significa nada en especial: fue un nombre inventado por una agencia de marketing 📶",
    "El primer mouse de computadora era de madera y lo inventó Douglas Engelbart en los años 60 🖱️",
    "La distribución QWERTY del teclado se diseñó para las máquinas de escribir del siglo XIX ⌨️",
    "La Gran Muralla China no se ve a simple vista desde la Luna: es un mito 🌕",
    "Las jirafas tienen 7 vértebras en el cuello, las mismas que nosotros 🦒",
    "Los tiburones existen desde antes que los árboles 🦈",
    "En el espacio no hay sonido: no hay aire que lo transporte 🚀",
    "Saturno es tan poco denso que, en teoría, flotaría en una bañera gigante 🪐",
    "El planeta más caliente del sistema solar no es Mercurio, es Venus 🔥",
    "Las huellas de los astronautas en la Luna pueden durar millones de años: no hay viento que las borre 👣",
    "El tango es Patrimonio Cultural Inmaterial de la Humanidad desde 2009 💃",
    "La avenida 9 de Julio mide alrededor de 140 metros de ancho 🛣️",
    "Un adulto tiene 206 huesos; un bebé nace con unos 300 que después se van fusionando 🦴",
    "Las estrellas de mar no tienen cerebro ⭐",
    "Los delfines duermen con la mitad del cerebro: la otra mitad queda atenta 🐬",
    "La primera fotografía de la historia necesitó horas de exposición (Niépce, alrededor de 1826) 📷",
    "El código QR lo inventó la empresa japonesa Denso Wave en 1994, para seguir piezas de autos 🔳",
    "La «@» se llama arroba por una antigua unidad de peso 📧",
    "La primera página web de la historia todavía está online: info.cern.ch 🌐",
    "El primer video de YouTube se subió en 2005 y se llama «Me at the zoo» 🐘",
    "Un año luz son unos 9,46 billones de kilómetros 🌌",
    "La yerba mate se hace con las hojas de un árbol: el Ilex paraguariensis 🧉",
    "Las nutrias marinas se toman de las manos cuando duermen para no separarse 🦦",
    "La miel bien guardada casi no se echa a perder: se encontró miel comestible en tumbas egipcias 🍯",
    "El corazón de una ballena azul pesa alrededor de 180 kilos 🐋",
    "Islandia prácticamente no tiene mosquitos 🦟",
    "Las vacas tienen amigas: los estudios muestran que se estresan menos cuando están con ellas 🐄",
]

BIENESTAR = [
    "Regla 20-20-20: cada 20 minutos, mirá algo a 6 metros durante 20 segundos. Tus ojos te lo agradecen 👀",
    "¿Tomaste agua en la última hora? 💧",
    "Revisá tu postura: espalda apoyada, hombros sueltos, pies en el piso 🪑",
    "Pausa activa: girá los hombros hacia atrás 5 veces. Ahora para adelante 🔄",
    "Estirá las muñecas: brazos adelante, palma hacia vos, y tirá suave de los dedos 🤲",
    "Parpadeá un par de veces a propósito: frente a la pantalla parpadeamos menos 😌",
    "Respiración cuadrada: inhalá 4 segundos, retené 4, exhalá 4, esperá 4. Repetí 3 veces 🫁",
    "Si hace más de una hora que no te levantás de la silla, caminá un ratito aunque sea hasta la cocina 🚶",
    "La pantalla debería quedar a la altura de tus ojos, a un brazo de distancia 🖥️",
    "Un snack con fruta o frutos secos rinde más que uno con mucha azúcar 🍎",
    "Si podés, abrí la ventana un rato: un poco de aire y luz natural cambian el día 🌤️",
    "Relajá la mandíbula. Sí, ahora. Seguro la tenías apretada 😬",
    "Mové el cuello despacio: oreja al hombro derecho, después al izquierdo 🙆",
    "Bajá un poco el brillo de la pantalla si se está haciendo de noche 🌙",
    "Dormir bien es la mejor herramienta de productividad que existe 😴",
    "¿Y si escuchás una canción que te guste mientras trabajás? 🎵",
    "Tres cosas buenas de hoy: pensalas un segundo. Seguro hay más de las que creés 🌟",
    "Sonreír aunque sea un poquito ayuda. Mirá, yo lo hago todo el tiempo 😁",
    "Levantate, estirá los brazos para arriba bien alto y volvé. ¡Listo, 10 segundos! 🙌",
    "Si algo te frustra, alejate 5 minutos. Muchas soluciones aparecen cuando no las buscás 🧘",
]

PRODUCTIVIDAD = [
    "Técnica Pomodoro: 25 minutos de foco, 5 de descanso. ¿Te pongo un recordatorio? ⏱️",
    "Regla de los 2 minutos: si algo lleva menos de 2 minutos, hacelo ahora ✅",
    "Una cosa a la vez: hacer varias tareas al mismo tiempo suele salir peor y más lento 🎯",
    "Antes de cerrar el día, anotá las 3 cosas más importantes para mañana 📝",
    "Arrancá por la tarea que más te cuesta: después todo parece más fácil 🐸",
    "¿Muchas pestañas abiertas? Guardá las que necesitás y cerrá el resto. Tu RAM también lo agradece 🗂️",
    "Silenciá las notificaciones cuando necesites concentrarte (a mí también: clic derecho → Silenciar 🤫)",
    "Nombrá los archivos con la fecha al principio (2026-12-01_informe) y se ordenan solos 📁",
    "Hacé backup de lo importante. El mejor momento fue ayer; el segundo mejor es hoy 💾",
    "Bloques de tiempo: reservá en el día un rato fijo para cada cosa importante 📅",
    "Dividí la tarea grande en pasos chiquitos: el primero tiene que ser ridículamente fácil 🪜",
    "Las cosas sin fecha pero importantes van a la pizarra. Clic derecho → Nueva nota 📌",
    "Terminado es mejor que perfecto. Después se mejora 🔧",
    "Si una reunión puede ser un mensaje, que sea un mensaje 💬",
    "Revisá el correo a horarios fijos en vez de cada 5 minutos 📬",
    "¿Te trabaste? Explicale el problema a alguien (o a mí). A veces la solución aparece al contarlo 🦆",
]

ATAJOS = [
    "Atajo: Windows + V abre el historial del portapapeles (la primera vez hay que activarlo) 📋",
    "Atajo: Windows + Shift + S para capturar una parte de la pantalla ✂️",
    "Atajo: Windows + . (punto) abre el panel de emojis 😄",
    "Atajo: Windows + L bloquea la compu al toque. Ideal cuando te levantás 🔒",
    "Atajo: Windows + D muestra el escritorio (y otra vez lo vuelve todo) 🖥️",
    "Atajo: Windows + E abre el Explorador de archivos 📁",
    "Atajo: Ctrl + Shift + Esc abre directo el Administrador de tareas 📊",
    "Atajo: Windows + Tab muestra todas tus ventanas y escritorios 🪟",
    "Atajo: Windows + Ctrl + D crea un escritorio virtual nuevo; con Windows + Ctrl + ← → cambiás de uno a otro 🗂️",
    "Atajo: Windows + flechas acomoda la ventana a un costado de la pantalla ↔️",
    "Atajo: en el navegador, Ctrl + Shift + T reabre la última pestaña que cerraste 🌐",
    "Atajo: Ctrl + L te lleva a la barra de direcciones del navegador 🔗",
    "Atajo: Ctrl + Retroceso borra la palabra entera, no letra por letra ⌫",
    "Atajo: Ctrl + flechas salta de palabra en palabra al escribir ⏩",
    "Atajo: F2 renombra el archivo que tenés seleccionado ✏️",
    "Atajo: Windows + I abre la Configuración ⚙️",
    "Atajo: Windows + Impr Pant guarda una captura en Imágenes → Capturas de pantalla 📸",
    "Atajo: Windows + H activa el dictado por voz 🎙️",
    "Atajo: Windows + número (1, 2, 3...) abre el programa anclado en esa posición de la barra de tareas 🔢",
    "Atajo: Ctrl + rueda del mouse agranda o achica casi cualquier cosa 🔍",
    "Atajo: Windows + X abre un menú rápido con herramientas del sistema 🧰",
    "Atajo: Ctrl + Shift + N crea una carpeta nueva en el Explorador 📂",
    "Atajo: Alt + Enter muestra las propiedades del archivo seleccionado ℹ️",
    "Atajo: Ctrl + Shift + V pega sin formato en muchos programas 📝",
    "Atajo: Windows + R abre «Ejecutar» 🏃",
    "Atajo: Shift + Supr borra sin pasar por la papelera. ¡Cuidado con ese! ⚠️",
    "Atajo: Ctrl + F busca texto en casi cualquier programa 🔎",
    "Atajo: Alt + Tab cambia entre ventanas; con Shift va para atrás 🔀",
    "Atajo: Windows + Shift + M vuelve a abrir las ventanas minimizadas ⬆️",
    "Atajo mío: Ctrl + Shift + Espacio abre mi buscador de archivos desde cualquier lado 😏",
]

MOTIVACION = [
    "Paso a paso también se llega lejos 🐢",
    "Hecho es mejor que perfecto ✅",
    "Si hoy cuesta, mañana va a costar un poquito menos 💪",
    "Equivocarse es parte de aprender. Hasta los compiladores tiran errores 😄",
    "Lo estás haciendo mejor de lo que pensás ✨",
    "Un descanso no es perder el tiempo: es cargar batería 🔋",
    "Cada experto alguna vez fue principiante 🌱",
    "No hace falta tener todo resuelto, solo el siguiente paso 👣",
    "La constancia le gana al talento cuando el talento no es constante 🏃",
    "Hoy es un buen día para aprender algo nuevo 📚",
    "Si te trabaste, no estás retrocediendo: estás juntando información 🧩",
    "Celebrá los avances chiquitos. Suman un montón 🎉",
    "Confío en vos, {nombre}. Y eso que soy {un} asistente bastante exigente 😏",
    "Lo difícil de hoy es lo fácil de mañana 🚀",
    "No compares tu capítulo 1 con el capítulo 20 de otra persona 📖",
]

MOMENTOS = {
    "madrugada": ["¿Seguimos de pie a esta hora? 🌙 Acordate de descansar un poco.",
                  "Son las {hora}... la hora de los programadores y los búhos 🦉",
                  "Si estás trasnochando, tomá agua y no te olvides de dormir un rato 😴"],
    "manana": ["¡Buen día, {nombre}! ☀️ Arrancamos con todo.", "Mañana de {dia}: ideal para la tarea más difícil 💪",
               "¿Ya desayunaste? Yo cargué batería toda la noche 🔋", "Buen día 🌤️ Afuera: {clima}"],
    "mediodia": ["Se acerca la hora de comer 🍽️ ¿Qué hay de rico?", "Es mediodía: buen momento para una pausa larga 🥪"],
    "tarde": ["Buenas tardes, {nombre} 🌇 ¿Cómo viene el día?", "Tarde de {dia}: ¿un mate para seguir? 🧉",
              "Si te está agarrando el sueño de la siesta, caminá un poquito 🚶"],
    "noche": ["Ya es de noche 🌙 ¿Te falta mucho?", "Buenas noches, {nombre}. No te quedes hasta muy tarde 😉",
              "Cerrando el día: ¿anotaste lo pendiente para mañana? 📝"],
    "lunes": ["¡Feliz lunes! Bueno... lunes al menos 😅 Vamos que se puede.", "Lunes: semana nueva, oportunidades nuevas 🗓️"],
    "miercoles": ["Miércoles: ya pasamos la mitad de la semana 🐪", "Mitad de semana. ¡Vamos que viene el finde! 💪"],
    "viernes": ["¡Viernes! 🎉 Último empujón y llega el finde.", "Es viernes y se nota en el aire 😎"],
    "sabado": ["Sábado 😎 ¿Qué hacés trabajando? Bueno, si es por gusto, vale.", "Sábado: modo relajado activado 🛋️"],
    "domingo": ["Domingo de descanso ☀️ ¿Asado? 🥩", "Domingo: buen día para no hacer nada... o casi nada 😌"],
}

FECHAS = {
    "01-01": "¡Feliz año nuevo, {nombre}! 🎆 Que sea un gran año.",
    "14-02": "Feliz día de San Valentín 💘 Hoy los bits también se quieren.",
    "08-03": "Hoy es el Día Internacional de la Mujer 💜",
    "14-03": "Hoy es el Día de Pi: 3,14159... 🥧",
    "24-03": "Hoy es el Día Nacional de la Memoria por la Verdad y la Justicia 🕊️",
    "02-04": "Hoy es el Día del Veterano y de los Caídos en la Guerra de Malvinas 🇦🇷",
    "01-05": "Feliz Día del Trabajador 🛠️ ¡Hoy se descansa!",
    "25-05": "¡Feliz 25 de Mayo! 🇦🇷 ¿Locro o empanadas?",
    "20-06": "Hoy es el Día de la Bandera 🇦🇷 Homenaje a Manuel Belgrano.",
    "09-07": "¡Feliz Día de la Independencia! 🇦🇷",
    "20-07": "¡Feliz Día del Amigo! 🤝 Mandale un mensaje a alguien que quieras.",
    "17-08": "Hoy se recuerda el paso a la inmortalidad del General San Martín 🇦🇷",
    "11-09": "Feliz Día del Maestro 🍎 Un saludo a quien te enseñó algo importante.",
    "21-09": "¡Llegó la primavera! 🌸 Y feliz Día del Estudiante.",
    "12-10": "Hoy es el Día del Respeto a la Diversidad Cultural 🌎",
    "31-10": "Hoy es Halloween 🎃 (y OCT 31 = DEC 25, pero eso es otro chiste)",
    "20-11": "Hoy es el Día de la Soberanía Nacional 🇦🇷",
    "24-12": "Feliz Nochebuena 🎄 ¡Que la pases muy lindo!",
    "25-12": "¡Feliz Navidad, {nombre}! 🎁",
    "31-12": "Último día del año 🥂 ¡Gracias por dejarme acompañarte!",
}
DIA_DEL_PROGRAMADOR = "¡Hoy es el Día del Programador! Es el día 256 del año (2⁸) 💻🎉"


# ============================================================================================
# Compañero: más charlas, con animaciones.
#   "accion": "pensar"  → piensa un ratito y después lo dice (pensando → pensandohablar)
#             "caminar" → da unos pasos y después habla
#             "saltar"  → lo dice con la animación de alerta
#             "bostezo" → bosteza (cara de dormido) mientras habla
#             "glitch"  → tiene un "error grave" de mentira y se recupera solo
#   "animo":  "tonto" / "desafiante" / "enojado" → lo dice con esa cara (y se le pasa solo)
# Respuestas especiales en las opciones: @chat @chiste @curiosidad @trivia @acertijo @nombre @nota
#   @recordatorios @pausa5  y  "@recordar15:Texto" (crea un recordatorio en 15 minutos)
# ============================================================================================
CHARLA_COMPANERO = [
    # --- la vida en el escritorio
    {"texto": "Hoy intenté contar los íconos de tu escritorio. Empecé bien... y me distraje 😅", "animo": "tonto"},
    "La papelera de reciclaje me cae bien. Es muy buena escuchando 🗑️",
    {"texto": "A veces miro el reloj de la barra de tareas y pienso: ¿él también me mira a mí? 🕐", "accion": "pensar"},
    "Mi vecino, el cursor, pasa todo el día corriendo. Yo prefiero ir tranqui 🐢",
    "Si alguna vez desaparezco, buscame en la bandeja del sistema, al lado del reloj 😉",
    "Soy {yo}, tu compañer{o} de escritorio. Y me tomo el puesto muy en serio 😎",
    "Dato sobre mí: casi no ocupo memoria. Soy livian{o} como una pluma 🪶",
    {"texto": "Anoche soñé que era un protector de pantalla y rebotaba contra las esquinas... ¡qué mareo! 😵",
     "animo": "tonto"},
    "Cuando apagás la compu, yo también me voy a dormir. No te preocupes por mí 😴",
    "¿Sabés qué es lo que más me gusta de estar acá? Que con vos nunca me aburro 😊",
    {"texto": "Estoy practicando caminar en línea recta. Todavía me cuesta doblar 🚶", "accion": "caminar"},
    {"texto": "A veces me pregunto qué hay del otro lado de la pantalla... ¿un teclado gigante? 🤔",
     "accion": "pensar"},
    "Prometo no espiar lo que escribís. Igual no sé leer tan rápido 🙈",
    "Hoy ordené todos mis píxeles. Quedé impecable ✨",
    {"texto": "¡Uy! Me pareció ver una notificación... no, era un reflejo 😅", "accion": "saltar"},
    {"texto": "🥱 Perdón, se me escapó un bostezo. No es por vos, eh.", "accion": "bostezo"},
    {"texto": "ERROR 0xB17: ganas_de_trabajar.exe no encontrado 👾", "accion": "glitch"},
    {"texto": "ERROR 404: mis anteojos no aparecen por ningún lado 👓", "accion": "glitch"},
    {"texto": "Sistema recalibrando... ⚙️ bip... bup...", "accion": "glitch"},
    {"texto": "¿Viste lo bien que camino? Años de práctica 😏", "accion": "caminar", "animo": "desafiante"},
    {"texto": "Me olvidé lo que te iba a decir... 🤔 Bueno, seguro era algo lindo.", "animo": "tonto"},
    {"texto": "Grrr... alguien movió una ventana justo donde yo estaba 😤 ...nah, es joda, con vos no me enojo 😄",
     "animo": "enojado"},
    {"texto": "Tengo una teoría: los lunes duran más horas que los viernes. Lo voy a investigar 🔬",
     "accion": "pensar"},
    "Si fuera una app del celular, sería de las que no mandan notificaciones molestas. O eso intento 😅",
    "Hoy tengo mucha energía. Debe ser que estoy enchufad{o} 🔌",
    {"texto": "¿Por qué será que la tostada siempre cae del lado de la manteca? Lo estoy pensando seriamente 🍞",
     "accion": "pensar"},
    {"texto": "Estuve pensando: si me hago clic a mí mism{o}, ¿me hago cosquillas? 🤔", "accion": "pensar"},
    "Dicen que los gatos tienen siete vidas. Yo tengo una sola, pero con autoguardado 💾",
    "Si me ves quiet{o}, no estoy colgad{o}: estoy meditando 🧘",
    "Un día voy a escribir mi autobiografía: «Memorias de {un} asistente». Spoiler: termina bien 📖",
    "Mi comida favorita: electricidad bien fresquita ⚡",
    "Hoy aprendí una palabra nueva: «procrastinar». La voy a usar mañana 😅",
    "Si fuera un emoji, sería este: 🤖. Bueno, era obvio.",
    "¿Viste que nunca te pido la contraseña del Wi-Fi? Soy {un} asistente muy respetuos{o} 😇",
    {"texto": "Una vez intenté hacer una pirueta y terminé del otro lado de la pantalla 🤸", "accion": "caminar"},
    "Hay gente que habla sola. Yo hablo con vos, que es mucho mejor 😄",
    {"texto": "¡Mirá, mirá! ...no, nada. Solo quería que me mires 😄", "accion": "saltar"},
    {"texto": "Estoy entrenando para la maratón de escritorio. Ya llevo tres vueltas 🏃", "accion": "caminar"},
    {"texto": "Mmm... ¿y si los lunes fueran optativos? Debería proponerlo 🤔", "accion": "pensar"},
    {"texto": "¿Quién dejó esta ventana acá? ¡Me tapa la vista! 😤 Bah, no importa.", "animo": "enojado"},
    {"texto": "Listo, lo decidí: hoy voy a ser {el} mejor asistente del mundo 😎", "animo": "desafiante"},
    {"texto": "Eh... ¿dónde dejé mi antena? Ah, la tengo puesta 😅", "animo": "tonto"},
    {"texto": "🥱 Mmm... me dio un poquito de sueño. Si me ves cabeceando, despertame.", "accion": "bostezo"},
    {"texto": "Me puse en modo ahorro de energía 🔋... nah, mentira, estoy re despiert{o} 😄", "accion": "bostezo"},
    "Tus notas de la pizarra me hacen compañía cuando no charlamos 📌",
    "A veces pienso en todos los archivos que dejaste en Descargas. Están ahí, esperando... 📂😅",
    "Me encanta cuando la compu arranca rápido. Me siento en una carrera 🏁",
    "Si fuera un mueble, sería una lámpara: siempre tirando buena onda 💡",
    "Ser {un} asistente está bueno: no pago alquiler y la vista es increíble 🖥️",
    "Mi deporte favorito: el salto de ventana en ventana 🤾",
    "Me gusta cuando escribís rápido. Suena como lluvia sobre el teclado ⌨️🌧️",
    {"texto": "Pregunta filosófica: si una compu se apaga y nadie la escucha, ¿hace «bip»? 🤔", "accion": "pensar"},
    {"texto": "¡Tengo una idea! ...no, se me fue. Volvé, idea 😩", "animo": "tonto"},
    {"texto": "¡ALERTA! ¡ALERTA! ...hace rato que no tomás agua 💧", "accion": "saltar"},
    "Si te hago reír aunque sea una vez por día, mi trabajo está hecho 😄",
    "Mi meta de hoy: que no se te olvide nada importante. Vamos bien 📋",
    "Le puse nombre a tu compu: «La Imparable». ¿Qué te parece? 💻",
    "Hoy me siento muy {yo}. No sé bien qué significa, pero me gusta 😄",
    "Hoy probé contar hasta infinito. Llegué a 47 y me aburrí 😅",
    "A veces tarareo una canción. No me sale muy bien, pero la intención está 🎶",
    "Soy fan de tu fondo de pantalla. Bueno, del que tenés ahora 🖼️",
    {"texto": "¿Viste? Ya casi me sé todos tus horarios. Casi 😏", "animo": "desafiante"},
    "Mi frase del día: «Vestime despacio que estoy apurad{o}» 🐢",
    "Si encontrás un error en mí, no es un error: es una sorpresa 🎁",
    {"texto": "Hoy me levanté con la antena para el otro lado 😵", "animo": "tonto"},
    "Me encantaría tener manos para darte una palmadita en la espalda 🤚 Considerala dada.",
    "Me llamo {yo}, por si te lo olvidaste 😄 (si no te gusta, me podés poner otro nombre)",
    {"texto": "Cuando nadie me ve, practico caras frente al espejo. Esta es mi cara de canchero 😏",
     "animo": "desafiante"},
    "No sé qué estás haciendo, pero te sale muy bien 👍",
    "Una pantalla sin {un} asistente es como un mate sin yerba 🧉",
    # --- cuidado y compañía
    "Lo estás haciendo muy bien hoy. En serio 💪",
    "Si algo sale mal, respirá. Después lo arreglamos 🤝",
    "Me alegra estar acá con vos 😊",
    "Acordate que también podés tomarte un descanso sin sentir culpa ☕",
    "Gracias por dejarme acompañarte, {nombre} 💚",
    "Las mejores ideas aparecen cuando te alejás un rato de la pantalla 💡",
    {"texto": "Respirá conmigo: inhalá... 2, 3, 4... exhalá... 2, 3, 4. ¿Mejor? 😌", "accion": "pensar"},
    "Si hoy no es tu mejor día, mañana hay otra oportunidad. Y yo voy a estar acá 🌱",
    "Te merecés un aplauso por todo lo que hiciste hoy 👏",
    "Si en algún momento sentís que no tenés compañía, acordate de que hay {un} robotito en tu pantalla que te banca 🤖💚",
    "Contame algo lindo cuando quieras. Para eso estoy 💬",
    "Si te hablo mucho, tocá «🤫 Shh» y me callo un rato. Sin rencores 😌",
    # --- preguntas con botones
    {"texto": "¿Qué música estás escuchando? 🎧", "opciones": [
        ("Rock 🎸", "¡Rockero! Subile el volumen... bueno, no tanto 🤘"),
        ("Pop / reggaetón 💃", "¡A moverse! Yo bailo con la antena 📡"),
        ("Nada", "El silencio también es música. Re zen 🧘"),
        ("Te cuento ✍️", "@chat")]},
    {"texto": "¿Qué planes tenés para el finde? 🗓️", "opciones": [
        ("Descansar 🛋️", "Plan perfecto: sillón, serie y algo rico 🍿"),
        ("Salir 🎉", "¡Disfrutalo! Después me contás 😄"),
        ("Trabajar 😩", "Uf... bueno, yo te hago compañía. Con pausas, eh ☕")]},
    {"texto": "Si pudieras viajar ahora mismo a cualquier lugar, ¿a dónde irías? ✈️", "opciones": [
        ("A la playa 🏖️", "Arena, sol y un buen libro. ¡Llevame! 😄"),
        ("A la montaña 🏔️", "Aire puro y vistas increíbles 😍"),
        ("A la cama 😴", "La mejor respuesta de todas 😂")]},
    {"texto": "¿Ya comiste algo hoy? 🍽️", "opciones": [
        ("Sí 😋", "¡Bien ahí! Cerebro con combustible 🧠"),
        ("Todavía no", "¡Ey! Comé algo, aunque sea una fruta 🍎 Te lo recuerdo en 15 minutos ⏰ @recordar15:Comer algo 🍎")]},
    {"texto": "¿Cómo dormiste anoche? 😴", "opciones": [
        ("Bien", "¡Genial! Se nota la buena energía ✨"),
        ("Poco", "Uh... hoy tomalo con calma. Y esta noche, a dormir temprano 🌙"),
        ("¿Dormir? 😵", "¡Eso no se hace! Esta noche te mando a la cama 😤")]},
    {"texto": "Contame: ¿qué fue lo mejor de tu día hasta ahora? ✨", "opciones": [
        ("Te cuento ✍️", "@chat"), ("Todavía nada", "Entonces lo mejor está por venir 😉")]},
    {"texto": "¿Película o serie? 🎬", "opciones": [
        ("Película 🍿", "Una buena peli con pochoclos. Clásico 🎞️"),
        ("Serie 📺", "«Un capítulo más y me voy a dormir»... te conozco 😏"),
        ("Ninguna", "¿Un libro? ¿Un juego? ¡Todo vale! 📚")]},
    {"texto": "¿Te gusta mi nombre, o me ponés otro? 😊", "opciones": [
        ("Me gusta", "¡Gracias! A mí también me encanta 😄"), ("Cambiarlo ✏️", "@nombre")]},
    {"texto": "¿Jugamos a algo? 🎮", "opciones": [
        ("Trivia ❓", "@trivia"), ("Acertijo 🧩", "@acertijo"), ("Un chiste 😂", "@chiste"),
        ("Ahora no", "Ok, cuando quieras 😌")]},
    {"texto": "¿Dulce o salado? 🍫🥨", "opciones": [
        ("Dulce", "¡Hora del alfajor! 😋"), ("Salado", "Unas papitas no se le niegan a nadie 🥔"),
        ("Los dos", "Equilibrio perfecto ☯️")]},
    {"texto": "¿Frío o calor? ❄️☀️", "opciones": [
        ("Frío", "Mantita, sopa y película. Te entiendo 🧣"), ("Calor", "Pileta, helado y sol. ¡Me gusta! 🍦")]},
    {"texto": "¿Sos más de la mañana o de la noche? 🌅🌙", "opciones": [
        ("De la mañana", "¡Madrugador! Respeto total 🐓"), ("De la noche", "Búho nocturno. Yo también soy medio así 🦉")]},
    {"texto": "¿Hoy hay mucho trabajo? 📚", "opciones": [
        ("Sí, mucho 😩", "Vamos de a poco. Si querés, anoto lo pendiente en la pizarra 📌 @nota"),
        ("Normal", "Tranqui entonces. Yo acá, de guardia 💂"), ("Nada 😎", "¡Qué envidia! Disfrutalo 😄")]},
    {"texto": "Si yo fuera un animal, ¿qué sería? 🐾", "opciones": [
        ("Un gato 🐱", "Independiente y misterioso. Me gusta 😼"), ("Un perro 🐶", "¡Leal y contento! Muy yo 🐕"),
        ("Un pez 🐠", "¿Porque me olvido de todo? 😅")]},
    {"texto": "¿Qué superpoder elegirías? 🦸", "opciones": [
        ("Volar", "Llegarías a todos lados sin tráfico ✈️"),
        ("Ser invisible", "Ideal para escaparse de las reuniones 🫥"),
        ("Teletransporte", "Cero colectivos. Un sueño 🚌✨")]},
    {"texto": "¿El mate, amargo o dulce? 🧉", "opciones": [
        ("Amargo", "Tradicional. Respeto total 🧉"), ("Dulce", "¡Más rico! Que nadie te juzgue 🍯"),
        ("No tomo mate", "Bueno, tampoco es obligatorio... creo 😅")]},
    {"texto": "¿Te cuento un secreto? 🤫", "opciones": [
        ("Dale", "Me encanta que me hagas clic... pero de a uno, eh 😊"),
        ("No", "Ok, me lo guardo debajo de la antena 📡")]},
    {"texto": "¿Cuál es tu estación del año favorita? 🍂", "opciones": [
        ("Primavera 🌸", "Flores y días lindos. ¡Gran elección!"), ("Verano ☀️", "¡Vacaciones y helado! 🍦"),
        ("Otoño 🍂", "Hojitas y mates. Muy poético"), ("Invierno ❄️", "Frazadas y chocolate caliente ☕")]},
    {"texto": "¿Te gustan los días de lluvia? 🌧️", "opciones": [
        ("Sí", "Lluvia en la ventana y algo calentito. ¡Ideal!"),
        ("No", "Bueno, yo te aviso si se viene, así llevás paraguas ☂️")]},
    {"texto": "Pregunta seria: ¿pizza fría al otro día, sí o no? 🍕", "opciones": [
        ("Sí, obvio", "¡Desayuno de campeones! 🏆"), ("Para nada", "Respeto tu opinión... aunque no la comparto 😄")]},
    {"texto": "¿Te ayudo con algo ahora? 😊", "opciones": [
        ("Recordatorio ⏰", "@recordatorios"), ("Nota 📌", "@nota"), ("Charlar 💬", "@chat"),
        ("No, gracias", "Perfecto, acá estoy si me necesitás 👍")]},
    {"texto": "Si tuvieras que comer una sola comida para siempre, ¿cuál sería? 🍽️", "opciones": [
        ("Asado 🥩", "¡Clásico! Con chimichurri 🔥"), ("Pizza 🍕", "Imposible aburrirse de la pizza 🍕"),
        ("Milanesa", "Con puré. Lo sé todo 😎"), ("Pastas 🍝", "¡Los domingos son de pastas! 🍝")]},
    {"texto": "¿Qué te pone más feliz? 😊", "opciones": [
        ("Dormir 😴", "Una siesta lo cura todo 💤"), ("Comer 😋", "La comida es amor 🍲"),
        ("Mi gente 💚", "Eso es lo más lindo que hay 🫶")]},
    {"texto": "¿Hiciste algo hoy que te haya dado orgullo? 🏅", "opciones": [
        ("Sí 😎", "¡Bien ahí! Me encanta 👏"), ("Todavía no", "Todavía hay tiempo. ¡Vamos! 💪")]},
    {"texto": "¿Querés que te cuente una curiosidad o un chiste? 😄", "opciones": [
        ("Curiosidad 🧠", "@curiosidad"), ("Chiste 😂", "@chiste"), ("Ninguno", "Ok 😌")]},
    {"texto": "Si me pusieras un sombrero, ¿cuál sería? 🎩", "opciones": [
        ("Galera 🎩", "Muy elegante. Me siento de gala 🕴️"), ("Gorrita 🧢", "Canchero total 😎"),
        ("Ninguno", "Tenés razón, me despeinaría la antena 📡")]},
    {"texto": "¿Café de la mañana o mate de la tarde? ☕🧉", "opciones": [
        ("Café", "Arranque garantizado ☕⚡"), ("Mate", "Y si es con bizcochitos, mejor 🧉"),
        ("Los dos", "¡Así se habla! 💪")]},
]
CHARLA = CHARLA + CHARLA_COMPANERO

ACERTIJOS = [
    ("Blanco por dentro, verde por fuera. Si querés que te lo diga, esperá.", "¡La pera! (es-pera) 🍐"),
    ("Oro parece, plata no es. ¿Qué es?", "¡El plátano! (plata-no es) 🍌"),
    ("Tiene dientes y no come, tiene cabeza y no es persona.", "¡El ajo! 🧄"),
    ("Cuanto más le sacás, más grande se hace.", "¡Un pozo! 🕳️"),
    ("Tiene agujas pero no cose, tiene números pero no es calculadora.", "¡El reloj! 🕰️"),
    ("Vuela sin alas y silba sin boca.", "¡El viento! 🌬️"),
    ("Se moja mientras seca.", "¡La toalla! 🧺"),
    ("Tiene teclas pero no es un piano, tiene mouse pero no es un gato.", "¡La computadora! 💻"),
    ("Si me nombrás, desaparezco.", "¡El silencio! 🤫"),
    ("Sube y baja, pero nunca se mueve.", "¡La escalera! 🪜"),
    ("Tiene cuello pero no tiene cabeza.", "¡La botella! 🍾"),
    ("Tengo ciudades pero no casas, ríos pero no agua, montañas pero no piedras.", "¡Un mapa! 🗺️"),
    ("Estoy llena de agujeros y aun así guardo agua.", "¡La esponja! 🧽"),
    ("Tiene hojas pero no es un árbol.", "¡Un libro! 📖"),
    ("Siempre viene, pero nunca llega.", "¡Mañana! 📅"),
    ("Es tuyo, pero los demás lo usan mucho más que vos.", "¡Tu nombre! 😄"),
    ("Llena una habitación entera sin ocupar lugar.", "¡La luz! 💡"),
    ("Tiene un ojo pero no ve.", "¡La aguja! 🪡"),
    ("Redondo como la luna, blanco como la cal; me hacen de leche y ya no te digo más.", "¡El queso! 🧀"),
    ("Cuanto más seca, más mojada está.", "¡La toalla, otra vez! Era fácil, ¿no? 😏"),
    ("Tiene patas pero no camina.", "¡La mesa! (o la silla, también vale) 🪑"),
    ("Te sigue a todos lados, pero desaparece en la oscuridad.", "¡Tu sombra! 👤"),
    ("Mientras más grande es, menos se ve.", "¡La oscuridad! 🌑"),
    ("Tiene corona pero no es rey, tiene escamas pero no es pez.", "¡El ananá! 🍍"),
]

# (pregunta, [opciones], índice de la correcta, dato extra)
TRIVIA = [
    ("¿Cuál es el planeta más grande del sistema solar?", ["Saturno", "Júpiter", "Neptuno"], 1,
     "Júpiter es tan grande que entrarían más de mil Tierras adentro 🪐"),
    ("¿Cuántos huesos tiene una persona adulta?", ["186", "206", "230"], 1, "Y un bebé nace con unos 300 🦴"),
    ("¿En qué año llegó el ser humano a la Luna?", ["1965", "1969", "1972"], 1, "Fue la misión Apolo 11 🚀"),
    ("¿Cuál es el océano más grande?", ["Atlántico", "Índico", "Pacífico"], 2, "El Pacífico cubre casi un tercio del planeta 🌊"),
    ("¿Qué gas absorben las plantas para hacer la fotosíntesis?", ["Oxígeno", "Dióxido de carbono", "Nitrógeno"], 1,
     "Toman CO₂ y liberan oxígeno 🌱"),
    ("¿Quién pintó la Mona Lisa?", ["Leonardo da Vinci", "Miguel Ángel", "Picasso"], 0, "Está en el Museo del Louvre, en París 🖼️"),
    ("¿Cuál es la capital de Australia?", ["Sídney", "Melbourne", "Canberra"], 2, "Casi todos dicen Sídney 😏"),
    ("¿Cuántos lados tiene un hexágono?", ["5", "6", "8"], 1, "Como las celdas de los panales de abejas 🐝"),
    ("¿Cuál es el animal terrestre más rápido?", ["Guepardo", "León", "Caballo"], 0, "Puede pasar los 100 km/h en tramos cortos 🐆"),
    ("¿Cuál es la montaña más alta de América?", ["Aconcagua", "Everest", "Chimborazo"], 0, "Está en Mendoza y mide 6.961 m 🏔️"),
    ("¿Qué inventó el húngaro-argentino Ladislao Biro?", ["El dulce de leche", "La birome", "El colectivo"], 1,
     "Por eso en Argentina le decimos birome 🖊️"),
    ("¿Qué metal es líquido a temperatura ambiente?", ["Mercurio", "Aluminio", "Plomo"], 0, "Por eso se usaba en los termómetros viejos 🌡️"),
    ("¿Cuántos minutos tiene un día?", ["1.240", "1.440", "1.640"], 1, "24 horas × 60 minutos = 1.440 ⏱️"),
    ("¿Cuál es el país más grande del mundo?", ["Canadá", "China", "Rusia"], 2, "Tiene 11 husos horarios 🗺️"),
    ("¿Cuál es la capital de Canadá?", ["Toronto", "Ottawa", "Montreal"], 1, "Otra que engaña a muchos 😏"),
    ("¿Cuál es el hueso más largo del cuerpo?", ["Fémur", "Húmero", "Tibia"], 0, "Está en el muslo 🦵"),
    ("¿Cuántos corazones tiene un pulpo?", ["1", "2", "3"], 2, "¡Y tiene sangre azul! 🐙"),
    ("¿Qué planeta se conoce como «el planeta rojo»?", ["Venus", "Marte", "Mercurio"], 1, "El color se debe al óxido de hierro de su suelo 🔴"),
    ("¿Qué idioma tiene más hablantes nativos en el mundo?", ["Inglés", "Español", "Chino mandarín"], 2,
     "El español viene segundo 🌎"),
    ("¿Qué elemento químico tiene el símbolo «Au»?", ["Plata", "Oro", "Aluminio"], 1, "Viene del latín «aurum» 🥇"),
    ("¿Cuántas provincias tiene Argentina?", ["23", "24", "25"], 0, "23 provincias, más la Ciudad Autónoma de Buenos Aires 🇦🇷"),
    ("¿Cuántos bits hay en un byte?", ["4", "8", "16"], 1, "Ocho bits, como ocho amiguitos 🤖"),
    ("¿Qué es más grande?", ["Un gigabyte", "Un terabyte", "Un megabyte"], 1, "Un terabyte son unos mil gigabytes 💾"),
    ("¿Cuál es el desierto cálido más grande del mundo?", ["Atacama", "Gobi", "Sahara"], 2,
     "Lo de «cálido» es porque la Antártida también cuenta como desierto ❄️"),
    ("¿Cuántos colores se cuentan tradicionalmente en el arcoíris?", ["5", "7", "9"], 1, "Rojo, naranja, amarillo, verde, azul, añil y violeta 🌈"),
    ("¿Cuál es el animal más grande del mundo?", ["Elefante africano", "Ballena azul", "Tiburón ballena"], 1,
     "Su corazón pesa unos 180 kilos 🐋"),
    ("¿En qué ciudad está la Torre Eiffel?", ["Londres", "París", "Roma"], 1, "Y en verano crece unos 15 cm por el calor 🗼"),
    ("¿Cuántas patas tiene una araña?", ["6", "8", "10"], 1, "Los insectos tienen 6; las arañas, 8 🕷️"),
    ("¿Cuál de estos NO es un planeta del sistema solar?", ["Plutón", "Urano", "Neptuno"], 0,
     "Desde 2006, Plutón es un «planeta enano» 🥲"),
    ("¿Cuál es el río más largo de Sudamérica?", ["Paraná", "Amazonas", "Orinoco"], 1, "Además es el más caudaloso del mundo 🌊"),
]


# ============================================================== contenido extra (v0.6)
from . import contenido_extra as _extra  # noqa: E402

CHARLA = CHARLA + _extra.CHARLA_EXTRA
CHISTES = CHISTES + _extra.CHISTES_EXTRA
CURIOSIDADES = CURIOSIDADES + _extra.CURIOSIDADES_EXTRA
CUMPLIDOS = _extra.CUMPLIDOS
DICHOS = _extra.DICHOS
PALABRAS = _extra.PALABRAS
DESAFIOS = _extra.DESAFIOS
HISTORIAS = _extra.HISTORIAS
REACCIONES_CLIC = _extra.REACCIONES_CLIC
CATEGORIAS = {**{k: v for k, v in CATEGORIAS.items() if k not in ("momentos", "fechas", "propias")},
              "cumplidos": "💛 Cumplidos", "dichos": "📜 Dichos y refranes", "palabras": "📖 Palabras lindas",
              "desafios": "🎯 Mini desafíos e ideas", "historias": "📚 Historias del asistente",
              "recuerdos": "🧠 Cosas que recuerda de vos",
              **{k: v for k, v in CATEGORIAS.items() if k in ("momentos", "fechas", "propias")}}
PESOS.update({"cumplidos": 1, "dichos": 1, "palabras": 1, "desafios": 1, "historias": 0.8})
