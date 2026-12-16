# 0.9.0 · Narración en español y subtítulos opcionales

El plan guarda texto y cuadros de entrada y salida. La voz solo se sintetiza al medir una frase sin duración o al solicitar audio. El motor no necesita credenciales ni servicios de voz. Ejecuta python cine.py doctor para comprobar espeakNG y FFmpeg. El kit Windows offline incluye eSpeak NG 1.52.0 y FFmpeg en `offline/`; el kit ligero requiere instalarlos en PATH si quieres locución. Se probó eSpeak NG 1.52.0 con es-419 (Latinoamérica) y FFmpeg con filtro ass. La voz es sintética y orientativa.

## Entregar versiones

Estos comandos usan el plan incluido, con tiempos ya resueltos. Se puede exportar sin voz aunque no esté instalado eSpeak NG.

~~~sh
python cine.py script mundos/puerto-del-sol -p producciones/narracion.json
python cine.py render mundos/puerto-del-sol -p producciones/narracion.json --voice --subtitles -o salidas/referencia.mp4
python cine.py render mundos/puerto-del-sol -p producciones/narracion.json --no-voice --subtitles -o salidas/muda.mp4
python cine.py render mundos/puerto-del-sol -p producciones/narracion.json --no-voice --no-subtitles -o salidas/limpia.mp4
python cine.py track mundos/puerto-del-sol -p producciones/narracion.json -o salidas/tiempos.json
python cine.py track mundos/puerto-del-sol -p producciones/narracion.json -o salidas/voz.wav
python cine.py track mundos/puerto-del-sol -p producciones/narracion.json -o salidas/texto.ass
python cine.py track mundos/puerto-del-sol -p producciones/narracion.json -o salidas/texto.srt
~~~

render omite ambas pistas por defecto. --voice añade AAC y --subtitles dibuja texto en la imagen. Sin voz se omite la pista de audio. WAV es mono PCM16 a 22050 Hz con los silencios del montaje. SRT conserva texto y tiempos en milisegundos. ASS guarda estilo y tiempos con resolución de centésimas. Usa los cuadros del JSON como referencia exacta. Las palabras de la voz definitiva pueden durar distinto. Ajusta la locución al intervalo de cada frase en posproducción.

## Crear un guion

Escribe un JSON con tiempos explícitos o toma producciones/guion-es.json como ejemplo automático.

~~~json
{
  "voice":"es-419","speed":165,"preset":"shorts",
  "style":{"font":"Arial","size":62,"animation":"fade"},
  "cues":[
    {"id":"intro","text":"¿Qué ocurre aquí?","start":0,"end":"2s"},
    {"id":"salto","text":"¡Mira!","caption":"¡MIRA!","end":"4s",
     "style":{"color":"FFD55C","x":0.45,"y":0.34,"animation":"pop"}}
  ]
}
~~~

~~~sh
python cine.py new mundos/puerto-del-sol -o salidas/plan.json
python cine.py script mundos/puerto-del-sol -p salidas/plan.json --file producciones/guion-es.json --dry-run
python cine.py script mundos/puerto-del-sol -p salidas/plan.json --file producciones/guion-es.json
python cine.py shot mundos/puerto-del-sol -p salidas/plan.json --id car-02 --start @vuelo
python cine.py rule mundos/puerto-del-sol elevar -p salidas/plan.json --at @vuelo --id car-02 --move 0 0 4 --duration 1
python cine.py sample mundos/puerto-del-sol -p salidas/plan.json -f @vuelo.end
~~~

- script --file reemplaza el guion al validar el plan. --dry-run muestra los tiempos sin escribir. script --remove lo elimina si no quedan referencias activas.
- voice admite cualquier código de voz local instalado en eSpeak NG, por ejemplo es-419, es, en-us o pt-br. speed indica palabras por minuto entre 80 y 400. El valor predeterminado es 165. Para audio pregrabado o música usa `audio`; consulta [GUIA-AGENTE.md](GUIA-AGENTE.md).
- id único con letras ASCII, dígitos, guion o guion bajo. Empieza por letra o guion bajo. text es lo hablado. caption reemplaza el texto mostrado. Usa caption vacío para solo voz u omite text para solo subtítulo con end explícito.
- `audio` opcional en una frase: ruta relativa a un WAV PCM16 mono o estéreo dentro de la carpeta del plan. Sustituye a eSpeak NG para esa frase; sin `end`, la duración se mide del WAV. Puedes registrarlo con `audio voice --file voz.wav --cue ID` o editar el guion. Si el audio no cabe en el intervalo, la exportación con voz falla sin recortarlo.
- start y end admiten cuadro entero, segundos con sufijo s o marcador del plan. El inicio se incluye y el final se excluye. Sin start se encadenan las frases desde 0. Sin end se sintetiza una frase y se redondea hacia arriba al cuadro siguiente. No se admiten solapamientos. Si la voz excede un tiempo explícito la exportación con audio devuelve un error. Aumenta speed o amplía el intervalo. No se recortan frases.
- Usa @id y @id.end en los controles que aceptan marcadores. Las reglas con when.at conservan la referencia. Los comandos shot --start, event --at, emit --start y claves de animación resuelven el tiempo al editar. Para cambiar las duraciones con reajuste automático usa [retime](MONTAJE.md). Al reemplazar el guion con script --file se conservan los cuadros absolutos. El final del montaje queda fuera del rango de cuadros consultables.
- El motor procesa una frase a la vez antes del render. No necesita sintetizar mientras dibuja. El plan conserva los tiempos y el texto al empaquetar. Cambiar la versión del sintetizador puede afectar la duración del audio.

## Subtítulos

Elige preset shorts, tiktok o plain. style global y style por frase pueden modificar cualquier opción. El tamaño se mide en una cuadrícula cuyo lado corto equivale a 1080 unidades. Los preajustes verticales dejan margen para la interfaz. Comprueba el resultado en el MP4, especialmente con fuentes grandes. preview y las máscaras de visibilidad evalúan la escena 3D sin texto.

| Campo | Control |
|---|---|
| x, y | Coordenadas de 0 a 1 desde la izquierda y arriba |
| align | Ancla ASS de 1 a 9 como teclado numérico, 5 centrado |
| font, size, bold, italic | Fuente local, tamaño y opciones booleanas |
| color, border | RRGGBB de relleno y borde |
| outline, shadow | Grosor y sombra |
| width | Caracteres aproximados por línea. 0 deja solo los saltos manuales |
| animation, fade | none, fade, pop o rise. Duración en milisegundos |

Usa la misma fuente en ambos equipos para reproducir el aspecto. Los subtítulos no detectan automáticamente la silueta ni la interfaz del teléfono.
