# Reacciones programables · 0.8.1

Usa rule para modificar el plan, rules para explicar lo ocurrido y check para detectar problemas. Una regla se activa una vez, en el primer cuadro que cumple su condición. El motor vuelve a calcular los disparos al abrir el plan. Saltar a un cuadro no requiere reproducir los anteriores.

## Prueba rápida

Desde la carpeta de cine.py, detén un coche al acercarse a la fuente y hazlo subir durante dos segundos. Confirma primero los IDs mediante inspect y query en mundos desconocidos.

```sh
python cine.py new mundos/puerto-del-sol -o producciones/prueba-reglas.json
python cine.py rule mundos/puerto-del-sol llegada -p producciones/prueba-reglas.json --near car-02 fuente 10.35 --id car-02 --stop
python cine.py rule mundos/puerto-del-sol subir -p producciones/prueba-reglas.json --after llegada --id car-02 --move 0 0 5 --duration 2 --delay 0.1 --dry-run
python cine.py rule mundos/puerto-del-sol subir -p producciones/prueba-reglas.json --after llegada --id car-02 --move 0 0 5 --duration 2 --delay 0.1
python cine.py rules mundos/puerto-del-sol -p producciones/prueba-reglas.json --name subir
python cine.py query mundos/puerto-del-sol -p producciones/prueba-reglas.json --id car-02 -f 150
```

El montaje incluido en producciones/reaccion.json ya contiene cuatro reglas. Examínalas con `python cine.py rules mundos/puerto-del-sol -p producciones/reaccion.json --name llegada`. Reproduce el ejemplo con `python cine.py render mundos/puerto-del-sol -p producciones/reaccion.json --ss 2 -o salidas/reaccion.mp4`.

## Crear una secuencia

Escribe un mapa de reglas JSON y usa rule MUNDO -p PLAN --file RUTA. Si pasas un nombre después de MUNDO, el archivo contiene solo el cuerpo de esa regla. --replace sustituye nombres existentes. Usa rule MUNDO NOMBRE -p PLAN --remove para eliminar una regla sin dependientes. También puedes editar el objeto rules directamente en el plan. No se ejecuta código externo.

```json
{
  "pulso": {
    "when": {"all":[{"at":"1s"},{"near":["car-02","fuente",11]}]},
    "steps": [
      {"env":{"light":0.3,"lightColor":[0.6,0.65,1]}, "duration":1},
      {"kind":"lamp","set":{"emissive":true},"at":0,"stagger":0.08,"jitter":0.04},
      {"emit":{"preset":"sparks","parent":"fuente","pos":[0,0,4],"burst":65}}
    ],
    "seed": 27
  },
  "eco": {
    "when":{"after":"pulso"}, "repeat":2, "gap":0.3,
    "steps":[
      {"id":"fuente","move":[0,0,1],"duration":0.5,"ease":"out"},
      {"id":"fuente","move":[0,0,-1],"duration":0.5,"ease":"in"}
    ]
  }
}
```

Cada paso empieza al terminar los anteriores. at dentro del paso indica segundos desde el inicio de la secuencia y permite hacer pasos simultáneos. delay suma una espera. duration, gap, jitter y stagger se expresan en segundos y se redondean a cuadros. repeat cuenta ejecuciones totales. Cada emisión se dispara al inicio de su paso y no bloquea los siguientes. Para esperar a que desaparezca añade un delay. Las propiedades mantienen el último valor hasta otra acción.

## Condiciones en when

| Clave | Valor |
|---|---|
| at | Cuadro absoluto, marcador o cadena de segundos como "2s". Sin condición, inicio en 0. |
| event / after | Nombre de evento existente que empieza / nombre de regla que termina. No se admiten ciclos de after. |
| near | [ID, ID, metros]. Distancia 3D entre centros de las cajas. |
| contact | [ID, ID]. Las cajas mundiales se tocan o solapan. Aproximación por cuadro, puede omitir cruces rápidos. Tanto near como contact requieren entidades activas. |
| state | [ID, campo, operador, valor]. Campos x, y, z del pivote mundial, height, heading, pitch, roll, alpha, visible, emissive o material. visible indica activación de la entidad. |
| ambient | [campo, operador, número]. brightness es la luminancia del multiplicador ambiental RGB. También admite fog, flash, rain y wind. |
| all / any | Lista de condiciones. Se requieren todas o basta una. |

Los operadores numéricos son ==, !=, <, <=, > y >=. Booleanos y nombres de materiales admiten == y !=. Las condiciones pendientes observan el estado del mismo cuadro tras cada ronda de cambios. Una regla disparada no vuelve a entrar por un ciclo de condiciones.

## Operaciones por paso

- Selecciona raíces por id, ids, kind o tag. stagger desfasa en orden de ID y jitter suma un retardo pseudoaleatorio reproducible con seed. Los hijos heredan las transformaciones.
- move recibe un desplazamiento XYZ en metros desde la posición al empezar el paso. away recibe [ID, distancia] y desplaza en horizontal alejándose del origen. No calcula rutas ni evita obstáculos. stop congela posición, orientación y instante del clip nativo.
- set admite valores finales de pos, heading, pitch, roll, scale, tint, visible, emissive, material y alpha efectiva. env modifica los campos de ambiente de CONTROLES.md. light identifica una luminaria existente y values contiene sus campos numéricos o RGB. Los colores son listas RGB de 0 a 1.
- ease admite smooth por defecto, linear, in, out y step. Las propiedades discretas cambian al terminar. Una acción sustituye la pista de la propiedad afectada a partir de su inicio. Si dos coinciden, la última programada prevalece y se informa el conflicto.
- emit contiene los datos de un emisor de PARTICULAS.md con preset opcional. Admite todos sus parámetros salvo start. La vida de las partículas puede extenderse más allá de la regla. Se mantiene el presupuesto de partículas del plan.

## Diagnóstico

rules muestra timeline en cuadros inclusivos. untriggered indica condiciones no alcanzadas. truncated indica secuencias que exceden el montaje. conflicts cuenta escrituras simultáneas o transiciones interrumpidas. Con --name se obtiene la definición y la traza de acciones, con --limit se controla su longitud y con -f se filtra por cuadro. sample incluye activeRules durante las secuencias. Los valores finales pueden persistir después. Las máscaras de audit y see incluyen las partículas y transparencias con su alfa real. Verifica los cuadros críticos con preview.

El motor admite por plan 128 reglas, hasta 128 pasos por regla y 256 repeticiones. La expansión permite 20 000 acciones por regla y 30 000 en total. Las comprobaciones espaciales se resuelven al cargar. En planes largos el coste crece con los cuadros y las condiciones pendientes.
