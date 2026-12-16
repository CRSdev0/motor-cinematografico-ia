# Luz, atmósfera, cámaras y tiempo · 0.7.2

El agente puede partir de cualquier preajuste o definir las pistas directamente. Descubre lights, markers y presets mediante inspect. Usa --dry-run antes de guardar. sample devuelve los valores efectivos sin renderizar una imagen.

## Ejemplo desde cero

```sh
python cine.py new mundos/puerto-del-sol -o producciones/luz.json
python cine.py shot mundos/puerto-del-sol -p producciones/luz.json --reset --id torre --style orbit --frames 168 --angle 11 --arc -28 --elevation 7 --fill 0.57 --fov 41
python cine.py mark mundos/puerto-del-sol -p producciones/luz.json noche 5s
python cine.py env mundos/puerto-del-sol -p producciones/luz.json --preset dawn --sky 6639B8 --horizon FFBA8C --sun-size 9 --sun-azimuth 3 --fog 0.15
python cine.py env mundos/puerto-del-sol -p producciones/luz.json --preset night --light-color 9383FF --horizon 52317D --sun-color 94FEFF --key noche --ease smooth
python cine.py light mundos/puerto-del-sol -p producciones/luz.json reloj --type spot --pos -3 -5 20 --target torre --cone 34 --radius 60 --color FFAC59 --intensity 1.2
python cine.py camera mundos/puerto-del-sol -p producciones/luz.json --aim-offset 0 0 -2 --zoom 0.92
python cine.py camera mundos/puerto-del-sol -p producciones/luz.json --zoom 1.02 --roll 3 --key 3s --ease smooth --loop pingpong
python cine.py sample mundos/puerto-del-sol -p producciones/luz.json -f noche --id torre
python cine.py preview mundos/puerto-del-sol -p producciones/luz.json -f noche -o salidas/noche.png
```

Para reproducir el montaje incluido ejecuta `python cine.py render mundos/puerto-del-sol -p producciones/aurora.json --ss 2 -o salidas/aurora.mp4`.

## Tiempo compartido

- --key y -f aceptan cuadros absolutos, segundos con sufijo s o un marcador existente. Un marcador se resuelve al escribir la clave. Moverlo después no desplaza las claves. El primer cuadro es 0.
- env, light, camera y edit sustituyen solo las pistas indicadas. Sin --key se asigna una constante. Con --key se conserva la base en el primer cuadro del plan o del plano. Para iniciar una transición más tarde, marca también el inicio. --ease admite linear, smooth, in, out y step. --loop admite once, repeat y pingpong.
- En JSON se puede especificar una curva por intervalo, por ejemplo `{"keys":[[0,0],[24,1],[48,0]],"ease":["in","out"],"loop":"repeat"}`. Al insertar otra clave adapta la lista o indica una curva global.
- Para reproducir 36 fotogramas de un clip nativo en 3 segundos y volver atrás, usa `edit --kind person --source-frame 36 --key 3s --loop pingpong`. Solo afecta al clip de los IDs elegidos. Admite muestras fraccionarias, pausas y reproducción inversa. Los eventos conservan su propio reloj.

## Ambiente y luminarias

- env --preset day, night, dawn o sunset copia sky, lightColor y light. Cualquier opción explícita de la misma orden prevalece. Conserva los demás canales. Colores RGB hexadecimales sin # en CLI y listas RGB de 0 a 1 en JSON. light multiplica lightColor por canal. Se usan los valores RGB directamente.
- --sky y --horizon controlan fondo y gradiente. --sun-size es el diámetro angular en grados de un disco decorativo, cero lo oculta. --sun-azimuth parte de +Y hacia +X. --sun-elevation y --sun-color permiten simular el sol o la luna. El disco no proyecta sombras.
- --rain, --flash y --fog van de 0 a 1. --wind desplaza la lluvia sobre X. --fog-distance fija la profundidad en metros a la que se acumula la bruma. --fog-color define su tono. La bruma usa ocho planos transparentes que se ordenan por profundidad junto con entidades semitransparentes y partículas. Los cruces entre superficies transparentes o las caras interiores de un mismo volumen aún pueden mostrar artefactos; confirma con preview.
- Los eventos antiguos blackout y storm siguen modulando cielo y luz después del ambiente base. Los canales explícitos rain, wind y flash prevalecen sobre los del evento. Para lluvia sin cambios de luz usa env --rain 0.4. Para una noche sin apagón usa env --preset night. sample informa qué eventos modulan el entorno.
- Guarda las pistas con env --export ruta.json y reutilízalas con env --file ruta.json. Se mezclan por campo. Las luminarias se guardan en lights dentro del plan. pack incluye todo el plan.
- light NOMBRE crea o edita una fuente. --type point o spot, --pos X Y Z, --color RRGGBB, --intensity y --radius en metros. Con spot usa --target ID o --direction X Y Z y --cone en grados. El objetivo prevalece sobre la dirección. --kind restringe los receptores. --parent ID vincula posición y dirección locales a una entidad. Usa - para soltar parent, target o kind. Esos enlaces y type son fijos. --remove elimina la fuente.
- Cada fuente suma color por distancia al centro de cada entidad visible, con caída cuadrática hasta el radio y atenuación angular del foco. No evalúa oclusión de la luz ni sombras físicas. Los objetos emisivos ignoran estas luces. sample --id muestra el factor RGB antes del tinte, materiales y niebla. Usa preview para juzgar exposición.

## Cámara y control de calidad

- shot --id A --include B C calcula el encuadre a partir de las cajas del grupo. La evaluación automática sigue usando el sujeto principal. Comprueba los demás con see --id A B C. Las oclusiones y el zoom pueden alterar la cobertura.
- camera --shot 0 modifica el primer plano. --offset y --aim-offset desplazan ojo y mirada en ejes del mundo sin perder el seguimiento. --pos y --aim sustituyen cada trayectoria por coordenadas absolutas. --roll inclina en grados, --shake añade vibración determinista en metros. --fov fija el ángulo horizontal y --zoom multiplica la focal después del ajuste automático. --clear borra los ajustes de camera. Volver a crear el plano con shot también los sustituye.
- Los ajustes se guardan en shots[n].lens. Usa check para validar las trayectorias, audit --safe para comprobar márgenes y preview para confirmar el aspecto. Las máscaras ignoran bruma, cielo decorativo y lluvia, pero contabilizan transparencias y partículas. Una buena puntuación geométrica no garantiza legibilidad.
