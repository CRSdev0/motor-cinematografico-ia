# Mini-escenas y diagramas · 0.9.3

Un **conjunto** (`sets`) es una escena aislada para planos explicativos. Los planos sin `set` usan el mundo base; los que declaran `"set": "cable"` muestran únicamente las entidades de ese conjunto y su ambiente. No hace falta apartar la cámara del mundo ni crear un mundo auxiliar.

## Crear un conjunto

Escribe un JSON con `entities` y, opcionalmente, `environment` con la misma sintaxis de pistas que `env`.

```json
{
  "entities": {
    "cable-fondo": {"kind":"diagram","pos":[0,4,0],"box":[14,0.4,10],"color":[0.025,0.04,0.09]},
    "cable-aislante-izq": {"kind":"diagram","pos":[-0.9,0,0.25],"box":[0.3,2,2.4],"color":[0.08,0.32,0.85],"alpha":0.35},
    "cable-aislante-der": {"kind":"diagram","pos":[0.9,0,0.25],"box":[0.3,2,2.4],"color":[0.08,0.32,0.85],"alpha":0.35},
    "cable-nucleo": {"kind":"diagram","pos":[0,0,0.95],"box":[1.1,1.1,1.1],"color":[1.0,0.55,0.18],"emissive":true}
  },
  "environment": {"sky":[0.015,0.025,0.06],"light":1.0,"lightColor":[0.85,0.92,1.0]}
}
```

```sh
python cine.py new mundos/puerto-del-sol --profile landscape -o producciones/mia.json
python cine.py set mundos/puerto-del-sol -p producciones/mia.json cable --file cable.json --dry-run
python cine.py set mundos/puerto-del-sol -p producciones/mia.json cable --file cable.json
python cine.py import mundos/puerto-del-sol -p producciones/mia.json --set cable --file modelos/globo.glb --id sonda --at 2 0 2 --height 0.6
python cine.py shot mundos/puerto-del-sol -p producciones/mia.json --id cable-nucleo --set cable --start 48 --style orbit --frames 96
python cine.py preview mundos/puerto-del-sol -p producciones/mia.json -f 60 --size 640x360 -o salidas/cable.png
```

- `set NOMBRE --file archivo.json` crea el conjunto. `--dry-run` valida sin guardar. `--replace` sustituye uno existente. `set NOMBRE --remove` lo quita si ningún plano lo usa. `set` sin nombre y `inspect` listan los conjuntos.
- Cada entidad del conjunto es una caja con `kind`, `pos`, `box` y `color`, o un GLB rígido añadido con `import --set NOMBRE ... --at X Y Z`. No se admite `copy` dentro de un conjunto.
- Los ID son únicos en todo el plan y los `parent` deben pertenecer al mismo conjunto. `clone`, `edit`, `delete`, `light`, `emit`, `rule`, `camera`, `audit`, `fix`, `see`, `collisions`, `pack` y `retime` funcionan con esos ID.
- `shot --set NOMBRE --id OBJETIVO` crea un plano sobre el conjunto. El objetivo y `--include` deben pertenecer a ese conjunto. Un plano sin `--set` vuelve al mundo base.
- Un emisor con `parent` dentro del conjunto solo existe mientras ese padre está visible; empieza su emisión en el cuadro del plano correspondiente. Los emisores o luces sin padre y las reglas o eventos son globales y siguen el reloj del plan.

## Ambiente y aislamiento

- `sets.NOMBRE.environment` reemplaza campo por campo al ambiente del plan en los cuadros de ese conjunto. Los campos no indicados se heredan del plan base. `env --set NOMBRE` edita esas pistas con la misma CLI que el ambiente global.
- En cada cuadro solo está activo el conjunto del plano: las demás entidades quedan ocultas para render, `query`, `see`, `audit`, `fix`, `collisions` y `sample`. `query` añade `set` a las entidades de un conjunto.
- `audit --id X` revisa solo los planos cuyo conjunto coincide con el de `X`. `audit --id X --shot N` falla si el plano N pertenece a otro conjunto.
- La bruma, las luces, las partículas y las transparencias del conjunto usan el mismo motor y las mismas reglas de evaluación que el mundo base. El render carga el mundo base para construir la escena, aunque no lo dibuje en planos aislados.

## Primitivas de diagrama

Además de cajas y GLB, una entidad de conjunto puede declarar `shape`:

| Forma | Campos |
|---|---|
| `cylinder` | `radius`, `height` |
| `cone` | `radius`, `height` |
| `tube` | `radius`, `inner`, `height` |
| `plane` | `width`, `depth` |
| `line` / `arrow` | `points` (dos vectores locales), `radius` opcional |

Todas usan `kind`, `pos`, `color` y los mismos estilos y opciones que una caja. Se renderizan, validan, miden con `see`/`audit` y participan en contactos mediante sus límites locales. Para rótulos y llamadas ancladas a estas piezas usa `overlay --anchor ID`; consulta [GUIA-AGENTE.md](GUIA-AGENTE.md).

## Ejemplo incluido

`producciones/cable.json` combina un plano del mundo base con un plano explicativo del interior de un cable, con transparencia, partículas y una caja animada. Ejecuta:

```sh
python cine.py render mundos/puerto-del-sol -p producciones/cable.json --size 640x360 -o salidas/cable.mp4
```

Para el contrato completo de los campos, consulta [FORMATO.md](FORMATO.md).
