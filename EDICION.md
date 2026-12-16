# Edición para agentes · 0.7

[Crear, combinar y compartir materiales propios](MATERIALES.md) · [Ejemplo con GLB](producciones/prisma.json)

Consulta inspect para descubrir tipos, etiquetas y opciones. Usa query --tag para ver los IDs. Para cambiar una ciudad entera desde la raíz del kit, ejecuta los comandos en orden.

```sh
python cine.py new mundos/puerto-del-sol -o producciones/cambio.json
python cine.py edit mundos/puerto-del-sol -p producciones/cambio.json --kind building --material gold --key 48 --dry-run
python cine.py edit mundos/puerto-del-sol -p producciones/cambio.json --kind building --material gold --key 48
python cine.py edit mundos/puerto-del-sol -p producciones/cambio.json --id torre --scale 1 1 0.25 --key 90 --ease in
python cine.py edit mundos/puerto-del-sol -p producciones/cambio.json --id car-01 car-02 --alpha 0 --key 72 --ease smooth
python cine.py edit mundos/puerto-del-sol -p producciones/cambio.json --tag landmark --emissive
python cine.py query mundos/puerto-del-sol -p producciones/cambio.json --id torre -f 60
python cine.py preview mundos/puerto-del-sol -p producciones/cambio.json -f 60 -o salidas/cambio.png
```

Elige un selector por orden. edit valida toda la selección antes de escribir. count indica el total y ids muestra hasta 20. --dry-run deja intacto el archivo. Sin --key se reemplaza la pista entera. Al insertar la primera clave posterior a cero se agrega el valor inicial en cero. Para retrasar el comienzo de una interpolación fija también una clave de partida.

| Objetivo | Opción |
|---|---|
| Expandir solo en horizontal | --scale 2 2 1 |
| Acelerar hacia el suelo | --lift -8 --key 48 --ease in |
| Frenar al llegar | --ease out |
| Suavizar ambos extremos | --ease smooth |
| Disipar | --alpha 0 --key 72 |
| Ignorar la luz ambiental | --emissive o --no-emissive |
| Cambiar paleta | --material gold, ice, stone, rust, lava u original |

## Armar objetos sin scripts

Las coordenadas de los hijos son locales. Este ejemplo toma el plan anterior y monta un GLB sobre una copia de un coche.

```sh
python cine.py clone mundos/puerto-del-sol -p producciones/cambio.json --id car-01 --as carroza --at 5 0 0.3
python cine.py import mundos/puerto-del-sol -p producciones/cambio.json --file modelos/globo.glb --id farol --tags fiesta --parent carroza --at 0 0 2 --height 2 --emissive
python cine.py edit mundos/puerto-del-sol -p producciones/cambio.json --id carroza --heading 90 --key 48 --ease smooth
python cine.py query mundos/puerto-del-sol -p producciones/cambio.json --id farol -f 48
```

import, clone y edit aceptan --parent para objetos creados. En edit usa --parent - para desvincular. Se conservan las coordenadas locales, por lo que puede cambiar la posición mundial. El padre transmite transformación, visibilidad, alpha y tinte. Un padre puede ser una entidad del mundo. Para cambiar el padre de una entidad base trabaja sobre un clon. Evita ciclos. Los hijos requieren --at al importar. find y place operan sobre la raíz y calculan el espacio de su propia malla, sin el volumen adicional de los hijos.

## JSON y diagnóstico

En create, cajas, copias y GLB aceptan parent, tags, scale, material, emissive y alpha constantes. Para animar usa changes. Ejemplo de contenido de changes

```json
{
  "torre": {
    "scale": {"keys": [[0,1],[24,[1,1,0.3]]], "ease":"in"},
    "material": {"keys": [[0,"original"],[12,"gold"]]}
  }
}
```

- scale admite un número o tres factores locales no negativos. Un eje en cero oculta el objeto. Usa 0.01 para una lámina. query devuelve center y height globales. Si una jerarquía induce cizalla, usa matrix para transformar puntos locales y suma pos.
- ease rige todos los segmentos de la pista. linear es el valor predeterminado. in y out son cuadráticas, smooth usa una curva cúbica y step conserva el valor hasta la siguiente clave. Los booleanos y materiales cambian por escalón.
- Los materiales estilizados conservan contraste según luminancia y respetan la luz global. En GLB se transforma el color difuso y se mantienen las texturas y los colores de vértice como multiplicadores. No hay reflejos físicos. emissive evita el oscurecimiento ambiental sin iluminar objetos cercanos. También se reconoce la etiqueta emissive.
- alpha va de 0 a 1. TinyDisplay mezcla por superficie, de modo que las capas superpuestas pueden oscurecer o mostrar caras interiores. Con alpha cero se excluye la entidad de las máscaras y los contactos. Con alpha intermedio, see, audit, compare y fix ponderan la oclusión por el alfa real de cada capa. Confirma el resultado con preview.
- En GLB con skins, morphs o animaciones internas, `edit --clip NOMBRE` activa un clip y `--clip-start`, `--clip-speed`, `--clip-loop`, `--clip-frame` controlan su reloj. Usa `--clip rest` para volver a la pose de reposo. Consulta [ANIMACION.md](ANIMACION.md).
- Para probar el ejemplo incluido, ejecuta `python cine.py render mundos/puerto-del-sol -p producciones/oro.json --ss 2 -o salidas/oro.mp4`.

