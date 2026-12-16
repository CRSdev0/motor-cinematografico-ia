# Biblioteca de recetas · 0.8.2

Una receta combina reglas, emisores, luces y materiales. Se expande al editar el plan. Para renderizar o compartir con pack basta el plan y sus recursos habituales. El mundo original permanece intacto.

## Descubrir, adaptar y comprobar

Desde el directorio de cine.py ejecuta este ejemplo sobre un plan nuevo. En otro mundo sustituye car-02 por una raíz que encuentres con query.

~~~sh
python cine.py recipes
python cine.py recipes impulso
python cine.py new mundos/puerto-del-sol -o producciones/vuelo.json
python cine.py apply-recipe mundos/puerto-del-sol impulso -p producciones/vuelo.json --param objetivo car-02 --param altura 6 --param inicio 1s --dry-run
python cine.py apply-recipe mundos/puerto-del-sol impulso -p producciones/vuelo.json --param objetivo car-02 --param altura 6 --param inicio 1s
python cine.py apply-recipe mundos/puerto-del-sol estela -p producciones/vuelo.json --param objetivo car-02 --param pos "[0,0,0.4]"
python cine.py rules mundos/puerto-del-sol -p producciones/vuelo.json --name impulso.subir
python cine.py check mundos/puerto-del-sol -p producciones/vuelo.json
~~~

- recipes devuelve un resumen por archivo con params, required y parts. Un nombre devuelve también la definición. errors separa archivos ilegibles o con formato inválido. El contenido se valida contra el mundo al aplicar.
- --dry-run compila el plan sin escribir. timeline muestra los disparos nuevos. Revisa untriggered, truncated y conflicts de todo el montaje. Son avisos, no bloquean el guardado. Comprueba el presupuesto con emitters y el resultado visual con preview.
- Para repetir la receta usa --prefix otro. Cada nombre interno recibe el prefijo de la instancia. Dos instancias aún pueden animar la misma propiedad o el mismo entorno. Los nombres ocupados bloquean la escritura.
- Usa --library DIRECTORIO en cualquiera de los tres comandos para tener una colección propia. Por defecto se utiliza biblioteca/recetas junto al motor. Para recibir una receta suelta usa su ruta terminada en .json en lugar del nombre.

## Extraer una creación

Este ejemplo parte de producciones/reaccion.json. Al pedir flotar, el motor incluye ascenso, llegada y la luz aura. La altura queda configurable sin editar JSON.

~~~sh
python cine.py save-recipe mundos/puerto-del-sol suspender -p producciones/reaccion.json --rules flotar --expose altura rules/ascenso/steps/0/move/2 --description "Suspende un sujeto cerca de una referencia y oscurece el ambiente"
python cine.py recipes suspender
python cine.py new mundos/puerto-del-sol -o producciones/adaptacion.json
python cine.py apply-recipe mundos/puerto-del-sol suspender -p producciones/adaptacion.json --param id.car-02 car-02 --param id.fuente fuente --param kind.lamp lamp --param altura 5 --dry-run
~~~

Selecciona nombres con --rules, --emitters, --lights y --materials. Cada opción acepta varios. Se incluyen las dependencias de after, los emisores dentro de pasos, las luces animadas y los materiales propios referenciados. Otros emisores y luces independientes deben seleccionarse explícitamente. --force permite sobrescribir una receta.

Los IDs, tipos, etiquetas, eventos y marcadores referenciados se ofrecen como parámetros con el valor de origen. Cambia las asociaciones con --param. Comprueba que existen en destino. Las entidades, GLB, eventos, marcadores, cámaras, pistas previas y condiciones iniciales del montaje se suministran en destino. Los tiempos en cuadros conservan su número de cuadro al cambiar de FPS. Una regla que depende de la trayectoria original puede no dispararse.

## Escribir desde cero

Guarda este ejemplo en biblioteca/recetas/salto.json. Los valores por defecto numéricos, booleanos o listas aceptan JSON por CLI. Las cadenas y los parámetros obligatorios con valor null reciben texto literal. Usa --expose CLAVE RUTA al exportar para sustituir un valor escalar o lista simple. Las rutas parten de parts y cuentan desde cero.

~~~json
{
  "format":"cine.recipe/1",
  "name":"salto",
  "description":"Sube una entidad raíz y vuelve a su posición inicial en un segundo.",
  "params":{"sujeto":null,"altura":2,"bajada":-2},
  "parts":{"rules":{"saltar":{"steps":[
    {"id":{"$":"sujeto"},"move":[0,0,{"$":"altura"}],"duration":0.5,"ease":"out"},
    {"id":{"$":"sujeto"},"move":[0,0,{"$":"bajada"}],"duration":0.5,"ease":"in"}
  ]}}}
}
~~~

Ajusta bajada al negativo de altura para regresar al punto de partida. Cada objeto {"$":"clave"} sustituye un valor completo. Puedes repetir la referencia. No se evalúan scripts. Consulta [reglas](REGLAS.md), [emisores](PARTICULAS.md), [luces](CONTROLES.md) y [materiales](MATERIALES.md) para los campos disponibles. Las bibliotecas previas de eventos, materiales y partículas siguen disponibles en sus comandos originales.
