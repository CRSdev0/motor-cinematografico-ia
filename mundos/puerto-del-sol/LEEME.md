# Puerto del Sol · Mundo 1

Motor 0.1, formato 1. Extrae esta carpeta y pasa su ruta a cine.py. Sus tres archivos de datos contienen todo lo necesario para reconstruir la ciudad. No hace falta puerto.py. Usa la guía START_HERE.md del kit del agente para la instalación y los comandos.

La ciudad costera contiene 154 entidades. La plaza se sitúa alrededor del origen y el mar al este (+X). La torre está al norte (+Y). Las fachadas principales miran al sur. IDs principales: plaza, fuente, torre y mar. La superficie de la plaza está aproximadamente en Z = 0,26 m. Los edificios son exteriores estilizados sin interiores transitables.

Las 42 gotas de agua son hijas de fuente. Los 14 peatones y 6 coches tienen movimientos precalculados durante 288 cuadros a 24 FPS. Los discos de sombra y mosaicos forman parte de las mallas correspondientes. Si se eleva la fuente, el mosaico también sube. El recorrido de referencia tiene cortes en los cuadros 96 y 192.

Para disponer de una base sin acciones nuevas, usa el mundo directamente. Para cambiarlo, genera un plan externo con new. El identificador de esta publicación es 3898d1d1306b2efb441cf4a21d496b386ba0d20acc9c1c62a4b353e2ecc56b42.
