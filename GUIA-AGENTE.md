# Guía del agente · Plan Agente Libre

Esta guía organiza el motor por tareas, no por comandos. Todas las funciones son opcionales: los planes anteriores siguen funcionando.

## Salidas compactas

`inspect`, `query`, `see`, `audit`, `fix`, `compare`, `status`, `emitters` y `library` aceptan:

- `--brief`: proyección compacta para agentes (sin detalles que no cambian la siguiente decisión).
- `--fields a,b,c`: conserva solo esos campos; en `query`/`see` se aplican a cada fila.

```sh
python cine.py inspect mundos/puerto-del-sol --brief
python cine.py query mundos/puerto-del-sol --kind building --tallest --limit 2 --fields id,pos,visible
python cine.py audit mundos/puerto-del-sol -p producciones/animacion.json --brief
```

## Empezar por intención

```sh
python cine.py brief mundos/puerto-del-sol -p producciones/mia.json --file brief.json
python cine.py status mundos/puerto-del-sol -p producciones/mia.json
```

`brief` guarda objetivo, audiencia, tono, formato, `mustShow`, `avoid` y lo que queda libre. `status` devuelve en una llamada el estado técnico, la cobertura del brief, lo no medido, los valores por defecto usados, el presupuesto de cuadros/partículas y los siguientes pasos sugeridos.

`pass` en `audit`/`fix`/`compare` significa **válido técnicamente**. Esas respuestas incluyen `scope: "technical-only"`, `unmeasured`, `creativeReview: "pending"`, `briefCoverage` y `defaultsUsed`. Nunca sustituyen una revisión visual.

## Cambiar varias cosas sin miedo

```json
{
  "expectedRevision": 4,
  "ops": [
    {"op": "edit", "id": "flexion", "key": 24, "offset": [0, 0, 0.5]},
    {"op": "overlay", "name": "titulo", "text": "Hola", "start": 0, "end": 24},
    {"op": "shot", "id": "flexion", "set": "escena", "start": 0, "style": "orbit"}
  ]
}
```

```sh
python cine.py apply mundos/puerto-del-sol -p producciones/mia.json --file cambios.json --dry-run
python cine.py apply mundos/puerto-del-sol -p producciones/mia.json --file cambios.json
python cine.py history mundos/puerto-del-sol -p producciones/mia.json
python cine.py diff mundos/puerto-del-sol -p producciones/mia.json --from 1 --to 2
python cine.py undo mundos/puerto-del-sol -p producciones/mia.json --steps 1
```

- `apply` admite `edit`, `emit`, `light`, `shot`, `rule`, `event`, `remove-event`, `set`, `material`, `clone`, `delete`, `env`, `camera`, `mark`, `overlay`, `transition` y `audio`.
- El lote es atómico. Las revisiones se guardan en `.revisions/<plan>/` junto al plan; nunca modifican el mundo.
- `undo` restaura como revisión nueva. `diff --patch` devuelve texto unificado.

## Ver sin gastar muchas llamadas

```sh
python cine.py storyboard mundos/puerto-del-sol -p producciones/mia.json -o salidas/hoja.png --frames 6
```

Genera una hoja de contactos con inicio, cortes, medios y final. Si el plan tiene rótulos, la hoja los muestra. No modifica el plan.

## Explorar direcciones distintas

```sh
python cine.py draft mundos/puerto-del-sol -p producciones/mia.json -o salidas/direcciones --directions 3
```

Crea planes hermanos `mia.direccion-a.json`, `-b`, `-c` (sin tocar el plan activo) y miniaturas en la carpeta indicada. Cada dirección declara ejes, compromisos y métricas técnicas muestreadas; ninguna se presenta como única ganadora. Para registrar la elegida:

```sh
python cine.py brief mundos/puerto-del-sol -p producciones/mia.json --approve B --note "mejor lectura"
```

## Varios sujetos obligatorios

```sh
python cine.py shot mundos/puerto-del-sol -p producciones/mia.json --id hero --set escena \
  --ensure amigo --style wide --angle 0 --frames 96
python cine.py audit mundos/puerto-del-sol -p producciones/mia.json
python cine.py fix mundos/puerto-del-sol -p producciones/mia.json --ensure amigo
```

`--ensure ID...` exige que esos sujetos cumplan visibilidad, área y recorte. `shot --ensure` los añade también al encuadre. En `fix`, las alternativas se etiquetan con su compromiso (`giro`, `picado`, `más cerca`, etc.).

## Rótulos, llamadas y transiciones

```sh
python cine.py overlay mundos/puerto-del-sol -p producciones/mia.json titulo \
  --text "Interior del cable" --start 0 --end 48 --x .5 --y .14 --size 64 --animation fade
python cine.py overlay mundos/puerto-del-sol -p producciones/mia.json senal \
  --text "Núcleo de cobre" --anchor cable-nucleo --start 48 --end 96 --dx .2 --dy -.1
python cine.py transition mundos/puerto-del-sol -p producciones/mia.json 1 --type fade --frames 8
```

- `overlay` con `--anchor ID` crea una llamada que sigue al objeto y dibuja un conector.
- Opciones de estilo: `--font`, `--color`, `--border`, `--size`, `--align`, `--outline`, `--shadow`, `--animation none|fade|pop|rise`, `--fade`, `--bold/--no-bold`, `--italic/--no-italic`, `--connector/--no-connector`.
- `transition` actúa en el corte del plano indicado (empezando en 1): `cut`, `fade`, `dip`, `flash`, `wipe` o `crossfade`. `frames` es par, de 2 a 60 y debe caber alrededor del corte.
- `fade`/`dip` funden a negro; `flash` destella a blanco; `wipe` descubre el plano con una cortinilla lateral; `crossfade` mezcla la pose final del plano anterior con la pose inicial del siguiente.
- `preview` muestra la escena 3D sin rótulos; `storyboard` y `render` reflejan rótulos y transiciones.

## Música, efectos y voz

```sh
python cine.py audio mundos/puerto-del-sol -p producciones/mia.json music --file musica.wav --gain .3 --fade-in .5 --fade-out 1 --loop
python cine.py audio mundos/puerto-del-sol -p producciones/mia.json sfx --file golpe.wav --frame 24 --gain .7
python cine.py render mundos/puerto-del-sol -p producciones/mia.json --size 1280x720 --voice -o salidas/final.mp4
```

- Los archivos se copian a `assets/audio-*` junto al plan; `pack` los incluye.
- La mezcla ocurre en `render`. Con voz y música, la música se atenúa bajo la voz (`--no-duck` en `audio` lo desactiva).
- `audio --remove music:0`, `audio --clear`, `audio` sin tipo para listar.
- **Voz por frase**: cualquier frase del guion puede usar un WAV propio en lugar de eSpeak NG.

```sh
python cine.py audio mundos/puerto-del-sol -p producciones/mia.json voice --file mi_voz.wav --cue uno
```

  También puedes declarar `"audio":"voz-uno.wav"` en la frase del guion (WAV PCM16 mono o estéreo dentro de la carpeta del plan). Sin `end`, la duración se mide desde el WAV; si el audio no cabe en el intervalo, la operación falla sin cambios. `track -o guia.wav` y `render --voice` usan el audio pregrabado; `pack` lo incluye. Las frases sin `audio` siguen usando eSpeak NG con cualquier voz local instalada.

## Biblioteca y plantillas

```sh
python cine.py library mundos/puerto-del-sol --kind glb --has clip --tag skin --min-size 0.5 --max-size 5
python cine.py library mundos/puerto-del-sol --kind particle --tag collision
python cine.py library mundos/puerto-del-sol --kind template --tag orbit
python cine.py apply-template mundos/puerto-del-sol -p producciones/mia.json explicativo-claro \
  --id hero --set escena --start 0 --frames 96 --fov 55
```

`library` indexa GLB con dimensiones/clips/skins/morphs, conjuntos, materiales, partículas (incluidos los presets como `debris`), recetas y plantillas de toma. Filtros: `--kind`, `--has clip|skin|morph|collision`, `--tag` (todas las etiquetas), `--min-size`/`--max-size` (dimensión máxima del GLB en metros, `--min-size` es la cota inferior y `--max-size` la superior), `--query` y `--limit`. Las plantillas son ingredientes: aceptan `--angle`, `--elevation`, `--fill`, `--arc`, `--fov`, `--start`, `--frames`, `--include` y `--ensure`.

## Primitivas para diagramas

Dentro de un conjunto (`sets`), además de cajas y GLB:

```json
{
  "entities": {
    "eje": {"kind":"diagram","shape":"cylinder","pos":[0,0,0],"radius":0.2,"height":2,"color":[0.9,0.5,0.2]},
    "tubo": {"kind":"diagram","shape":"tube","pos":[1,0,0],"radius":0.45,"inner":0.25,"height":2,"color":[0.2,0.7,0.9],"alpha":0.6},
    "punta": {"kind":"diagram","shape":"cone","pos":[2,0,0],"radius":0.5,"height":2,"color":[0.3,0.9,0.4]},
    "piso": {"kind":"diagram","shape":"plane","pos":[0,0,0],"width":8,"depth":4,"color":[0.15,0.15,0.2]},
    "linea": {"kind":"diagram","shape":"line","pos":[3,0,1],"points":[[0,0,0],[0,0,1.2]],"radius":0.05,"color":[1,1,1]},
    "flecha": {"kind":"diagram","shape":"arrow","pos":[4,0,1],"points":[[0,0,0],[0,0,1.2]],"radius":0.06,"color":[1,0.2,0.2]}
  }
}
```

Formas: `cylinder`, `tube`, `cone`, `plane`, `line`, `arrow`. Se validan, renderizan y miden con las mismas máscaras, contactos y `audit`.

## Render más rápido y multi-formato

```sh
python cine.py render mundos/puerto-del-sol -p producciones/mia.json -o salidas/final.mp4 --reuse
python cine.py render mundos/puerto-del-sol -p producciones/mia.json -o salidas/final.mp4 --resume
python cine.py render mundos/puerto-del-sol -p producciones/mia.json -o salidas/pieza.mp4 --formats 9:16,16:9,1:1
```

- `--reuse` reutiliza segmentos de planos cuyo contenido no cambió; si solo cambian rótulos, audio o subtítulos, no vuelve a renderizar los planos.
- `--resume` reanuda un render interrumpido renderizando solo segmentos ausentes o inválidos.
- La caché vive en `.cache/render/` junto al plan y conserva hasta tres segmentos recientes por plano. Si hay `crossfade`, el render se hace directo para mezclar ambos planos correctamente.
- `--formats` produce un MP4 por aspecto con nombres `pieza-9x16.mp4`, `pieza-16x9.mp4`, etc. Usa `--size` como lado largo si se indica.

## Errores y recuperación

Los errores devuelven `ok: false`, `error`, `detail` y, cuando se reconoce el caso, `hint` con la siguiente acción. `history`, `undo` y `diff` permiten revertir experimentos sin intervención humana.

## Criterio de uso responsable

Usar un preset no es un delito; entregar sin mirar sí. Antes de exportar:

1. `status` para ver qué falta y qué no se midió.
2. `storyboard` o `preview` para revisar imagen.
3. `audit`/`fix` para lo técnico; `--ensure` si hay varios sujetos.
4. `draft` o `compare` si todas las opciones se parecen demasiado.
5. Registrar la dirección elegida en `brief` si se exploraron alternativas.

La evaluación del propio plan (línea base guionizada, ensayos con agentes independientes y revisión humana ciega) se documenta en [EVALUACION-PAL.md](EVALUACION-PAL.md).
