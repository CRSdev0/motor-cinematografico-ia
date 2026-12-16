# Revisión autónoma · Motor 0.3

## Una orden para entregar

Con el kit extraído, después de instalar las dependencias indicadas en START_HERE.md, ejecuta desde la carpeta de cine.py lo siguiente.

```text
python cine.py fix mundos/puerto-del-sol -p producciones/ensayo.json --video salidas/corregido.mp4 --report salidas/revision.json
```

El ensayo trae dos tomas defectuosas de un globo. El resultado esperado es `status=pass`, `changed=[0,1]` y un MP4 de 84 cuadros. El director deduce el sujeto de cada toma. Para tu película cambia la ruta del mundo y del plan. Si un plano apunta a coordenadas, indica `--id` con el ID que debe verse. Esta opción sustituye el objetivo de evaluación en todas las tomas seleccionadas. En una reparación pasa a ser el centro de seguimiento.

### Cómo decidir leyendo solo la respuesta JSON

1. Si `ok=false`, corrige el error indicado. No uses un archivo de una ejecución anterior.
2. Si `status=pass`, usa `activePlan` de fix. Si ya cumplía las metas se conserva el plan original. Si hubo cambios, activePlan apunta a una copia junto al original, con las mismas referencias de recursos. Con --video se exporta después de pasar la revisión.
3. Si `status=review`, examina únicamente `remaining`, `shots[].intervals`, `action` y `worstFrame`. Puede haber una copia con correcciones parciales. No se exporta el MP4 automático. Para examinar un problema puntual usa audit -f o preview con activePlan. No repitas fix a ciegas con idénticos parámetros.
4. El código de salida 0 significa que la herramienta se ejecutó. Para decidir si la imagen pasa, comprueba status. El informe completo queda en disco si pides --report. Usa destinos nuevos para vídeo e informe.

## Herramientas

| Necesidad | Comando de ejemplo |
|---|---|
| Medir una entidad concreta durante un cuadro | `python cine.py audit mundos/puerto-del-sol -p producciones/ensayo.json --id globo -f 43` |
| Evaluar todos los planos sin cambiarlos | `python cine.py audit mundos/puerto-del-sol -p producciones/amanecer.json` |
| Comparar hasta tres finalistas de una toma | `python cine.py compare mundos/puerto-del-sol -p producciones/ensayo.json --shot 1` |
| Reparar una toma sin exportar | `python cine.py fix mundos/puerto-del-sol -p producciones/ensayo.json --shot 1` |
| Buscar contactos del globo en un intervalo | `python cine.py collisions mundos/puerto-del-sol -p producciones/amanecer.json --id globo -f 0 --until 95` |
| Comprobar una versión vertical | `python cine.py audit mundos/puerto-del-sol -p producciones/amanecer.json --aspect 9:16 --resolution 384` |

Los índices comienzan en cero. Los intervalos incluyen ambos extremos. Sin --id, collisions compara pares donde al menos una entidad está animada, editada, creada o depende de otra que lo está. Con --id también incluye obstáculos estáticos frente a ese sujeto. Devuelve hasta diez intervalos y guarda todos al usar --report. Para medir choques de cámara usa audit. El comando check de versiones anteriores sigue disponible como prueba geométrica rápida.

## Interpretación y recuperación

| Código | Significado y siguiente acción |
|---|---|
| OCCLUDED | La fracción visible cae por debajo de --min-visible, por defecto 0,90. Revisa occluders y deja a fix buscar otro ángulo. |
| LOW_COVERAGE | El sujeto visible ocupa menos de --min-area, por defecto 0,01 del fotograma. Acerca la cámara o usa un objetivo más grande. |
| CROPPED | La silueta aislada toca un borde. Es una alerta de posible recorte. Usa --allow-crop solo cuando sea intencional. El estilo close lo permite por defecto y --no-allow-crop lo desactiva. |
| OUT_OF_FRAME | La caja del sujeto queda totalmente fuera de un plano del volumen de cámara. Reencuadra hacia el sujeto. |
| NO_PROJECTION | No hay píxeles aislados aunque la caja no esté totalmente fuera. Prueba mayor resolución o comprueba la geometría. |
| HIDDEN | El sujeto o un ancestro está oculto o a escala cero. Revisa las pistas antes de cambiar la cámara. |
| CAMERA_CONTACT | El volumen de protección de la cámara se superpone con un obstáculo. Usa fix o modifica la elevación. |
| SUBJECT_CONTACT | Posible colisión del sujeto. Revisa su colocación y trayectoria. El motor no mueve los actores para hacer pasar una prueba de cámara. |

El valor --radius define el semilado en metros de la caja de cámara, por defecto 0,20. --ignore ID es repetible y solo excluye entidades de los contactos. No hace transparentes los obstáculos. Para una toma intencionalmente ocluida, ajusta el umbral en una evaluación de esa toma y conserva ese criterio en el informe. Los umbrales no se añaden al mundo.

## Métricas y alcance

TinyDisplay representa cada entidad mediante un color plano único y profundidad. Por cuadro se dibujan la escena completa y el sujeto aislado. La medida se refiere al ID exacto con sus partes internas. Los hijos que tengan ID propio cuentan como entidades distintas. Se admiten 4095 IDs. No se guardan imágenes de las máscaras ni se envían al agente.

- visible es la fracción de píxeles de la silueta aislada dentro del encuadre que se ven en la escena. Un sujeto detrás de un muro puede dar 0. Sin proyección se devuelve null.
- area divide los píxeles visibles por el total del cuadro. El informe expone minVisibility sobre los cuadros medibles y minScreenArea sobre todos. Consulta siempre issues, incluso con visibilidad 1.
- bounds son izquierda, arriba, derecha y abajo de la silueta aislada en coordenadas normalizadas desde la esquina superior izquierda. minMargin es la menor distancia normalizada al borde. Un sujeto parcialmente recortado puede tener visible igual a 1.
- blockers contiene los cuatro oclusores con más píxeles por cuadro. occluders agrega esos conteos por toma. contacts cuenta incidencias de contactos, no píxeles.
- failedFrames cuenta cuadros con errores de cámara o de presentación, sin duplicar coincidencias. Los avisos SUBJECT_CONTACT se contabilizan aparte y mantienen status en review. Cada toma resume los primeros seis intervalos. El informe incluye todos los cuadros analizados y alternativas comprobadas.

La resolución de análisis por defecto es 108 × 192 en shorts y 192 × 108 en landscape. --resolution ajusta el lado largo entre 96 y 640, conservando el aspecto entero. Las transparencias y los emisores de partículas se contabilizan con su alfa real: visible es la fracción ponderada del sujeto y blockers incluye entidades y claves `particles:<emisor>`. Cuando hay transparencias o partículas, la respuesta añade `maskMode: "alpha"`; con emisores añade `particlesIncluded: true`. La bruma, el cielo decorativo, la lluvia, el pelo, los reflejos, las sombras y los detalles subpíxel pueden exigir revisión visual. La medida no es una valoración artística.

Los contactos usan cajas mundiales aproximadas. Para parte de la geometría nativa se separan componentes o bandas de altura. Se comprueban penetraciones y se interpolan límites entre cuadros consecutivos. Un cruce se atribuye al cuadro de llegada. No se barre el salto de cámara entre cortes. Se excluyen pares ancestro-descendiente. Rotaciones rápidas, formas huecas, articulaciones y trayectorias curvas pueden generar falsos positivos o negativos. Una consulta de un solo cuadro mide ese instante.

`audit`, `fix` y `compare` separan lo técnico de lo creativo: añaden `scope: "technical-only"`, `unmeasured` (ritmo, claridad, estética, emoción), `creativeReview: "pending"`, `briefCoverage` y `defaultsUsed`. `status` resume todo en una llamada. `--ensure ID...` exige que otros sujetos cumplan visibilidad, área y recorte; `fix` los incluye en el encuadre y etiqueta sus alternativas con compromisos (`label`, `tradeoff`). Consulta [GUIA-AGENTE.md](GUIA-AGENTE.md).

## Política de corrección

audit mide cada cuadro solicitado. compare prueba la toma original y hasta diez alternativas que cambian azimut, elevación y tamaño del sujeto. Usa nueve muestras uniformes cuando es posible y añade el peor cuadro y el inicio de cada problema. Prioriza menos contactos de cámara, después menos cuadros con fallos y por último una puntuación técnica de 0 a 100. Esta última pondera el peor cuadro al 55 % y el promedio al 45 %. Las métricas de bestSampled solo describen las muestras.

fix conserva las tomas sanas. Revisa todos los cuadros de hasta tres finalistas por toma problemática y solo cambia la cámara si mejora y desaparecen sus fallos. Mantiene duración, cortes y animaciones. Una cámara manual defectuosa puede convertirse en seguimiento automático. Si no encuentra solución conserva la toma y deja constancia de ello. La cámara de un plano corregido queda en selected. Las alternativas y el detalle están en --report.

El perfil shorts ya es vertical. --video codifica H.264 sin audio con lado largo de hasta 1280 píxeles y verifica la lectura de los cuadros con ffprobe. Evalúa el montaje entero, no admite --shot. Con --shot revisa el alcance seleccionado y usa render para salidas personalizadas. La revisión visual por máscaras se hace antes de codificar, con la resolución de análisis indicada.

