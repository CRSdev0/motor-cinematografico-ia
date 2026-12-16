# Montaje por bloques · 0.9.1

Una frase de script.cues define un bloque desde start incluido hasta end excluido. Usa su ID para dirigir planos, reglas, emisores y cambios. El plan sigue siendo un JSON autocontenido. La voz y los subtítulos siguen siendo opcionales.

## Adaptar un montaje existente

~~~sh
python cine.py blocks mundos/puerto-del-sol -p producciones/bloques.json
python cine.py retime mundos/puerto-del-sol -p producciones/bloques.json --id cielo --duration 62 --dry-run
python cine.py retime mundos/puerto-del-sol -p producciones/bloques.json --id cielo --duration 62 -o salidas/largo.json
python cine.py rules mundos/puerto-del-sol -p salidas/largo.json
python cine.py audit mundos/puerto-del-sol -p salidas/largo.json --safe
python cine.py render mundos/puerto-del-sol -p salidas/largo.json --no-voice --subtitles -o salidas/largo.mp4
~~~

En este ejemplo el ascenso comienza en el cuadro 90 en lugar del 67. blocks --id vuelo devuelve solo ese bloque. shot indica el índice del plano activo al inicio. cuts, rules, events y emitters indican inicios dentro del intervalo. gapBefore y tail miden silencios en cuadros.

Para crear una versión guiada por la voz local en español, usa este comando sobre el plan original.

~~~sh
python cine.py retime mundos/puerto-del-sol -p producciones/bloques.json --id cielo --text "Poco a poco, el cielo se oscurece." -o salidas/locucion.json
~~~

- --duration acepta cuadros, segundos con sufijo s o auto. Los tiempos explícitos funcionan sin eSpeak NG. Si una voz no cabe, la exportación con voz avisa. La versión muda conserva el intervalo solicitado.
- --text mide la nueva frase salvo que indiques duración. El subtítulo pasa a usar el texto nuevo salvo si estaba oculto. Usa --caption para personalizarlo. Cambiar solo caption conserva el tiempo.
- --measure vuelve a medir todas las frases habladas o una con --id. --speed 180 cambia la velocidad global y vuelve a medir todas las locuciones. El motor sintetiza una frase a la vez.
- --file cambios.json ajusta varios bloques a la vez. Las duraciones se calculan sobre el mismo montaje. Ejemplo para dos frases con tiempos de posproducción.

~~~json
{
  "cielo":{"duration":"2.5s","caption":"Cae la noche"},
  "vuelo":{"duration":54}
}
~~~

- --dry-run evalúa el resultado sin escribir. Sin -o se actualiza el plan tras validarlo. Con -o se crea una copia nueva. Guarda las versiones con GLB en la misma carpeta del plan.
- changes indica los intervalos antes y después. moved cuenta cortes, claves y otras referencias trasladadas. inserted cuenta las claves lineales añadidas. drift compara el disparo esperado con el observado, incluidos los disparos que se pierden o aparecen. Revisa también untriggered, truncated y conflicts. Son avisos. Si dos claves de una pista o dos cortes colisionan se rechaza el cambio completo.

## Dirigir desde el guion

~~~sh
python cine.py new mundos/puerto-del-sol -o salidas/dirigida.json
python cine.py script mundos/puerto-del-sol -p salidas/dirigida.json --file producciones/guion-es.json --fit
python cine.py shot mundos/puerto-del-sol -p salidas/dirigida.json --id car-02 --start @vuelo
python cine.py rule mundos/puerto-del-sol elevar -p salidas/dirigida.json --at @vuelo --id car-02 --move 0 0 4 --duration @vuelo
python cine.py retime mundos/puerto-del-sol -p salidas/dirigida.json --id vuelo --duration 3s --dry-run
~~~

script --file --fit establece la longitud del plan al final del guion y recorta los planos que empiezan fuera de esa duración. Revisa removedCuts con --dry-run antes de aplicarlo a un montaje existente. Úsalo al comenzar. Para editar una producción ya dirigida usa retime. El archivo guion-es.json calcula tiempos mediante eSpeak NG. También puedes usar tiempos explícitos como explica [NARRACION.md](NARRACION.md).

@vuelo representa el primer cuadro y @vuelo.end el límite posterior. En duration de un paso de regla, @vuelo representa la longitud del bloque. Un número conserva una duración fija en segundos. El inicio de la regla puede depender de un bloque distinto o de una condición espacial.

## Alcance

Se mantienen el orden, las pausas entre frases y la cola final. Se desplazan cortes, claves de lente, transformaciones, iluminación, ambiente, marcadores, eventos, emisores del plan y condiciones temporales de reglas. Dentro de cada bloque las posiciones se escalan proporcionalmente y se redondean a cuadros enteros. Para conservar la interpolación de pistas lineales sin bucle, se insertan claves en las fronteras donde cambia el ritmo. Las curvas con easing y bucles conservan su modo y recolocan sus claves originales.

Los clips nativos sin pistas sourceFrame siguen su propio reloj. Las condiciones espaciales se vuelven a evaluar. Los tiempos relativos fijos de pasos, las vidas de partículas y el movimiento físico no se estiran automáticamente. Vincula las acciones narrativas a frases, comprueba drift y revisa los cuadros críticos. Conserva el plan original para evitar acumular redondeos en ajustes sucesivos.
