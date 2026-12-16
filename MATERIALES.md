# Materiales propios · 0.7.1

Las definiciones viven en el plan. No requieren plugins, shaders ni scripts. Empieza con una paleta de cualquier longitud o escribe las operaciones como JSON. Desde la raíz del kit ejecuta

```sh
python cine.py new mundos/puerto-del-sol -o producciones/color.json
python cine.py material mundos/puerto-del-sol -p producciones/color.json --name coral --colors 240A31 C72C58 FFECA1
python cine.py edit mundos/puerto-del-sol -p producciones/color.json --kind building --material coral --key 24
python cine.py preview mundos/puerto-del-sol -p producciones/color.json -f 60 -o salidas/coral.png
python cine.py materials mundos/puerto-del-sol -p producciones/color.json --name coral --export biblioteca/materiales/coral.json
```

- material crea una definición. --dry-run valida y muestra cinco muestras RGB de negro a blanco, antes de textura, tinte e iluminación. --replace sustituye la definición completa del nombre para todas sus instancias. Los nombres integrados están reservados.
- materials lista builtin, custom y library. Usa --name para obtener la receta propia y --export para guardarla en un archivo nuevo.
- Para reutilizarla en otro plan usa material con --name libre --library coral o --name libre --file ruta.json. Se incrusta una copia independiente. pack conserva las recetas y los GLB. No hace falta entregar la biblioteca.
- Asigna nombres con edit --id, --kind o --tag y con import --material. Usa original para restaurar el material fuente. Los cambios de nombre por --key son instantáneos. Anima tint y alpha para transiciones continuas.
- Para repetir el ejemplo de ciudad y globo usa `python cine.py render mundos/puerto-del-sol -p producciones/prisma.json --ss 2 -o salidas/prisma.mp4`.

## Receta JSON

Se puede escribir directamente como valor de un nombre dentro de materials en el plan o como archivo para --file. No hay que indicar un material base.

```json
{
  "layers": [
    {"contrast": 1.2, "gamma": 1.1, "ramp": ["0B1821","167369","F8FADE"]},
    {"match":"DA5040","tolerance":0.18,"ramp":["FCBF66"],"mix":0.8}
  ],
  "emissive": false,
  "alpha": 0.92
}
```

Cada campo es opcional. Las capas se ejecutan en orden sobre RGB normalizado. Dentro de una capa se sigue este orden.

1. match selecciona por color original, con diferencia máxima por canal tolerance de 0 a 1. Usa seis cifras hexadecimales para cada color.
2. matrix transforma RGB con nueve coeficientes por filas. multiply y add son vectores RGB de tres números.
3. contrast ajusta alrededor de 0,5. Se limita a 0..1 y gamma aplica el exponente 1/gamma.
4. ramp interpola los colores indicados por luminancia. Un solo color da un acabado plano. mix mezcla la salida con la entrada de la capa, de 0 a 1.

alpha multiplica la opacidad del objeto. emissive ignora la luz ambiental si vale true. Una pista explícita de emissive en changes tiene prioridad. Ambos se pueden indicar también en material con --alpha y --emissive.

## Crear texturas repetibles

La receta biblioteca/materiales/mosaico.json muestra una baldosa de píxeles. tile.rows es una cuadrícula rectangular de colores hexadecimales. Cada dimensión debe ser potencia de dos entre 1 y 256. tile.size controla el período en unidades locales y tile.plane el plano de proyección xy, xz o yz. El patrón sigue a la malla. Las caras de canto pueden mostrar franjas. La textura multiplica el color. Usa una capa con ramp de un solo blanco para conservar sus colores.

Las operaciones se calculan al cargar, por cara nativa o por color difuso de material GLB. En GLB, los colores de vértice y la textura original modulan el resultado. Una baldosa sustituye la textura predeterminada en la variante. No hay sombreado físico, reflejos reales ni ejecución de código arbitrario. Las máscaras de visibilidad ponderan las superficies semitransparentes por su alfa real, igual que las partículas. En el render, las superficies semitransparentes comparten la cola ordenada de atrás hacia delante con partículas y bruma; mezclar por superficie aún puede oscurecer caras interiores o mostrar artefactos en cruces complejos.
