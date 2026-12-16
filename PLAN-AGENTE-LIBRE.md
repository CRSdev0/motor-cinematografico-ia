# Plan Agente Libre

**Herramienta para agentes, con cuidado del conformismo**

- **Nombre del plan:** Plan Agente Libre (PAL)
- **Base:** Motor cinematográfico 0.9.4
- **Fecha:** 2026-12-15
- **Regla de oro:** Agent-First, Human-Observable, con 2 CPU virtuales, 7,8 GiB de RAM, sin GPU, minimizando tokens e intervención humana.

> **Estado de implementación:** este plan se implementó en la versión **0.13.0** y se completó en **0.13.1** con salidas `--brief`/`--fields`, audio pregrabado por frase, transiciones `wipe`/`crossfade` en render y storyboard, y filtros de biblioteca por etiquetas y dimensiones. La guía de uso por tareas está en [GUIA-AGENTE.md](GUIA-AGENTE.md). Evidencia reproducible: `python -m unittest discover -s pruebas -v`, `salidas/verificar0131.log` y la línea base guionizada `herramientas/evaluar_pal.py` → `salidas/evaluacion-pal.json`. La evaluación de Fase 5 se ejecutó como piloto con tres agentes independientes y revisión humana ciega; resultados y límites en `EVALUACION-PAL.md` y `salidas/evaluacion-final-pal.json`.

## 1. Resumen ejecutivo

El motor ya permite descubrir un mundo, editar, dirigir, revisar, corregir, montar, narrar, aislar mini-escenas, animar GLB, simular partículas con colisión y empaquetar una entrega verificable. Este plan **no reemplaza nada de eso**: lo conserva y lo amplía.

El problema que aborda el plan no es la falta de comandos, sino el **conformismo del agente**: que use siempre el mismo estilo, la misma cámara orbital, las mismas recetas, los valores por defecto y entregue en cuanto una métrica técnica devuelve `pass`. La herramienta debe hacer que **explorar, variar y salir del piloto automático sea barato**, sin añadir burocracia ni obligar a más llamadas de las necesarias.

La estrategia tiene cinco movimientos:

1. **Honestidad de estado:** separar “válido técnicamente” de “listo creativamente”; declarar siempre lo no medido y los valores por defecto usados.
2. **Intención primero:** un `brief` opcional en el plan que fija objetivo, audiencia, tono, restricciones y entregable.
3. **Exploración barata:** `storyboard`, `apply` transaccional, historial/undo, borradores divergentes y alternativas con compromisos explícitos.
4. **Libertad expresiva:** rótulos, llamadas, transiciones, audio completo, voces configurables, primitivas de diagrama.
5. **Evaluación anticonformista:** medir éxito, coste y diversidad de resultados con agentes independientes y revisión humana ciega.

## 2. Diagnóstico: dónde nace el conformismo

Fortalezas actuales que deben conservarse:

- CLI no interactiva con JSON por `stdout` y errores con código distinto de cero.
- Mundo de solo lectura con hash; planes JSON autocontenidos y validación atómica.
- `--dry-run`, `fix`, `compare`, `audit`, `see`, `retime`, `pack`, `set`, `track`, `script`.
- Render CPU con TinyDisplay, sin GPU, con afinidad limitada a dos procesadores lógicos.
- Documentación en español y pruebas de regresión (85 pruebas en 0.9.4).
- Capacidades expresivas ya existentes: materiales, luces, partículas, reglas, eventos, mini-escenas, clips GLB, morphs, colisiones de partículas, narración y subtítulos.

Mecanismos concretos que hoy favorecen la salida genérica:

| Mecanismo actual | Síntoma en el agente | Consecuencia | Cambio propuesto |
|---|---|---|---|
| `audit`/`fix` devuelven `status: "pass"` | El agente interpreta `pass` como “terminado” y deja de mirar | Entrega técnicamente válida pero creativamente pobre | Mantener `status` técnico y añadir `scope`, `briefCoverage`, `unmeasured`, `defaultsUsed` |
| `fix` ordena variantes por una puntuación geométrica y elige la primera que pasa | El agente acepta la cámara elegida por el motor | Planos repetitivos, misma órbita y mismo encuadre | Alternativas con compromisos; `draft` con direcciones distintas |
| Buenos valores por defecto (`new`, `shot`, recetas) | Usar el defecto es más barato que decidir | Estética uniforme entre producciones | Defectos neutros, resumen de defectos usados y personalización barata |
| Recetas y ejemplos canónicos | El agente copia el ejemplo publicado | Pocas variantes de estilo y estructura | Biblioteca de ingredientes y plantillas descomponibles, no películas cerradas |
| Cada orden es una operación suelta | Ajustar una producción requiere decenas de llamadas | Se recorta la exploración por coste | `apply` por lotes, historial, `undo` y `diff` |
| `compare` devuelve un ranking con puntuación única | El agente optimiza el número, no la intención | Buenas métricas, resultado mediocre | Presentar compromisos y separar métricas de juicio estético |
| No hay forma barata de ver varios cuadros | El agente confía solo en números | No detecta ritmo, composición ni artefactos | `storyboard` con cuadros clave y métricas por plano |
| Documentación organizada por comandos | El agente nuevo lee poco y usa lo primero que encuentra | Quedan ocultas capacidades como `set`, clips GLB o colisiones | Índice por tareas y `status` con siguientes acciones sugeridas |
| No hay capa de presentación ni audio completo | El agente solo puede cortar y narrar | Vídeos funcionales pero poco cinematográficos | Rótulos, llamadas, transiciones, música y efectos |

**Idea central:** el conformismo no se combate obligando a hacer más pasos, sino haciendo que **la primera opción fácil no sea la única opción cómoda**.

## 3. Principios de diseño

1. **`pass` técnico no es “listo”.** La herramienta debe decir qué comprobó y qué no.
2. **La intención manda.** Un `brief` explícito pesa más que un valor por defecto o una puntuación genérica.
3. **Divergir es barato.** Producir dos o tres direcciones distintas debe costar menos que reintentar a ciegas.
4. **Presets como ingredientes, no como techos.** Una receta ahorra trabajo mecánico; no debe cerrar decisiones creativas.
5. **Lo no medido se declara.** Ritmo, gracia, claridad narrativa o emoción no se fingen con un número.
6. **Siempre hay una puerta abierta.** El JSON del plan y las APIs de bajo nivel siguen disponibles para el agente que quiera salirse de las plantillas.
7. **Cero burocracia.** `brief`, `draft` y revisión creativa son opcionales y baratos; nunca bloquean una exportación por sí solos.
8. **Compatibilidad primero.** Los planes 0.9.x y los campos JSON existentes siguen funcionando.

## 4. Qué se conserva, qué se modifica y qué se añade

### Se conserva sin cambios funcionales

- Contrato de mundo y hash de base.
- Mundo de solo lectura y planes autocontenidos.
- Comandos existentes y sus nombres.
- Validación atómica y `--dry-run`.
- Render CPU, `pack`, `view`, `script`, `track`, `retime`, `blocks`.
- Mini-escenas (`sets`), clips/morphs GLB y colisiones de partículas.
- Percepción con transparencias y partículas; orden de transparencias.
- Documentación y pruebas actuales.

### Se modifica de forma aditiva y compatible

- `audit`, `fix`, `compare`: nuevos campos de honestidad y alternativas; `status` y campos actuales se conservan.
- `inspect`, `--help`, `START_HERE.md`: capa de descubrimiento por tareas y capacidades.
- `fix`/`compare`: dejar de presentar una puntuación única como veredicto; conservar la puntuación como dato técnico.
- `new`: arranque con valores neutros y posibilidad de partir de un brief.
- `pack`: incluir metadatos de brief, revisiones elegidas y manifiesto de lo no medido si existen.

### Se añade

- `brief`: intención de producción dentro del plan.
- `status`: estado compacto de producción y acciones sugeridas.
- `apply`, `history`, `undo`, `diff`: lotes transaccionales e historial.
- `storyboard`: hoja de contactos con cuadros clave y métricas.
- `draft`/`directions`: varias direcciones creativas baratas.
- `library`: biblioteca indexada de ingredientes y activos.
- Capa audiovisual: `overlay`/`title`/`callout`, `transition`, `audio`.
- Primitivas de diagrama y etiquetas 3D.
- Caché de render por segmento, reanudación y render multi-formato.

## 5. Capacidades del plan

### 5.1 `brief`: intención de producción

**Problema:** el agente no tiene dónde dejar escrito para qué es el vídeo, y por tanto todo lo demás se juzga con criterios genéricos.

**Propuesta:** campo opcional `brief` en el plan, editable con `brief`.

```json
{
  "brief": {
    "goal": "Explicar cómo circula la corriente por un cable",
    "audience": "público general",
    "tone": ["claro", "cercano", "dinámico"],
    "format": {"profile": "landscape", "duration": "8s"},
    "mustShow": ["cable-nucleo", "electrones"],
    "avoid": ["texto pequeño", "movimiento brusco"],
    "deliverables": ["mp4"],
    "free": ["paleta", "estilo de cámara"]
  }
}
```

- `brief` sin `--file` devuelve el brief actual y su cobertura.
- `brief --file brief.json` o banderas puntuales lo crea o actualiza; `--clear` lo elimina.
- `free` documenta explícitamente lo que queda a libertad del agente: evita que “libre” signifique “sin criterio”.
- No bloquea `render` ni `pack`; solo enriquece `status`, `draft` y la revisión.

**Contra el conformismo:** separa lo que el usuario exige de lo que el agente decide. Las decisiones libres deben poder justificarse o variar entre direcciones.

**Compatibilidad:** campo opcional nuevo; planes sin `brief` funcionan igual. `pack` lo conserva.

### 5.2 `status`: estado de producción en una llamada

**Problema:** el agente necesita varias llamadas (`inspect`, `blocks`, `audit`, `sample`, `rules`) para saber dónde está.

**Propuesta:** un resumen compacto con lo esencial y próximos pasos, sin volcar tablas.

```json
{
  "ok": true,
  "plan": "producciones/animacion.json",
  "technicalStatus": "pass",
  "brief": {
    "present": true,
    "coverage": {"mustShow": "2/2", "avoid": "sin comprobar", "tone": "no medible"},
    "missing": []
  },
  "creative": {
    "unmeasured": ["ritmo", "claridad", "estética", "emoción"],
    "defaultsUsed": ["camara orbital", "sin audio", "sin rotulos"],
    "directions": ["A", "B", "C"]
  },
  "budget": {"frames": 96, "estimatedSeconds": 2.1, "particlePeakBound": 60},
  "next": [
    "python cine.py storyboard ...",
    "python cine.py draft ... --directions 3",
    "python cine.py render ..."
  ]
}
```

- `status` no sustituye a `audit`; lo resume y añade lo que falta.
- `creative.unmeasured` siempre está presente en producciones sin revisión creativa.
- `defaultsUsed` se calcula comparando el plan con los valores neutros del motor.
- `next` es orientativo y limitado a 3–5 acciones para no inflar tokens.

### 5.3 Revisión honesta en `audit`, `fix` y `compare`

**Problema:** `status: "pass"` es una señal demasiado fuerte.

**Propuesta:** conservar todos los campos actuales y añadir:

```json
{
  "status": "pass",
  "scope": "technical-only",
  "briefCoverage": {"mustShow": "2/2", "avoid": "unmeasured"},
  "unmeasured": ["ritmo", "claridad", "estética", "emoción"],
  "creativeReview": "pending"
}
```

- `scope` indica que las métricas son geométricas y de píxeles.
- `creativeReview` vale `pending` hasta que exista una revisión visual o humano-observable; no impide exportar.
- `compare` añade a cada alternativa una etiqueta de compromiso (`intimate`, `wide`, `dynamic`, `safe`) además de su puntuación técnica.
- `fix` sigue eligiendo una cámara técnicamente válida, pero informa de las alternativas viables y de lo que no ha evaluado.
- Los informes (`--report`) guardan el detalle completo; la salida compacta no se vuelve más pesada.

**Compatibilidad:** `status` mantiene exactamente su valor y significado técnico; los campos nuevos son aditivos.

### 5.4 `apply`, historial, `undo` y `diff`

**Problema:** una edición compleja son muchas llamadas y no hay vuelta atrás.

**Propuesta:** un lote JSON de operaciones existentes, atómico y con resumen mínimo.

```json
{
  "expectedRevision": 4,
  "ops": [
    {"op": "edit", "id": "flexion", "clip": "saludar", "clipLoop": "repeat"},
    {"op": "edit", "id": "flexion", "scale": 1.5, "key": 24},
    {"op": "emit", "name": "polvo", "preset": "debris", "pos": [0, 0, 3], "collide": 0, "start": 24},
    {"op": "shot", "id": "flexion", "start": 0, "set": "escena", "style": "orbit"}
  ]
}
```

```sh
python cine.py apply mundos/puerto-del-sol -p producciones/animacion.json --file cambios.json --dry-run
python cine.py apply mundos/puerto-del-sol -p producciones/animacion.json --file cambios.json
python cine.py history mundos/puerto-del-sol -p producciones/animacion.json --limit 5
python cine.py diff mundos/puerto-del-sol -p producciones/animacion.json --from 4 --to 5
python cine.py undo mundos/puerto-del-sol -p producciones/animacion.json --steps 1
```

- El lote se valida completo y se escribe una sola vez; si una operación falla no se guarda nada.
- Las revisiones se guardan como copias hermanas en `producciones/.revisions/` (o carpeta configurable), con límite por defecto de 50 y poda explícita.
- `undo` restaura una revisión anterior como nueva revisión (no borra historia).
- `apply` admite las operaciones de autoría más usadas (`edit`, `emit`, `light`, `rule`, `shot`, `event`, `set`, `overlay` cuando exista). No es necesario que cubra comandos de solo lectura.
- Coste esperado: una llamada y un resumen de una línea por operación aplicada, más `changed: false` si no hubo cambios reales.

**Contra el conformismo:** reduce el coste de probar y descartar; el agente puede explorar más sin miedo a romper el plan.

### 5.5 `storyboard`: observación barata

**Propuesta:** un comando que genera una hoja de contactos PNG con N cuadros clave (inicio, cuts, medio, peor cuadro, extremos de movimiento) y devuelve JSON corto.

```sh
python cine.py storyboard mundos/puerto-del-sol -p producciones/animacion.json -o salidas/animacion-story.png --frames 6
```

Respuesta:

```json
{
  "output": "salidas/animacion-story.png",
  "frames": [0, 18, 36, 54, 72, 95],
  "reduced": "192x108 por cuadro",
  "shots": [
    {"shot": 0, "target": "flexion", "technical": "pass", "minVisibility": 1.0, "note": "orbita"}
  ],
  "unmeasured": ["ritmo", "claridad", "estética", "emoción"]
}
```

- Nunca sustituye a `audit`, pero permite que un agente con visión o una persona vea varios momentos en una sola imagen.
- Usa los mismos cuadros y el mismo render que `preview`; no introduce un pipeline distinto.
- No guarda vídeo ni máscaras.

### 5.6 `draft`/`directions`: divergencia barata

**Problema:** `fix` y `compare` optimizan una métrica; el agente acepta la primera opción y todas las producciones se parecen.

**Propuesta:** `draft` genera 2–4 direcciones distintas y baratas (sin renderizar vídeo completo) y devuelve una comparación cualitativa y cuantitativa sin un único ganador.

```sh
python cine.py draft mundos/puerto-del-sol -p producciones/cable.json --directions 3 -o salidas/direcciones
```

Cada dirección es un plan candidato no destructivo más una miniatura/storyboard reducido:

| Dirección | Cámara | Ritmo | Presentación | Compromiso |
|---|---|---|---|---|
| A · Íntima | más cerca, estática, foco en el núcleo | pausado | rótulo breve | menos contexto |
| B · Diagrama claro | amplia y estable, incluye todo el conjunto | medio | etiquetas y llamadas | menos tensión visual |
| C · Dinámica | órbita y acercamiento, más partículas | rápido | rótulos con entrada | más riesgo de oclusión |

- Las direcciones deben diferir en al menos dos ejes (distancia, movimiento, duración, partículas, luz, texto, sonido) y declarar sus compromisos.
- Si el `brief` define `tone` o `free`, las direcciones se filtran o etiquetan contra él; nunca se presenta una sola opción como “la mejor”.
- `draft` no modifica el plan activo; el agente elige con `apply`/`new` o copiando la dirección.
- La selección se puede registrar en `brief.approved` con motivo.

**Contra el conformismo:** convierte la divergencia en una operación de bajo coste y evita que una puntuación geométrica decida el estilo.

### 5.7 Dirección por objetivos múltiples

Ampliar `shot`, `audit` y `fix` para expresar intención, no solo estilo:

- `--ensure ID [ID...]`: todos deben quedar visibles y con área mínima.
- `--min-visible`, `--min-area`, `--safe` aplicados a todos los sujetos obligatorios.
- `--fill`, `--margin`, `--look-room` para composición; `--safe` ya existe.
- `fix`/solver devuelve la mejor cámara que cumple o explica qué restricción lo impide y qué alternativa más cercana existe.
- Se integra con `see` y `audit` existentes; no añade un segundo simulador.

### 5.8 Biblioteca de ingredientes

**Problema:** hoy hay recetas de eventos, reglas, materiales, partículas y conjuntos, pero el agente no puede descubrir por capacidad todo lo disponible ni combinarlo con confianza.

**Propuesta:** `library` indexa y consulta:

- GLB de `modelos/` y `producciones/assets/`: dimensiones, skins, morphs, clips, etiquetas y miniatura.
- Materiales, partículas, conjuntos, recetas y plantillas de toma.
- Ejemplos publicados con su intención, no como únicos modelos a copiar.

```sh
python cine.py library mundos/puerto-del-sol --kind glb --has clip --query "persona"
python cine.py library mundos/puerto-del-sol --kind set --query cable
```

- Las plantillas de toma se guardan como **ingredientes**: cámara + presentación + ritmo + restricciones, no como películas cerradas.
- `apply-template` debe permitir sustituir objetivos, duración y estilo; nunca imponer un único resultado.
- No se indexan ni envían assets externos sin autorización; todo es local y sin red.

### 5.9 Capa audiovisual: presentación y sonido

Añadir al plan secciones opcionales y compatibles:

- `overlays`: títulos, rótulos, llamadas/flechas 2D, textos anclados a ID o a pantalla, con posición, estilo, entrada/salida y zona segura.
- `transitions`: por corte, por ejemplo `cut`, `fade`, `dip`, `wipe`; se aplican al render sin cambiar la lógica de `shots`.
- `audio`: pistas de música y efectos con volumen, bucle, fundido, marcadores y atenuación bajo la voz; audio por frase opcional además de la voz sintética.
- Voces: permitir cualquier voz local de eSpeak NG y audio pregrabado por frase; el motor sigue sin necesitar red ni credenciales. Las voces externas solo como adaptador local explícito.

Reglas:

- Todos los campos son opcionales; sin ellos el comportamiento 0.9.4 no cambia.
- `preview` y las máscaras pueden ignorar overlays/audio; `storyboard` y `render` los muestran.
- `pack` incluye los archivos de audio referenciados por hash, igual que los GLB.

### 5.10 Primitivas de diagrama y etiquetas

Ampliar los conjuntos (`sets`) para explicadores:

- Primitivas nativas: `cylinder`, `tube`, `cone`, `plane` de una cara, `line`, `arrow`.
- Etiquetas 3D ancladas a una entidad o punto, orientadas a cámara.
- Grupos con transformación conjunta y estilos de arista.
- Validación de presupuesto de geometría y de máscaras; sin código ejecutable.

No sustituye GLB: los GLB siguen siendo el vehículo para modelos importados complejos y animados.

### 5.11 Render incremental, reanudable y multi-formato

- Caché por plano/cuadro basada en hash de entradas relevantes (plan, mundo, assets, opciones de render, resolución).
- `render --resume` reanuda desde el último segmento válido; `render --reuse` reutiliza planos cuyo hash no cambió.
- Estimación previa de coste (`status.budget`) y poda de caché con límite configurable para respetar RAM/disco.
- Render multi-formato desde el mismo plan (`--format 9:16,16:9,1:1`) con reencuadre validado por formato; nunca sustituye a `audit` por aspecto.
- En 2 CPU el ahorro de no re-renderizar planos intactos es una mejora directa de autonomía.

### 5.12 Ergonomía para agentes

- `inspect --capabilities` o `help --tasks`: índice por tarea (“explicar”, “aislar”, “animar GLB”, “añadir escombros”, “revisar”).
- `--brief`/`--fields`/`--limit` en las salidas grandes; por defecto se mantienen los campos actuales para no romper consumidores.
- Errores con `hint` y siguiente comando sugerido, sin volcar stack traces ni rutas internas innecesarias.
- `changed: false` y salida mínima cuando una operación no modifica nada.
- `doctor --profile`: recordatorio de 2 CPU/7,8 GiB/sin GPU y prueba de rendimiento opcional.

## 6. Fases de implementación

Cada fase termina con pruebas, documentación, actualización de versión y verificación del kit. Las fases son incrementales; ninguna borra lo existente.

### Fase 0 · Línea base y salvaguardas

- Etiquetar 0.9.4 como referencia congelada.
- Medir con agentes independientes una tarea común (por ejemplo, explicar el cable en 8 s) y registrar: llamadas, tokens, tiempo, uso de valores por defecto, si revisó imagen, si probó más de una dirección.
- Definir el protocolo de evaluación ciega y las métricas de la sección 7.
- No añadir capacidades todavía.

**Salida:** informe de línea base y pruebas de conformismo reproducibles.

### Fase 1 · Honestidad, lote y observación barata (0.10.0)

- `brief`, `status`.
- Campos aditivos de honestidad en `audit`/`fix`/`compare`.
- `apply`, `history`, `undo`, `diff`.
- `storyboard`.
- `hint` en errores más comunes.
- Índice de tareas en `START_HERE.md` y `--help`.

**Criterios de aceptación:**

- Un lote de 20 operaciones se aplica o se rechaza en una sola llamada; `undo` restaura el plan byte a byte.
- `storyboard` produce una imagen con 4–9 cuadros clave y metadatos; no altera el plan.
- `audit`/`fix` mantienen todos los campos anteriores y añaden `scope`, `unmeasured`, `briefCoverage`, `defaultsUsed`.
- Las 85 pruebas previas siguen pasando; nuevas pruebas cubren lote, undo, storyboard y honestidad.
- El tamaño de salida de `status` es compacto (objetivo orientativo: menos de 1.500 tokens).

### Fase 2 · Divergencia y dirección por objetivos (0.11.0)

- `draft`/`directions` con 2–4 alternativas divergentes y miniaturas baratas.
- `brief.approved` y cobertura de brief.
- `compare`/`fix` con compromisos explícitos y alternativas viables, no solo primer `pass`.
- `shot`/`audit`/`fix` con `--ensure` y umbrales multi-sujeto.

**Criterios de aceptación:**

- `draft --directions 3` produce tres direcciones distintas en al menos dos ejes medibles y ninguna se presenta como única ganadora.
- Un brief con `mustShow` incompleto aparece como cobertura parcial, no como `pass` creativo.
- Pruebas con dos sujetos verifican que `fix` no sacrifica uno para mejorar el otro sin avisar.

### Fase 3 · Lenguaje audiovisual (0.12.0)

- `overlay`/`title`/`callout`, `transition`, `audio`.
- Voces locales configurables y audio por frase.
- Plantillas de presentación como ingredientes.

**Criterios de aceptación:**

- Un plan 0.9.4 sin estas secciones renderiza exactamente igual.
- `render` valida duración/streams de audio y subtítulos; `pack` incluye assets referenciados.
- `storyboard` refleja rótulos y transiciones.
- Pruebas de píxeles y audio para al menos una transición, un rótulo y una mezcla con atenuación.

### Fase 4 · Biblioteca, primitivas y rendimiento (0.13.0)

- `library` indexada y búsqueda por capacidades.
- Primitivas de diagrama y etiquetas 3D.
- `render --resume`/`--reuse` y multi-formato.
- `doctor --profile`.

**Criterios de aceptación:**

- `library` responde consultas por tipo, etiqueta, clip o dimensiones sin abrir GLB manualmente.
- Un render interrumpido se reanuda sin perder segmentos válidos; un cambio en un plano reutiliza los demás.
- El uso de memoria y tiempo se mantiene dentro del perfil 2 CPU/7,8 GiB; se documenta la medición.

### Fase 5 · Evaluación anticonformista y ajuste

- Repetir el benchmark de Fase 0 con agentes nuevos.
- Comparar éxito, coste, intervención humana, revisión visual y diversidad.
- Ajustar fricciones o eliminar funciones que solo añadan pasos sin mejorar resultados.

## 7. Cómo mediremos el éxito (y que no se convierta en otra métrica que optimizar)

### Métricas de capacidad y ahorro

- Tasa de tareas completadas sin intervención humana.
- Llamadas, tokens, tiempo de reloj y tiempo de render por tarea.
- Errores recuperados sin ayuda y número de reintentos.
- Uso de CPU/RAM dentro de 2 CPU y 7,8 GiB.
- Regresiones de compatibilidad: planes y pruebas anteriores.

### Métricas de libertad y anticonformismo

- **Diversidad de resultados:** distancia entre deliverables de ejecuciones independientes con el mismo brief (variación de encuadre, ritmo, paleta, uso de audio/rótulos, duración de planos). No se premia “usar más funciones”, sino que los resultados que pasan sean distintos y adecuados.
- **Convergencia prematura:** porcentaje de ejecuciones que exportan tras el primer `pass` técnico sin `storyboard`, sin revisión visual y sin considerar alternativa. Objetivo: reducirla de forma sostenida.
- **Cobertura de brief:** logrado / exigido en `mustShow` y restricciones verificables.
- **Conciencia de límites:** presencia de `unmeasured` y de supuestos en las decisiones; no se puntúa como éxito ocultar lo no medido.
- **Calidad ciega:** evaluación humana ciega de claridad, ritmo, adecuación al brief y acabado; es el contrapeso obligatorio a las métricas de diversidad.

### Regla anti-Goodhart

Ninguna puntuación única decide el éxito global. Si una métrica de diversidad sube pero baja la calidad ciega, el cambio se rechaza. Si una capacidad aumenta el número de llamadas sin mejorar calidad o tiempo hasta el primer resultado válido, se simplifica o se elimina.

### Protocolo mínimo de evaluación

1. Tres encargos con brief distinto (explicador, demostración de producto, pieza vertical breve).
2. Dos sesiones nuevas de agente por encargo, sin historial, con el kit y la misma documentación.
3. Registrar llamadas, tokens, tiempo, intervención humana y artefactos.
4. Evaluación humana ciega de los vídeos finales y de las hojas de contacto.
5. Repetir tras cada fase; publicar solo conclusiones agregadas.

## 8. Compatibilidad y versionado

- El formato de mundo no cambia.
- El plan sigue siendo formato 1 con campos opcionales nuevos (`brief`, `revisions` fuera del plan, overlays, transitions, audio).
- Los campos y comandos actuales se mantienen; las novedades son aditivas.
- Las revisiones se guardan fuera del plan activo y nunca modifican el mundo base.
- Cada fase actualiza versión menor, pruebas, guías, `README.md`, `START_HERE.md`, kit y verificación de entrega, como en 0.9.2–0.9.4.
- Los planes antiguos deben abrir y renderizar sin migración; si una función nueva requiere migración, debe ser explícita y opcional.

## 9. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Exceso de opciones y tokens | Divulgación progresiva: `status` compacto; brief/direcciones opcionales; ayuda por tareas; no obligar a leer todos los documentos. |
| Burocracia que frene al agente | Nada de aprobaciones obligatorias; `render` y `pack` siguen funcionando sin brief ni revisión creativa. |
| Diversidad superficial o aleatoria | Las direcciones se juzgan con calidad ciega y adecuación al brief; no se premia variar por variar. |
| Plantillas que crean un nuevo canon | Plantillas como ingredientes descomponibles; library con varios estilos; ejemplos publicados como referencia, no como respuesta única. |
| `fix`/ranking siguen imponiendo un estilo | Etiquetas de compromiso, alternativas visibles y opción de explorar direcciones antes de aceptar. |
| Goodhart en métricas | Separar técnico de creativo; revisión humana ciega; ninguna métrica única de éxito. |
| Sobrecoste en 2 CPU / 7,8 GiB | Storyboard y draft a baja resolución; caché con límite; medir tiempo y memoria en cada fase. |
| Complejidad de audio y overlays | Sección aislada y opcional; sin cambios al render cuando no se usan; pruebas de regresión visual. |
| Pérdida de trabajo por experimentos | `apply` atómico, revisiones, `undo` y `diff`; los borradores `draft` no pisan el plan activo. |

## 10. Fuera de alcance de este plan

- Editor gráfico humano o interfaz visual completa.
- GPU, PBR real, sombras físicas o motores alternativos.
- Fractura automática de mallas y colisiones de partículas contra geometría arbitraria.
- Servicios de voz en la nube o autenticación externa.
- Telemetría remota; las métricas de evaluación son locales y reproducibles.
- Convertir el motor en una colección de plantillas cerradas que produzcan siempre el mismo corto.

## 11. Primer sprint concreto (Fase 1)

1. Definir el esquema de `brief` y sus pruebas de compatibilidad.
2. Implementar `status` reutilizando `inspect`, `audit`, `blocks` y el cálculo de valores usados; salida compacta.
3. Añadir campos `scope`, `unmeasured`, `briefCoverage` y `defaultsUsed` a `audit`/`fix`; conservar `status`.
4. Implementar `apply` para `edit`, `emit`, `light`, `shot`, `event`, `set`; validación atómica y `changed`.
5. Añadir revisiones hermanas, `history`, `undo`, `diff`.
6. Implementar `storyboard` reutilizando `preview` y el muestreo de cuadros clave.
7. Añadir `hint` a los errores más frecuentes de `apply`, `shot`, `edit` y `audit`.
8. Reorganizar `START_HERE.md` con un índice por tareas y enlazar el plan.
9. Escribir pruebas nuevas y mantener las 85 existentes.
10. Empaquetar y verificar el kit de la nueva versión.

## 12. Criterio de cierre

El plan habrá cumplido su objetivo cuando un agente nuevo, con el mismo brief y el mismo presupuesto, pueda:

- llegar antes a un resultado técnicamente válido;
- entender sin ambigüedad qué queda sin medir;
- explorar al menos dos direcciones distintas sin un coste desproporcionado;
- elegir y modificar ingredientes sin editar código del motor;
- recuperarse de un error sin intervención humana;
- y entregar producciones que no sean todas la misma película, sin que la herramienta le haya obligado a pasar por un cuestionario.
