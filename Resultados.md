# Puerto del Sol · Prueba de renderizado en CPU

[Ver el MP4](Puerto-del-Sol.mp4) · [Mediciones originales](mediciones.json) · [Escena](puerto.py) · [Medidor](medir.py)

![Tres fotogramas de la película](planos.jpg)

Tres planos de cuatro segundos. La cámara baja hacia la plaza, recorre la fuente y asciende hacia el puerto. La ciudad contiene 47 edificios residenciales y comerciales, una torre de reloj, 14 peatones articulados, 6 coches y 5 veleros. Geometría procedural de colores planos, sombreado por caras y sombras de contacto simuladas. Los peatones y coches utilizan trayectorias predefinidas sin detección de colisiones. Sin audio, importación GLB, texturas ni física.

## Mediciones

Windows, Ryzen 5 7500F, Python 3.13, Panda3D 1.10.16 con TinyOffscreenGraphicsPipe y TinyGraphicsStateGuardian. Salida interna 1920 × 1080 para suavizar bordes mediante reducción Lanczos a 1280 × 720. MP4 H.264 con libx264 veryfast CRF 17 a 24 FPS, 288 fotogramas decodificados por ffprobe en cada ejecución. Archivo final de 11.312.461 bytes verificado también con FFmpeg y -xerror.

| Ejecución | Dibujo y lectura (s) | Dibujo y codificación (s) | Verificación (s) | Total (s) | CPU (s de núcleo) | CPU sobre dos procesadores | Pico comprometido (MiB) | Pico RSS sumado (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 10,59 | 11,00 | 1,30 | 12,95 | 18,67 | 72,1 % | 272,3 | 257,6 |
| 2 | 10,90 | 11,35 | 1,09 | 13,16 | 18,89 | 71,8 % | 275,0 | 265,7 |
| 3 | 9,59 | 9,99 | 1,06 | 11,75 | 17,91 | 76,2 % | 272,1 | 260,8 |

El dibujo incluye actualizar escena, mover cámara, rasterizar y leer RGB. Está incluido en el tiempo de codificación conjunta porque ambos trabajan en paralelo por tubería. El total se mide desde crear el proceso hasta su salida e incluye construcción, carga, cierre y verificación. Proceso nuevo por repetición, sin vaciar la caché del sistema. Se conserva el MP4 de la tercera ejecución.

Se aplicó un Job Object de Windows antes de arrancar el proceso de escena, con afinidad 0 y 2 y límite de memoria comprometida de 7,8 GiB para el conjunto Python, FFmpeg y ffprobe. Se verificó la afinidad heredada por FFmpeg. Un hilo de x264 y uno de filtros. El consumo de CPU se calcula con los tiempos de usuario y núcleo del grupo divididos por el doble del tiempo de pared. El pico comprometido viene del contador del grupo. La suma de memoria residente (RSS) se muestreó aproximadamente cada 40 ms, puede duplicar páginas compartidas y omitir picos breves. Se excluyen el supervisor y el sistema operativo. No se emularon microarquitectura, frecuencia de 2,8 GHz, contención de hipervisor ni RAM física total de la VM. Los resultados corresponden a esta escena en el Ryzen limitado.

## Repetir en Windows

Desde esta carpeta con Python 3.13 x64 y FFmpeg y ffprobe en PATH, ejecutar `python medir.py`. Vuelve a generar el MP4 y las mediciones. Las dependencias locales ya están en .deps. En otra máquina usar `python -m pip install --target .deps panda3d==1.10.16 pywin32==312 psutil==7.2.2`. En una VM con solo los procesadores 0 y 1, cambiar la máscara de afinidad de 5 a 3 en medir.py. La opción de diagnóstico `python puerto.py test` requiere Pillow y no forma parte del cronometraje.

SHA-256 del MP4 entregado `DCD9334849CA5A51A72485D67479AB1B1B706EEDC31F5AA9F38A4D6FE8609D9C`.

