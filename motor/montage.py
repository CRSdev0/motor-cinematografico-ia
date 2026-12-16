"""Montaje por frases. Reconstruye un plan validado antes de escribirlo."""
from bisect import bisect_right
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import math

from . import narration
from .controls import when
from .events import write
from .scene import Scene, mix, read, require

COMMANDS={"blocks":"Localizar frases, planos y acciones en la línea temporal",
          "retime":"Reajustar el montaje al cambiar la duración de las frases"}


def arguments(c,cmd):
    c.add_argument("--id",help="ID de frase sin @")
    if cmd=="blocks":
        return
    c.add_argument("--duration",help="Cuadros, segundos con s o auto")
    c.add_argument("--text",help="Nueva locución. Sin duración se mide con eSpeak NG")
    c.add_argument("--caption",help="Sustituir el texto visible")
    c.add_argument("--file",type=Path,help="Mapa JSON de cambios por ID")
    c.add_argument("--measure",action="store_true",help="Volver a medir la voz, por defecto de todo el guion")
    c.add_argument("--speed",type=int,help="Velocidad global de la guía. Recalcula las frases habladas")
    c.add_argument("-o","--output",type=Path,help="Guardar una copia nueva")
    c.add_argument("--dry-run",action="store_true")


def inventory(scene,selected):
    shots=[s["start"] for s in scene.shots]
    rows=[]
    last=0
    for c in scene.plan["script"]["cues"]:
        a,b=c["start"],c["end"]
        if not selected or selected==c["id"]:
            def inside(f):
                return f is not None and a<=f<b
            rows.append(dict(id=c["id"],text=c.get("text",""),start=a,end=b,duration=b-a,
                             seconds=(b-a)/scene.fps,gapBefore=a-last,shot=bisect_right(shots,a)-1,
                             cuts=[f for f in shots if inside(f)],
                             rules=[n for n,v in scene.behaviors.log.items() if inside(v["start"])],
                             events=[g["name"] for g in scene.plan.get("events",[]) if inside(round(g["at"]*scene.fps))],
                             emitters=[n for n,v in scene.plan.get("emitters",{}).items() if inside(v.get("start",0))]))
        last=b
    require(rows,"ID desconocido. Consulta blocks")
    return dict(blocks=rows,fps=scene.fps,frames=scene.frames,tail=scene.frames-last,guide="MONTAJE.md")


def patches(a,data):
    ids={c["id"] for c in data["cues"]}
    values={k:getattr(a,k) for k in ("text","caption","duration") if getattr(a,k) is not None}
    if a.file:
        require(not (a.id or values or a.measure),"Usa --file sin cambios individuales")
        edits=read(a.file)
    elif a.id:
        require(a.id in ids,"ID desconocido. Consulta blocks")
        if a.measure:
            require("duration" not in values,"Elige --measure o --duration")
            values["duration"]="auto"
        edits={a.id:values}
    else:
        require(not values and (a.measure or a.speed is not None),"Usa --id con cambios, --file o --measure")
        edits={}
    require(isinstance(edits,dict) and edits.keys()<=ids,"IDs desconocidos en el mapa de cambios")
    for k,v in edits.items():
        require(isinstance(v,dict) and v and v.keys()<={"text","caption","duration"},f"{k}: usa text, caption o duration")
    if a.speed is not None:
        data["speed"]=a.speed
    if a.speed is not None or (a.measure and not a.id):
        for c in data["cues"]:
            if str(edits.get(c["id"],{}).get("text",c.get("text",""))).strip():
                edits.setdefault(c["id"],{}).setdefault("duration","auto")
    require(edits,"Sin cambios que aplicar")
    return edits


def adjust(scene,data,edits):
    for c in data["cues"]:
        change=edits.get(c["id"],{})
        if "text" in change:
            c["text"]=change["text"]
            if "caption" not in change and c.get("caption")!="":
                c.pop("caption",None)
        if "caption" in change:
            c["caption"]=change["caption"]
    narration.settings(data)
    knots={0:0}
    delta=0
    changes=[]
    with TemporaryDirectory() as tmp:
        for c in data["cues"]:
            a,b=c["start"],c["end"]
            change=edits.get(c["id"],{})
            d=change.get("duration","auto" if "text" in change and c["text"].strip() else b-a)
            if d=="auto":
                require(c.get("text","").strip(),f"{c['id']}: hace falta texto para medir la voz")
                samples=narration.synth(data,c,Path(tmp)/"frase.wav")
                d=math.ceil(samples*scene.fps/22050)
            elif isinstance(d,str):
                d=round(float(d[:-1])*scene.fps) if d.endswith("s") else int(d)
            require(type(d) is int and d>0,f"{c['id']}: duración mínima de un cuadro")
            knots[a]=c["start"]=a+delta
            delta+=d-(b-a)
            knots[b]=c["end"]=b+delta
            if change or (a,b)!=(c["start"],c["end"]):
                changes.append(dict(id=c["id"],before=[a,b],after=[c["start"],c["end"]]))
    knots[scene.frames]=scene.frames+delta
    require(1<=knots[scene.frames]<=100000,"Montaje fuera del límite de 100000 cuadros")
    return knots,changes


class Clock:
    def __init__(self,knots):
        self.old=sorted(knots)
        self.new=[knots[f] for f in self.old]
        self.bends=[]
        slope=1
        for i,f in enumerate(self.old):
            next_slope=(self.new[i+1]-self.new[i])/(self.old[i+1]-f) if i+1<len(self.old) else 1
            if next_slope!=slope:
                self.bends.append(f)
            slope=next_slope

    def __call__(self,f):
        i=bisect_right(self.old,f)-1
        if i<0:
            return f
        if i==len(self.old)-1:
            return f+self.new[i]-self.old[i]
        # El último cuadro de un bloque nunca pasa al siguiente al comprimir.
        a,b=self.old[i:i+2]
        x,y=self.new[i:i+2]
        return min(y-1,x+round((f-a)*(y-x)/(b-a)))


def remap(scene,plan,clock):
    fps=scene.fps
    counts={}
    def move(f,key):
        new=clock(f)
        if new!=f:
            counts[key]=counts.get(key,0)+1
        return new
    def tracks(fields,label):
        for k,t in fields.items():
            if isinstance(t,dict) and "keys" in t:
                keys=[[move(f,"keys"),v] for f,v in t["keys"]]
                require(len({f for f,_ in keys})==len(keys),f"Se superponen claves de {label}.{k}. Amplía el bloque")
                # Una curva lineal puede cruzar un bloque entero sin tener claves dentro.
                if t.get("ease","linear")=="linear" and t.get("loop","once")=="once":
                    used={f for f,_ in keys}
                    for (a,u),(b,v) in zip(t["keys"],t["keys"][1:]):
                        j=bisect_right(clock.bends,a)
                        while j<len(clock.bends) and clock.bends[j]<b:
                            f=clock.bends[j]
                            if clock(f) not in used:
                                keys.append([clock(f),mix(u,v,(f-a)/(b-a))])
                                used.add(clock(f))
                                counts["inserted"]=counts.get("inserted",0)+1
                            j+=1
                    keys.sort(key=lambda k:k[0])
                t["keys"]=keys
    plan["frames"]=clock(scene.frames)
    for shot in plan["shots"]:
        shot["start"]=move(shot["start"],"cuts")
        tracks(shot.get("lens",{}),"lens")
    require(len({s["start"] for s in plan["shots"]})==len(plan["shots"]),"Dos cortes coinciden. Amplía el bloque")
    tracks(plan["environment"],"environment")
    for name,spec in plan.get("sets",{}).items():
        for k,t in spec.get("environment",{}).items():
            tracks({k:t},f"sets.{name}.environment")
    for section in ("changes","lights"):
        for name,fields in plan.get(section,{}).items():
            tracks(fields,name)
    for k,f in plan.get("markers",{}).items():
        plan["markers"][k]=move(f,"markers")
    for e in plan.get("emitters",{}).values():
        start=e.get("start",0)
        e["start"]=move(start,"emitters")
        if e.get("duration") is not None:
            end=start+round(e["duration"]*fps)
            diff=(clock(end)-e["start"])-(end-start)
            if diff:
                e["duration"]=max(1,clock(end)-e["start"])/fps
    for g in plan.get("events",[]):
        origin=g["at"]
        old=round(origin*fps)
        new=move(old,"events")
        for step in g["steps"]:
            f=round((origin+step.get("delay",0))*fps)
            start=move(f,"eventSteps")
            if start-new!=f-old:
                step["delay"]=(start-new)/fps
            for field in ("duration","hold"):
                if field in step:
                    n=round(step[field]*fps)
                    length=clock(f+n)-clock(f)
                    if n!=length:
                        step[field]=max(1,length)/fps
                    f+=n
        if new!=old:
            g["at"]=new/fps
    def condition(cond):
        if "at" in cond:
            v=cond["at"]
            if not str(v).startswith("@") and str(v) not in scene.plan.get("markers",{}):
                f=when(scene,v)
                mapped=move(f,"rules")
                if mapped!=f:
                    cond["at"]=mapped
        for key in ("all","any"):
            for child in cond.get(key,[]):
                condition(child)
    for rule in plan.get("rules",{}).values():
        condition(rule.get("when",{}))
    return counts


def run(scene,a):
    require("script" in scene.plan,"Añade frases con script --file")
    if a.cmd=="blocks":
        return inventory(scene,a.id)
    source=a.plan.resolve()
    path=a.output.resolve() if a.output else source
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Guarda el plan fuera del mundo")
    require(not a.output or not path.exists(),"Usa un nombre nuevo para la copia")
    require(not scene.models or path.parent==source.parent,"Guarda la copia junto al plan con sus GLB")
    plan=deepcopy(scene.plan)
    data=plan["script"]
    edits=patches(a,data)
    knots,changes=adjust(scene,data,edits)
    clock=Clock(knots)
    moves=remap(scene,plan,clock)
    candidate=Scene(scene.root,plan,path.parent)
    report=candidate.behaviors.report()
    drift=[]
    for name,info in scene.behaviors.log.items():
        expected=clock(info["start"]) if info["start"] is not None else None
        actual=report["timeline"][name]["start"]
        if actual!=expected:
            drift.append(dict(rule=name,expected=expected,actual=actual))
    if not a.dry_run:
        write(path,plan)
    return dict(saved=not a.dry_run,plan=str(path),beforeFrames=scene.frames,frames=candidate.frames,
                fps=scene.fps,changes=changes,moved=moves,drift=drift,untriggered=report["untriggered"],
                truncated=report["truncated"],conflicts=report["conflicts"])
