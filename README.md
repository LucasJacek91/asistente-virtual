# Asistente Virtual

Un personaje animado que vive en el escritorio de Windows: recordatorios, notas en una pizarra de corcho,
búsqueda de archivos, estado de la PC, clima y un chat con IA. Puede leer en voz alta (español, inglés y japonés)
y se le pueden poner tus propios GIF como apariencia.

Hecho con Python y PySide6. Licencia MIT. Créditos de terceros en `CREDITOS.txt`, historial de cambios en `CHANGELOG.md`.

## Instalación

### Opción A: instalador (sin Python)
Bajá `Setup-AsistenteVirtual-X.exe` desde la sección **Releases** y ejecutalo. Se instala solo para tu usuario,
sin permisos de administrador, y al desinstalar no borra tus datos (`%APPDATA%\AsistenteVirtual`).

### Opción B: desde el código
1. Instalá **Python 3.13** (sirve de 3.10 a 3.13; con 3.14 las voces sin internet no andan) desde https://www.python.org/downloads/
   y marcá **"Add python.exe to PATH"**.
2. Descargá el código, descomprimilo y hacé doble clic en **`instalar.bat`**.
3. Para abrirlo, **`iniciar.bat`**.

Para que arranque con Windows: Ajustes → General → "Abrir el asistente al prender la computadora".

### Armar el instalador vos
En Windows, con internet y [Inno Setup 6](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup`):
doble clic en `instalador\construir.bat`. Baja el Python embebido, instala las dependencias y deja el instalador en `dist\`.
Las voces y motores (Kokoro, Piper, Vosk, edge-tts) no vienen incluidos: se instalan desde Ajustes con un botón.

### Tests
`python -m pip install pytest` y después `python -m pytest`.

## Cómo se usa

| Acción | Resultado |
|---|---|
| Clic | Te cuenta algo (chiste, curiosidad, charla...) o cierra el globo |
| **Doble clic** | **Chat dentro del globo**: escribís ahí mismo, sin ventanas |
| Clic derecho | Menú con todo |
| Arrastrar | Lo movés; recuerda dónde lo dejaste |
| **Ctrl+Shift+Espacio** | Buscador de archivos, desde cualquier programa |
| **Ctrl+Alt+T** | Copiar texto de la pantalla (marcás un rectángulo) |
| **Ctrl+Alt+Espacio** | Hablarle por micrófono |
| Menú → 🤫 Silenciar | Deja de hablar solo por 30 min, 1 h, 3 h, hasta mañana o hasta que lo actives |

Casi todo pasa **en el globo de diálogo**: el chat, el estado de la PC (con barritas), el clima, los
archivos encontrados (como links que se abren con un clic). Las ventanas solo se abren si las pedís
(Recordatorios, Ajustes, el buscador, o "Ver detalle" / "historial" desde el globo).

## Funciones

### ⏰ Recordatorios
Menú → Recordatorios: un calendario donde elegís el día, escribís el texto y la hora, y si se repite
(una vez, todos los días, de lunes a viernes, semanal, mensual, anual). Los días con recordatorios
se marcan en el calendario.

También se pueden escribir **como hablás**, en la ventana o en el chat:
- *recordame mañana a las 9 llamar al médico*
- *avisame en 20 minutos que saque la pizza*
- *recordame todos los días a las 18 hacer ejercicio*
- *recordame cada lunes a las 8 sacar la basura*
- *recordame el 24 de diciembre comprar regalos*

Cuando llega la hora aparece la notificación de Windows (abajo a la derecha) y el personaje salta con
un globo con dos botones: **✔ Listo** y **⏰ 10 min más**. Si no le hacés caso por 5 minutos, se enoja
y te lo repite. Si la PC estaba apagada a esa hora, te lo avisa al prenderla.

**🔔 Cuando pase algo** (en vez de a una hora):
- *recordame cuando enchufe la compu cargar el celu*  ·  *cuando desenchufe la notebook...*
- *avisame cuando vuelva internet de mandar el mail*
- *cuando abra Excel recordame actualizar la planilla*  ·  *cada vez que abra Spotify, tomar agua* (se repite)
- *recordame la próxima vez que prenda la compu sacar las fotos*  ·  *cuando vuelva a la compu...*

Aparecen arriba de todo en la ventana de Recordatorios con una 🔔.

### 📌 Pizarra de corcho
Menú → Nueva nota. La pizarra aparece detrás del personaje con tus post-its:
- la pizarra se mueve desde el marco y **se agranda desde cualquier borde o esquina**, como una ventana;
- cada nota se arrastra desde su franja de arriba y **se agranda desde su esquinita de abajo a la derecha**;
- clic derecho en una nota: color, tamaño de letra, tamaño original o borrar;
- clic derecho en el corcho: nueva nota, acomodar notas, cambiar colores;
- en el chat: *anotá comprar yerba*.

### 🔍 Búsqueda de archivos
Ctrl+Shift+Espacio o Menú → Buscar archivos. Busca mientras escribís, por partes del nombre y sin
importar tildes ni mayúsculas (*fact 2024* encuentra *Factura_marzo_2024.pdf*). Filtros por tipo
(documentos, imágenes, música, videos, programas...). Enter abre, Ctrl+Enter abre la carpeta.

En **Ajustes → Búsqueda** elegís los **discos y carpetas** a indexar, las carpetas a ignorar y cada
cuánto se actualiza el índice. El índice se arma solo en segundo plano (la primera vez tarda un poco
si elegís un disco entero).

### 📊 Estado de la PC
Menú → ¿Cómo anda la PC? (o preguntándolo en el chat): te lo muestra en el globo con barritas. Con "Ver detalle" se abre el panel completo: CPU (con gráfico), RAM, discos, batería, red, temperatura y los procesos
que más consumen. Te avisa si:
- queda poca batería (20%) o está crítica (10%);
- un disco tiene menos de 10% o 5 GB libres;
- la CPU está al máximo un buen rato o la RAM casi llena (y te dice qué programa es);
- se cae internet, vuelve, o anda lento;
- la temperatura pasa los 85 °C.

Los límites se cambian en **Ajustes → Alertas**. La temperatura en Windows no siempre está disponible:
si no aparece, abrí [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases)
y la leo de ahí.

### 🌤 Clima
Menú → ¿Cómo está el clima?, o en el chat. En el primer saludo del día te cuenta el pronóstico, y si
se viene lluvia te avisa. La ciudad se cambia en **Ajustes → Clima**. Datos: [Open-Meteo.com](https://open-meteo.com)
(gratis, sin registro).

### 💬 Chat (en el globo)
Doble clic en el personaje y escribí en el globo. La charla sigue ahí mismo: cada respuesta aparece en
el globo con el campo para seguir escribiendo. Abajo tenés links a **📜 historial** (ventana con toda la
conversación) y **🧹 nueva charla**. **Sin IA** ya entiende comandos:
- *abrime firefox*, *abrí la calculadora*, *abrime descargas*, *abrí youtube*
- *recordame...*, *anotá...*, *mis recordatorios*
- *buscá archivos factura* (te muestra los archivos como links: tocá el nombre para abrirlo o 📂 para la carpeta)
- *buscá en internet receta de pizza*, *¿cómo está el clima?*, *¿cómo anda la PC?*, *¿qué hora es?*

**Con IA** charla de cualquier tema y usa esas mismas funciones sola ("pegame una nota para llamar
al plomero", "¿qué pasó hoy con...?" → busca en internet y resume con las fuentes).
Configuración en **Ajustes → IA / Chat**:

- **Ollama** (recomendado, gratis, sin cuenta, funciona sin internet):
  1. Bajalo de https://ollama.com/download e instalalo.
  2. En una terminal: `ollama pull qwen2.5:3b` (≈2 GB, anda con 8 GB de RAM; con más PC, `qwen2.5:7b`).
  3. En Ajustes → IA elegí Ollama y tocá "Probar conexión".
- **API en la nube** compatible con OpenAI (Groq, Google Gemini y OpenRouter tienen planes gratis):
  elegila en "Completar con", pegá tu API key y probá.

Para abrir programas uso lo que está en el menú Inicio y el escritorio. Podés agregar nombres propios
en **Ajustes → Apps** (ej. *juego* → `C:\Juegos\juego.exe`, y después "abrime juego").
Por seguridad nunca ejecuto comandos arbitrarios.

### 🧮 Cuentas, dólar y traducciones (en el chat)
- *el 21% de 32.000*, *raíz de 144 por 3*, *(1500+320)/4*
- *10 km a millas*, *30 °C a fahrenheit*, *2 GB a MB*, *3 horas a minutos*
- *¿cuánto falta para Navidad?*, *¿cuántos días faltan para el 15/3?*, *¿cuánto falta para mi cumple?*
- *¿a cuánto está el dólar?* (oficial, blue, MEP, CCL, tarjeta y cripto, con la brecha), *100 dólares a pesos*,
  *50000 pesos a dólares*, *euro*, *real* — datos de dolarapi.com
- *traducí hello world*, *¿cómo se dice mariposa en inglés?*, *¿qué significa awkward?*

### 📋 Resumen del día
El primer saludo de cada día trae el resumen: clima, recordatorios de hoy, avisos "cuando pase algo",
notas de la pizarra, dólar y si la compu necesita algo (poco disco, batería, hace días que no se reinicia).
También con Menú → 📋 Resumen del día, o escribiendo *resumen del día* / *¿qué tengo hoy?*.

### 🎯 Modo foco (Pomodoro)
*foco 25* (o Menú → 🧰 Útiles → Modo foco): bloques de concentración. Mientras dura no habla solo, pone
cara de concentrado y muestra el tiempo que falta arriba de la cabeza. Al terminar te ofrece el descanso
(cada 4 bloques, uno largo). *¿cuánto falta?*, *terminar foco*. Tiempos en Ajustes → Útiles.

### 🤫 No molestar en pantalla completa
Si jugás, mirás una peli o presentás algo en pantalla completa, se esconde solo (y la pizarra también).
Los avisos que lleguen mientras tanto se guardan y, al salir, te cuenta todo lo que te perdiste
(y si tenés el celular vinculado, te llegan ahí en el momento).

### 👀 Comenta lo que estás haciendo
Reacciona (poquito, con espera) a lo que tenés adelante: YouTube, Netflix, mails, WhatsApp, redes,
Excel, Word, PowerPoint, VS Code, Godot, Photoshop/Krita/Aseprite, OBS, Discord, la canción que suena en
Spotify, juegos y lanzadores, el Administrador de tareas (te ofrece ver cómo anda la PC), la carpeta
Descargas... En reuniones (Zoom, Teams, Meet) se queda callado. Si llevás 2 horas sin parar, te sugiere
una pausa. Cada comentario trae **🚫 No me avises de esto**. Todo se ajusta en **Ajustes → Útiles**.

### 📋 Portapapeles inteligente
Cuando copiás algo, a veces te ofrece una mano: una **fecha** ("viernes 18 hs reunión") → crear el
recordatorio; un **link** → abrirlo; un texto en **inglés** → traducirlo; una **cuenta** ("1250*3+18") → el
resultado. Cada tipo se apaga con un botón o en Ajustes → Útiles.

### 🧹 Limpiar Descargas
Menú → 🧰 Útiles → Limpiar Descargas (o *limpiá descargas*): te muestra los archivos grandes, los
instaladores viejos, las copias repetidas y lo que no tocás hace meses. Marcás lo que quieras y va a la
**papelera de reciclaje** (se puede recuperar). También **ordena** la carpeta en subcarpetas por tipo
(Imágenes, Documentos, Videos...) con botón para **deshacer**. Cada tanto te sugiere una limpieza.

### 🔠 Copiar texto de la pantalla
**Ctrl+Alt+T** (o Menú → 🧰 Útiles): la pantalla se congela, marcás un rectángulo y te copia el texto
que hay adentro (de una imagen, un video, un PDF escaneado...). Usa el reconocedor que trae Windows
10/11, sin instalar nada. Si está en inglés, te ofrece traducirlo.

### 📱 En tu celular (Telegram)
En **Ajustes → Celular**: creás un bot gratis con **@BotFather** en Telegram, pegás el token, tocás
**Vincular** y le mandás el código que aparece. Después te llegan los recordatorios al celu (siempre, o
solo cuando no estás en la compu) y le podés escribir como en el chat: *recordame a las 18 sacar la ropa*,
*anotá comprar pan*, *¿qué tengo hoy?*, *¿cómo anda la PC?*. Solo le responde a tu chat.

### 🔊 Que te hable (voz del asistente)
Clic derecho → **🔊 Hablar en voz alta**, o **Ajustes → Voz del asistente**. Lee lo que dice con voces
naturales (nada de robot), en **español, inglés o japonés**. Si elegís una voz en inglés o japonés, traduce
cada frase y la dice en ese idioma, pero en el globo vos seguís leyendo en español.

| Motor | Calidad | Internet | Qué se baja |
|---|---|---|---|
| **Microsoft** (recomendado) | la más natural: Elena y Tomás de Argentina, Nanami (japonés), Ava (inglés)... | sí | nada (`instalar.bat` ya lo instala) |
| **Kokoro** | muy buena; 3 voces en español, 5 en japonés y varias en inglés | no | un modelo de ~190 MB para todas (+ el lector de kanji para japonés) |
| **Piper** | buena; Daniela (argentina), México, España e inglés | no | cada voz, ~60-110 MB |

Desde ahí mismo instalás el motor y bajás las voces con un botón, y ajustás **velocidad**, **tono**
(más agudo o más grave), **volumen** y, en Piper, la **expresividad**. Con ▶ Probar escuchás cómo queda.
Podés elegir qué lee: todo, solo respuestas del chat y avisos, o solo avisos. Mientras habla, mueve la boca;
si cerrás el globo, se calla. Con 🔄 Más voces aparecen todas las de Microsoft en ese idioma.

### 🎤 Hablarle por micrófono
Tocá 🎤 en el chat (o **Ctrl+Alt+Espacio**) y hablá: escribe lo que decís y lo manda. Funciona **sin
internet** con Vosk (la primera vez baja un modelo en español de unos 40 MB). Él **no habla**: te
contesta en el globo, como siempre. `instalar.bat` instala lo necesario (si falla, todo lo demás anda igual).

### 🧠 Memoria
Recuerda lo que le contás: *me llamo...*, *mi cumple es el 14 de marzo*, *me gusta el mate amargo*,
*tengo un perro que se llama Toby*, *soy de Racing*, *mi comida favorita es...*, *trabajo de...*,
*mi hermana se llama...* — y lo que elegís en sus preguntas con botones ("¿playa o montaña?").
Después lo usa: te pregunta por tu mascota, te saluda el día de tu cumple, te cuenta cuánto falta,
y si hay IA se lo pasa para que te conozca. También guarda las últimas charlas para retomarlas.
*¿qué sabés de mí?*, *olvidate de...*, *olvidá todo* — o en **Ajustes → Memoria**. Queda solo en tu compu.

### 💭 Charla: un compañero que habla solo
Trae **más de 800** cosas para decir, en categorías que activás o desactivás en **Ajustes → Charla**:
- 💬 **charla**: comentarios de su vida en el escritorio, sueños, ocurrencias, ánimo y compañía, y
  preguntas con botones para responder ("¿mate o café?", "¿cómo dormiste?", "¿qué planes tenés para el finde?")
- 🎯 **según lo que pasa**: la hora, el día, el clima, la batería, el uso de la PC, cuánto hace que está
  prendida, tus notas y recordatorios, cuánto tiempo llevan juntos, cuántos clics le hiciste...
- 😂 chistes (primero la pregunta, el remate con el botón "¿Qué?")
- 🧩 acertijos y ❓ trivia con opciones (si te equivocás, se pone canchero 😏)
- 🧠 curiosidades, ⌨️ atajos de Windows, 🌿 pausas y bienestar, 🚀 productividad, ✨ motivación
- 🕐 frases según la hora y el día, y 📅 fechas especiales (feriados argentinos, Navidad, Día del Programador...)
- 💛 cumplidos, 📜 dichos y refranes (con su opinión), 📖 palabras lindas (con su significado),
  🎯 mini desafíos e ideas, 📚 historias de su vida en la compu y 🧠 cosas que recuerda de vos
- ✍️ tus propias frases, con variables: `{nombre}`, `{hora}`, `{dia}`, `{fecha}`, `{clima}`, `{cpu}`,
  `{ram}`, `{notas}`, `{proximo}`

Muchas charlas vienen **actuadas**: piensa antes de hablar, sale a caminar, salta, bosteza, se pone
canchero, se hace el despistado, se "enoja" en broma o tiene un glitch de mentira.

Al hacerle clic también tiene **reacciones cortitas** (saluda, salta, bosteza, se hace el canchero...).
**Sin IA también charla**: entiende saludos, "¿cómo estás?", "gracias", "te quiero", "estoy aburrido",
"estoy cansado", "jaja", insultos (se enoja 😤), "tirame una moneda/un dado", "elegí entre pizza o
empanadas", "contame un chiste/una historia/una palabra linda", "¿qué sabés hacer?" y mucho más.

Habla solo cada 20 minutos (configurable). Menú → **💭 Contame algo** para pedirle algo puntual.
Cuando habla por su cuenta, el globo trae un botón **🤫 Shh** que lo silencia por una hora.

### 🎭 Todas sus caras aparecen solas
Cada animación tiene su momento:

| Animación | Cuándo aparece |
|---|---|
| Tranqui / charlando | Siempre / al hacerle clic |
| Paseando | Sale a caminar solo, o mientras te cuenta algo |
| ¡Alerta! | Recordatorios, avisos, si acertás una trivia, o **cuando volvés a la PC** después de 10 minutos |
| Durmiendo | Si no lo tocás un rato (de noche le da sueño antes, y bosteza antes de dormirse) |
| En brazos | Cuando lo arrastrás |
| Pensando / ¡Ya sé! | Con su menú abierto, en el chat, el clima, en modo foco, la respuesta de un acertijo |
| Despistado | Algo salió mal o no encontró algo, o se distrae solo |
| Canchero | Te enseña algo, te desafía con una trivia o un acertijo, o te gana |
| Error grave | Varios errores seguidos, la PC a full o con poca memoria... o un glitch de mentira 👾 |
| Enojado | Muchos clics, sacudirlo, despertarlo seguido, ignorar un aviso, trasnochar... |

Para verlas a mano: Menú → Personaje → 🎭 Probar ánimos.

### 🤫 Silencio
Menú → Silenciar: 30 minutos, 1 hora, 3 horas, hasta mañana a las 8 o hasta que lo actives.
En silencio no cuenta cosas ni saluda, y muestra un 🔇 chiquito. **Los recordatorios y los avisos
importantes (batería, disco, internet caído) te los sigue mostrando.**

### 👤 Nombre y género
El asistente se llama como vos quieras, y habla de sí mismo con ese nombre ("Me llamo Lunita"), también
cuando usa IA. Para cambiarlo:
- Menú → Personaje → **✏️ Cambiar mi nombre** (lo escribís en el globo);
- en el chat: *"te voy a llamar Lunita"*, *"tu nombre es Max"*; y *"¿cómo te llamás?"* para preguntarle;
- Ajustes → General.

La primera vez que lo abrís se presenta y te pregunta si te gusta su nombre.

En Ajustes → General también elegís si es varón o mujer: cambia cómo habla de sí mismo/a ("me quedé
dormido/dormida", "estoy listo/lista"), cómo se presenta la IA y, si usás la apariencia de Bit, su look
(versión violeta con moño).

### 🎨 Temas y colores (como Windows 98)
Ajustes → Apariencia. Temas incluidos: Menta (claro), Noche (oscuro), Windows 98, Atardecer, Lavanda,
Bosque y Alto contraste. Podés cambiar **cada color**: ventanas, campos, selección, botones, globo de
diálogo, marco y corcho de la pizarra, chinches, los 6 colores de las notas, las barras... Tocá una
parte de la vista previa para elegirla (doble clic para cambiar su color), elegí la letra y su tamaño,
esquinas redondeadas o rectas, y guardalo como tema propio. El tema también arregla el calendario
que se veía negro con el modo oscuro de Windows.

## Ánimos

| Ánimo | Animaciones | Cuándo aparece |
|---|---|---|
| Normal | `idle` / `hablar` | Siempre que no pase nada especial |
| Pensando | `pensando` / `pensandohablar` | Con el menú abierto y mientras hace algo que tarda (chat, clima...). Contesta con `pensandohablar` |
| Tonto | `tonto` / `tontohablar` | Algo salió mal o no encontró algo |
| Error grave | `errorgrave` / `errorgravehablar` | Error interno o 3 errores en 5 minutos. Hacé clic para "reiniciarlo" |
| Desafiante | `desafiante` / `desafiantehablar` | Te enseña una función que no conocías |
| Enojado | `enojado` / `enojadohablar` | 5 clics en 3 s, sacudirlo, despertarlo mucho o ignorar un aviso |

## Apariencias (skins) con GIFs

**La forma fácil: Ajustes → 🎭 Animaciones** (o Menú → Personaje → Editar mis animaciones). Hay un casillero
por cada estado con su vista previa animada: **arrastrás un GIF** (o PNG/WEBP) encima y queda puesto, sin
renombrar nada. Si soltás varios archivos juntos y el nombre dice qué son ("gato pensando.gif"), los
acomoda solos. Las vacías muestran (clarito) cuál usa en su lugar. Con ➕ Nueva armás una desde cero; las que
vienen incluidas no se tocan: al editarlas se crea una copia tuya.

**A mano:** Menú → Personaje → Apariencia → Abrir carpeta de apariencias. Creá una subcarpeta (ej. `gato`) con:

```
idle.gif (obligatorio)   hablar.gif   caminar.gif   caminar_izquierda.gif   alerta.gif
dormir.gif   arrastrar.gif
pensando.gif    pensandohablar.gif      tonto.gif       tontohablar.gif
desafiante.gif  desafiantehablar.gif    errorgrave.gif  errorgravehablar.gif
enojado.gif     enojadohablar.gif
```

Lo que falte se reemplaza por lo más parecido. Los GIF necesitan fondo transparente.
Ejemplo en `assets\skins\ejemplo_gif`.

## Datos

Todo se guarda en `%APPDATA%\AsistenteVirtual` (Menú → Abrir carpeta de datos):
`config.json`, `recordatorios.json`, `notas.json`, `memoria.json`, `indice_archivos.db`, `error.log`,
el modelo de voz (`vosk\`), las voces descargadas (`voces\`) y tus skins.

## Estructura del código

```
main.py                     arranque, estilo, registro de errores
app/asistente.py            controlador: personaje, globo, menú, ánimos y disparadores
app/ajustes.py              ventana de Ajustes
app/personaje.py, globo.py, skin.py   el personaje, su globo (con botones) y las apariencias
app/tareas.py, red.py       hilos en segundo plano y pedidos HTTP
app/atajos.py               atajo de teclado global (Windows)
app/modulos/recordatorios.py, fechas.py   recordatorios, calendario e intérprete de frases
app/modulos/pizarra.py      pizarra de corcho y post-its
app/modulos/busqueda.py     índice SQLite y buscador
app/modulos/sistema.py      monitor y alertas
app/modulos/clima.py        Open-Meteo
app/modulos/apps.py         abrir programas, carpetas y sitios
app/modulos/cerebro.py, chat.py   comandos, IA con herramientas y ventana de chat
app/modulos/frases.py       qué contar y cuándo (usa app/contenido.py)
app/modulos/charla.py       charla sin IA (saludos, emociones, juegos...)
app/modulos/calculos.py     cuentas, conversiones, días que faltan y cotizaciones
app/modulos/traductor.py    traducciones inglés ↔ español
app/modulos/memoria.py      lo que sabe de vos y las charlas guardadas
app/modulos/resumen.py      resumen del día
app/modulos/foco.py         modo foco (Pomodoro)
app/modulos/vigia.py, reacciones.py   ventana activa, pantalla completa y comentarios
app/modulos/portapapeles.py portapapeles inteligente
app/modulos/descargas.py    limpieza y orden de Descargas
app/modulos/ocr.py          copiar texto de la pantalla
app/modulos/telegram.py     bot de Telegram (celular)
app/modulos/microfono.py    reconocimiento de voz con Vosk
app/modulos/habla.py        voz del asistente (Microsoft / Kokoro / Piper), descargas y traducción
app/modulos/japones.py      lectura de japonés para Kokoro
app/ajustes_voz.py          Ajustes → Voz del asistente
app/editor_animaciones.py   Ajustes → Animaciones (arrastrar y soltar)
app/contenido.py, contenido_extra.py   chistes, curiosidades, charlas, dichos, palabras, reacciones...
app/temas.py, estilo.py, apariencia.py   temas, colores y su editor
app/voz.py                  varón / mujer
app/texto.py                formato del texto del globo
```
