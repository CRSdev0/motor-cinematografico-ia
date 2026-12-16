"""Controles de ambiente, luminarias, dirección y tiempo. Sin dependencias gráficas."""
import math
import re
from .scene import require, value, validate_track, EASING, Scene, read
from .materials import rgb
from .spatial import linear, rotate, dot
from pathlib import Path

PRESETS={
    "day":("7DCEE9","FFFFFF",1),
    "night":("0A1031","667FE0",.52),
    "dawn":("FFB294","FFD0B4",.82),
    "sunset":("EA7881","FFAB76",.92),
}
ENV=dict(light=1,lightColor=[1,1,1],rain=0,wind=0,flash=0,fog=0,fogColor=[.8,.86,.95],
         fogDistance=90,horizon=None,sky=None,sunSize=0,sunColor=[1,.92,.65],sunAzimuth=0,sunElevation=14)
LAMP=dict(pos=[0,0,0],color=[1,1,1],intensity=1,radius=12,cone=45,direction=[0,1,-1])
LENS=dict(pos=None,aim=None,offset=[0,0,0],aimOffset=[0,0,0],roll=0,fov=None,zoom=1,shake=0)
COMMANDS={"env":"Luz ambiental, cielo, sol, niebla y clima",
          "light":"Crear o animar luces puntuales y focos",
          "camera":"Animar posición, mirada, óptica y vibración de un plano",
          "mark":"Guardar un marcador de tiempo","sample":"Evaluar cámara, entorno y luces por cuadro"}


def when(scene,text):
    if text is None:
        return None
    text=str(text)
    if text.startswith("@"):
        require(text in scene.cue_times and scene.cue_times[text]<scene.frames,f"Frase desconocida o fuera del plan: {text}")
        return scene.cue_times[text]
    marks=scene.plan.get("markers",{})
    if text in marks:
        return marks[text]
    f=round(float(text[:-1])*scene.fps) if text.endswith("s") else int(text)
    require(0<=f<scene.frames,f"Tiempo fuera del montaje 0..{scene.frames-1}")
    return f


def key_options(c):
    c.add_argument("--key",help="Cuadro, segundos (1.5s) o marcador")
    c.add_argument("--ease",choices=EASING)
    c.add_argument("--loop",choices=["repeat","pingpong","once"])


def put(dest,k,v,f,initial,ease,loop,start=0):
    if f is None:
        dest[k]=v
        return
    current=dest.get(k,initial)
    track=dict(current) if isinstance(current,dict) else {}
    keys=dict(track.get("keys",[]))
    if not keys and f>start:
        keys[start]=current
    keys[f]=v
    track["keys"]=sorted(keys.items())
    if ease:
        track["ease"]=ease
    if loop:
        track["loop"]=loop
    dest[k]=track


def validate_fields(data,defaults):
    require(isinstance(data,dict),"Se espera un objeto de pistas")
    for k,track in data.items():
        require(k in defaults,f"Campo desconocido {k}. Opciones: {', '.join(defaults)}")
        kind="tint" if k in ("sky","horizon","lightColor","color","sunColor","fogColor") else (
            "pos" if isinstance(defaults[k],list) or k in ("pos","aim") else "heading")
        validate_track(kind,track)
        limits={"light":(0,100),"intensity":(0,100),"rain":(0,1),"flash":(0,1),"fog":(0,1),
                "fogDistance":(1,1150),"sunSize":(0,60),"sunElevation":(-90,90),
                "radius":(.001,1e6),"cone":(1,179),"zoom":(.01,100),"fov":(5,150),"shake":(0,30)}
        if k in limits:
            lo,hi=limits[k]
            for _,v in track["keys"] if isinstance(track,dict) else [(0,track)]:
                require(lo<=v<=hi,f"{k} requiere un valor entre {lo} y {hi}")


def validate(scene):
    plan=scene.plan
    validate_fields(plan["environment"],ENV)
    for name,spec in scene.sets.items():
        require(isinstance(spec.get("environment",{}),dict),f"{name}: environment debe ser un objeto")
        validate_fields(spec.get("environment",{}),ENV)
    require(isinstance(plan.get("markers",{}),dict) and isinstance(plan.get("lights",{}),dict),"markers y lights deben ser objetos")
    for name,f in plan.get("markers",{}).items():
        require(re.fullmatch("[a-zA-Z_][a-zA-Z0-9_.-]*",name) and type(f) is int and 0<=f<scene.frames,
                f"Marcador inválido o fuera de montaje: {name}")
    for name,s in plan.get("lights",{}).items():
        require(re.fullmatch("[a-zA-Z0-9_.-]+",name) and isinstance(s,dict),"Luminaria inválida")
        validate_fields({k:v for k,v in s.items() if k not in ("parent","target","kind","type")},LAMP)
        require(s.get("type","point") in ("point","spot"),"Usa point o spot")
        for k in ("parent","target"):
            require(k not in s or s[k] in scene.items,f"{name}: {k} inexistente")
        require("kind" not in s or any(e["kind"]==s["kind"] for e in scene.items.values()),"Tipo de receptor desconocido")


def lamps(scene,state,f):
    result={}
    for name,s in scene.plan.get("lights",{}).items():
        lamp={k:value(v,f) for k,v in dict(LAMP,**s).items()}
        lamp.update(scene.behaviors.values(("light",name),f))
        lamp.setdefault("type","point")
        pos=lamp["pos"]
        if "parent" in lamp:
            parent=state[lamp["parent"]]
            if not parent["visible"]:
                lamp["intensity"]=0
            mat=linear(parent)
            lamp["pos"]=pos=[x+y for x,y in zip(parent["pos"],rotate(mat,pos))]
            lamp["direction"]=rotate(mat,lamp["direction"])
        if lamp.get("type")=="spot":
            d=lamp["direction"]
            if "target" in lamp:
                d=[a-b for a,b in zip(state[lamp["target"]]["center"],pos)]
            length=math.hypot(*d)
            require(length>1e-8,f"Foco {name} sin dirección en cuadro {f}")
            lamp["direction"]=[x/length for x in d]
        result[name]=lamp
    return result


def illumination(base,lights,item,s):
    if s["emissive"]:
        return [1,1,1]
    if not lights:
        return base
    rgb=list(base)
    for lamp in lights.values():
        if lamp.get("kind",item["kind"])!=item["kind"] or not lamp["intensity"]:
            continue
        ray=[x-y for x,y in zip(s["center"],lamp["pos"])]
        dist=math.hypot(*ray)
        if dist>=lamp["radius"]:
            continue
        power=lamp["intensity"]*(1-dist/lamp["radius"])**2
        if lamp.get("type")=="spot" and dist:
            edge=math.cos(math.radians(lamp["cone"]/2))
            power*=max(0,(dot(ray,lamp["direction"])/dist-edge)/(1-edge))
        for j,c in enumerate(lamp["color"]):
            rgb[j]+=c*power
    return rgb


def arguments(c,cmd):
    if cmd=="sample":
        c.add_argument("-f","--frame",default="0")
        c.add_argument("--id")
        return
    c.add_argument("--dry-run",action="store_true")
    if cmd=="mark":
        c.add_argument("name")
        c.add_argument("time")
        return
    key_options(c)
    if cmd=="env":
        c.add_argument("--preset",choices=PRESETS)
        c.add_argument("--set",dest="set_name",help="Editar el ambiente de un conjunto aislado")
        c.add_argument("--file",type=Path,help="Objeto JSON con pistas de entorno")
        c.add_argument("--export",type=Path,help="Exportar pistas a un archivo nuevo")
        fields=ENV
    elif cmd=="camera":
        c.add_argument("--shot",type=int,default=0)
        c.add_argument("--clear",action="store_true",help="Restablecer los ajustes del plano antes de editarlo")
        fields=LENS
    else:
        c.add_argument("name")
        c.add_argument("--type",choices=["point","spot"])
        for k in ("parent","target","kind"):
            c.add_argument("--"+k)
        c.add_argument("--remove",action="store_true")
        fields=LAMP
    for k in fields:
        flag="--"+re.sub(r"([A-Z])",r"-\1",k).lower()
        if k in ("sky","horizon","color","lightColor","fogColor","sunColor"):
            c.add_argument(flag,dest=k,metavar="RRGGBB")
        elif k in ("pos","aim","offset","aimOffset","direction"):
            c.add_argument(flag,dest=k,type=float,nargs=3)
        else:
            c.add_argument(flag,dest=k,type=float)


def sample(scene,f,key=None):
    state=scene.state(f)
    env=scene.effects.environment(f)
    lights=lamps(scene,state,f)
    eye,aim,fov=scene.camera(f,state)
    out=dict(frame=f,seconds=f/scene.fps,environment=env,lights=lights,
             camera=dict(pos=eye,aim=aim,fov=fov,roll=scene.camera_roll(f)))
    if scene.behaviors.log:
        out["activeRules"]=scene.behaviors.active(f)
    if scene.particles.emitters:
        out["particles"]=scene.particles.evaluate(f,state,env)[1]
    out["channels"]=sorted(scene.environment_source(f))
    from .effects import amount
    out["modifiers"]=[st["op"] for st,start,_ in scene.effects.weather if amount(st,(f-start)/scene.fps)*st.get("intensity",1)>0]
    if key:
        require(key in state,"ID desconocido")
        out["subject"]=dict(id=key,rgb=illumination(env["rgb"],lights,scene.items[key],state[key]))
    return out


def run(scene,a):
    from .events import write
    from .review import write_new
    if a.cmd=="sample":
        return sample(scene,when(scene,a.frame),a.id)
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Guarda el plan fuera del mundo")
    plan=scene.plan
    start=0
    if a.cmd=="mark":
        f=when(scene,a.time)
        plan.setdefault("markers",{})[a.name]=f
    else:
        f=when(scene,a.key)
        require(f is not None or not (a.loop or a.ease),"Usa --key para curvas")
        patch={}
        if a.cmd=="env":
            set_name=getattr(a,"set_name",None)
            if set_name is None:
                dest=plan["environment"]
            else:
                require(set_name in plan.get("sets",{}),"Conjunto desconocido. Consulta inspect")
                dest=plan["sets"][set_name].setdefault("environment",{})
                starts=[s["start"] for s in scene.shots if s.get("set")==set_name]
                start=min(starts) if starts else 0
            defaults=dict(ENV,sky=scene.world["sky"],horizon=value(dest.get("sky",scene.world["sky"]),0))
            if a.file:
                require(f is None,"Importa las pistas sin --key")
                data=read(a.file)
                validate_fields(data,ENV)
                dest.update(data)
            if a.preset:
                sky,color,power=PRESETS[a.preset]
                patch.update(sky=rgb(sky),lightColor=rgb(color),light=power)
        elif a.cmd=="camera":
            require(0<=a.shot<len(scene.shots),"Índice de plano inválido")
            shot=scene.shots[a.shot]
            start=shot["start"]
            end=scene.shots[a.shot+1]["start"] if a.shot+1<len(scene.shots) else scene.frames
            require(f is None or start<=f<end,"La clave debe estar dentro del plano")
            if a.clear:
                shot.pop("lens",None)
            eye,aim,_=scene.camera(start,scene.state(start))
            defaults=dict(LENS,pos=eye,aim=aim,fov=shot["fov"])
            dest=shot.setdefault("lens",{})
        else:
            defaults=LAMP
            sources=plan.setdefault("lights",{})
            if a.remove:
                require(a.name in sources,"Luz desconocida")
                del sources[a.name]
                dest={}
            else:
                dest=sources.setdefault(a.name,{})
                for k in ("parent","target","kind","type"):
                    v=getattr(a,k)
                    if v=="-":
                        dest.pop(k,None)
                    elif v is not None:
                        dest[k]=v
        for k in defaults:
            v=getattr(a,k)
            if v is not None:
                patch[k]=rgb(v) if isinstance(v,str) else v
        if a.cmd!="light":
            require(patch or (a.cmd=="env" and (a.file or a.export)) or (a.cmd=="camera" and a.clear),"Indica al menos una propiedad")
        elif a.remove:
            require(not patch and f is None,"Usa --remove sin pistas")
        for k,v in patch.items():
            put(dest,k,v,f,defaults[k],a.ease,a.loop,start)
    candidate=Scene(scene.root,plan,path.parent)
    result=sample(candidate,f if f is not None else start)
    if a.cmd=="env" and a.export:
        out=a.export.resolve()
        require(out.suffix.lower()==".json" and not out.is_relative_to(scene.root) and not out.exists(),
                "Exporta a un JSON nuevo fuera del mundo")
        if not a.dry_run:
            write_new(out,dest)
    if not a.dry_run:
        write(path,plan)
    return dict(result,saved=not a.dry_run,plan=str(path))
