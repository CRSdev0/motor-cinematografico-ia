from pathlib import Path
from tempfile import TemporaryDirectory
import os
import zipfile
import subprocess as sp
import sys
import json

root=Path(__file__).resolve().parents[1]
with TemporaryDirectory(prefix='cine entrega ') as temp:
    with zipfile.ZipFile(root/'entregas'/'kit-agente-0.13.2-win64-py313.zip') as z:
        z.extractall(temp)
    offline=(Path(temp)/'offline').resolve()
    def run(*args):
        env=dict(os.environ,PATH=str(offline/'bin')+os.pathsep+str(offline/'espeak-ng')+os.pathsep+os.environ.get('PATH',''))
        sp.run([sys.executable,*args],cwd=temp,check=True,env=env)
    clean=dict(os.environ,PATH="")
    def cine(*args,env=clean):
        r=sp.check_output([sys.executable,'-S','cine.py',*map(str,args)],cwd=temp,env=env)
        return json.loads(r)
    world='mundos/puerto-del-sol'
    before=cine('inspect',world)
    bare=cine('doctor')
    assert not bare['panda3d']
    for key,relative in (('ffmpeg','bin/ffmpeg.exe'),('ffprobe','bin/ffprobe.exe'),('espeakNG','espeak-ng/espeak-ng.exe')):
        assert Path(bare[key]).resolve()==(offline/relative).resolve(),(key,bare[key])
    run('-m','pip','install','--disable-pip-version-check','--no-index','--find-links','offline','--target','.deps','-r','requirements.txt')
    installed=cine('doctor')
    print(installed)
    assert installed['version']=='0.13.2'
    for tool in ('ffmpeg','ffprobe','espeakNG'):
        assert Path(installed[tool]).resolve().is_relative_to(offline),(tool,installed[tool])
    ffmpeg=installed['ffmpeg'];ffprobe=installed['ffprobe']
    cine('preview',world,'-p','producciones/oro.json','-f','60','-o','oro.png')
    assert cine('query',world,'-p','producciones/oro.json','--id','torre','-f','60')['results'][0]['material']=='gold'
    cine("preview",world,"-p","producciones/prisma.json","-f","80","-o","prisma.png")
    cine("pack",world,"-p","producciones/prisma.json","-o","prisma.zip")
    with zipfile.ZipFile(Path(temp)/"prisma.zip") as bundle:
        bundle.extractall(Path(temp)/"copia")
    cine("preview","copia/world","-p","copia/plan.json","-f","80","-o","copia.png")
    def pixels(file):
        return sp.check_output([ffmpeg,"-v","error","-i",file,"-pix_fmt","rgb24","-f","rawvideo","pipe:1"],cwd=temp)
    assert pixels("prisma.png")==pixels("copia.png")
    assert "prisma" in cine("materials",world,"-p","producciones/prisma.json")["custom"]
    assert {"impulso","estela"} <= {r["name"] for r in cine("recipes")["recipes"]}
    cine("new",world,"-o","recetas.json")
    for name in ("impulso","estela"):
        result=cine("apply-recipe",world,name,"-p","recetas.json","--param","objetivo","car-02")
        assert not result["conflicts"] and not result["untriggered"]
    cine("preview",world,"-p","recetas.json","-f","38","-o","recetas.png")
    cine("pack",world,"-p","recetas.json","-o","recetas.zip")
    with zipfile.ZipFile(Path(temp)/"recetas.zip") as bundle:
        bundle.extractall(Path(temp)/"portatil")
    cine("preview","portatil/world","-p","portatil/plan.json","-f","38","-o","portatil.png")
    assert pixels("recetas.png")==pixels("portatil.png")
    blocks="producciones/bloques.json"
    edit=cine("retime",world,"-p",blocks,"--id","cielo","--duration","62","-o","largo.json")
    assert edit["frames"]==203 and not edit["drift"]
    assert cine("rules",world,"-p","largo.json")["timeline"]["ascenso"]["start"]==90
    assert cine("audit",world,"-p","largo.json","--safe")["status"]=="pass"
    narrated="producciones/narracion.json"
    assert cine("script",world,"-p",narrated)["markers"]["@cielo"]==28
    cine("track",world,"-p",narrated,"-o","guion.srt")
    assert "MIRA ESE AUTO" in (Path(temp)/"guion.srt").read_text(encoding="utf8")
    for voice in (False,True):
        dest="guia.mp4" if voice else "muda.mp4"
        cine("render",world,"-p",narrated,"--size","180x320","--subtitles",
             "--voice" if voice else "--no-voice","-o",dest)
        tracks=json.loads(sp.check_output([ffprobe,"-v","error","-show_entries","stream=codec_type,nb_frames",
                                            "-of","json",dest],cwd=temp))["streams"]
        assert tracks[0]["nb_frames"]=="180"
        assert any(t["codec_type"]=="audio" for t in tracks)==voice
    aurora="producciones/aurora.json"
    assert cine("sample",world,"-p",aurora,"-f","noche")["frame"]==120
    assert cine("audit",world,"-p",aurora,"--safe")["status"]=="pass"
    cine("preview",world,"-p",aurora,"-f","noche","-o","noche.png")
    fx="producciones/luciernagas.json"
    assert cine("emitters",world,"-p",fx,"-f","4s")["active"]==368
    cine("preview",world,"-p",fx,"-f","4s","-o","fx.png")
    cine("pack",world,"-p",fx,"-o","fx.zip")
    with zipfile.ZipFile(Path(temp)/"fx.zip") as z:
        z.extractall(Path(temp)/"efectos")
    cine("preview","efectos/world","-p","efectos/plan.json","-f","96","-o","fx-copy.png")
    assert pixels("fx.png")==pixels("fx-copy.png")
    demo="producciones/reaccion.json"
    assert cine("rules",world,"-p",demo)["timeline"]["destello"]["start"]==98
    # El destello de chispas del ejemplo tapa brevemente algo más del 10 % del coche de forma intencional.
    assert cine("audit",world,"-p",demo,"--safe","--min-visible",".88")["status"]=="pass"
    cine("preview",world,"-p",demo,"-f", "108","-o","reaccion.png")
    cine("pack",world,"-p",demo,"-o","reaccion.zip")
    with zipfile.ZipFile(Path(temp)/"reaccion.zip") as z:
        z.extractall(Path(temp)/"replay")
    cine("preview","replay/world","-p","replay/plan.json","-f","108","-o","replay.png")
    assert pixels("reaccion.png")==pixels("replay.png")
    cable="producciones/cable.json"
    report=cine("audit",world,"-p",cable)
    assert report["status"]=="pass" and [s["id"] for s in report["shots"]]==["torre","cable-nucleo"]
    assert cine("inspect",world,"-p",cable)["sets"]["cable"]["entities"]==6
    cine("pack",world,"-p",cable,"-o","cable.zip")
    with zipfile.ZipFile(Path(temp)/"cable.zip") as bundle:
        bundle.extractall(Path(temp)/"cable")
    assert cine("audit","cable/world","-p","cable/plan.json")["status"]=="pass"
    anim="producciones/animacion.json"
    animation=cine("audit",world,"-p",anim)
    assert animation["status"]=="pass"
    assert [s["id"] for s in animation["shots"]]==["flexion"]
    cine("pack",world,"-p",anim,"-o","anim.zip")
    with zipfile.ZipFile(Path(temp)/"anim.zip") as bundle:
        bundle.extractall(Path(temp)/"anim")
    assert cine("audit","anim/world","-p","anim/plan.json")["status"]=="pass"
    # Plan Agente Libre: brief/status, storyboard, library, apply e historial.
    status=cine("status",world,"-p",cable)
    assert status["technicalStatus"]=="pass" and "unmeasured" in status["creative"]
    cine("storyboard",world,"-p",cable,"-o","cable-story.png","--frames",4,"--tile",128)
    assert (Path(temp)/"cable-story.png").exists()
    assert cine("library",world,"--has","clip")["count"]>=2
    cine("new",world,"-o","pal.json","--profile","landscape")
    cine("brief",world,"-p","pal.json","--goal","Prueba PAL","--must-show","torre")
    (Path(temp)/"ops.json").write_text(json.dumps({"ops":[
        {"op":"overlay","name":"titulo","text":"Puerto del Sol","start":0,"end":24},
        {"op":"edit","id":"torre","heading":30}]}))
    applied=cine("apply",world,"-p","pal.json","--file","ops.json")
    assert applied["saved"] and applied["revision"]==2
    assert cine("undo",world,"-p","pal.json")["restoredFrom"]==1
    assert cine("history",world,"-p","pal.json")["current"]==3
    fountain=cine("see",world,"-f","120","--aspect","16:9","--id","fuente")["objects"][0]
    assert .70<fountain["visible"]<.80 and fountain["cropped"]>.2
    assert cine('query',world,'--kind','building','--tallest','--limit','1')['results'][0]['id']=='torre'
    run('-S','-m','unittest','discover','-s','pruebas','-v')
    cine('new',world,'-o','nueva.json')
    plan=Path(temp)/'nueva.json'
    data=json.loads(plan.read_text())
    data['changes']={'torre':{'tint':[.35,.7,.9]}}
    plan.write_text(json.dumps(data))
    print(cine('check',world,'-p','nueva.json','--obstacles','building'))
    print(cine('render',world,'-p','nueva.json','--size','320x180','-o','salidas/prueba.mp4'))
    print(cine("render",world,"-p","producciones/amanecer.json","--size","180x320","-o","salidas/globo.mp4"))
    fix=cine("fix",world,"-p","producciones/ensayo.json","--video","salidas/corregido.mp4","--report","salidas/qa.json")
    assert fix["status"]=="pass" and fix["changed"]==[0,1] and fix["video"]["stream"]["nb_read_frames"]=="84"
    assert cine("audit",world,"-p",fix["activePlan"],"--resolution","384")["status"]=="pass"
    print("Reparadas y verificadas",fix["changed"])
    assert "puerto-nocturno" in cine("events",world)["library"]
    result=cine("event",world,"puerto-nocturno","-p","otra.json","--video","salidas/otra.mp4")
    assert result["video"]["stream"]["nb_read_frames"]=="288"
    print("Receta local aplicada",result["active"])
    assert cine("inspect",world)==before
    print('Base intacta',before['base'])
