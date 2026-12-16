# Producción vertical · 0.6

El perfil shorts es el predeterminado al crear un plan con new o event y al trabajar sin plan. El mundo y los archivos originales se conservan. Para comenzar desde la raíz del kit con un sujeto conocido ejecuta

```sh
python cine.py new mundos/puerto-del-sol -o producciones/plaza.json
python cine.py shot mundos/puerto-del-sol -p producciones/plaza.json --reset --id fuente --style orbit --angle 0 --elevation 60 --fill 0.60 --frames 120
python cine.py preview mundos/puerto-del-sol -p producciones/plaza.json -f 60 -o salidas/plaza.png
python cine.py see mundos/puerto-del-sol -p producciones/plaza.json -f 60 --id fuente
python cine.py render mundos/puerto-del-sol -p producciones/plaza.json -o salidas/plaza.mp4
```

El ejemplo exporta directamente. Para exigir una revisión automática usa fix --safe --video en lugar de render -o y lee status y activePlan. La fuente puede generar avisos de contacto con bancos y oclusión por la plaza. Si el plano apunta a coordenadas indica --id al revisar o selecciona un plano con sujeto. Para una copia vertical de un montaje existente y para exportar el ejemplo incluido usa

```sh
python cine.py new mundos/puerto-del-sol -p producciones/amanecer.json -o producciones/vuelo-vertical.json
python cine.py audit mundos/puerto-del-sol -p producciones/short.json --shot 2 --safe
python cine.py render mundos/puerto-del-sol -p producciones/short.json --ss 2 -o salidas/short.mp4
```

El plan guarda profile. Los planes anteriores sin ese campo conservan landscape. Para crear en horizontal usa new --profile landscape. Las copias con GLB comparten la carpeta de recursos y deben quedar junto al plan original. Las cámaras automáticas recalculan el encuadre con el aspecto activo. Las manuales mantienen su FOV horizontal, revisa los bordes y el espacio superior al adaptar un montaje.

El perfil shorts usa 360×640 en preview y 720×1280 en render, event --video y fix --video. Para más resolución usa render --size 1080x1920. MP4 H.264, píxel cuadrado, sin audio por defecto, FPS y duración del proyecto. --size y --aspect son ajustes para una sola ejecución. Mantén el mismo aspecto al medir y exportar.

En audit, compare y fix añade --safe para detectar UI_OVERLAP y buscar alternativas que protejan al sujeto en vertical. El margen orientativo reserva 8 % a la izquierda, 18 % a la derecha, 10 % arriba y 22 % abajo. Se evalúa la silueta aislada del sujeto dentro del cuadro. Revisa también los recortes con see. Los márgenes no garantizan la posición de la interfaz de cada dispositivo. Para incrustar subtítulos usa render --subtitles. La voz guía se activa por separado con --voice. Consulta [Narración](NARRACION.md).

