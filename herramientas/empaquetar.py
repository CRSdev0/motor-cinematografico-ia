"""Genera las entregas únicamente desde una lista explícita de fuentes."""
from pathlib import Path
import zipfile
import hashlib
root=Path(__file__).resolve().parents[1]
out=root/"entregas"
out.mkdir(exist_ok=True)
world=root/"mundos"/"puerto-del-sol"
data=[world/n for n in ("world.json","geometry.json.gz","motion.json.gz","LEEME.md")]
engine=[root/n for n in ("cine.py","requirements.txt","FORMATO.md","DIRECCION.md","EVALUACION.md","EVENTOS.md","PERCEPCION.md","SHORTS.md","EDICION.md","MATERIALES.md","CONTROLES.md","PARTICULAS.md","REGLAS.md","NARRACION.md","MONTAJE.md","CONJUNTOS.md","ANIMACION.md","GUIA-AGENTE.md","PLAN-AGENTE-LIBRE.md","EVALUACION-PAL.md")]+sorted((root/"motor").glob("*.py"))
engine+=sorted((root/"motor"/"library").glob("*.json"))
engine += [root/"BIBLIOTECA.md"] + [root/"biblioteca"/"recetas"/n for n in ("impulso.json","estela.json")]
engine += [root/"biblioteca"/"conjuntos"/"cable-interior.json"]
kit=engine+data+[root/"START_HERE.md",root/"producciones"/"recorrido.json",root/"producciones"/"suspension.json",root/"pruebas"/"test_motor.py"]
def pack(name,files):
    dest=out/(name+".zip")
    with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p,p.relative_to(root),compress_type=zipfile.ZIP_STORED if p.suffix==".whl" else zipfile.ZIP_DEFLATED)
    print(name,dest.stat().st_size,hashlib.sha256(dest.read_bytes()).hexdigest())
kit += [root/"pruebas"/"test_v02.py",root/"modelos"/"globo.glb",root/"producciones"/"amanecer.json"]
kit += [root/"producciones"/"assets"/(hashlib.sha256((root/"modelos"/"globo.glb").read_bytes()).hexdigest()+".glb")]
kit += [root/"pruebas"/"test_v03.py",root/"producciones"/"ensayo.json"]
kit += [root/"pruebas"/"test_v04.py",root/"producciones"/"anomalia.json",root/"biblioteca"/"puerto-nocturno.json"]
kit += [root/"pruebas"/"test_v05.py",root/"pruebas"/"test_v06.py",root/"producciones"/"short.json"]
kit += [root/"pruebas"/"test_v07.py",root/"producciones"/"oro.json"]
kit += [root/"pruebas"/"test_materials.py",root/"producciones"/"prisma.json"]
kit += [root/"biblioteca"/"materiales"/n for n in ("prisma.json","mosaico.json")]
kit += [root/"pruebas"/"test_v072.py",root/"producciones"/"aurora.json"]
kit += [root/"pruebas"/"test_v080.py",root/"producciones"/"luciernagas.json",root/"biblioteca"/"particulas"/"luciernagas.json"]
kit += [root/"pruebas"/"test_v081.py",root/"producciones"/"reaccion.json",root/"producciones"/"disparadores.json"]
kit += [root/"pruebas"/"test_v082.py"]
kit += [root/"pruebas"/"test_v090.py",root/"producciones"/"guion-es.json",root/"producciones"/"narracion.json"]
kit += [root/"pruebas"/"test_v091.py",root/"producciones"/"bloques.json"]
kit += [root/"pruebas"/"test_v093.py",root/"producciones"/"cable.json"]
kit += [root/"pruebas"/"test_v094.py",root/"producciones"/"animacion.json"]
for name in ("crecer.glb","saludo.glb"):
    kit += [root/"modelos"/name, root/"producciones"/"assets"/(hashlib.sha256((root/"modelos"/name).read_bytes()).hexdigest()+".glb")]
kit += [root/"pruebas"/n for n in ("test_v010.py","test_v011.py","test_v012.py","test_v013.py")]
pack("motor-0.13.2",engine)
pack("puerto-del-sol",data)
pack("kit-agente-0.13.2",kit)
wheels=list((root/"offline").glob("panda3d-1.10.16-cp313-cp313-win_amd64.whl"))
if wheels:
    bundled=sorted((root/"offline").glob("*.whl"))
    for folder in (root/"offline"/"bin",root/"offline"/"espeak-ng"):
        if folder.exists():
            bundled+=sorted(path for path in folder.rglob("*") if path.is_file())
    manifest=root/"offline"/"COMPONENTES.json"
    if manifest.is_file():
        bundled.append(manifest)
    pack("kit-agente-0.13.2-win64-py313",kit+bundled)
