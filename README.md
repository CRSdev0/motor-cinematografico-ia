# Motor cinematográfico 0.13.2 · Plan Agente Libre

La versión 0.13.2 no cambia el formato de planes: hace autosuficiente el kit Windows con las ruedas de Python y los componentes nativos portables (FFmpeg, ffprobe y eSpeak NG). El motor busca primero esos ejecutables en `offline/` y después en `PATH`. La versión 0.13.1 completa el **Plan Agente Libre (PAL)**: añade salidas compactas `--brief`/`--fields`, audio pregrabado por frase, transiciones `wipe` y `crossfade` reflejadas también en `storyboard`, y filtros de biblioteca por etiquetas y dimensiones. La base 0.13.0 incorpora: `brief` y `status` para declarar intención y conocer límites; campos de honestidad en `audit`/`fix`/`compare`; `apply` atómico con `history`, `undo` y `diff`; `storyboard`; `draft` con direcciones divergentes; encuadre multi-sujeto con `--ensure`; `library` y `apply-template`; rótulos y llamadas ancladas (`overlay`); transiciones (`transition`); música y efectos (`audio`); primitivas de diagrama (`cylinder`, `tube`, `cone`, `plane`, `line`, `arrow`); y render incremental (`--reuse`, `--resume`) y multi-formato (`--formats`). [Guía del agente](GUIA-AGENTE.md) · [Plan Agente Libre](PLAN-AGENTE-LIBRE.md).

La versión 0.9.4 reproduce animaciones internas de GLB con skin y morph targets, con clips controlables por `edit --clip`, `--clip-start`, `--clip-speed`, `--clip-loop` y `--clip-frame`. Las partículas admiten colisiones analíticas en un plano horizontal con `collide`, `bounce` y `friction`, y el preset `debris` para escombros. La fractura automática de mallas no está incluida; se compone con fragmentos animados y escombros. [Animación GLB y colisiones 0.9.4](ANIMACION.md) · [Ejemplo animado](producciones/animacion.json) · [MP4](producciones/animacion.mp4).

La versión 0.9.3 añade conjuntos aislados (`sets`) para planos explicativos: un plano con `set` muestra solo su mini-escena y su ambiente, sin apartar la cámara ni crear un mundo auxiliar. `set` define cajas y entorno, `import --set` añade GLB, `shot --set` dirige el plano y `edit`, `emit`, `pack`, `audit` y `retime` conservan el conjunto. [Mini-escenas y diagramas 0.9.3](CONJUNTOS.md) · [Ejemplo del interior de un cable](producciones/cable.json) · [MP4](producciones/cable.mp4).

La versión 0.9.2 hace que see, audit, compare y fix contabilicen transparencias y partículas con su alfa real. La visibilidad se pondera por capa, los emisores aparecen como `particles:<emisor>` y la bruma, las entidades semitransparentes y las partículas comparten una cola ordenada de atrás hacia delante. [Percepción y evaluación](PERCEPCION.md).

[Montaje por bloques 0.9.1](MONTAJE.md)

[Narración y subtítulos 0.9.0](NARRACION.md)

[Biblioteca de recetas 0.8.2](BIBLIOTECA.md) | `python cine.py recipes`

[Reacciones programables 0.8.1](REGLAS.md) · [Ejemplo vertical](producciones/reaccion.json)

[Emisores de partículas 0.8.0](PARTICULAS.md) · [Ejemplo vertical](producciones/luciernagas.json)

[Luz, atmósfera, cámaras y tiempo 0.7.2](CONTROLES.md) · [Ejemplo vertical](producciones/aurora.json)

[Crear, combinar y compartir materiales propios](MATERIALES.md) · [Ejemplo con GLB](producciones/prisma.json)

[Edición en grupo, materiales y animación 0.7](EDICION.md) · [Plan de ejemplo](producciones/oro.json)

[Vídeos verticales 9:16 para TikTok y Shorts](SHORTS.md) · [Ejemplo editable](producciones/short.json)

[Percepción con transparencias y partículas 0.9.2](PERCEPCION.md) · `python cine.py see mundos/puerto-del-sol -f 120 --kind car tree fountain`

[Empezar aquí](START_HERE.md) · [Guía por tareas](GUIA-AGENTE.md) · [Contrato de los datos](FORMATO.md) · [Kit ligero](entregas/kit-agente-0.13.2.zip) · [Kit Windows x64 CPython 3.13 offline](entregas/kit-agente-0.13.2-win64-py313.zip)

[Guía de acontecimientos 0.4](EVENTOS.md) · [Anomalía, MP4](producciones/anomalia.mp4) · [Plan editable](producciones/anomalia.json) · [Receta reutilizable](biblioteca/puerto-nocturno.json) · [Mundo y producción](entregas/anomalia.zip)

La demostración de cinco planos dura 12 segundos e incluye un relámpago. El plan combina una receta de cuatro acciones con una trayectoria adicional para separar dos coches y cámaras específicas. Se procesaron los 288 cuadros a 24 FPS en 16,35 s de renderizado y codificación, 17,60 s incluyendo carga y verificación del exportador, con dos procesadores lógicos del Ryzen y TinyDisplay. Salida 1280 × 720 con --ss 2. El perfil no reproduce la frecuencia del Xeon. No se midió la RAM de esta versión.

[Revisión automática](EVALUACION.md) · [Comparación antes y después](producciones/comparacion-03.mp4) · [Informe completo](producciones/ajuste.qa.json)

La versión 0.3 incorpora audit, compare, collisions y fix. El ensayo de dos cámaras defectuosas conservó los 84 fotogramas y redujo de 52 a cero los cuadros con incidencias de cámara o presentación bajo los umbrales predeterminados. La referencia se midió a 192 × 108 y se volvió a comprobar a 384 × 216. El montaje y los modelos originales siguen disponibles.

[Importación y dirección de cámaras](DIRECCION.md) · [Amanecer horizontal](producciones/amanecer.mp4) · [Vertical](producciones/amanecer-vertical.mp4) · [Plan y recursos](entregas/amanecer.zip)

La versión 0.2 añade import, find, place, edit, clone, delete y shot. El ejemplo utiliza un GLB original de dos mallas y siete materiales, 192 cuadros a 24 FPS. El montaje se ejecutó en TinyDisplay con --ss 2 sobre dos procesadores lógicos del Ryzen. El renderizado con codificación tardó 10,91 s a 1280 × 720 y 9,35 s a 720 × 1280 en una ejecución por tamaño. Las cifras históricas de abajo corresponden al motor 0.1.

El punto de entrada es cine.py. El código de motor/ no conoce los nombres ni la geometría de ningún mundo. mundos/puerto-del-sol/ es la primera publicación. El generador de autor está en herramientas/publicar_puerto.py y solo es necesario para volver a publicar la ciudad. Volver a publicar puede cambiar el hash e invalidar planes antiguos. Los scripts puerto.py y medir.py de la raíz son la prueba histórica y no se distribuyen en el kit.

| Producción | Plan | Resultado verificado en CPU |
|---|---|---|
| [Recorrido](producciones/recorrido.mp4) | [Tres planos](producciones/recorrido.json) | 288 cuadros a 24 FPS, 14,08 s de dibujo y codificación |
| [Suspensión](producciones/suspension.mp4) | [Dos planos](producciones/suspension.json) | 144 cuadros a 24 FPS, 7,39 s de dibujo y codificación |

Medición de una ejecución por plan con dos procesadores lógicos del Ryzen 5 7500F, resolución final de 1280 × 720 con --ss 2. No es una medición en el Xeon. No se midió el pico de memoria en esta versión. Los informes históricos de la raíz corresponden al prototipo anterior.

Para verificar usa `python -m unittest discover -s pruebas -v`. Para crear los ZIP de la versión usa `python herramientas/empaquetar.py` y para probar la entrega Windows en otra carpeta usa `python herramientas/verificar_entrega.py`. Esta última requiere CPython 3.13 x64 y pip; no necesita FFmpeg, ffprobe ni eSpeak NG en `PATH`, porque usa los componentes incluidos en `offline/`. La prueba instala las ruedas locales temporalmente y ejecuta la CLI con los paquetes globales de Python desactivados y `PATH` vacío para comprobar que el motor encuentra los componentes del kit. El visor de escritorio se debe validar manualmente. La portabilidad técnica es distinta de una evaluación ciega con agentes nuevos, aún pendiente.

