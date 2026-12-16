# Evaluación PAL · Fase 5

Este documento registra la evaluación de la Fase 5 del Plan Agente Libre. Separa tres niveles para no confundir evidencia:

1. **Línea base guionizada** (`herramientas/evaluar_pal.py`): reproducible, automática, sin LLM.
2. **Ensayos con agentes independientes**: sesiones nuevas con el kit extraído y encargos breves.
3. **Revisión humana ciega**: un revisor externo puntúa los vídeos sin saber qué ensayo es cuál.

## 1. Línea base guionizada

Comando:

```sh
python herramientas/evaluar_pal.py
```

Resultado en `salidas/evaluacion-pal.json` (mismo mundo sintético y mismo encargo para dos políticas):

| Política | Llamadas | Tiempo | Bytes de respuesta | Brief | Direcciones | Storyboard | Estado técnico | Defaults usados |
|---|---:|---:|---:|---|---:|---|---|---|
| Directa | 4 | 0,87 s | 1.811 | No | 0 | No | pass | cámaras automáticas, sin brief, sin rótulos, sin audio |
| PAL | 12 | 3,46 s | 12.141 | Sí | 3 distintas | Sí | pass | cámaras automáticas, sin audio |

Lectura:

- La política directa es más barata y ya obtiene `pass` técnico. Es exactamente el atajo que el Plan Agente Libre quiere hacer visible: `pass` no dice nada sobre brief, alternativas, rótulos o revisión.
- La política PAL gasta más llamadas porque declara brief, explora tres direcciones distintas, registra la elegida, genera storyboard, añade un rótulo y exporta en dos formatos con caché. Su valor no es “hacer más”, sino dejar rastro verificable de intención, divergencia y observación.
- Estas cifras no son tokens de un LLM ni calidad estética; son una línea base estructural.

## 2. Ensayos con agentes independientes

Diseño: tres sesiones de agente nuevas, cada una en una copia aislada del kit `kit-agente-0.13.1-win64-py313.zip` extraído en una carpeta temporal propia, con dependencias offline instaladas y sin acceso al repositorio original ni a los demás ensayos. Cada sesión recibió un brief distinto y la obligación de registrar cada llamada a `cine.py`, su informe y su MP4.

| Ensayo | Encargo | Llamadas registradas | Estado técnico | MP4 | Evidencia persistente |
|---|---|---:|---|---|---|
| A | Explicar el interior de una cañería con agua (vertical, 8 s) | 90 (78 ok, 12 fallidas recuperadas) | review (contactos/oclusión del diagrama) | 720×1280, 24 fps, 192 cuadros, 8 s, H.264+AAC | `salidas/ensayos-pal/trial-a/entrega/` |
| B | Presentar la Torre del Reloj como protagonista (vertical, 8 s) | 100 (91 ok, 9 fallidas recuperadas) | pass | 720×1280, 24 fps, 192 cuadros, 8 s, H.264+AAC | `salidas/ensayos-pal/trial-b/entrega/` |
| C | Fuente + coche con partículas y transición (vertical, 6 s) | 92 (90 ok, 2 fallidas; 90 en registro) | review (contactos AABB estáticos y oclusión parcial de la fuente) | 720×1280, 24 fps, 144 cuadros, 6 s, H.264+AAC | `salidas/ensayos-pal/trial-c/entrega/` |

Cada carpeta contiene `final.mp4`, `hoja.png`, `informe.json`, `registro.jsonl`, `plan.json` y `brief.json`. El agregado está en `salidas/evaluacion-agentes-pal.json`.

### Qué usaron realmente los agentes

- **Los tres** usaron `brief`, `status`, `storyboard`, `audit` o `fix`, `overlay`, `transition` y `audio`. Los tres entregaron MP4 con audio y rótulos, lejos del mínimo técnico.
- **A** usó `draft` (3 direcciones, eligió C · Dinámica), `apply` (6 revisiones), `fix`, `render --reuse`, primitivas de tubo, crossfade y audio con música + 2 efectos. 12 rótulos de una línea.
- **B** usó `library`, `draft` (A y C ocultaban la torre; construyó una dirección híbrida propia a partir de B), `overlay` con llamada anclada, `dip` y `crossfade`, y música sintetizada a 90 BPM sincronizada con cortes de 64 cuadros. No usó `fix`.
- **C** no usó `draft`; eligió manualmente una estructura de tres planos, usó `fix` y `audit` varias veces, 5 emisores de partículas, `wipe` y `flash`, y audio. Hizo dos ediciones directas del JSON permitidas por el contrato.

### Hallazgos de los ensayos (evidencia para la siguiente iteración)

Bugs reales encontrados por agentes y corregidos después en el kit:

1. `overlay --fade` se parseaba como decimal y la validación exigía entero (6 fallos en B, 1 en C).
2. Los saltos de línea `\n` en rótulos ASS mostraban solo la primera línea; ahora se traducen a `\N`.
3. La proyección de llamadas ancladas invertía el roll y tenía un factor 2 erróneo; corregido y cubierto con prueba.
4. `draft` fallaba con planos de objetivo por coordenadas; ahora omite la métrica de sujeto y lo declara.
5. `--fields` con un campo inexistente ahora lista los campos disponibles.

Fricciones que permanecen como insumo de diseño:

- `brief.format` rechaza claves extra (`fps`, `frames`, `size`) y `brief.mustShow` solo acepta IDs de entidad, no conceptos; los agentes tuvieron que adaptar el brief.
- Los agentes hicieron 90–100 llamadas: la libertad se paga en descubrimiento y depuración. Hay margen para `status.next` más dirigido y mejores ayudas de `query`.
- `technicalStatus: review` en A y C proviene de heurísticas conservadoras (piezas del diagrama que se tocan, flujo dentro de una tubería translúcida, contactos AABB estáticos). Sin revisión humana no se puede distinguir defecto real de falso positivo.
- A echó en falta primitivas curvas (esferas, toros, codos); resolvió los codos con intersecciones de tubos.
- El incidente de entorno de este ensayo (copias de `trial-*` en `%TEMP%` en vez de `%TEMP%/pal-trials/`) hizo que A trabajara en la raíz del kit y que B/C se aislaran en subcarpetas propias. No afectó a los MP4, pero debe corregirse en la próxima ejecución para un aislamiento limpio.

## 3. Revisión humana ciega

Procedimiento:

```sh
python herramientas/preparar_revision_ciega.py <carpeta_trials> salidas/revision-ciega
```

Genera:

- `salidas/revision-ciega/video-N.mp4` y `video-N-hoja.png` (seis cuadros clave extraídos del MP4).
- `salidas/revision-ciega/LEEME.md` con los briefs y la escala.
- `salidas/revision-ciega/plantilla-revision.json` para que el revisor puntúe claridad, ritmo, adecuación al brief, acabado y originalidad (1–5; 0 = no aplica/no juzgable).
- `salidas/revision-ciega-clave.json` fuera de la carpeta del revisor, con la relación etiqueta ↔ ensayo.

La revisión humana es la parte que **no puede completar el propio agente**: requiere una persona que vea los vídeos y rellene la plantilla. Hasta que exista, el estado de calidad estética se mantiene como `pendiente de revisión humana` y no se usa para declarar éxito de calidad.

### Revisión ciega recibida

El revisor humano externo devolvió `revision-completada.json` (fecha 2026-12-15, revisor anónimo). Se guardó una copia en `salidas/revision-ciega/revision-completada.json`; la agregación reproducible está en `salidas/evaluacion-final-pal.json` mediante `herramientas/agregar_revision_ciega.py`.

Escala: 1 muy deficiente … 5 excelente; 0 = no aplica/no juzgable.

| Vídeo | Ensayo | Brief | Claridad | Ritmo | Adecuación | Acabado | Originalidad | Media | Estado técnico |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| video-1 | A · cañería | A | 5 | 5 | 5 | 4 | 5 | 4,80 | review |
| video-2 | B · Torre | B | 5 | 5 | 5 | 5 | 4 | 4,80 | pass |
| video-3 | C · fuente + coche | C | 5 | 4 | 5 | 5 | 4 | 4,60 | review |
| **Media** | | | **5,00** | **4,67** | **5,00** | **4,67** | **4,33** | **4,73** | |

Comentario del revisor (video-1):

> «Mejoraría las conexiones de las cañerías, ahora mismo son muy simples y si lo miras con atención no tienen sentido.»

Lectura de la revisión:

- Los tres vídeos se entienden y cumplen el brief; la nota más baja es originalidad (4,33), no claridad ni adecuación.
- El único comentario cualitativo señala las **uniones de tuberías** del explicador como demasiado simples. Coincide con la limitación que declaró el agente A: el motor no tiene esferas, toros ni codos curvos y resolvió los codos con intersecciones de tubos. Es la primera mejora de capacidad sugerida por la evaluación humana.
- Los vídeos A y C obtuvieron `technicalStatus: review` por heurísticas geométricas conservadoras y aun así fueron valorados con 4,8 y 4,6 de media. La revisión humana es imprescindible para no confundir un falso positivo de contacto/oclusión con un defecto visible.
- El alcance es un **piloto**: un revisor, tres vídeos y una sesión de agente por encargo, no las dos sesiones por encargo del protocolo ideal ni una muestra estadísticamente representativa. No se usa para declarar superioridad general de PAL.
- La revisión no justifica retirar ninguna función PAL: las tres sesiones usaron de forma natural brief, status, storyboard, overlay, transition y audio; A y B usaron draft. Sí deja como siguientes mejoras: uniones/codos curvos y reducir el coste de 90–100 llamadas por pieza.

## 4. Criterio de lectura

- No se declara que PAL “hace mejores vídeos” solo porque aumente llamadas o diversidad estructural.
- Si los ensayos independientes no usan las funciones PAL, el problema es de descubrimiento o de coste, no del agente.
- Si la revisión ciega muestra resultados peores o iguales con más coste, se simplifican las funciones que solo añadan pasos.
- Toda conclusión debe indicar qué parte es medida, qué parte es guionizada y qué parte proviene de la revisión humana.

## 5. Conclusión de la Fase 5

La Fase 5 se ejecutó como piloto: línea base guionizada + tres sesiones nuevas de agente con el kit extraído + revisión humana ciega de un revisor. Los resultados están en `salidas/evaluacion-pal.json`, `salidas/evaluacion-agentes-pal.json` y `salidas/evaluacion-final-pal.json`.

No hay evidencia para retirar funcionalidades de PAL. Las mejoras priorizadas por la evidencia son:

1. **Uniones de tuberías y primitivas curvas**: esfera, toro, codos o tubo por polilínea con empalmes; el revisor señaló las conexiones del explicador.
2. **Reducir fricción y llamadas**: 90–100 llamadas por pieza; el brief podría aceptar claves extra (`fps`, `frames`, `size`) y `mustShow` conceptos además de IDs; `status.next` puede ser más dirigido.
3. **Repetir el piloto con dos sesiones por encargo y más revisores** antes de cualquier conclusión estadística; corregir además el incidente de carpetas temporales para garantizar aislamiento limpio.
4. **Mantener la separación técnico/creativo**: A y C con `review` técnico recibieron buena valoración humana; conviene afinar umbrales o falsos positivos de contactos/oclusión en diagramas.
