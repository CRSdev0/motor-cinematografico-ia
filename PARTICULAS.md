# Emisores para agentes · 0.8.0

El agente puede definir un efecto con datos del plan sin fabricar GLB. Empieza con emitters para descubrir opciones y con query para ubicar el pivote del objeto. Usa emit para crear o ajustar por nombre. --dry-run comprueba sin guardar.

## Ejemplo ejecutable sin preajustes

Desde la carpeta de cine.py, crea un anillo de luz alrededor de la fuente y comprueba su coste antes de exportar.

```sh
python cine.py new mundos/puerto-del-sol -o producciones/anillo.json
python cine.py emit mundos/puerto-del-sol -p producciones/anillo.json halo --parent fuente --pos 0 0 4 --shape ring --radius 3 --style star --rate 35 --life 2 --direction 0 0 1 --speed 2 --colors FFFFFF 66FFDD B670FF --size 0.04 0.35 0 --alpha 0 1 0 --seed 7
python cine.py check mundos/puerto-del-sol -p producciones/anillo.json
python cine.py emitters mundos/puerto-del-sol -p producciones/anillo.json -f 5s --name halo --samples 1
python cine.py preview mundos/puerto-del-sol -p producciones/anillo.json -f 5s -o salidas/halo.png
python cine.py emitters mundos/puerto-del-sol -p producciones/anillo.json --name halo --export biblioteca/particulas/halo.json
python cine.py emit mundos/puerto-del-sol -p producciones/anillo.json estela --library halo --parent car-01 --pos 0 0 2 --radius 0.3 --start 1s
```

Para repetir el vídeo incluido usa `python cine.py render mundos/puerto-del-sol -p producciones/luciernagas.json --ss 2 -o salidas/luciernagas.mp4`.

## Componer y reutilizar

- Combina emisores con nombres distintos. Para retocar uno, repite emit con su nombre y solo los campos que quieras cambiar. Para borrarlo usa --remove. La orden se valida antes de escribir el plan.
- emitters --preset smoke muestra la receta completa. Hay fire, smoke, dust, sparks, water y debris (escombros con rebote). Copia cualquiera con emit NOMBRE --preset smoke. Las opciones explícitas prevalecen. Un preset o archivo nuevo reemplaza los parámetros anteriores salvo parent, pos y start si la receta no los especifica.
- --export escribe un JSON nuevo sin padre, posición ni inicio. Reutilízalo con --file ruta.json o --library NOMBRE desde biblioteca/particulas. El plan incluye los datos resueltos, por lo que pack no depende de archivos de biblioteca.
- En el JSON del plan, emitters es un objeto por nombre. Ejemplo de un emisor que se activa en el cuadro 24

```json
{
  "emitters": {
    "pulso": {
      "start": 24, "pos": [0,0,6], "burst": 60, "rate": 0, "seed": 15,
      "life": 1.6, "style": "streak", "spread": 180, "gravity": [0,0,-3],
      "colors": ["FFF4CE","EC64E4"], "size": [0.1,0.01], "alpha": [1,1,0]
    }
  },
  "particleBudget": 800
}
```

## Parámetros

| Propiedades CLI y JSON | Interpretación |
|---|---|
| start, duration | Inicio absoluto en cuadros. La CLI también admite segundos con s o marcadores. Duración de la emisión en segundos, indefinida si se omite. Las partículas ya nacidas siguen vivas. |
| rate, burst, life | Partículas por segundo, ráfaga inicial y vida individual en segundos. El flujo nace desde el inicio. Para una sola ráfaga usa rate 0 y burst positivo. |
| parent, pos, follow | ID opcional y posición XYZ en metros desde su pivote local o en el mundo. Por defecto se usa la pose del padre al nacer, redondeada al cuadro anterior. Con --follow la nube acompaña al padre. Usa --parent - para soltar. |
| shape, radius, extent | Origen point, disc, ring, sphere o box. Radio en metros o tres dimensiones completas de la caja. El disco y el anillo son perpendiculares a direction. |
| direction, spread, speed | Eje local XYZ, semiángulo del cono en grados de 0 a 180 y rapidez en m/s. Usa 180 para todas las direcciones. |
| gravity, drag, turbulence | Aceleración mundial XYZ en m/s², resistencia lineal en 1/s y amplitud de oscilación por eje en metros. |
| variation, seed | Variación relativa de tamaño y rapidez entre 0 y 1. Con 0 ambos son exactos. La semilla entera y el índice de nacimiento fijan la aleatoriedad. Cambia la semilla entre emisores para evitar patrones repetidos. |
| colors, size, alpha | Listas de colores hexadecimales, tamaños en metros y opacidades de 0 a 1. Cada lista se interpola linealmente a intervalos uniformes de vida. Un solo valor es constante. |
| style, spin, stretch | Silueta disc, quad, star o streak. Giro en grados/s. streak se orienta con la velocidad proyectada y usa stretch como multiplicador de longitud. |
| emissive | Por defecto ignora la iluminación. --no-emissive multiplica el color por la luz ambiental. Para iluminar vecinos crea una fuente con light. |
| collide, bounce, friction | Altura Z de un plano horizontal de colisión, restitución vertical 0..1 y fracción de velocidad horizontal conservada por impacto 0..1. Sin collide no hay rebotes. No se combina con turbulence ni con mallas. |

## Presupuesto y límites

- El coste máximo aproximado por emisor es burst + rate × min(life, duration). --limit fija un máximo individual de 500 por defecto y --budget el global del plan, 1500 por defecto. Ambos admiten 1 a 4096. El límite controla cantidad, no segundos ni memoria. El área en pantalla también influye en el coste.
- Se atienden los emisores en orden del plan y se conservan primero los nacimientos más recientes de cada uno. check estima el pico y posibles descartes sin renderizar. emitters -f y sample -f indican active y dropped. active incluye partículas fuera del encuadre o con alpha cero. render informa particlePeak y maxDroppedPerFrame.
- Las trayectorias son analíticas, sin simulación de fluidos. Con collide cada partícula rebota en un plano horizontal Z con bounce y friction, en tramos cerrados que se evalúan directamente en cualquier cuadro; no hay colisión contra mallas, cajas ni entre partículas. La fractura automática de mallas no está incluida: compón fragmentos animados, morphs GLB y partículas debris. Consulta [ANIMACION.md](ANIMACION.md). Las siluetas miran a cámara y se ordenan por profundidad en lotes que se intercalan con entidades semitransparentes y con la bruma. Los cruces entre superficies transparentes o las caras interiores de un mismo volumen aún pueden mostrar artefactos; confirma con preview. see, audit, compare y fix incluyen los emisores activos con su alfa real: el sujeto pierde visibilidad bajo una nube opaca y blockers la atribuye como `particles:<emisor>`. La respuesta indica `maskMode: "alpha"` y `particlesIncluded: true`. La bruma, el cielo decorativo y la lluvia siguen fuera de las máscaras; usa preview para evaluar el aspecto final.
