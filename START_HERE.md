# Motor cinematográfico 0.13.2 · Inicio para agentes

**Empieza por tareas:** [Guía del agente (PAL)](GUIA-AGENTE.md) · [Plan Agente Libre](PLAN-AGENTE-LIBRE.md)

```sh
python cine.py brief <mundo> -p plan.json --file brief.json
python cine.py status <mundo> -p plan.json
python cine.py storyboard <mundo> -p plan.json -o salidas/hoja.png
python cine.py draft <mundo> -p plan.json -o salidas/direcciones --directions 3
python cine.py apply <mundo> -p plan.json --file cambios.json --dry-run
```

| Quiero... | Usa... |
|---|---|
| Saber qué falta y qué no se midió | `status`, `brief` |
| Cambiar varias cosas y poder volver atrás | `apply`, `history`, `undo`, `diff` |
| Ver varios cuadros en una imagen | `storyboard` |
| Explorar estilos sin perder el plan | `draft`, `brief --approve` |
| Que varios sujetos se vean bien | `shot --ensure`, `audit --ensure`, `fix --ensure` |
| Rótulos, llamadas y transiciones | `overlay`, `transition` |
| Música, efectos y voz | `audio`, `render --voice` |
| Descubrir activos y plantillas | `library`, `apply-template` |
| Diagramas con primitivas | `set` con `cylinder`, `tube`, `cone`, `plane`, `line`, `arrow` |
| Renderizar rápido o en varios formatos | `render --reuse`, `--resume`, `--formats` |

[Animación GLB, colisiones de partículas y fractura 0.9.4](ANIMACION.md) · [Ejemplo animado](producciones/animacion.json)

[Mini-escenas aisladas y diagramas 0.9.3](CONJUNTOS.md) · [Ejemplo: interior de un cable](producciones/cable.json)

[Percepción con transparencias y partículas 0.9.2](PERCEPCION.md)

[Montaje por bloques 0.9.1](MONTAJE.md)

[Narración y subtítulos 0.9.0](NARRACION.md)

[Biblioteca de recetas 0.8.2](BIBLIOTECA.md) | `python cine.py recipes`

[Reacciones programables 0.8.1](REGLAS.md) · [Ejemplo vertical](producciones/reaccion.json)

[Emisores de partículas 0.8.0](PARTICULAS.md) · [Ejemplo vertical](producciones/luciernagas.json)

[Luz, atmósfera, cámaras y tiempo 0.7.2](CONTROLES.md) · [Ejemplo vertical](producciones/aurora.json)

[Crear, combinar y compartir materiales propios](MATERIALES.md) · [Ejemplo con GLB](producciones/prisma.json)

[Edición en grupo, materiales y animación 0.7](EDICION.md) · [Plan de ejemplo](producciones/oro.json)

[Vídeos verticales 9:16 para TikTok y Shorts](SHORTS.md) · [Ejemplo editable](producciones/short.json)

[Percepción y evaluación](EVALUACION.md) · `python cine.py see mundos/puerto-del-sol -f 120 --kind car tree fountain`

Trabaja desde la raíz extraída donde está `cine.py`. El mundo es de solo lectura por convención. El motor no ejecuta código del mundo. Pon los planes, imágenes y vídeos en otra carpeta. Para obtener todas las opciones usa `python cine.py --help` y `python cine.py query --help`. Las operaciones devuelven JSON por salida estándar. Un error de operación devuelve código distinto de cero. Los diagnósticos de Panda3D y FFmpeg pueden salir por stderr.

**Para importar un GLB, buscar espacio y dirigir el primer plano, sigue [Dirección 0.2](DIRECCION.md).** El kit contiene modelos/globo.glb y el plan completo de ejemplo producciones/amanecer.json.

## Requisitos

Python 3.13 x64 recomendado. Inspección, consultas, creación de planes, control geométrico y empaquetado usan la biblioteca estándar. Para imágenes y visor usa Panda3D 1.10.16 con TinyDisplay. Para importar y mostrar GLB se usa panda3d-gltf 1.3.0. Para MP4 y locución se requieren además ffmpeg con libx264, ffprobe y eSpeak NG. No se requiere GPU. En Windows y Linux el render limita su afinidad a dos procesadores lógicos disponibles. El motor no reserva ni impone 7,8 GiB. La cuota de RAM corresponde al entorno anfitrión.

```text
python cine.py doctor
```

El kit Windows x64 CPython 3.13 ya incluye las ruedas y los componentes nativos: Panda3D y panda3d-gltf en `offline/*.whl`, FFmpeg/ffprobe en `offline/bin/` y eSpeak NG en `offline/espeak-ng/`. El motor los busca primero dentro del kit y después en `PATH`; no hace falta configurar `PATH`. Para instalarlo sin red desde la raíz extraída:

```text
python -m pip install --no-index --find-links offline --target .deps -r requirements.txt
```

Con el kit ligero y acceso a PyPI usa `python -m pip install --target .deps -r requirements.txt` e instala FFmpeg, ffprobe y, si quieres voz, eSpeak NG en `PATH`. El doctor muestra la ruta resuelta de cada componente. `offline/COMPONENTES.json` registra versiones y procedencia de los componentes del kit Windows. La exportación de prueba comprueba los componentes nativos con `PATH` vacío.

## Activar efectos por intención

```text
python cine.py events mundos/puerto-del-sol
python cine.py event mundos/puerto-del-sol levitate -p producciones/coches.json --at 1 --height 6 --video salidas/coches.mp4
```

[Guía de efectos y recetas](EVENTOS.md). La biblioteca incluye apagón, huida, levitación y tormenta. Para reproducir el montaje del ejemplo usa `python cine.py render mundos/puerto-del-sol -p producciones/anomalia.json --ss 2 -o salidas/anomalia.mp4`. Contiene un relámpago.

## Para revisar y corregir una producción con una sola orden

```text
python cine.py fix mundos/puerto-del-sol -p producciones/ensayo.json --video salidas/corregido.mp4 --report salidas/revision.json
```

Usa activePlan si status es pass. Si aparece review, revisa remaining y action. El original se conserva. [Guía de evaluación y corrección](EVALUACION.md).

## Primer recorrido

```text
python cine.py inspect mundos/puerto-del-sol
python cine.py query mundos/puerto-del-sol --kind building --tallest --limit 1
python cine.py query mundos/puerto-del-sol --near fuente --kind bench
python cine.py query mundos/puerto-del-sol --id person-01 -f 72
python cine.py new mundos/puerto-del-sol -o producciones/mi-toma.json
```

La torre debería medir 24,8 m. Las distancias se calculan entre pivotes en metros. `visible` indica que la entidad está habilitada en la escena, independientemente del encuadre. Para crear una película, edita solo el JSON generado. Conserva `base` y `format`. Por ejemplo, sustituye el valor de `changes` por este objeto para hacer subir la fuente con sus gotas.

```json
{
  "fuente": {
    "offset": {"keys": [[0,[0,0,0]], [72,[0,0,3]], [144,[0,0,0]]]}
  }
}
```

```text
python cine.py check mundos/puerto-del-sol -p producciones/mi-toma.json --obstacles building
python cine.py preview mundos/puerto-del-sol -p producciones/mi-toma.json -f 72 -o salidas/f72.png
python cine.py render mundos/puerto-del-sol -p producciones/mi-toma.json --size 640x360 -o salidas/borrador.mp4
python cine.py render mundos/puerto-del-sol -p producciones/mi-toma.json --ss 2 -o salidas/final.mp4
python cine.py pack mundos/puerto-del-sol -p producciones/mi-toma.json -o salidas/entrega.zip
```

Revisa las advertencias aunque `valid` sea verdadero. Antes del máster comprueba el primer plano, los cortes y los extremos del movimiento. Usa nombres nuevos o `--force` para reemplazar una salida propia. El ZIP de `pack` incluye datos de la base y plan, requiere este motor y se extrae antes de utilizarlo. No incluye el MP4. Para compartir únicamente la edición envía el JSON y los GLB que referencia en su carpeta assets a quien tenga la misma base.

## Visor humano

En un equipo con escritorio ejecuta `python cine.py view mundos/puerto-del-sol -p producciones/suspension.json --size 960x540`. Espacio reproduce o pausa. WASD desplaza la cámara, Q/E baja o sube y las flechas giran. R vuelve a la dirección del plano. Coma y punto cambian de cuadro y Esc sale. La cámara libre no modifica el JSON.

## Referencias

- [Contrato y creación de otros mundos](FORMATO.md)
- [Guía de Puerto del Sol](mundos/puerto-del-sol/LEEME.md)
- [Plan de recorrido](producciones/recorrido.json) y [plan de suspensión](producciones/suspension.json)

Si el hash no coincide, recupera la versión correcta del mundo. Si una edición no funciona, consulta el ID y su posición en el mismo cuadro antes de corregirla. Para una nueva producción usa otro archivo.

