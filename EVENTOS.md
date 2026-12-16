# Eventos 0.4 · Guía para agentes

## Empezar con una intención

Ejecuta desde la raíz del kit. Con Python, Panda3D y FFmpeg instalados, la segunda orden crea un plan con los planos predeterminados del mundo, eleva los coches y exporta el resultado.

```text
python cine.py events mundos/puerto-del-sol
python cine.py event mundos/puerto-del-sol levitate -p producciones/vuelo-coches.json --at 1 --height 6 --video salidas/vuelo-coches.mp4
```

Si el plan no existe, event lo crea. Si ya existe, añade el evento sin borrar sus planos ni sus pistas. Para probar sin escritura añade --dry-run. Los cambios de un evento son independientes del mundo y se aplican a las entidades seleccionadas al crearlo. Con --video se conservan las cámaras del plan y se renderiza con el tamaño del perfil en CPU. Para encuadrar una acción específica usa shot. Para otro formato o calidad usa render por separado.

Para reproducir el corto de referencia con sus cinco planos, luces y ajustes de movimiento:

```text
python cine.py render mundos/puerto-del-sol -p producciones/anomalia.json --ss 2 -o salidas/anomalia.mp4
```

## Catálogo

| Receta | Qué hace | Ejemplo de opciones |
|---|---|---|
| blackout | Reduce la luz y cambia el cielo. Oculta entidades sun o con etiqueta sun al superar la mitad de intensidad. | --duration 0.4 --intensity 1 |
| levitate | Eleva cada raíz car con balanceo y giro deterministas. | --height 5 --tilt 12 --duration 3 |
| stampede | Dirige una huida radial de las raíces person desde su centro de grupo o un foco. | --origin fuente --distance 8 --duration 3 |
| storm | Gotas de lluvia tridimensionales alrededor de la cámara, luz fría, viento y relámpagos ocasionales. | --wind 5 --intensity 0.8 --no-lightning |
| anomaly | Combina los cuatro efectos genéricos para un mundo con coches y personas. El último paso empieza a los 6 s. | --seed 35 |
| puerto-nocturno | Receta local del corto, ajustada a los colores de las fachadas, faroles y vehículos de Puerto del Sol. | --seed 35 |

El catálogo de events informa los tipos disponibles, incompatibilidades y recetas locales inválidas. Con -p también muestra los eventos activos, sus fotogramas de inicio y una muestra de los IDs. En esta ciudad el Sol se representa mediante cielo e iluminación. No hay un disco solar en la base. Las recetas con relámpagos incluyen cambios breves de luminosidad. Para evitarlos usa --no-lightning al aplicar la receta.

## Flujo de trabajo sin coordenadas

```text
python cine.py event mundos/puerto-del-sol blackout -p producciones/fuga.json --at 1 --duration 0.5
python cine.py event mundos/puerto-del-sol stampede -p producciones/fuga.json --origin fuente --at 1.5 --distance 7
python cine.py event mundos/puerto-del-sol storm -p producciones/fuga.json --at 4 --no-lightning
python cine.py events mundos/puerto-del-sol -p producciones/fuga.json
python cine.py query mundos/puerto-del-sol -p producciones/fuga.json --id person-01 -f 60
python cine.py collisions mundos/puerto-del-sol -p producciones/fuga.json --id person-01 --frame 36 --until 110
python cine.py preview mundos/puerto-del-sol -p producciones/fuga.json -f 60 -o salidas/fuga.png
python cine.py save-event mundos/puerto-del-sol -p producciones/fuga.json --as evacuacion
```

Para repetir en otro plan usa `python cine.py event mundos/puerto-del-sol evacuacion -p producciones/otra.json`. El ejemplo anterior conserva el ID explícito fuente. Para hacerlo portable a un mundo que no tenga esa referencia omite --origin o cambia el foco. Para quitar un evento usa `python cine.py remove-event mundos/puerto-del-sol stampede -p producciones/fuga.json`. Se recuperan las trayectorias anteriores.

## Parámetros y decisiones

- --at indica segundos desde el inicio, por defecto 0. --duration indica segundos de transición o carrera. Al resolver el plan el inicio se redondea al cuadro más cercano. --hold hace que apagón, tormenta o levitación permanezcan activos los segundos indicados y vuelvan suavemente al estado original durante otra transición de igual duración. Sin hold se mantienen. La estampida termina con cada actor en su posición final.
- --kind sustituye el tipo original. --tag selecciona raíces con una etiqueta. --id puede repetirse para enumerar entidades raíz. Usa solo uno de estos mecanismos. Las recetas mixtas con varios movimientos se parametrizan por paso en el JSON.
- --height y --distance son metros, --tilt grados y --wind metros por segundo sobre el eje X. La altura es nominal y oscila hasta un 3,5 %. La distancia de huida es máxima. --intensity va de 0 a 1. --seed controla las variaciones sin depender del orden de renderizado.
- --name asigna un identificador a la instancia. Una segunda aplicación con el mismo nombre requiere --replace. Esto evita aplicar duplicados por reintento. Para modificar una receta aplicada vuelve a suministrar la configuración completa de reemplazo. Los nombres usan letras ASCII, números, guion, punto o guion bajo.
- El plan conserva los pasos y los IDs resueltos. Los objetos añadidos después no se incorporan automáticamente. Quita el evento antes de eliminar una creación referenciada. Cada actor admite un movimiento de evento por plan. Si dos eventos intentan moverlo se rechaza el conflicto. Divide los grupos o usa claves manuales.
- La levitación suma altura, giro e inclinación al clip y a las pistas existentes. Mantiene la visibilidad original. No todos los vehículos están dentro de la ciudad a la vez. La estampida toma la pose del comienzo, controla traslación y rumbo y mueve las articulaciones simples cuando existen. No se combinan sus desplazamientos con cambios de posición posteriores. Los efectos ambientales se componen en el orden del plan.
- query devuelve el entorno evaluado en el fotograma solicitado. audit, collisions, shot y fix usan las posiciones resultantes. La lluvia y los relámpagos son efectos visuales excluidos de las máscaras de visibilidad y del análisis de colisiones. Revisa un fotograma de color antes del máster.
- --video requiere un destino nuevo. No hace reparación automática de cámara. Para validar y reparar tomas dirigidas usa [Evaluación](EVALUACION.md). Si el plano apunta a coordenadas, identifica el sujeto con --id y limita el análisis al plano relevante mediante --shot.

## Crear una biblioteca compartida

Con save-event --as nombre la receta se guarda en la carpeta biblioteca/ del directorio actual. Usa nombres en minúsculas ASCII, dígitos, guion o guion bajo. Con -o ruta.json se crea una receta portátil en una ubicación elegida. Con --name se guarda una sola instancia sin su desplazamiento global. Por defecto se guardan todas con sus tiempos relativos al montaje. Se incluyen las semillas, los selectores y los parámetros, sin congelar los IDs derivados de tipos o etiquetas. Las listas explícitas de IDs y origin sí se conservan. No se guardan cámaras ni pistas externas a los eventos. Usa pack para distribuir la producción completa con el mundo y los GLB.

Para crear una combinación nueva sin editar el motor guarda el ejemplo como biblioteca/suspension.json y ejecuta `python cine.py event mundos/puerto-del-sol suspension -p producciones/otra-toma.json`.

```json
{
  "format": 1,
  "description": "Los bancos se elevan y regresan al suelo",
  "steps": [
    {"op":"blackout","duration":0.7,"intensity":0.6,"hold":6},
    {"op":"levitate","kind":"bench","delay":1,"duration":2,"height":4,"tilt":8,"hold":2}
  ]
}
```

Los pasos se describen con datos. No ejecutan scripts. Se admiten hasta 32 pasos por receta, 64 eventos por plan y 128 actores por estampida. delay es relativo al inicio del evento, en segundos. Un paso que empiece fuera del montaje se rechaza. Una transición que se extienda más allá del final produce un aviso. Pueden añadirse opciones lights para materiales nativos y groundColors para ocultar caras de sombra pintadas durante levitación. Véase biblioteca/puerto-nocturno.json. lights asocia kind y colores RGB8 de caras a un color emit y una fracción de activación. Solo se usa con blackout. No genera rebote de luz ni ilumina la geometría vecina.

La huida es coreografía procedural. Prueba nueve direcciones por actor frente a cajas de obstáculos iniciales en el plano XY. No resuelve terrenos irregulares, rutas complejas, tráfico ni separación dinámica entre personas. No simula gravedad ni meteorología física. La exportación sigue siendo silenciosa.

