# Motor 0.2 · Del GLB a un plano dirigido

Usa Python desde la carpeta de cine.py. Para instalar las dependencias consulta START_HERE.md. La guía trabaja sobre un plan nuevo, sin cambiar el ejemplo publicado. Cada comando de edición escribe en el plan indicado. Añade `--dry-run` para obtener el resultado sin guardar. Para bifurcar el montaje copia el JSON dentro de la misma carpeta. Para trasladarlo usa pack.

## 1. Buscar apoyo e importar

```text
python cine.py inspect mundos/puerto-del-sol
python cine.py new mundos/puerto-del-sol -o producciones/vuelo.json
python cine.py import mundos/puerto-del-sol -p producciones/vuelo.json --file modelos/globo.glb --id viajero --height 2.4 --on auto --near fuente --until 12 --dry-run
python cine.py import mundos/puerto-del-sol -p producciones/vuelo.json --file modelos/globo.glb --id viajero --height 2.4 --on auto --near fuente --until 12
python cine.py query mundos/puerto-del-sol -p producciones/vuelo.json --id viajero
```

El importador mide el modelo después de convertir Y arriba a Z arriba. Usa metros. Centra el pivote en la cara inferior de su caja de límites. `--height` ajusta la altura con escala uniforme. También acepta `--scale` o el tamaño original. Las dimensiones de model.dimensions corresponden al original. query devuelve la altura final y el centro en el mundo.

Elige una de estas formas de colocación.

- `--on auto` recorre entidades con surfaceZ explícito. Si se indica `--near ID`, prioriza el pivote más próximo a esa referencia. Sin referencia busca cerca del centro de cada apoyo.
- `--on plaza` restringe el apoyo. También se acepta el ID de un objeto box, cuya cara superior es un rectángulo de apoyo.
- `--at X Y Z` coloca directamente sin buscar ni verificar colisión.

Para reconsiderar la colocación antes de animar, prueba lo siguiente. find solo consulta. place repite la búsqueda y aplica el candidato indicado. Los índices comienzan en 1.

```text
python cine.py find mundos/puerto-del-sol -p producciones/vuelo.json --id viajero --on plaza --near fuente --limit 4 --until 12
python cine.py place mundos/puerto-del-sol -p producciones/vuelo.json --id viajero --on plaza --near fuente --pick 2 --until 12 --dry-run
```

La retícula predeterminada tiene paso de 0,25 m y margen de 0,12 m. Ajusta `--step` y `--margin`. La respuesta incluye cuántas posiciones se comprobaron, cuántas pasaron y qué obstáculos eliminaron más candidatos. Los recuentos rejectedBy atribuyen cada descarte al primer obstáculo que lo invalida. Si falla, reduce el modelo, prueba otro apoyo o disminuye el paso. No reduzcas automáticamente el margen si el sujeto va a moverse.

El intervalo `--frame 0 --until 12` incluye ambos extremos. Si se omite until se comprueba un solo cuadro. Límite de 600 cuadros y 30.000 posiciones por superficie. Se usan cajas conservadoras alineadas a los ejes del mundo, con la orientación del modelo aplicada. Las mallas agregadas de la base que envuelven toda la zona se separan por componentes conectados cuando procede. La prueba asume un rectángulo horizontal continuo y considera las entidades habilitadas. No detecta agujeros, pendiente, material del suelo, animación interna de extremidades ni contactos entre cuadros. No garantiza que una trayectoria posterior sea válida. El objeto a colocar debe ser una raíz de pose fija. place sustituye pos y quita offset del objeto.

## 2. Dirigir y animar

```text
python cine.py edit mundos/puerto-del-sol -p producciones/vuelo.json --id viajero --key 12 --lift 0
python cine.py edit mundos/puerto-del-sol -p producciones/vuelo.json --id viajero --key 95 --lift 8 --heading 95 --height 4
python cine.py shot mundos/puerto-del-sol -p producciones/vuelo.json --id viajero --reset --frames 96 --style follow --elevation 22
python cine.py shot mundos/puerto-del-sol -p producciones/vuelo.json --id viajero --start 48 --style orbit --arc 65
python cine.py check mundos/puerto-del-sol -p producciones/vuelo.json --obstacles building person tree lamp car fountain
python cine.py preview mundos/puerto-del-sol -p producciones/vuelo.json --frame 65 -o salidas/encuadre.png
python cine.py render mundos/puerto-del-sol -p producciones/vuelo.json --size 1280x720 --ss 2 -o salidas/vuelo.mp4
python cine.py pack mundos/puerto-del-sol -p producciones/vuelo.json -o salidas/vuelo.zip
```

### Edición por ID

| Operación | Efecto |
|---|---|
| edit --at X Y Z | Reemplaza la posición local de la entidad, antes de offset. |
| edit --offset X Y Z o --lift M | Sustituye el desplazamiento relativo. lift equivale a offset 0 0 M. |
| edit --heading H --pitch P --roll R | Orientación en grados con el orden de Panda3D, ejes Z, X, Y. |
| edit --face torre | Calcula un giro horizontal del frente local −Y hacia el centro de la torre en el cuadro elegido. Si el modelo mira en otra dirección ajusta heading. |
| edit --scale K o --height M | Multiplicador uniforme o altura en metros de la caja rotada. height y face actúan sobre raíces. |
| edit --tint R G B | Multiplica el color con canales entre 0 y 1. |
| edit --no-visible o --visible | Oculta o muestra el objeto. |
| clone --id viajero --as segundo | Crea una instancia independiente con la pose del cuadro 0. No copia pistas, hijos ni clips. Comparten el mismo archivo GLB. |
| delete --id segundo | Quita una creación del plan o desactiva una entidad de la base. Corrige antes cualquier referencia de cámara que quede sin destino. |

Todas las acciones de la tabla requieren mundo y -p. edit necesita --id. Con `--key N` se inserta o sustituye una clave. Si la primera está después del cuadro cero, se conserva el valor inicial en cero. Sin key se sustituye la pista completa de cada propiedad indicada. Los ángulos interpolan numéricamente, así que se puede pasar de 0 a 360 para una vuelta. La copia física en assets se conserva incluso después de delete porque podría estar compartida con otro plan.

### Cámaras

| Estilo de shot | Comportamiento |
|---|---|
| wide | Plano general, sujeto y entorno. |
| follow | Sigue el centro del sujeto y mantiene el encuadre mientras cambia de tamaño. |
| orbit | Desplaza el ojo alrededor del objetivo, 80° por defecto. |
| dolly | Se acerca progresivamente hasta la distancia de encuadre. |
| high / low | Picado o contrapicado. Verifica que la cámara no quede bajo el suelo. |
| close | Acercamiento que permite recortar el sujeto. |

Cada plano usa un objetivo por ID. `--reset` reemplaza el montaje, `--start` añade o sustituye el corte de ese cuadro y `--frames` fija la duración total en cuadros. Las tomas terminan en el siguiente corte. `--angle` controla el azimut inicial (0 desde −Y, 90 desde +X). `--arc` suma un desplazamiento angular, `--elevation` fija la altura angular, `--fill` limita la fracción de pantalla ocupada por la caja proyectada y `--fov` fija la apertura horizontal. Valores de fill superiores a 1 permiten recortes.

Si omites angle, el director compara hasta ocho azimuts comenzando por 0 y acepta el primero sin obstáculos detectados en el segmento central. Con todos bloqueados elige el de menos muestras bloqueadas y lo informa. Evalúa hasta 240 cuadros por plano. Se puede indicar `--obstacles building tree` para elegir tipos. Usa check con los obstáculos de interés sobre el montaje completo. La proyección se recalcula en cada cuadro para el aspecto real de salida. Para dirigir y evaluar una versión vertical usa `--aspect 9:16` en shot y check, y `--size 720x1280` en render. El ángulo de inicio se guarda y no se vuelve a buscar al renderizar.

## 3. Compatibilidad e intercambio

El perfil admite GLB 2.0 de hasta 64 MiB con escena, mallas, skins, morph targets, un buffer BIN integrado, color base y texturas PNG/JPEG embebidas en vistas de buffer. TinyDisplay representa materiales simplificados y no reproduce fielmente la iluminación PBR. Las extensiones requeridas admitidas se limitan a KHR_materials_unlit; reexporta activos comprimidos como geometría convencional. Las animaciones internas de esqueleto y morph se cargan y controlan con `edit --clip`, `--clip-speed`, `--clip-start`, `--clip-loop` y `--clip-frame`; el importador informa el catálogo `model.clips` y la cantidad de skins y morphs. Las pistas TRS de nodos rígidos sin skin no las carga panda3d-gltf 1.3.0. El movimiento de la entidad completa sigue controlándose con `edit`. Consulta [Animación GLB y colisiones](ANIMACION.md). Usa modelos de procedencia confiable. El cargador nativo no se ejecuta en una caja de seguridad.

El motor copia una vez el GLB a `assets/<sha256>.glb` junto al JSON y valida su contenido al abrir. Con pack se envían mundo, plan y recursos referenciados, sin el motor ni el vídeo. Tras extraer, ejecuta desde la raíz del motor `python cine.py check ruta/world -p ruta/plan.json`. Para una entrega integral utiliza el kit 0.2. Para ver directamente el ejemplo de ocho segundos usa `python cine.py view mundos/puerto-del-sol -p producciones/amanecer.json`.
