# Contrato de mundo y producción · versión 1

[Reacciones programables 0.8.1](REGLAS.md) · [Ejemplo vertical](producciones/reaccion.json)

[Emisores de partículas 0.8.0](PARTICULAS.md) · [Ejemplo vertical](producciones/luciernagas.json)

[Luz, atmósfera, cámaras y tiempo 0.7.2](CONTROLES.md) · [Ejemplo vertical](producciones/aurora.json)

El motor busca en el directorio indicado un archivo world.json y, opcionalmente, geometry.json.gz y motion.json.gz. El identificador SHA-256 combina en ese orden el nombre UTF-8 y el resumen binario SHA-256 de los bytes de cada fichero presente. La documentación queda fuera del hash. Los paquetes de datos no requieren scripts. El lector no constituye un aislamiento de seguridad para entradas hostiles.

## Mundo mínimo

Guarda como `mundos/estudio/world.json` y ejecuta `python cine.py preview mundos/estudio -o salidas/estudio.png`. Este ejemplo no requiere recursos de la ciudad.

```json
{
  "format": 1, "name": "Estudio", "units": "m", "up": "Z",
  "fps": 24, "frames": 48, "sky": [0.24,0.46,0.61],
  "landmarks": ["pieza"],
  "entities": {
    "pieza": {"kind":"prop","pos":[0,0,0],"box":[2,2,3],"color":[1,0.66,0.23]}
  },
  "shots": [
    {"start":0,"pos":[6,-8,4],"endPos":[-4,-8,4],"target":"pieza","fov":55}
  ]
}
```

Ejes diestros en metros, +Z arriba, +Y al frente con giro cero. Los ID usan letras ASCII, números, puntos, guiones y guiones bajos. Cada entidad declara kind y pos. El pivote de box es el centro de su base. parent opcional vincula posición, giro, escala, tinte y visibilidad al padre. Los valores de autoría son locales al padre. La consulta devuelve pos y center globales, bounds locales de reposo, heading en grados, scale uniforme o por eje y height en metros. Los límites de reposo no siguen la deformación de extremidades.

Para mallas, declara bounds como [mínimo,máximo] y guarda en geometry.json.gz un objeto JSON comprimido con gzip. Cada ID apunta a una lista de partes. Cada parte es una lista de caras convexas, cada cara es [RGB entero 0..255, lista de vértices XYZ locales]. La primera parte es raíz. Para cada parte adicional hay un pivote local en joints. motion.json.gz asigna a cada ID animado una lista de tantos cuadros como frames del mundo. Cada muestra es [x,y,z,heading,visible,...girosDePartes]. Los giros de partes usan el eje Y local. Al prolongar un montaje se mantiene la última muestra. Los formatos son internos de esta versión, con soporte de GLB de producción en el motor 0.2.

## Edición de un plan

- format y base los fija new. frames determina la longitud total a los fps del mundo. Cuadros desde 0 hasta frames menos uno.
- shots se ordena por start y comienza en 0. Cada plano termina justo antes del siguiente. pos y endPos opcional son posiciones globales de cámara. target es un punto o el ID cuyo centro se sigue. endTarget permite animar un punto. La interpolación lineal toma como extremo temporal el inicio del siguiente plano o frames, exclusivo. fov horizontal en grados de 5 a 150. Para vertical usa por ejemplo `--size 720x1280` y revisa la composición.
- create permite nuevas cajas o copias estáticas de la geometría original de una entidad sin hijos ni clip. Cada nueva entidad necesita un ID libre. Ejemplo de valor para create en Puerto del Sol.
  
```json
{
  "banco-extra": {"copy":"bench-01","pos":[2,-4,0.28]},
  "cubo": {"kind":"prop","box":[1,1,1],"color":[1,0.5,0.2],"pos":[-3,-4,0.28]}
}
```

- changes asigna a cada ID propiedades editadas. pos sustituye la traslación del clip. offset se suma después. heading sustituye el giro Z, scale multiplica el tamaño, visible oculta o muestra y tint multiplica el color RGB con componentes entre 0 y 1.
- environment admite sky RGB entre 0 y 1 y light como multiplicador de color global para las mallas. El cielo y los colores precalculados se controlan por separado. La iluminación no proyecta sombras físicas.
- Cada propiedad de changes o environment admite un valor constante o `{"keys":[[0,1],[48,0.25]]}`. Los fotogramas se ordenan estrictamente. Se mantienen los extremos, los números y vectores se interpolan según ease (linear por defecto) y los booleanos y materiales se aplican por escalón. Consulta [Edición 0.7](EDICION.md) para alpha, emissive, material y jerarquías.
- check verifica estructura de edición, jerarquías, referencias y poses de cámara. Con --obstacles seguido de tipos comprueba el segmento entre cámara y objetivo frente a cajas locales, omitiendo al propio sujeto seguido. Las advertencias son intervalos inclusivos y se muestran las primeras 40. Puede haber falsos positivos por cajas holgadas y falsos negativos en el borde del encuadre. Usar preview para revisar mallas y composición.
- render produce H.264 sin audio por defecto. El guion opcional script se describe en NARRACION.md. Se exporta a 720 × 1280 en shorts, --ss 2 duplica cada dimensión interna antes de reducir. preview guarda un PNG de 360 × 640 en shorts. Los resultados solo reemplazan el destino al terminar.

La versión 0.2 cubre animación dirigida, cortes y consulta espacial básica. Las trayectorias no resuelven colisiones. No incorpora simulación de gravedad, audio, cartografía de navegación, extensiones de terceros ni servicio MCP.

## Extensiones compatibles de producción 0.2

La base conserva su contrato y su hash de la versión 1. Para planes 0.2 con modelos o cámaras automáticas se requiere motor 0.2. Los planes anteriores siguen siendo válidos. En create, una instancia GLB contiene kind, pos, glb (SHA-256 hex), pivot (centro inferior original) y bounds locales relativos al pivote. La ruta se deriva del hash junto al plan. Los campos pitch y roll se añaden a changes. En cada plano automático se guardan start, target por ID, fov y auto con style, angle, elevation, arc y fill. El ojo se calcula con las ocho esquinas de la caja y el aspecto real. Las cámaras manuales originales conservan su semántica.

Un objeto con surfaceZ declara un rectángulo de apoyo que ocupa la proyección XY de bounds en ese Z local. El autor debe comprobar la continuidad y planitud de esa zona. Los detalles de uso están en [Dirección](DIRECCION.md).

## Extensión 0.4

Los planes admiten una lista opcional events. Cada grupo contiene name, at en segundos, seed y steps. Los pasos retienen la configuración, el selector original y la lista targets resuelta para esa publicación. El motor no consulta el archivo de receta para reproducir un plan existente. [Contrato de recetas y límites](EVENTOS.md). Los planes 0.1 a 0.3 siguen funcionando sin este campo.

## Extensión 0.9.3: conjuntos aislados

- `sets` es opcional. Asocia nombres válidos a `{"entities": {...}, "environment": {...}}`. `entities` contiene de 1 a 512 cajas o GLB con la misma sintaxis que `create`, sin `copy`. Los ID son únicos frente al mundo y a `create`.
- Cada plano admite `set` opcional. Si falta, el plano usa el mundo base. Si apunta a un conjunto, `target` e `include` deben pertenecer a ese conjunto. `shots`, `query`, `see`, `audit`, `fix`, `collisions` y `render` solo consideran visibles las entidades del conjunto activo en cada cuadro.
- `sets.NOMBRE.environment` admite los mismos campos y pistas que `environment` y sustituye al ambiente base campo por campo en los cuadros de ese conjunto. `env --set NOMBRE` edita esas pistas.
- Los `parent` no cruzan conjuntos. Reglas, eventos y luces o emisores sin padre siguen siendo globales. Los emisores con padre de un conjunto solo emiten cuando ese padre está visible.
- `pack` incluye los conjuntos en `plan.json` y los GLB referenciados en `assets`. `retime` recoloca también las pistas de `sets.*.environment`. Los planes anteriores siguen siendo válidos sin `sets`. Consulta [CONJUNTOS.md](CONJUNTOS.md).

## Extensión 0.9.4: clips GLB y colisiones de partículas

- Los GLB admiten `skins`, `targets` de morph y `animations` de esqueleto o pesos. `model.clips` describe cada clip con `fps: 30`, `frames` y `seconds`.
- `changes` admite `clip` (texto o `rest`), `clipStart` (cuadro del plan), `clipSpeed` (0..1000), `clipLoop` (`once`, `repeat`, `pingpong`) y `clipFrame` (cuadro explícito del clip). Solo se aplican a entidades con clips GLB; el nombre debe existir. Los campos se evalúan por cuadro y cada instancia tiene su propio rig.
- Los emisores admiten `collide` (altura Z del plano o `null`), `bounce` (0..1) y `friction` (0..1). Con `collide` no se admite `turbulence`. Las filas de partículas incluyen `bounces`. No hay fractura automática de mallas. Consulta [ANIMACION.md](ANIMACION.md).

## Extensiones 0.10–0.13: Plan Agente Libre

- `brief`: objeto opcional con `goal`, `audience`, `tone`, `format` (`profile`, `duration`, `aspect`), `mustShow`, `avoid`, `deliverables`, `free` y `approved` (`direction`, `note`). No bloquea render ni pack. `brief --file`, banderas o `--approve`; `status` resume cobertura, `unmeasured` y valores por defecto usados.
- Los planos admiten `ensure`: lista de ID del mismo conjunto que deben cumplir visibilidad, área y recorte en `audit`, `compare` y `fix`. `shot --ensure` los añade también a `include`.
- `overlays`: lista de hasta 64 rótulos (`type: "text"`) o llamadas (`type: "callout"` con `anchor`). Campos comunes: `id`, `text`, `start`, `end`, estilo (`font`, `size`, `bold`, `italic`, `color`, `border`, `outline`, `shadow`, `align`, `animation`, `fade`). Texto usa `x`,`y`; llamada usa `dx`,`dy`,`connector`. `end` puede ser igual a `frames`.
- `transitions`: objeto indexado por el número de plano que empieza el corte (`"1"`, `"2"`, ...), con `{"type":"cut|dip|fade|flash|wipe|crossfade","frames":par 2..60}`. La ventana debe caber alrededor del corte. `crossfade` mezcla la pose final del plano anterior con la inicial del siguiente.
- `audio`: objeto opcional con `music` (`file`, `start`, `gain`, `fadeIn`, `fadeOut`, `loop`), `sfx` (`file`, `frame`, `gain`) y `duck` booleano. `file` es una ruta relativa dentro de la carpeta del plan; los archivos se copian a `assets/audio-*` y `pack` los incluye.
- `script.cues[].audio`: WAV PCM16 mono o estéreo relativo al plan que sustituye a la voz sintética de esa frase. `audio voice --file voz.wav --cue ID` lo copia a `assets/audio-*`; `pack` incluye también esos WAV.
- Salidas: `--brief` y `--fields` están disponibles en `inspect`, `query`, `see`, `audit`, `fix`, `compare`, `status`, `emitters` y `library`. `library` acepta `--tag`, `--min-size` y `--max-size` además de `--kind`, `--has`, `--query` y `--limit`.
- Primitivas en `sets.*.entities`: `shape` igual a `cylinder`, `cone` (`radius`, `height`), `tube` (`radius`, `inner`, `height`), `plane` (`width`, `depth`), `line` o `arrow` (`points` de dos vectores locales, `radius`). Sustituyen a `box`/GLB en esa entidad.
- Revisión y estado: `audit`, `fix` y `compare` añaden `scope: "technical-only"`, `unmeasured`, `creativeReview`, `briefCoverage` y `defaultsUsed`; `status` es de solo lectura. `fix` añade `alternatives` con `label`, `tradeoff`, `score`, `failedFrames` y `selected`.
- `apply` admite lotes atómicos de `edit`, `emit`, `light`, `shot`, `rule`, `event`, `remove-event`, `set`, `material`, `clone`, `delete`, `env`, `camera`, `mark`, `overlay`, `transition` y `audio`, con `expectedRevision` opcional. Las revisiones viven en `.revisions/<plan>/` junto al plan, nunca dentro del mundo.
- `render --reuse/--resume` cachea segmentos por plano en `.cache/render/`; `--formats` genera variantes por aspecto. Los campos anteriores siguen siendo válidos. Consulta [GUIA-AGENTE.md](GUIA-AGENTE.md).





