# Un mundo que se puede entregar a otro agente

**Informe de decisión técnica · 14 de diciembre de 2026 · Etapa previa a la implementación**

## 1. Decisión

**El requisito mínimo es producir un vídeo completo con 2 vCPU y 7,8 GiB de RAM, sin GPU, pantalla, navegador ni servicios remotos.** Recomiendo probar primero Python con Panda3D y TinyDisplay para rasterizar por software, y FFmpeg con libx264 para MP4. El agente recibe la misma CLI, catálogo y línea temporal en todos los entornos. La elección del renderizador es provisional hasta validar un mundo con personajes. El presupuesto se refiere al motor y sus procesos auxiliares. Ejecutar también el modelo de lenguaje en esa misma CPU requeriría una evaluación aparte.

El primer hito sigue siendo que un agente nuevo encuentre un lugar libre, encuadre un sujeto y exporte una imagen sin asistencia. Debe poder consultar el catálogo sin importar el motor gráfico ni cargar texturas.

La condición decisiva es que alguien prepare o valide el mundo una vez. De una malla se pueden estimar superficies, dimensiones y líneas de visión. Una puerta decorativa puede parecer idéntica a una que se abre. Ningún importador puede garantizar por geometría qué hay detrás, si se permite entrar o qué animación abre la puerta. Un GLB sin anotaciones se acepta como recurso con capacidades desconocidas. Convertirlo en mundo requiere un proceso de publicación.

| Objetivo | Viabilidad y límite inicial |
|---|---|
| Tres cortos independientes en una misma plaza | Alta con recursos preparados, trayectorias y efectos dirigidos. No exige simulación urbana. |
| Agente nuevo sin ayuda | Hipótesis central a medir con sesiones aisladas. Depende de documentación local, calidad de datos y manejo de errores. |
| Fotogramas en cualquier orden | Alta para curvas y cachés precalculadas. Condicional para física, partículas y filtros temporales. |
| Importación arbitraria de humanoides | Parcial. Esqueletos, poses de reposo, escala y animaciones pueden ser incompatibles. |
| Inundaciones físicamente creíbles o multitudes autónomas | Proyectos separados. Para una toma lejana puede bastar una superficie animada y reacciones coreografiadas. |
| Identidad visual entre máquinas o motores | No se promete. Validar estado y resultado visual por separado. |

### Entorno de referencia para la aceptación

| Parámetro | Supuesto aportado para el diseño |
|---|---|
| CPU del anfitrión | Intel Xeon Platinum 6985P-C, Xeon 6 Granite Rapids, x86-64 |
| Asignación | 2 vCPU en total, 1 hilo por núcleo reportado |
| Frecuencia | 2,8 GHz de referencia, sin garantía de frecuencia sostenida |
| Memoria | 7,8 GiB disponibles para el entorno completo |
| Gráficos | Sin GPU ni pantalla para la producción automatizada |

**Política inicial de recursos.** Un único trabajo de exportación por entorno. Solapar dibujo y codificación por tubería, con un hilo de x264 y una cola de hasta dos cuadros. Las revisiones de máscaras y los análisis costosos se ejecutan por separado. Hacer los tres ensayos de agentes en sesiones independientes sucesivas si comparten la máquina.

Apuntar a un pico de 2 GiB para todo el trabajo, incluidos Python, recursos cargados, cachés y FFmpeg. Dejar unos 5,8 GiB de margen para el sistema, el agente y otros procesos cuando se cumpla esa meta. Es un presupuesto inicial de diseño. Ante excesos, medir por zona y reducir cachés o descargar activos inactivos antes de degradar la imagen. Registrar el pico conjunto observado durante la ejecución, evitando sumar máximos ocurridos en momentos distintos.

**Validación en la máquina objetivo.** Medir por separado arranque en frío, primera miniatura, borrador y máster. Repetir tres veces el mismo trabajo y reportar mediana, peor ejecución, memoria máxima y fotogramas verificados. Contabilizar carga, evaluación, renderizado, codificación y verificación del archivo en el tiempo del máster. Para 12 s a 24 FPS, el objetivo de 300 s equivale a 1,04 s por cuadro de media incluyendo esos costes. No se exige reproducción a 24 FPS durante el cálculo. Una prueba con afinidad limitada en otro procesador no certifica este perfil.

### Evidencia local y límites

Se hizo una microprueba aislada de rasterización por software en Windows, Ryzen 5 7500F, Python 3.13, Panda3D 1.10.16 y FFmpeg 9.0.1. Se seleccionaron TinyOffscreenGraphicsPipe y TinyGraphicsStateGuardian. La afinidad del proceso se fijó antes de crear FFmpeg, con máscaras 0x5 y 0x55 para restringir la ejecución a dos o cuatro procesadores lógicos. La máquina anfitriona cuenta con GPU, pero estas rutas de dibujo y codificación son de CPU. No equivale a una máquina virtual lenta o sin controlador gráfico instalado.

Se distribuyeron 400 cajas de color plano en una cuadrícula de 20 por 20 y se movió la cámara en órbita. Se midió desde el lanzamiento de FFmpeg hasta su cierre, con la escena ya cargada, incluyendo dibujo, copia RGB, inversión vertical, conversión a yuv420p y codificación libx264 veryfast CRF 20. Un hilo de filtros y uno o tres de codificación respectivamente. Cada salida final se verificó con ffprobe, 144 cuadros, 24 FPS y 6 s. Tiempos en segundos.

| CPU lógicas disponibles | Resolución | Tres ejecuciones | Mediana |
|---|---|---|---|
| 2 | 640 × 360 | 0,650 / 0,583 / 0,546 | 0,583 |
| 4 | 640 × 360 | 0,744 / 0,557 / 0,592 | 0,592 |
| 2 | 1280 × 720 | 1,923 / 1,811 / 1,771 | 1,811 |
| 4 | 1280 × 720 | 1,353 / 1,321 / 1,368 | 1,353 |

La prueba confirma que se pueden generar y codificar cuadros sencillos sin aceleración gráfica. Excluye carga de GLB, materiales complejos, sombras, rig, máscaras, audio, QA y consumo de memoria. No extrapolar estos tiempos a la plaza. Todos los demás presupuestos son propuestas. No se implementó el motor.

## 2. Elección y condiciones para cambiarla

Comparé las opciones bajo la misma tarea de abrir un paquete local, consultar sin dibujar, previsualizar, producir un fotograma exacto y diagnosticarlo. Doy prioridad al acceso del agente y al costo de mantener esas operaciones. El rendimiento queda pendiente de medición con la misma escena.

| Opción | Qué se reutiliza | Coste y motivo de elección |
|---|---|---|
| **Panda3D + TinyDisplay** | [Rasterización por software y límites](https://docs.panda3d.org/1.10/python/programming/rendering-process/supported-renderer-features), [importación glTF](https://docs.panda3d.org/1.11/python/pipeline/gltf-files). | Primer candidato. Python dirige y el motor nativo dibuja. Sin GLSL, texturas de profundidad ni multisampling en TinyDisplay. Validar materiales simplificados, animación y máscaras antes de adoptarlo. |
| **Mesa LLVMpipe + OpenGL** | [Rasterizador CPU con LLVM](https://docs.mesa3d.org/drivers/llvmpipe.html). | Alternativa para el mismo visor Panda3D si se requieren shaders. Medir coste de compilación, hilos, memoria y distribución en cada sistema operativo. |
| **Three.js** | [GLTFLoader](https://threejs.org/docs/pages/GLTFLoader.html), [AnimationMixer](https://threejs.org/docs/pages/AnimationMixer.html), [lectura asíncrona de buffers](https://threejs.org/docs/pages/WebGLRenderer.html) y [BVH de mallas](https://github.com/gkjohnson/three-mesh-bvh). | Alternativa para un visor web opcional. Node y visor comparten tipos, matemáticas y objetos de consulta. Permite controlar cada pasada. Exige integrar cámaras, efectos, gestión de memoria y exportación. |
| **Babylon.js** | [Grupos de animación](https://doc.babylonjs.com/typedoc/classes/_babylonjs_core.AnimationGroup), [profundidad de campo y bloom](https://doc.babylonjs.com/features/featuresDeepDive/postProcesses/defaultRenderingPipeline), [pasos sincronizados](https://doc.babylonjs.com/features/featuresDeepDive/animation/advanced_animations) y [proyectos con cambios sobre recursos](https://doc.babylonjs.com/toolsAndResources/inspectorv2/projectFile). | Alternativa web junto a Three.js. Podría ganar si sus efectos, animación e inspector reducen integración. Probar que se puede controlar el tiempo, extraer máscaras y reasociar IDs tras importar. Su archivo de proyecto merece probarse como formato de autoría. Por sí solo no define las consultas que necesita el agente. |
| **Godot** | [Movie Maker](https://docs.godotengine.org/en/stable/tutorials/animation/creating_movies.html) con FPS fijos, PNG y WAV, [consultas físicas](https://docs.godotengine.org/en/stable/classes/class_physicsdirectspacestate3d.html) y visor nativo. | Mejor alternativa si falla la captura web o el mundo necesita mucha interacción física. Requiere distribuir el ejecutable y conectar el modelo de datos al árbol de escenas. Puede exponer la misma CLI. Probar exportación con dispositivo gráfico disponible. |
| **Blender + Python** | [Ejecución por lotes](https://docs.blender.org/manual/en/latest/advanced/command_line/render.html), [evaluación por cuadro y rayos](https://docs.blender.org/api/current/bpy.types.Scene.html?highlight=ray_cast), rigs, geometría y [Cryptomatte](https://docs.blender.org/manual/en/2.81/compositing/types/matte/cryptomatte.html). | Primera opción si manda el acabado offline, el trabajo de rigging o la simulación compleja. Para el piloto lo usaría en preparación de recursos. Un segundo renderizador obliga a comprobar materiales, luces, cámaras y deformaciones dos veces. |
| **OpenUSD** | [Capas, referencias y composición](https://openusd.org/dev/usdfaq.html). | Considerarlo como fuente de producción si hay edición concurrente, variantes anidadas, cargas parciales o intercambio habitual entre aplicaciones. Añade conversión y validación hacia el visor web. No resuelve dirección ni conocimiento por sí solo. |
| **Motor gráfico propio** | Control de memoria, planificación del render y formatos. | Descartado hasta demostrar un límite concreto. Replicar importadores, skinning, sombras y compatibilidad de GPU consumiría el esfuerzo dedicado al agente. |

La primera comparación pasa a ser TinyDisplay frente a OpenGL con LLVMpipe si el primero falla en calidad o funcionalidad. [Chromium documenta la retirada de la activación automática de WebGL por SwiftShader](https://chromium.googlesource.com/chromium/src/%2B/main/docs/gpu/swiftshader.md). Usar un navegador sin ventana no garantiza tener WebGL. Godot también debe demostrar salida de imagen en CPU antes de considerarse. Blender queda como herramienta externa de preparación.

- **Perfil visual básico.** Colores por vértice, texturas pequeñas, materiales mates, luz sencilla, oclusión ambiental precalculada y sombras de contacto simuladas. Mantener la luz solar separada del color base para poder apagarla. Para el efecto nocturno se pueden mezclar dos conjuntos de colores precalculados. Conservar fuentes completas y declarar degradaciones. Rechazar efectos imprescindibles sin alternativa CPU.
- **CLI primero.** Añadir [MCP](https://modelcontextprotocol.io/specification/latest/server/tools) cuando otro cliente lo necesite. Publicar las mismas operaciones, esquemas y errores. Una skill puede enseñar el flujo creativo, pero el paquete debe funcionar sin instalarla.
- **FFmpeg primero.** [Remotion](https://www.remotion.dev/docs/renderer/render-media) aporta composición React programática. Reservarlo para plantillas de grafismo recurrentes, revisando sus [condiciones de uso](https://www.remotion.dev/license). Evitar dos relojes de composición.
- **Portabilidad medida.** Certificar primero en un entorno limpio sin dispositivo gráfico expuesto y con 2 vCPU. Registrar sistema operativo, cuota efectiva, RAM disponible al inicio y espacio temporal libre. Una ejecución con 4 vCPU solo sirve de comparación.

## 3. Arquitectura mínima

Un repositorio modular y una CLI Python. Las consultas leen índices compactos y proxies sin inicializar Panda3D. Un proceso persistente opcional mantiene cargada la toma durante las revisiones. Para exportar, un proceso dibuja y entrega RGB a FFmpeg mediante una tubería con contrapresión. Con 2 vCPU empezar con un hilo de codificación. Limitar el conjunto del árbol de procesos y evitar otros trabajos simultáneos. El visor humano usa la misma escena en ventana cuando haya escritorio y puede bajar resolución al mover la cámara.

En el publicador convertir activos con panda3d-gltf a derivados compatibles, conservando GLB como fuente. Convertir una sola vez entre Y arriba del paquete y Z arriba de Panda3D por medio del adaptador. Probar orientación con un trípode de referencia, una cámara y un rig. Guardar geometría simplificada por zona, cargar solo lo visible y sus dependencias, compartir mallas y limitar texturas según la distancia. No recorrer vértices desde Python por cuadro. Medir RAM máxima de procesos y caché antes de fijar límites.

```text
Agente → CLI JSON ───────┐
         MCP opcional ───┴→ resolver paquete y validar operaciones
                                     ↓
                    base + cambios + secuencia + instante
                                     ↓
                            estado evaluado
                         ↙                  ↘
            consultas e índices       adaptador de escena
                      ↓                 ↙             ↘
                 informe QA       visor libre     cuadros y máscaras
                      ↑                                ↓
                      └──────── métricas ─────── FFmpeg → ffprobe
```

**Una sola autoridad por dato.** El manifiesto identifica el mundo. El catálogo describe entidades e instancias. El GLB conserva malla, rig, materiales y clips locales. La producción manda sobre cambios y tiempo. Los objetos del renderizador, índices, miniaturas y cachés se pueden reconstruir. El visor lee el mismo estado y mantiene su cámara de exploración separada. El humano puede volar, seleccionar por ID, pausar, avanzar un cuadro, comparar base y producción y volver a la cámara dirigida sin alterar el montaje.

Separar cuatro funciones pequeñas desde el comienzo. Resolver un mundo y sus dependencias, evaluar una producción en un instante, consultar ese estado y dibujarlo. Implementar un solo adaptador final. No intentar una interfaz universal que replique todas las funciones de todos los motores. Mantener un espacio de nombres para capacidades específicas y declarar cuándo se pierde portabilidad.


## 4. Qué recibe un agente

Distribuir tres piezas. Un runtime versionado por plataforma con CLI, rasterizador CPU, visor opcional, decodificadores y herramientas multimedia disponibles localmente. Un directorio o ZIP de mundo de solo lectura. Una carpeta escribible por producción. Para una entrega a una máquina limpia, ofrecer un paquete integral con los tres y sus dependencias redistribuibles, o indicar previamente qué debe instalarse. Diferenciar «mundo autocontenido con runtime compatible» de «entrega ejecutable sin instalación».

```text
plaza.world/
  START_HERE.md          guía breve, ejemplos, limitaciones y recuperación
  world.json             versión, ejes, unidades, origen, alcance y capacidades
  entities.json          entidades, instancias, relaciones y referencias
  assets.json            catálogo, escala, clips, materiales y procedencia
  assets/                GLB, texturas, iluminación, audio y fuentes
  spatial/               volúmenes, superficies, anclajes y colisión simplificada
  schemas/               esquemas JSON de esta versión
  examples/              consulta y plano mínimo con resultado esperado
  world.lock.json        tamaños y SHA-256 de archivos del mundo
  LICENSES/              atribución y condiciones por recurso

gravedad.production/
  production.json        hash de base, versión, semilla y perfiles de salida
  changes.json           operaciones ordenadas sobre la base
  timeline.json          pistas, planos y montaje
  assets/                recursos nuevos
  extensions/            capacidades opcionales declaradas
  run.lock.json          versiones exactas y hashes de entradas
  cache/                 índices y simulaciones regenerables
  output/                fotogramas, audio, video e informes
```

Usar rutas relativas normalizadas. El identificador de contenido de la base se calcula sobre los bytes de su lock ordenado, que excluye el propio lock. Verificar todos los archivos y rechazar entradas inesperadas, rutas que escapen del paquete, enlaces externos y colisiones de mayúsculas. Fijar límites de tamaño descomprimido, texturas y geometría. Una suma de verificación confirma integridad frente a un valor conocido, no acredita autoría. Tratar texto de recursos y metadatos como datos. Abrir un mundo no ejecuta scripts.

**Publicación.** Validar cada activo con [Khronos glTF Validator](https://github.com/KhronosGroup/glTF-Validator). Recorrer referencias externas y extensiones requeridas según [glTF 2.0](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html). Comprobar carga sin red, generar inventario y proxies, revisar anotaciones y ejecutar ejemplos. Aplicar [glTF Transform](https://gltf-transform.dev/) a derivados conservando fuentes. Validar los enlaces semánticos después de fusionar mallas u optimizar. Un GLB puede referir recursos externos y no garantiza que el runtime soporte sus extensiones.

**Compatibilidad.** Declarar versión del esquema, rango de runtime y capacidades obligatorias y opcionales. Si falta una obligatoria, fallar antes del render con ID, ruta y corrección. Migrar a copia, probar ejemplos y conservar el lock anterior. Para compartir, exportar un delta si el receptor posee la misma base o un paquete completo con dependencias transitivas cuando sea posible. Prohibir aplicar silenciosamente cambios sobre una versión distinta. La reasignación entre versiones exige mapa de IDs y reporte de conflictos.

### Ejemplo de entidad publicado

Ejemplo conceptual de contrato. Los IDs los asigna el publicador una vez. Los nombres son alias. Un objeto instanciado puede tener ID propio aunque comparta malla con otros cien.

```json
{
  "id": "b17",
  "kind": "building",
  "aliases": ["Torre del reloj"],
  "parent": "district01",
  "asset": "tower.v2",
  "local": {"p": [12, 0, -4], "q": [0, 0, 0, 1], "s": [1, 1, 1]},
  "boundsLocal": {"min": [-4, 0, -4], "max": [4, 28, 4]},
  "anchors": {"roof": [0, 28, 0]},
  "relations": [{"type": "faces", "target": "square01"}],
  "capabilities": ["material.override"],
  "interior": "unknown"
}
```

Convención interna diestra, metros, Y arriba, cámara hacia −Z local, cuaterniones XYZW y ángulos de API en grados con sufijo explícito. Registrar frente de cada activo. Aplicar la transformación de instancia una vez sobre la jerarquía interna del GLB. Separar parentesco de transformación y relaciones como pertenece, conecta, contiene, mira hacia o sostiene. Los nodos internos editables requieren una clave persistente o mapa de enlace ligado al hash del activo. Nunca depender de índices de carga o nombres duplicados.

Un catálogo de componentes opcionales permite reutilizar la misma estructura en una estación o en anatomía. Por ejemplo, un compartimento puede declarar presión y conexiones, un órgano puede declarar tejido y relaciones de contención. Conservar vocabulario por dominio, unidades y procedencia de cada dato relevante, distinguiendo autor, estimación y desconocido. Para cuerpos microscópicos o mundos enormes, definir escala de visualización y coordenadas locales antes de usar tolerancias en metros.

## 5. Consultar sin enviar el mundo al modelo

Empezar con mapas por ID, tipo y etiqueta, listas de relaciones y cajas en coordenadas mundiales. Para una plaza pequeña, medir primero un recorrido lineal. Añadir una jerarquía de volúmenes envolventes (BVH) para rayos contra triángulos estáticos y actualizar por separado objetos móviles. Indexar geometría compartida una vez. Las deformaciones de esqueletos necesitan proxies actualizados o verificación en píxeles. Toda consulta devuelve versión del estado, instante, unidades, método y límites.

| Pregunta | Procedimiento | Respuesta útil |
|---|---|---|
| ¿Cuál es el edificio más alto? | Filtrar edificios, agrupar sus partes y medir techo menos base sobre el eje vertical global. Diferenciar altura de cota absoluta. | ID, altura, definición del techo y precisión. Refinar con vértices si dos cajas casi empatan. |
| ¿Dónde cabe la criatura? | Pedir huella, altura, margen, pendiente y apoyo. Muestrear suelo permitido, comprobar toda la huella, solapamientos y espacio superior. Barrer el volumen del movimiento. | Tres poses ordenadas por holgura y visibilidad, con obstáculos y motivo de descarte. Un centro libre es insuficiente. |
| ¿Desde dónde se ve la plaza? | Definir puntos representativos ponderados. Muestrear anillos, alturas y balcones. Proyectar, lanzar rayos y refinar los mejores con máscaras. | Poses, lente, cobertura, oclusores y rango temporal validado. |
| ¿Puede caminar este actor? | Superficies marcadas, radio, altura libre, escalón y pendiente por perfil. Validar obstáculos dinámicos. | Ruta o segmento bloqueado. Incorporar [Recast/Detour](https://github.com/isaac-mason/recast-navigation-js) al necesitar rutas complejas. |
| ¿Qué puedo animar o iluminar? | Resolver componentes del activo e instancia, clips, duración, rig, morphs, materiales, emisivos, fuentes y entorno. | Propiedades editables, límites, unidades y vínculos compartidos. |

Al mover un edificio, invalidar también los descendientes, anclajes, ocupación, rutas y visibilidad afectados. Una caché depende de hashes de entradas, tiempo y versión del algoritmo. Si faltan datos críticos, devolver «desconocido» y sugerir la consulta o medición que lo resolvería.

### Interfaz propuesta para el primer contacto

Sintaxis ilustrativa, aún sin implementar. El contexto se puede pasar por parámetros o un archivo de sesión explícito. Las consultas son de solo lectura.

```text
cine doctor --world plaza.world --offline
cine inspect --world plaza.world --summary --json
cine production new toma01 --base plaza.world --seed 42
cine query --project toma01 --kind building --sort heightM:desc --limit 3
cine place --project toma01 --near square01 --radiusM 4 --heightM 12 --limit 3
cine camera suggest --project toma01 --target b17 --aspect 9:16 --limit 3
cine apply --project toma01 --file plan.json --dry-run
cine apply --project toma01 --file plan.json --if-revision 0
cine preview --project toma01 --frames 0,48,95 --width 480
cine check --project toma01 --report issues.json
cine render --project toma01 --profile vertical --resume
cine pack --project toma01 --mode delta
```

El resumen incluye extensión del mundo, cantidades, hitos, capacidades, zonas sin datos y siguiente consulta. Devolver campos seleccionables, paginación, resultados ordenados y rutas a informes extensos. Ejemplo de fallo recuperable, suponiendo que la plaza está ocupada.

```json
{"ok":false,"code":"CLEARANCE","at":"plan.json#/ops/2","blocker":"lamp04","requiredM":4,"availableM":3.2,"suggestedQuery":"place","revision":0}
```

**Tres niveles de libertad**

1. Acciones de dirección como encuadrar, seguir, distribuir o apagar el sol generan un plan inspeccionable con IDs resueltos. Guardar el resultado y la intención, para que una nueva versión del planificador no cambie una película anterior.
2. Operaciones tipadas de bajo nivel crean, duplican, ocultan, reubican y modifican componentes, geometría, texturas, huesos y curvas. Una eliminación en producción oculta la entidad base y comprueba referencias. Clonar materiales compartidos al editar una sola instancia. Una modificación geométrica genera un derivado por hash y recalcula límites y colisiones.
3. Extensiones versionadas declaran entradas, salidas, permisos, dependencias, coste y modo temporal. Priorizar generadores que devuelvan operaciones o cachés. Para código externo usar aislamiento efectivo del sistema operativo con recursos limitados, sin red por defecto y escritura restringida. Mientras no exista ese aislamiento, permitir únicamente extensiones locales confiables habilitadas expresamente. Un shader o acceso directo al motor se marca como dependiente del adaptador.

Validar el lote completo antes de publicarlo de forma atómica. Usar revisión esperada e ID de operación para evitar duplicados por reintentos. Rechazar ciclos, referencias rotas y dos escritores incompatibles de una propiedad. Deshacer recuperando una revisión. Promover un efecto a biblioteca solo después de parametrizar referencias, documentar unidades, atribución y compatibilidad y probar en un segundo contexto.


## 6. Dirección de cámara y montaje

Separar **acción del mundo**, **toma** y **montaje**. Dos cámaras pueden cubrir el mismo acontecimiento. Cada tramo del montaje referencia una toma, un intervalo de acción y su posición de salida. Así se puede remontar una reacción o repetirla a cámara lenta sin duplicar la ciudad. Un fundido evalúa ambas tomas en el solapamiento y mezcla en espacio lineal. Para el piloto bastan cortes.

Cada toma registra objetivo y anclajes, ventana temporal, relación de aspecto, tamaño deseado en pantalla, punto de interés, márgenes, lente, enfoque, trayectoria y restricciones. Ofrecer plano general, medio y primer plano basados en cuerpo, torso y rostro. Si faltan anclajes, indicar el uso aproximado de límites. El control manual puede fijar pose, roll, FOV vertical, planos de recorte y distancia de enfoque. Si se especifica focal, incluir tamaño de sensor y política de recorte.

**Planificador inicial**

1. Para una esfera de radio r y cámara centrada, iniciar la distancia en r / sin(θ/2), donde θ es el menor ángulo total entre FOV horizontal y vertical. Para reservar margen reducir antes el FOV útil según la fracción de pantalla permitida. Refinar proyectando la geometría de interés. Una criatura alargada puede encuadrarse mal con la esfera sola.
2. Generar posiciones por azimut, altura y distancia, incluidos picados, contrapicados y aéreos. Descartar poses dentro de obstáculos o con el sujeto fuera de los márgenes obligatorios. Ordenar por visibilidad, tamaño, composición, fondo y continuidad. Ofrecer tres alternativas distintas.
3. Construir órbitas y travelling mediante curvas de posición parametrizadas por longitud de arco, orientación interpolada y curvas de velocidad. El zoom cambia el FOV. El travelling cambia la perspectiva. Seguimiento con trayectoria precalculada para evitar depender del historial de reproducción.
4. Comprobar el volumen barrido de la cámara y las esquinas del plano cercano. Muestrear más cerca de obstáculos y cambios rápidos. Validar foco, horizonte, espacio de mirada y dirección de pantalla entre cortes.
5. Generar una hoja de contacto con inicio, máximo de acción, final y peor cuadro detectado. Corregir una variable por intento, conservar la mejor alternativa y detenerse tras un presupuesto fijado. Recomponer 9:16 con restricciones propias y zonas seguras para subtítulos.

## 7. Tiempo, simulación y salida

**Reloj de producción.** Índices enteros desde cero, intervalos [inicio, fin), FPS racionales p/q y tiempo del cuadro n igual a n·q/p. Cada pista declara si usa tiempo de acción, toma o montaje. No acumular deltas del monitor. Narración, sonidos y subtítulos se sitúan en el montaje, con vínculos opcionales a eventos. Calcular posiciones de audio desde tiempos absolutos a 48 kHz redondeando cada frontera una vez. A 24 FPS corresponden 2.000 muestras por cuadro y canal.

| Clase de estado | Implementación | Cómo saltar al cuadro 170 |
|---|---|---|
| Función del tiempo | Curvas, pose, lente, intensidad, clips con mezcla y pesos explícitos. | Evaluar directamente la instantánea. Reiniciar el mezclador si conserva estado. |
| Eventos persistentes | Aparición, cambio de material, corte de energía. Orden estable por instante, prioridad e ID. | Reconstruir desde base o índice de eventos. Evitar disparar el mismo evento dos veces. |
| Estado acumulativo | Física, partículas con colisión, agentes, tela. Paso fijo, generadores aleatorios independientes por sistema y orden de creación estable. | Restaurar el último estado completo anterior y avanzar, o leer caché precalculada. |
| Historial de imagen | Antialias temporal, exposición adaptativa, estelas. | Desactivar, reconstruir historial con prerrodaje definido o procesar secuencialmente por toma. |

Ordenar la evaluación como base y cambios, eventos, animación y cinemática, simulación, restricciones y cámara, iluminación y efectos, pasadas de imagen. Definir quién controla cada transformación. Una entidad que pasa de animada a física hereda pose y velocidad, con un instante explícito de traspaso. Fijar exposición en las pruebas de oscuridad. Si se usa desenfoque de movimiento, registrar obturador y submuestras.

No introducir física para hacer flotar objetos si basta una trayectoria. **Quitar gravedad por sí solo no eleva objetos en reposo.** Para un efecto físico, añadir impulsos identificados o velocidades previas y distinguirlos del cambio de gravedad. [Rapier JS](https://rapier.rs/docs/user_guides/javascript/determinism/) documenta determinismo bajo condiciones de inicialización y orden. Esto no cubre la lógica externa, los filtros ni la GPU. Si se usa, probar paso de 1/120 s a 24 FPS, cinco pasos por cuadro. Guardar también estado aleatorio, eventos, controladores y versión de la caché.

### Flujo de render

- Fijar versiones, fuentes, semilla y perfil de color. Verificar el backend activo y fallar con diagnóstico si requiere GPU. Entregar como mínimo un perfil CPU autónomo. Probar miniaturas de 320 × 180, borradores de 640 × 360 a 12 FPS y salida de 1280 × 720 a 24 FPS. El borrador toma uno de cada dos cuadros del reloj maestro. Para vertical intercambiar ancho y alto y recomponer.
- Mantener la escena cargada y pedir cuadros por índice. En CPU exportar por toma o segmento a archivos temporales, verificar antes de publicarlos y reanudar desde el último segmento válido. Usar una cola de uno o dos cuadros. Para una imagen individual o depuración usar PNG.
- En modo de diagnóstico exportar secuencia PNG numerada por toma. Comprobar volteo vertical, alfa, conversión lineal a salida, sombras y posprocesado con carta de prueba. Diferenciar render de color y máscara. Guardar cada cuadro de forma atómica con hash de entradas y reanudar solo si coincide. Para alto rango dinámico evaluar otra salida antes de limitar a 8 bits.
- Mezclar audio sin conexión, producir WAV y SRT o WebVTT. Ofrecer subtítulos incrustados con tipografía local si se desea. Montar la secuencia y codificar MP4 H.264, yuv420p y AAC mediante [FFmpeg](https://www.ffmpeg.org/ffmpeg.html). Validar con [ffprobe](https://ffmpeg.org/ffprobe.html) y decodificación completa.
- A 720p un cuadro RGB8 ocupa 2,64 MiB y 288 cuadros unos 759 MiB sin comprimir. Evitar almacenarlos todos en RAM. Reservar 1080p para una prueba posterior.

Ejemplo de ensamblado para 288 PNG de diagnóstico desde cero y mezcla ya ajustada a 12 segundos. La conversión de color del máster debe calibrarse aparte con la carta de prueba.

```powershell
ffmpeg -framerate 24 -start_number 0 -i frames/%06d.png -i mix.wav -map 0:v:0 -map 1:a:0 -c:v libx264 -threads 1 -preset veryfast -crf 18 -pix_fmt yuv420p -c:a aac -ar 48000 -movflags +faststart corto.mp4
ffprobe -v error -count_frames -show_streams -show_format -of json corto.mp4
ffmpeg -v error -xerror -i corto.mp4 -f null -
```

## 8. Control de calidad de menor a mayor coste

| Nivel | Qué comprueba | Cuándo se ejecuta |
|---|---|---|
| Datos | Esquemas, referencias, escalas, clips inexistentes, valores no finitos, pistas incompatibles, saltos de pose y eventos. | Cada cambio. |
| Geometría | Frustum, proyección de anclajes, colisiones, apoyo de pies, barridos, rayos, velocidad, aceleración y tirones de cámara. | Cada cuadro cuando sea barato. Subdividir trayectorias rápidas. |
| Píxeles auxiliares | Máscaras de entidad, profundidad si está disponible, histograma de luminancia y recorte de luces en regiones relevantes. | Cuadros clave y anomalías a baja resolución. Ampliar alrededor de fallos. |
| Imagen y sonido finales | Emoción, legibilidad, ritmo, estética, continuidad perceptiva, mezcla, sombras extrañas y artefactos de rig. | Hoja de contacto, fragmentos dudosos y visionado final. |

Para un sujeto opaco, dibujar una [pasada de IDs](https://threejs.org/manual/pages/picking.html) con profundidad y otra del objetivo aislado con la misma cámara y resolución. Contar píxeles visibles V y aislados A dentro del cuadro de W × H. Desactivar mezcla, suavizado y transformación de color en IDs. Mantener deformación y recorte alfa. Agrupar piezas por entidad y distinguir instancias.

- **Visibilidad dentro del cuadro** = V/A. Si A es cero devolver «sin proyección medible» y diagnosticar distancia, recorte o escala.
- **Ocupación visible** = V/(W·H). Un objetivo diminuto puede estar visible al 100 %.
- **Recorte por encuadre** se comprueba aparte con anclajes y límites proyectados. Si hace falta una fracción más precisa, medir silueta aislada en un lienzo ampliado con igual densidad de píxeles y proyección extendida. Comparar A con esa silueta completa cuando quepa. Un rostro cortado puede conservar V/A = 1.

Cristales, humo, pelo, reflejos, transparencias y desenfoque pueden invalidar estas aproximaciones. Marcar confianza y revisar color final. No informar «sin problemas» sobre cuadros no evaluados. Por ejemplo, muestrear cada seis cuadros no descarta una oclusión de dos.

Los umbrales pertenecen a la intención de la toma. Un apagón admite oscuridad, una revelación admite oclusión y un salto admite falta de apoyo. Declarar excepciones por entidad, intervalo, regla y motivo. Medir discontinuidades de cámara dentro de cada toma y continuidad narrativa entre ellas, sin penalizar el salto deliberado de un corte.

**Presupuesto del agente.** Proponer resumen de hasta 1.500 tokens medidos con el tokenizador del agente, cinco resultados por defecto y hasta seis miniaturas por primera revisión de toma. Devolver intervalos agrupados, peor cuadro, métrica y sugerencia en vez de listas de 288 filas. Mantener trazas completas en disco. Contar por separado mensajes, imágenes, llamadas, esperas y reintentos. Comparar en una tarea equivalente contra inspección por capturas, con el mismo modelo, herramientas de edición y límite de tiempo. El ahorro es útil solo si se conserva la tasa de éxito.


## 9. Ruta por fases y criterios de salida

Las metas numéricas son umbrales iniciales para decidir, no resultados medidos. Ajustar el presupuesto de tiempo después de la primera medición y antes de comparar candidatos. Registrar cualquier cambio. Las fases son secuenciales salvo la preparación de recursos una vez validado el contrato.

| Fase | Entrega y prueba que habilita avanzar |
|---|---|
| 0 · Reducir incertidumbre | En el perfil de referencia de 2 vCPU y 7,8 GiB sin GPU, cargar un GLB con personaje animado, dos instancias, textura y oclusor. Exigir orientación correcta, pose controlada, color y máscara por ID exacta, sin iluminación ni conversión de color en la máscara. Comparar con referencias y probar 120 cuadros a 720p tres veces. Registrar arranque, p95, memoria máxima y errores. Si TinyDisplay no supera los requisitos, repetir con LLVMpipe y el mismo contenido. |
| 1 · Entrega mínima | Publicar una habitación o esquina con diez entidades. Un agente sin historial, solo con paquete y runtime, debe identificar el objeto más alto, encontrar una pose libre, guardar un cambio y devolver una imagen verificable. Reabrir en otra ruta sin red y verificar hash de base. Bloquear avance si requiere editar código o preguntar por IDs. |
| 2 · Plaza reutilizable | Plaza, tres calles, seis edificios, cuatro humanoides, dos vehículos, mobiliario, sol y entorno regulables. Clips de reposo y marcha. Preparar 20 consultas con verdad conocida, incluidas respuestas vacías, obstáculos y cambios de estado. Exigir 20/20 en datos y tolerancias geométricas definidas por caso. Comprobar que dos producciones simultáneas no comparten cambios. |
| 3 · Cine y salida | Producir tres planos de 12 segundos en total con seguimiento, corte, audio y subtítulos. Validar 288 cuadros a 24 FPS, 1280 × 720 y recomposición 720 × 1280. Interrumpir y reanudar desde el último segmento. Metas propuestas con 2 vCPU para el piloto de plaza, hasta 2 segundos por miniatura en caliente, 30 segundos para el borrador completo y 5 minutos por máster. Si se exceden, perfilar antes de recortar calidad. |
| 4 · Diagnóstico y extensiones | Introducir los fallos controlados de la sección 10. Detectar todos los casos críticos conocidos y distinguir controles deliberados. Una extensión externa al núcleo genera curvas reutilizables y funciona en dos producciones. Repetir en orden aleatorio y comparar estados. |
| 5 · Ensayo ciego | Ejecutar los tres encargos con agentes independientes, clonar la base por hash y entregar únicamente paquete, herramientas y encargo. Exigir tres resultados completos sin asistencia ni cambios al núcleo. Repetir con dos sesiones nuevas por encargo para medir fragilidad. |
| 6 · Generalización | Publicar un segundo mundo con otra disposición, escala y vocabulario, por ejemplo una estación con módulos y esclusas. Reutilizar las operaciones de consulta, encuadre, montaje y render sin editar el núcleo. Confirmar que no hay IDs de la plaza incrustados en herramientas ni documentación general. |

## 10. Protocolo de aceptación

**Preparar antes del ensayo.** Mantener un juego de respuestas de referencia fuera del paquete. Entregar a todos el mismo mundo y la misma biblioteca local, incluida una criatura original compatible que aún no esté instanciada en la plaza. Así se mide importación y dirección sin confundirlas con la capacidad de generar modelos. En otra ronda probar un activo desconocido. Ocultar soluciones de los tres encargos y directorios de otras sesiones. Permitir al agente escribir planes y extensiones en su producción. Registrar si hubo cambios externos, intervenciones humanas o instrucciones adicionales.

| Encargo | Evidencia mínima verificable | Revisión artística |
|---|---|---|
| Aparece una criatura gigante | Importación desde biblioteca, escala coherente con edificios y apoyo o vuelo declarado. Al menos un plano de revelación de 2 s con V/A ≥ 0,80 y ocupación ≥ 0,08 por cuadro, sin recorte de anclajes obligatorios. | ¿Se percibe el tamaño por referencias y reacción? |
| Desaparece el Sol | En un cuadro marcado desaparecen disco y luz directa. Declarar tratamiento de cielo, sombras, reflejos y luz ambiente. Medir descenso de luminancia de una fachada fija con exposición bloqueada y cámara de control. Meta de al menos 50 % frente a la referencia iluminada, calibrada previamente. | ¿Se entiende el evento y sigue leyéndose la acción? |
| Deja de funcionar la gravedad | Al menos tres objetos móviles pierden apoyo, con inicio trazable, y la arquitectura queda fija. Registrar si se usaron curvas o simulación. Si se afirma simulación, verificar además el vector de gravedad y la evolución de un objeto de control sin impulso ni fuerzas externas. | ¿Se distingue la ingravidez de una simple subida sincronizada? |

Para cada corto exigir al menos tres tomas, MP4 reproducible de 12 s, plan editable, informe de calidad, miniaturas, versiones y delta que otro proceso pueda volver a abrir. Probar narración, sonido y subtítulos en al menos un corto. Exigir una segunda relación de aspecto en uno de los tres. Mantener un encargo de estilo libre posterior para evitar optimizar solo las métricas.

**Repetibilidad.** Comparar la ejecución lineal con 20 cuadros seleccionados con semilla fija en orden aleatorio, incluyendo ambos lados de eventos y cortes, más una ejecución tras reiniciar. Exigir IDs, eventos y cámara activa idénticos. Para la plaza usar error máximo de posición de 0,1 mm y de orientación de 0,01° en la misma configuración. Comparar rotaciones por distancia angular, pues q y −q son equivalentes. Con el mismo backend y sin efectos estocásticos, proponer como alarma más de 0,1 % de píxeles con diferencia superior a 2/255 en algún canal de color, antes de comprimir. Calibrar por perfil y revisar bordes. En otra CPU comparar estado, composición y métricas, sin exigir igualdad binaria del MP4.

**Fallos controlados.** Preparar positivos y negativos para ID duplicado, recurso ausente, dependencia fuera del paquete, versión incompatible, escala ×100, objetivo tras pared, objetivo cortado sin oclusión, intersección de cámara entre cuadros, apoyo perdido, clip inexistente, salto de cámara, sobreexposición y desfase audiovisual. Incluir controles de oscuridad intencional, vuelo y corte. Exigir que los errores de paquete detengan la carga y que los errores visuales identificables localicen toma e intervalo. Verificar sincronía con destello y pulso de audio a tiempo conocido, tolerancia de un cuadro tras decodificar. Un contador de fotogramas por sí solo no comprueba sincronía.

**Autonomía.** Contar como fallo cualquier ayuda humana para completar el encargo, edición del núcleo, mutación de la base, salida irrecuperable o incumplimiento técnico. Registrar por sesión modelo, contexto inicial, tiempo hasta primera imagen válida, tokens por modalidad, llamadas, errores recuperados, tiempo de CPU, memoria máxima y duración total. Primera meta de tres de tres. En nueve ensayos acumulados exigir al menos ocho éxitos y dos por encargo. Nueve sesiones son una prueba piloto, insuficiente para afirmar fiabilidad general. Evaluar por separado legibilidad, ritmo y coherencia por revisión humana sin revelar el motor empleado.

## 11. Riesgos que justificarían cambiar el diseño

| Señal observada | Decisión |
|---|---|
| El agente pregunta qué significa una entidad o abre el código del motor para orientarse. | Arreglar catálogo, errores y guía de inicio antes de añadir herramientas. |
| Las consultas devuelven ubicaciones antiguas tras editar. | Revisar dependencias e invalidación. Comparar con reconstrucción completa en pruebas. |
| La exportación supera el presupuesto de CPU o memoria. | Medir texturas, sombras, copias y cola. Reducir concurrencia, dividir por sectores si se justifica y probar alternativa nativa. |
| El aspecto cambia entre visor y máster. | Unificar cámara, color, iluminación y pasadas. Mantener imágenes de referencia. Evitar un segundo motor final mientras no aporte una mejora verificable. |
| Los deltas necesitan resolver ediciones simultáneas o capas anidadas. | Evaluar OpenUSD con una secuencia real antes de diseñar otro sistema de composición. |
| Una extensión requiere permisos amplios o comportamiento imposible de reconstruir. | Ejecutar en entorno aislado de autoría y distribuir los resultados precalculados. Declarar dependencias si no se pueden hornear. |
| El agente aprueba planos técnicamente correctos pero confusos. | Revisar hojas de contacto y montaje completo. Medir intención artística aparte y ampliar controles de dirección. |

**Orden de inversión recomendado.** Financiar primero la comparación mínima y la transferencia a un agente nuevo. Después, construir la plaza y el recorrido completo hasta MP4. Posponer multitudes, fluidos, física general, servicios remotos, editor tradicional y compatibilidad simultánea con varios renderizadores. El indicador más útil será cuánto tarda un agente sin contexto en producir y corregir su primera toma válida sobre un mundo ajeno.

