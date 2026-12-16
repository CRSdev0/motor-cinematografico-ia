"""Direcciones creativas divergentes y baratas, sin modificar el plan activo."""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
from . import brief as brief_meta
from .events import write
from .scene import Scene, require

DIRECTIONS={
 "A":dict(name="Íntima",axes={"encuadre":"cercano","movimiento":"pausado"},
          compromise=["más cerca","menos contexto"]),
 "B":dict(name="Clara",axes={"encuadre":"amplio","movimiento":"estable"},
          compromise=["más contexto","menos tensión visual"]),
 "C":dict(name="Dinámica",axes={"encuadre":"medio","movimiento":"alto"},
          compromise=["más movimiento","más riesgo de oclusión"]),
 "D":dict(name="Detalle",axes={"encuadre":"detalle","movimiento":"medio"},
          compromise=["máximo detalle","posible recorte"]),
}
COMMANDS={"draft":"Generar direcciones creativas divergentes sin cambiar el plan activo"}


def arguments(c,cmd):
    c.add_argument("-o","--output",type=Path,required=True,help="Carpeta para manifiesto y storyboards")
    c.add_argument("--directions",type=int,default=3,help="De 2 a 4 direcciones")
    c.add_argument("--frames",type=int,default=4,help="Cuadros por miniatura, de 4 a 9")
    c.add_argument("--tile",type=int,default=160,help="Lado largo de cada cuadro")
    c.add_argument("--force",action="store_true",help="Reemplazar borradores previos")


def _clamp(value,low,high):
    return max(low,min(high,value))


def _auto_variant(shot,key):
    shot=deepcopy(shot)
    cfg=shot["auto"]
    base=dict(cfg)
    if key=="A":
        cfg.update(style="dolly",fill=_clamp(base["fill"]*1.2,.55,1.05),
                   elevation=_clamp(base["elevation"]-4,-10,80),arc=0)
    elif key=="B":
        cfg.update(style="wide",fill=_clamp(base["fill"]*.8,.4,.65),
                   elevation=_clamp(base["elevation"]+6,-10,80),arc=0)
    elif key=="C":
        cfg.update(style="orbit",fill=_clamp(base["fill"]*1.02,.5,.8),
                   elevation=_clamp(base["elevation"]+3,-20,75),
                   arc=max(70.0,base["arc"] if base["arc"]>=40 else 80.0),angle=base["angle"]+25)
    else:
        cfg.update(style="follow",fill=_clamp(max(base["fill"],.65)*1.3,.8,1.25),
                   elevation=_clamp(base["elevation"]+10,-10,80),arc=20,angle=base["angle"]-20)
    return shot


def _manual_variant(shot,key):
    shot=deepcopy(shot)
    lens=shot.setdefault("lens",{})
    def scalar(name,default):
        value=lens.get(name,default)
        return value if isinstance(value,(int,float)) and not isinstance(value,bool) else None
    zoom=scalar("zoom",1.0)
    if zoom is not None:
        factor={"A":1.12,"B":.9,"C":1.0,"D":1.25}[key]
        lens["zoom"]=round(zoom*factor,4)
    if key=="C":
        roll=scalar("roll",0.0); shake=scalar("shake",0.0)
        if roll is not None:
            lens["roll"]=roll+4
        if shake is not None:
            lens["shake"]=max(shake,.012)
    return shot


def make_direction(plan,key):
    candidate=deepcopy(plan)
    candidate.pop("brief",None)
    for shot in candidate["shots"]:
        if "auto" in shot:
            updated=_auto_variant(shot,key)
            shot.clear();shot.update(updated)
        else:
            updated=_manual_variant(shot,key)
            shot.clear();shot.update(updated)
    if key=="C":
        for emitter in candidate.get("emitters",{}).values():
            if emitter.get("rate"):
                emitter["rate"]=round(emitter["rate"]*1.2,4)
            if emitter.get("burst"):
                emitter["burst"]=min(emitter.get("limit",emitter["burst"]),round(emitter["burst"]*1.2))
    return candidate


def camera_summary(plan):
    rows=[]
    for index,shot in enumerate(plan["shots"]):
        if "auto" in shot:
            cfg=shot["auto"]
            rows.append(dict(shot=index,style=cfg["style"],angle=round(cfg["angle"],2),elevation=round(cfg["elevation"],2),
                             fill=round(cfg["fill"],3),arc=round(cfg["arc"],2)))
        else:
            rows.append(dict(shot=index,manual=True,lens=shot.get("lens",{})))
    return rows


def _quick_metrics(scene,frames,aspect):
    from . import review
    args=argparse.Namespace(cmd="audit",world=None,plan=Path("."),report=None,ignore=[],id=None,shot=None,
                            aspect=aspect,resolution=160,min_visible=.9,min_area=.01,radius=.2,safe=False,
                            allow_crop=None,frame=None,ensure=None,video=None,output=None)
    runner=review.Reviewer(scene,args)
    issues=Counter(); failed=0; values=[]; worst_score=100.0; shots=[]
    try:
        for index,shot in enumerate(scene.shots):
            start=shot["start"]
            end=scene.shots[index+1]["start"] if index+1<len(scene.shots) else scene.frames
            sample=[f for f in frames if start<=f<end] or [start]
            crop=shot.get("auto",{}).get("style")=="close"
            if not isinstance(shot["target"],str):
                shots.append(dict(shot=index,target=shot["target"],score=None,failedFrames=0,
                                  minVisibility=None,issues={},note="objetivo por coordenadas: usa audit --id"))
                continue
            metrics,_=runner.evaluate(index,shot["target"],shot,sample,crop)
            failed+=metrics["failedFrames"]
            issues.update(metrics["issues"])
            if metrics["minVisibility"] is not None:
                values.append(metrics["minVisibility"])
            worst_score=min(worst_score,metrics["score"])
            shots.append(dict(shot=index,target=shot["target"],score=metrics["score"],
                              failedFrames=metrics["failedFrames"],minVisibility=metrics["minVisibility"],
                              issues=metrics["issues"],ensure=metrics.get("ensure")))
    finally:
        runner.engine.app.destroy()
    return dict(framesSampled=len(frames),score=round(worst_score,2),failedFrames=failed,
                minVisibility=round(min(values),5) if values else None,issues=dict(issues),shots=shots)


def run(scene,a):
    from . import storyboard
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Guarda el plan fuera del mundo")
    require(2<=a.directions<=4,"Usa --directions entre 2 y 4")
    require(4<=a.frames<=9,"Usa --frames entre 4 y 9")
    outdir=a.output.resolve()
    require(not outdir.is_relative_to(scene.root),"Escribe los borradores fuera del mundo base")
    if outdir.exists():
        require(outdir.is_dir(),"La salida de draft debe ser una carpeta")
        require(a.force or not any(outdir.iterdir()),"La carpeta no está vacía. Usa una nueva o --force")
    keys=list(DIRECTIONS)[:a.directions]
    prepared=[]
    for key in keys:
        plan=make_direction(scene.plan,key)
        candidate=Scene(scene.root,plan,scene.directory)
        target=path.with_name(f"{path.stem}.direccion-{key.lower()}.json")
        require(a.force or not target.exists(),f"Ya existe {target.name}. Usa --force o renómbralo")
        frames=storyboard.select_frames(candidate,a.frames)
        prepared.append((key,candidate,plan,target,frames))
    outdir.mkdir(parents=True,exist_ok=True)
    rows=[]
    for key,candidate,plan,target,frames in prepared:
        story_path=outdir/f"direccion-{key.lower()}.png"
        sheet=storyboard.build(candidate,frames,story_path,tile=a.tile,force=a.force)
        metrics=_quick_metrics(candidate,frames,scene.aspect)
        rows.append(dict(id=key,name=DIRECTIONS[key]["name"],axes=DIRECTIONS[key]["axes"],
                         compromise=DIRECTIONS[key]["compromise"],plan=str(target),storyboard=str(story_path),
                         frames=sheet["frames"],camera=camera_summary(plan),metrics=metrics))
    for key,candidate,plan,target,frames in prepared:
        write(target,plan)
    manifest=dict(plan=str(path),outputDir=str(outdir),directions=rows,activePlan=str(path),
                  unmeasured=list(brief_meta.UNMEASURED),briefCoverage=brief_meta.coverage(scene),
                  defaultsUsed=brief_meta.defaults_used(scene),guide="PLAN-AGENTE-LIBRE.md")
    write(outdir/"direcciones.json",manifest)
    return dict(manifest,outputDir=str(outdir),listFile=str(outdir/"direcciones.json"))
