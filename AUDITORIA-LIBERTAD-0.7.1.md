# Auditoría de libertad creativa · Motor 0.7.1

**Objetivo.** Un agente que recibe un mundo desconocido debe poder descubrir, combinar, modificar, evaluar y compartir sus propias soluciones. Se revisaron la CLI, el contrato JSON, los módulos de motor y la biblioteca de Puerto del Sol. Las propuestas siguientes aún no forman parte de la API.

## Hallazgo principal

El motor es flexible para editar entidades. El agente pierde autonomía al coordinar varias pistas, definir comportamientos o controlar las cámaras y el entorno. Por ejemplo, puede crear un material propio, pero la lluvia, el tono de tormenta y los rayos comparten una operación. Una nueva receta de eventos está limitada a combinar cuatro operaciones existentes.

## Mapa de decisiones

| Área | Qué puede hacer hoy | Qué conviene abrir al agente | Atajos que conservaría o añadiría |
|---|---|---|---|
| Luz y color | Animar intensidad global y cielo por JSON, tinte y emisión por objeto | RGB e intensidad separados, dirección, luces locales, alcance, conos, anclajes y grupos afectados | Día, noche, amanecer, estudio |
| Cielo y clima | Fondo RGB, apagón y tormenta con parámetros | Degradado, sol y luna orientables, niebla por distancia, nubes, viento, lluvia y relámpagos independientes | Despejado, tormenta, eclipse |
| Cámara | Siete estilos, posiciones inicial y final, seguimiento y FOV fijo por toma | Curvas de posición, mirada, FOV y giro, ancla del sujeto, encuadre de grupos, vibración y transición | Órbita, seguimiento, travelling |
| Tiempo y montaje | Claves por propiedad, una interpolación para toda la pista y cortes por fotograma | Marcadores en segundos y cuadros, curvas por tramo, bucles, desfase, retiming, pistas reutilizables y transiciones | Entrada suave, caída, pulso |
| Objetos y geometría | Cajas, copias, GLB rígidos y jerarquías de objetos creados | Primitivas, curvas y extrusiones, pivotes editables, grupos reutilizables con hijos y conversión local/global | Tubo, columna, cartel |
| Materiales | Capas RGB, patrones, emisión, opacidad y cambio por nombre | Seleccionar partes y ranuras del GLB, animar parámetros y mezclar materiales sin saltos | Paletas y biblioteca propia |
| Actores | Clips nativos, giro a un objetivo al editar, huida colectiva | Mirada continua, articulaciones, rutas, gestos, clips y acciones por grupo con variación reproducible | Caminar, mirar, celebrar |
| Eventos y comportamiento | Recetas de blackout, storm, levitate y stampede | Componer pistas, condiciones, esperas, disparadores por proximidad y acciones sobre selecciones | Apagón, estampida, levitación |
| Efectos y movimiento | Lluvia y rayos específicos, desplazamientos por claves | Emisores con forma, tasa, vida, tamaño, color, gravedad, arrastre, semilla y límites | Polvo, agua, humo, chispas |
| Mundo y colocación | IDs, etiquetas, cajas y búsqueda sobre apoyos planos declarados | Consultas por región y relación, apoyos de malla, anclas, zonas transitables y comprobación del grupo completo | Cerca de, encima de, camino libre |
| Percepción y autocorrección | Máscaras opacas, revisión por sujeto, colisiones aproximadas y márgenes verticales fijos | Condiciones por varios objetivos y regiones, márgenes configurables, brillo y contraste por sujeto, continuidad y advertencias por incertidumbre | Rostro legible, producto completo |
| Sets y reutilización | Un mundo por plan, recursos incrustados o empaquetados | Sets aislados por plano, capas visibles y colecciones importables con referencias por rol | Diagrama, interior, detalle |
| Audio y texto | Vídeo sin audio, revisión opcional de márgenes | Narración, pistas, ganancia, fundidos, marcadores, subtítulos y estilos con anclaje | Voz protagonista, subtítulos verticales |
| Acabado y salida | MP4 H.264, PNG, aspecto, tamaño y supermuestreo | Exposición y gradación, guías, exportación por intervalos y perfiles editables de coste y calidad | Borrador, vertical, horizontal |
| Extensibilidad | JSON de materiales y eventos, biblioteca, CLI y ZIP | Contrato consultable de campos, unidades y límites, recetas parametrizadas, validación y migración de versiones | Plantilla mínima y ejemplo por módulo |

## Primera prioridad · luz y atmósfera

Los puntos de control actuales son motor/scene.py (validación), motor/effects.py (ambiente), motor/events.py (operaciones), motor/render.py (color, emisión) y motor/weather.py (lluvia y rayos).

En pruebas en memoria sobre Puerto del Sol, light igual a 0,4 produjo RGB [0,4; 0,4; 0,4]. Cambiar sky mantuvo la luz blanca. La validación rechazó light como vector, lightColor y fog. También rechazó FOV animado, roll y ease en una cámara manual. En el código de blackout el multiplicador nocturno es (0,19, 0,27, 0,54). Las reglas lights seleccionan caras por tipo y color, sin iluminar objetos cercanos. El color solar y el tono de tormenta están fijados en código.

**Diseño recomendado.** Día y noche deben ser recetas editables. Al aplicarlas, guardar una copia de sus valores efectivos en el plan. Una edición posterior cambia solo los campos pedidos. Separar la apariencia nocturna de la acción de apagar luminarias. Conservar el comportamiento de recetas antiguas y de environment.light escalar. Permitir colores HEX en CLI y RGB normalizado en JSON. Documentar el espacio de color y la conversión.

Ejemplo conceptual de un plan nuevo, todavía sin implementar, con luz cálida que pasa a violeta mientras el cielo conserva su tono.

```json
{
  "environment": {
    "sky": [0.07, 0.10, 0.22],
    "light": 0.55,
    "lightColor": {
      "keys": [[0,[1,0.68,0.35]], [48,[0.55,0.35,1]]],
      "ease": "smooth"
    }
  }
}
```

El preajuste resuelto aporta valores iniciales. Las pistas explícitas los modifican. Cada evento declara los canales que afecta y si sustituye, suma o multiplica. Una consulta debe explicar el valor efectivo, su origen y posibles conflictos. El objeto emisivo conserva su color propio. Emitir luz sobre los vecinos requiere además una fuente vinculada.

## Orden de implementación sugerido

1. **Color y entorno.** RGB ambiental, intensidad, cielo y clima independientes. Recetas editables, inspección por cuadro, exportación y prueba de compatibilidad. Mantener el camino barato de multiplicación RGB por entidad.
2. **Tiempo y cámaras.** Compartir el evaluador de curvas entre entidades, cámaras y ambiente. Permitir objetivos relativos, anclas y cambios de óptica sin generar listas de fotogramas a mano.
3. **Composición de acciones.** Selectores por rol, repetición, desfase, disparadores acotados y semillas. Reutilizar esta base para emisores, personajes, luces vinculadas y efectos. Añadir pruebas de visibilidad, exposición y coste a cada módulo.
4. **Producción completa.** Pistas de voz y texto, sets independientes, montaje por marcadores y salida por intervalos. Ampliar geometría y animación GLB según las fricciones observadas en producciones reales.

## Pruebas de aceptación propuestas

- Partir de noche, cambiar la iluminación a magenta y mantener idénticos cielo, lluvia y materiales. Probar también lluvia diurna sin oscurecer la escena.
- Animar la luz sin alterar el color de un GLB emisivo. Verificar con datos RGB de una imagen pequeña, además de consultar el estado.
- Seguir a dos sujetos con zoom suave y conservarlos dentro de márgenes elegidos por el agente. Si el encuadre falla, devolver el sujeto, los cuadros y la causa.
- Crear un efecto que no figure en la biblioteca y reutilizarlo en otro mundo cambiando únicamente las referencias a roles. Ejecutar la producción empaquetada sin archivos de autoría externos.
- Comparar planes antiguos y nuevos con dos procesadores lógicos, sin GPU y límite externo de 7,8 GiB. Registrar carga, segundos por cuadro, memoria máxima y coste de análisis. Probar primero luz por objeto y reservar el cálculo por vértice o las sombras para planos que lo necesiten. Aún no se ha medido el coste de esas funciones futuras.

**Criterio de entrega.** Cada capacidad debe poder descubrirse, previsualizarse sin escritura, parametrizarse, consultarse por fotograma y exportarse. Mantener las recetas como datos portables. La auditoría no modifica el motor ni los mundos.
