# Animación GLB, colisiones de partículas y fractura · 0.9.4

Los GLB pueden reproducir sus animaciones internas de esqueleto y de morph targets. Las partículas pueden rebotar en un plano horizontal con física analítica determinista. La fractura automática de mallas no está incluida; se compone con piezas animadas o con morphs y partículas de escombros.

## GLB animado

`import` acepta skins, morph targets y animaciones internas. El resultado de `model` informa cuántas hay y el catálogo de clips:

```json
"model": {
  "animations": 1,
  "clips": {"saludar": {"fps": 30, "frames": 30, "seconds": 1.0}},
  "skins": 1,
  "morphs": 0
}
```

```sh
python cine.py new mundos/puerto-del-sol --profile landscape -o producciones/animacion.json
python cine.py import mundos/puerto-del-sol -p producciones/animacion.json --file modelos/saludo.glb --id flexion --at -1.8 0 0 --height 2
python cine.py edit mundos/puerto-del-sol -p producciones/animacion.json --id flexion --clip saludar --clip-loop repeat --clip-speed 1
python cine.py preview mundos/puerto-del-sol -p producciones/animacion.json -f 12 -o salidas/flexion.png --size 640x360
```

### Controles en `changes`

| Campo | Efecto |
|---|---|
| `clip` | Nombre del clip interno. `rest` o vacío desactiva la animación y vuelve a la pose de reposo. Admite pistas por clave. |
| `clipStart` | Cuadro del plan donde empieza la reproducción automática. Por defecto 0. |
| `clipSpeed` | Segundos de clip por segundo del plan. 1 es tiempo real; 0 pausa en el cuadro inicial. |
| `clipLoop` | `once` (por defecto, se queda en el último cuadro), `repeat` o `pingpong`. |
| `clipFrame` | Cuadro explícito dentro del clip (30 fps), admite decimales y pistas. Si existe, prevalece sobre el cálculo automático. |

Sin `clipFrame`, el cuadro se calcula como `max(0, cuadro - clipStart) × clipSpeed × 30 / fps_del_plan`. El periodo de `repeat` y `pingpong` es `frames - 1`; `once` limita al último cuadro muestreado.

```sh
python cine.py edit mundos/puerto-del-sol -p producciones/animacion.json --id flexion --clip-frame 15 --key 24 --ease smooth
python cine.py edit mundos/puerto-del-sol -p producciones/animacion.json --id flexion --clip rest --key 72
python cine.py query mundos/puerto-del-sol -p producciones/animacion.json --id flexion -f 12
```

- `query` y `sample` exponen `clip`, `clipFrame`, `clipStart`, `clipSpeed` y `clipLoop` en entidades animadas.
- Cada instancia de un GLB tiene su propio reloj. Dos copias del mismo archivo pueden reproducir clips distintos.
- `clip`, `clipFrame`, `clipStart`, `clipSpeed` y `clipLoop` se validan contra el catálogo real del GLB. Un nombre desconocido o animar un modelo sin clips devuelve error sin escribir.
- El render, `preview`, `see`, `audit`, `fix` y las máscaras dibujan la pose deformada real. Las cámaras automáticas, `contacts`, `collisions` y los límites de `state` siguen usando la caja de reposo del modelo; si una animación se sale de esa caja, revisa el encuadre con `preview` y `see`.
- Límite del cargador: `panda3d-gltf 1.3.0` crea animaciones para nodos con skin o pesos morph. Las pistas TRS de nodos rígidos sin skin no se cargan; reexporta con skin/morph o anima la entidad completa con `edit`.
- El motor corrige durante la carga la interpolación lineal del cargador y enlaza sus AnimBundle con tolerancia de nombre raíz. No se modifica `.deps`.

## Partículas con colisión

Un emisor con `collide` igual a una altura Z rebota contra ese plano horizontal:

```sh
python cine.py emit mundos/puerto-del-sol -p producciones/animacion.json escombros --preset debris --pos 0 0 3 --start 0 --rate 28 --burst 18 --collide 0 --bounce 0.35 --friction 0.72 --budget 220
```

| Campo | Efecto |
|---|---|
| `collide` | Altura Z del plano de colisión. `null` o ausente desactiva rebotes. |
| `bounce` | Restitución vertical entre 0 y 1. Con 0 la partícula se apoya; con 0.5 conserva la mitad de la velocidad de caída. |
| `friction` | Fracción de velocidad horizontal que conserva en cada impacto, entre 0 y 1. |
| `drag`, `gravity` | Se aplican por tramo entre impactos. El plano es infinito y horizontal. |

- Cada tramo es una fórmula cerrada con gravedad, arrastre lineal, rebote y fricción. No se avanza estado: cualquier cuadro se evalúa directamente y en cualquier orden.
- Con `collide` no se admite `turbulence`. Tampoco hay colisión contra mallas, cajas, otros planos ni entre partículas.
- Cuando el rebote vertical baja de 0.05 m/s la partícula queda apoyada y desliza. `emitters --samples` incluye `bounces`.
- `debris` es un preset de escombros con colisión en Z=0. Ajusta `--collide` a la altura de tu suelo.

## Fractura

El motor no corta mallas ni genera automáticamente piezas de un GLB roto. Una fractura creíble se compone con:

1. Varias entidades de fragmentos (cajas, GLB o hijas con `parent`) que se ocultan, escalan o separan con `edit` y claves.
2. Morphs o clips internos del GLB para abolladuras, grietas o apertura de paneles.
3. Un emisor `debris` con `collide` en la altura del suelo para las esquirlas que caen y rebotan.

`producciones/animacion.json` reúne un GLB con skin animada, otro con morph target y escombros con colisión dentro de una mini-escena aislada. Para verlo:

```sh
python cine.py render mundos/puerto-del-sol -p producciones/animacion.json --size 640x360 -o salidas/animacion.mp4
```
