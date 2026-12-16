# Percepción de cámara · 0.9.2

Desde la raíz del kit, con Panda3D instalado, usa el mismo plan, fotograma y aspecto que para preview. Sin plan se utiliza la cámara original del mundo.

```sh
python cine.py see mundos/puerto-del-sol -f 120
python cine.py see mundos/puerto-del-sol -f 120 --static --min-pixels 32 --details
python cine.py see mundos/puerto-del-sol -f 120 --kind car tree fountain
python cine.py see mundos/puerto-del-sol -f 120 --id fuente car-06 tree-04 --resolution 640
python cine.py see mundos/puerto-del-sol -p producciones/amanecer.json --aspect 9:16 -f 35 --details
```

- Empieza por counts. Por tipo, seen suma complete, partial y unknown. Se cuenta cada ID con al menos un píxel. Ajusta --min-pixels para descartar motas. Usa --details para obtener todas las filas ordenadas de mayor a menor superficie visible.
- --kind devuelve los objetos visibles de los tipos indicados. --id incluye objetivos ausentes y no admite filtros. --static excluye entidades con clip, curvas, acciones de actor o antepasados animados, aunque estén quietas en ese instante. Los vehículos y peatones siguen tapando el fondo.
- En objects, pixels cuenta muestras visibles ponderadas por la opacidad de lo que se interpone, inFramePixels la silueta aislada dentro del cuadro y silhouettePixels la silueta aislada extendida fuera del cuadro. visible, cropped y occluded son las tres fracciones de esa última y suman 1 salvo redondeo. blockers identifica hasta cuatro oclusores delanteros con sus píxeles perdidos: las entidades usan su ID y las partículas usan `particles:<emisor>`. Un cristal al 50 % resta menos que un muro opaco. Cada hijo cuenta por separado, incluidas las gotas de la fuente.
- Exige status igual a complete y un mínimo de pixels para asegurar que un objeto entero tiene un tamaño útil. Para una tolerancia, comprueba que visible sea numérico y supere tu umbral. Si predomina cropped abre el plano. Si predomina occluded cambia el ángulo y repite see. audit mide la visibilidad dentro del cuadro y sigue usando su propio criterio de recorte.
- hidden indica desactivación, outside queda fuera de cámara y occluded queda totalmente tapado en el cuadro. Un valor null significa que falta una medida fiable. depthLimit indica que la caja alcanza un plano de profundidad, tileLimit que excedería nueve cuadros contiguos, noSamples que falta proyección medible y boundsMismatch que las muestras contradicen la caja.
- TinyDisplay calcula las máscaras en CPU con profundidad. Una pasada de identificadores opacos mide la silueta y los oclusores sólidos; después, una pasada de oclusión dibuja al sujeto en blanco y cada transparencia o emisor activo en negro con su alfa real para obtener la visibilidad ponderada y atribuir la pérdida a cada capa. Cuando hay transparencias o emisores, la respuesta incluye `maskMode: "alpha"`; con emisores añade `particlesIncluded: true`. La resolución predeterminada es 320×180 en horizontal. Confirma encuadres finales a 640 y con preview. Los porcentajes dependen del muestreo, especialmente para objetos pequeños. Se ignoran iluminación, bruma, cielo decorativo y lluvia superpuesta. No mide legibilidad artística ni garantiza otros fotogramas.
