"""Reglas declarativas. Resolver una vez al abrir el plan y consultar sin avanzar el reloj."""
from bisect import bisect_right
from collections import defaultdict
import json
import math
import re
from pathlib import Path
from .scene import Scene, EASING, read, require, number, validate_track, vec, mix, value
from .controls import ENV, LAMP, validate_fields, when
from .effects import unit
from .spatial import aabb
from .particles import PRESETS, validate as validate_particles

COMMANDS={"rule":"Crear, importar o quitar reacciones", "rules":"Consultar disparos y pasos resueltos"}
FIELDS={"pos","heading","pitch","roll","scale","visible","alpha","emissive","tint","material"}
OPS={"set","move","away","stop","env","light","emit"}
SELECT={"id","ids","kind","tag"}


def seconds(scene,x):
    require(number(x) and x>=0,"Se esperan segundos no negativos")
    return round(x*scene.fps)


def targets(scene,step):
    require(len(SELECT & step.keys())==1,"Elige id, ids, kind o tag")
    if "id" in step:
        ids=[step["id"]]
    elif "ids" in step:
        ids=step["ids"]
    else:
        ids=[i for i,e in scene.items.items() if
             (e["kind"]==step["kind"] if "kind" in step else step["tag"] in e.get("tags",[]))]
    require(isinstance(ids,list) and ids and all(i in scene.items for i in ids),
            f"Selección vacía o ID desconocido en {step}. Consulta inspect")
    return sorted(set(ids))


def condition(scene,c,names):
    require(isinstance(c,dict) and len(c)==1,"Cada condición requiere una clave")
    key,arg=next(iter(c.items()))
    if key in ("all","any"):
        require(isinstance(arg,list) and arg,"Grupo de condiciones vacío")
        return key,[condition(scene,v,names) for v in arg]
    if key=="at":
        require(arg is not None,"Falta el tiempo de inicio")
        return key,when(scene,arg)
    if key=="after":
        require(arg in names,f"Regla anterior desconocida: {arg}")
    elif key=="event":
        group=next((g for g in scene.plan.get("events",[]) if g["name"]==arg),None)
        require(group is not None,f"Evento desconocido: {arg}")
        return "at",round(group["at"]*scene.fps)
    elif key in ("near","contact"):
        require(isinstance(arg,list) and len(arg)==(3 if key=="near" else 2) and
                all(i in scene.items for i in arg[:2]) and arg[0]!=arg[1],"Usa dos IDs distintos y existentes")
        if key=="near":
            require(number(arg[2]) and arg[2]>=0,"Distancia no válida")
    elif key=="ambient":
        require(isinstance(arg,list) and len(arg)==3 and arg[0] in ("brightness","rain","flash","wind","fog")
                and arg[1] in ("==","!=","<",">","<=",">=") and number(arg[2]),
                "Usa ambient [brightness|rain|flash|wind|fog, operador, número]")
    elif key=="state":
        require(isinstance(arg,list) and len(arg)==4,"Usa state [ID, campo, operador, valor]")
        i,k,op,v=arg
        require(i in scene.items and k in FIELDS-{"pos","tint","scale"}|{"x","y","z","height"},
                "Usa un estado escalar, x, y, z, height, visible, emissive o material")
        if k in ("visible","emissive","material"):
            require(op in ("==","!="),"Compara estados discretos con == o !=")
            require(not isinstance(v,dict),"Valor de estado inválido")
            validate_track(k,v,scene.materials)
        else:
            require(number(v) and op in ("==","!=","<",">","<=",">="),"Comparación numérica inválida")
    else:
        raise ValueError(f"Condición desconocida: {key}. Usa at, event, near, contact, state, ambient, after, all o any")
    return key,arg


def dependencies(test):
    key,arg=test
    if key=="after":
        yield arg
    elif key in ("all","any"):
        for child in arg:
            yield from dependencies(child)


def observed(test):
    key,arg=test
    if key in ("near","contact"):
        yield from arg[:2]
    elif key=="state":
        yield arg[0]
    elif key in ("all","any"):
        for child in arg:
            yield from observed(child)


def compare(a,op,b):
    return {"==":a==b,"!=":a!=b,"<":a<b,">":a>b,"<=":a<=b,">=":a>=b}[op]


def matches(test,f,ends,get_state,scene):
    key,arg=test
    if key=="at":
        return f>=arg
    if key=="after":
        return arg in ends and ends[arg]<=f
    if key in ("all","any"):
        return (all if key=="all" else any)(matches(t,f,ends,get_state,scene) for t in arg)
    if key=="ambient":
        k,op,b=arg
        env=scene.effects.environment(f)
        a=sum(x*y for x,y in zip(env["rgb"],(.2126,.7152,.0722))) if k=="brightness" else env.get(k,0)
        return compare(a,op,b)
    state=get_state()
    if key=="state":
        i,k,op,b=arg
        a=state[i]["pos"]["xyz".index(k)] if k in ("x","y","z") else state[i][k]
        return compare(a,op,b)
    i,j=arg[:2]
    if not state[i]["visible"] or not state[j]["visible"]:
        return False
    if key=="near":
        return math.dist(state[i]["center"],state[j]["center"])<=arg[2]
    a,b=(aabb(state[k],scene.items[k]["bounds"]) for k in (i,j))
    return all(a[1][q]>=b[0][q] and b[1][q]>=a[0][q] for q in range(3))


def prepare(scene,name,rule):
    require(isinstance(rule,dict) and not set(rule)-{"when","steps","seed","repeat","gap"},
            f"{name}: usa when, steps, seed, repeat y gap")
    steps=rule.get("steps")
    require(isinstance(steps,list) and 1<=len(steps)<=128,"Usa de 1 a 128 pasos")
    repeat=rule.get("repeat",1)
    seed=rule.get("seed",0)
    require(type(seed) is int and type(repeat) is int and 1<=repeat<=256,"seed entero y repeat de 1 a 256")
    cursor=0
    jobs=[]
    for index,st in enumerate(steps):
        require(isinstance(st,dict) and len(OPS & st.keys())==1,f"{name}: una operación por paso entre {sorted(OPS)}")
        op=next(iter(OPS & st.keys()))
        fields=st[op]
        group=op in ("set","move","away","stop")
        allowed={op,"at","delay","duration","ease"}
        if group:
            allowed.update(SELECT|{"stagger","jitter"})
        if op=="light":
            allowed.add("values")
        require(not set(st)-allowed,f"{name}: campos desconocidos {sorted(set(st)-allowed)}")
        ids=targets(scene,st) if group else [None]
        length=st.get("duration",0)
        if isinstance(length,str) and length.startswith("@"):
            require(length+".end" in scene.cue_times,f"Duración de frase desconocida: {length}")
            duration=scene.cue_times[length+".end"]-scene.cue_times[length]
        else:
            duration=seconds(scene,length)
        start=(seconds(scene,st["at"]) if "at" in st else cursor)+seconds(scene,st.get("delay",0))
        ease=st.get("ease","smooth")
        require(ease in EASING,"Curva desconocida")
        if op in ("set","env","light"):
            if op=="light":
                require(fields in scene.plan.get("lights",{}),"Crea la luz con light antes de animarla")
                fields=st.get("values")
            require(isinstance(fields,dict) and fields and all(not isinstance(v,dict) for v in fields.values()),
                    "Usa valores finales constantes por paso")
            if op=="set":
                require(set(fields)<=FIELDS,f"Campos admitidos: {sorted(FIELDS)}")
                for k,v in fields.items():
                    validate_track(k,v,scene.materials)
            else:
                validate_fields(fields,ENV if op=="env" else LAMP)
        elif op=="move":
            vec(fields,"Desplazamiento XYZ")
        elif op=="away":
            require(isinstance(fields,list) and len(fields)==2 and fields[0] in scene.items and
                    number(fields[1]) and fields[1]>=0,"Usa away [ID, metros]")
        elif op=="stop":
            require(fields is True and duration==0,"stop requiere true y es instantáneo")
        elif op=="emit":
            require(isinstance(fields,dict) and "start" not in fields and not duration,
                    "Usa emit con parámetros del emisor. Programa el inicio con at y la duración dentro de emit")
            preset=fields.get("preset")
            require("preset" not in fields or preset in PRESETS,"Preset inexistente")
            fields=dict(PRESETS.get(preset,{}),**{k:v for k,v in fields.items() if k!="preset"})
            validate_particles(scene,{"probe":fields})
        for j,i in enumerate(ids):
            require((len(jobs)+1)*repeat<=20000,"Reduce las acciones de grupo o repeat")
            if group:
                require("parent" not in scene.items[i],f"{i}: usa la raíz para acciones de grupo")
            stagger=st.get("stagger",0)
            jitter=st.get("jitter",0)
            seconds(scene,stagger)
            seconds(scene,jitter)
            delay=round(scene.fps*(j*stagger+jitter*unit(seed,f"{index}/{i}")))
            at=start+delay
            jobs.append((at,op,i if group else st.get("light"),fields,duration,ease))
            cursor=max(cursor,at+duration)
    gap=seconds(scene,rule.get("gap",0))
    require(repeat==1 or cursor+gap>0,"Añade duración o gap para repetir")
    return [(at+r*(cursor+gap),*job) for r in range(repeat) for at,*job in jobs],cursor*repeat+gap*(repeat-1)



class Behaviors:
    def __init__(self):
        self.channels=defaultdict(dict)
        self.targets=set()
        self.materials=defaultdict(set)
        self.emitters={}
        self.log={}
        self.trace=defaultdict(list)
        self.conflicts=[]
        self.scheduled=0

    def values(self,scope,f):
        result={}
        for key,(times,segments) in self.channels.get(scope,{}).items():
            j=bisect_right(times,f)-1
            if j<0:
                continue
            end,a,b,ease=segments[j]
            start=times[j]
            result[key]=b if f>=end else mix(a,b,EASING[ease]((f-start)/(end-start)))
        return result

    def apply(self,scene,f,name,job,state):
        op,i,fields,duration,ease=job
        self.trace[name].append(dict(start=f,end=f+duration,op=op,target=i))
        if op=="emit":
            key=f"rule.{name}.{len(self.emitters)}"
            require(key not in scene.plan.get("emitters",{}),f"Nombre de emisor reservado: {key}")
            self.emitters[key]=dict(fields,start=f)
            return
        if op in ("env","light"):
            scope=(op,i)
            if op=="env":
                base=dict(ENV,sky=scene.world["sky"])
                base.update(scene.plan["environment"])
                if base["horizon"] is None:
                    base["horizon"]=base["sky"]
            else:
                base=dict(LAMP,**scene.plan["lights"][i])
            before={k:value(base[k],f) for k in fields}
            before.update(self.values(scope,f))
        else:
            scope=("entity",i)
            self.targets.add(i)
            before=state()[i]
            if op=="stop":
                fields={k:before[k] for k in ("pos","heading","pitch","roll","sourceFrame") if k in before}
            if op=="away":
                origin,distance=fields
                other=state()[origin]
                x,y=[u-v for u,v in zip(before["pos"][:2],other["pos"][:2])]
                angle=math.atan2(y,x) if x or y else math.tau*unit(0,i)
                fields=[distance*math.cos(angle),distance*math.sin(angle),0]
            if op in ("move","away"):
                fields={"pos":[a+b for a,b in zip(before["pos"],fields)]}
            if "material" in fields:
                self.materials[i].add(fields["material"])
        for k,v in fields.items():
            times,segments=self.channels[scope].setdefault(k,([],[]))
            if times and (times[-1]==f or segments[-1][0]>f):
                self.conflicts.append(dict(rule=name,frame=f,scope=scope,field=k))
            times.append(f)
            segments.append((f+duration,before[k],v,ease))

    def compile(self,scene):
        rules=scene.plan.get("rules",{})
        require(isinstance(rules,dict) and len(rules)<=128,"rules debe ser un objeto de hasta 128 reglas")
        if not rules:
            return
        watched=set()
        pending={}
        graph={}
        for name,r in rules.items():
            require(re.fullmatch("[A-Za-z0-9_.-]+",name),f"Nombre de regla inválido: {name}")
            jobs,length=prepare(scene,name,r)
            test=condition(scene,r.get("when",{"at":0}),rules)
            watched.update(observed(test))
            for _,op,i,fields,_,_ in jobs:
                if op not in ("light","env","emit"):
                    watched.add(i)
                if op=="away":
                    watched.add(fields[0])
            graph[name]=set(dependencies(test))
            pending[name]=(test,jobs,length)
            self.log[name]=dict(start=None,end=None,actions=len(jobs))
            self.scheduled+=len(jobs)
            require(self.scheduled<=30000,"El plan supera 30000 acciones. Reduce repeticiones o grupos")
        while graph:
            ready={n for n,deps in graph.items() if not deps}
            require(ready,f"Ciclo entre reglas: {list(graph)}")
            graph={n:deps-ready for n,deps in graph.items() if n not in ready}
        for i in reversed(scene.order):
            if i in watched and "parent" in scene.items[i]:
                watched.add(scene.items[i]["parent"])
        order=[i for i in scene.order if i in watched]
        ends={}
        queue=defaultdict(list)
        for f in range(scene.frames):
            if not pending and not queue:
                break
            cached=None
            def state():
                nonlocal cached
                if cached is None:
                    cached=scene.state(f,order=order)
                return cached
            # Las reglas de una ronda observan la misma instantánea. Los cambios
            # inmediatos se ven en la ronda siguiente, dentro del mismo cuadro.
            while True:
                batch=queue.pop(f,[])
                for name,job in batch:
                    self.apply(scene,f,name,job,state)
                if batch:
                    cached=None
                triggered=[n for n,(test,_,_) in pending.items() if matches(test,f,ends,state,scene)]
                if not triggered:
                    break
                for n in triggered:
                    _,jobs,length=pending.pop(n)
                    ends[n]=f+length
                    self.log[n].update(start=f,end=f+length,cut=f+length>=scene.frames)
                    for at,*job in jobs:
                        if f+at<scene.frames:
                            queue[f+at].append((n,job))

    def report(self):
        return dict(timeline=self.log,untriggered=[n for n,r in self.log.items() if r["start"] is None],
                    truncated=[n for n,r in self.log.items() if r.get("cut")],
                    conflicts=len(self.conflicts),examples=self.conflicts[:5])

    def active(self,f):
        return [n for n,r in self.log.items() if r["start"] is not None and r["start"]<=f<=r["end"]]


def arguments(c,cmd):
    if cmd=="rules":
        c.add_argument("--name")
        c.add_argument("--limit",type=int,default=12)
        c.add_argument("-f","--frame")
        return
    c.add_argument("name",nargs="?")
    c.add_argument("--file",type=Path,help="Con nombre, una regla. Sin nombre, un mapa de reglas")
    c.add_argument("--replace",action="store_true")
    c.add_argument("--remove",action="store_true")
    c.add_argument("--dry-run",action="store_true")
    cond=c.add_mutually_exclusive_group()
    cond.add_argument("--at",help="Cuadro, marcador o segundos con s")
    cond.add_argument("--near",nargs=3,metavar=("A","B","METROS"))
    cond.add_argument("--contact",nargs=2)
    cond.add_argument("--after")
    selector=c.add_mutually_exclusive_group()
    selector.add_argument("--id",nargs="+",dest="ids")
    selector.add_argument("--kind")
    selector.add_argument("--tag")
    op=c.add_mutually_exclusive_group()
    op.add_argument("--move",type=float,nargs=3)
    op.add_argument("--away",nargs=2,metavar=("ID","METROS"))
    op.add_argument("--stop",action="store_true",default=None)
    op.add_argument("--set",help="JSON de propiedades finales")
    c.add_argument("--duration",type=lambda v:v if v.startswith("@") else float(v),help="Segundos o duración de @frase")
    for field in ("delay","stagger","jitter","gap"):
        c.add_argument("--"+field,type=float)
    c.add_argument("--repeat",type=int)
    c.add_argument("--seed",type=int)


def run(scene,a):
    from .events import write
    if a.cmd=="rules":
        out=scene.behaviors.report()
        out.update(conditions=["at","near","contact","state","ambient","event","after","all","any"],
                   operations=sorted(OPS),guide="REGLAS.md")
        if a.name:
            require(a.name in out["timeline"],"Nombre desconocido. Consulta rules")
            out["definition"]=scene.plan["rules"][a.name]
            require(1<=a.limit<=500,"Usa --limit de 1 a 500")
            trace=scene.behaviors.trace[a.name]
            out["trace"]=[r for r in trace if a.frame is None or r["start"]<=a.frame<=r["end"]][:a.limit]
        if a.frame is not None:
            out["active"]=scene.behaviors.active(a.frame)
        return out
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Usa un plan fuera del mundo")
    rules=scene.plan.setdefault("rules",{})
    require(a.name or a.file,"Indica un nombre o --file")
    args={k:v for k,v in vars(a).items() if k in ("at","near","contact","after","move","away","stop",
          "set","ids","kind","tag","delay","duration","stagger","jitter","repeat","gap","seed") and v is not None}
    if a.remove:
        require(a.name in rules and not (a.replace or a.file or args),"Usa NOMBRE --remove sin otras acciones")
        del rules[a.name]
    else:
        if a.file:
            require(not args,"Usa --file sin condiciones ni acciones adicionales")
            data=read(a.file)
            additions={a.name:data} if a.name else data
        else:
            cond={k:args.pop(k) for k in ("at","near","contact","after") if k in args}
            if a.near:
                cond["near"][2]=float(a.near[2])
            if a.away:
                args["away"][1]=float(a.away[1])
            if a.set is not None:
                args["set"]=json.loads(a.set)
            options={k:args.pop(k) for k in ("repeat","gap","seed") if k in args}
            additions={a.name:dict(when=cond or {"at":0},steps=[args],**options)}
        require(isinstance(additions,dict) and additions,"Indica un mapa de reglas válido")
        require(a.replace or not rules.keys() & additions.keys(),"Nombre ocupado. Usa --replace")
        rules.update(additions)
    candidate=Scene(scene.root,scene.plan,path.parent)
    if not a.dry_run:
        write(path,scene.plan)
    return dict(saved=not a.dry_run,plan=str(path),**candidate.behaviors.report())
