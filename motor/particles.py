"""Emisores con trayectorias analíticas. Sin avanzar una simulación para buscar un cuadro."""
import argparse
import math
import random
import re
from collections import OrderedDict
from pathlib import Path

from .controls import when
from .materials import rgb
from .scene import Scene, mix, number, read, require, vec
from .spatial import linear, orient, rotate

LIBRARY=Path("biblioteca")/"particulas"
COMMANDS={"emit":"Crear, ajustar o quitar un emisor de partículas",
          "emitters":"Consultar recetas, presupuesto y partículas vivas, o exportar una receta"}

DEFAULT=dict(start=0,duration=None,parent=None,pos=[0,0,0],follow=False,seed=1,
             shape="point",radius=.3,extent=[1,1,1],rate=40,burst=0,life=1.5,
             direction=[0,0,1],spread=25,speed=2,gravity=[0,0,0],drag=0,
             turbulence=0,variation=.2,style="disc",size=[.16,.04],alpha=[1,0],
             colors=["FFFFFF"],spin=0,stretch=3,emissive=True,limit=500,
             collide=None,bounce=.35,friction=.8)

PRESETS={
    "fire":dict(shape="disc",radius=.5,rate=95,life=.95,speed=2.7,spread=16,
                size=[.52,.36,.02],alpha=[.96,.83,0],colors=["FFFBC4","FFB325","FF4617","762233"],
                turbulence=.16,spin=80),
    "smoke":dict(shape="disc",radius=.4,rate=22,life=3.5,speed=1.6,spread=18,
                 size=[.42,1.35,2.5],alpha=[.12,.42,0],colors=["5D5560","C3B8B4"],emissive=False,
                 turbulence=.35,spin=23),
    "dust":dict(shape="disc",radius=1,rate=0,burst=95,life=1.8,speed=2.4,spread=83,
                drag=1.4,size=[.22,.72,1.1],alpha=[.6,.38,0],colors=["AC7851","FEE3B9"],emissive=False),
    "water":dict(rate=140,life=1.65,speed=7.2,spread=10,gravity=[0,0,-9.81],variation=.09,
                 style="streak",size=[.065,.035],colors=["D7FFFF","36BEFF"],alpha=[.9,.72,0]),
    "sparks":dict(rate=0,burst=90,life=1.35,speed=6,variation=.45,spread=145,
                  gravity=[0,0,-6],style="streak",size=[.065,.01],stretch=6,
                  colors=["FFFFDB","FFCE52","FF4A17"],alpha=[1,1,0]),
    "debris":dict(shape="box",extent=[.8,.8,.4],rate=45,burst=18,life=2.2,speed=3,spread=55,
                  gravity=[0,0,-9.81],drag=.15,turbulence=0,style="quad",size=[.14,.05],spin=260,
                  colors=["C9B8A6","8A7A6E","4B4448"],alpha=[1,1,.8],emissive=False,
                  collide=0.0,bounce=.35,friction=.72)
}

SHAPES=("point","disc","ring","sphere","box")
STYLES=("disc","quad","star","streak")
RANGES=dict(rate=(0,10000),burst=(0,10000),life=(.001,120),speed=(0,10000),spread=(0,180),
            drag=(0,100),turbulence=(0,1000),variation=(0,1),stretch=(.01,100),spin=(-36000,36000),
            radius=(0,10000),limit=(1,4096),seed=(0,1000000))


def validate(scene,specs=None):
    plan=scene.plan
    budget=plan.get("particleBudget",1500)
    require(type(budget) is int and 1<=budget<=4096,"particleBudget debe estar entre 1 y 4096")
    if specs is None:
        specs=plan.get("emitters",{})
    require(isinstance(specs,dict),"emitters debe ser un objeto por nombre")
    result={}
    for name,spec in specs.items():
        require(re.fullmatch("[A-Za-z0-9_.-]+",name) and isinstance(spec,dict),f"Emisor inválido {name}")
        require(not set(spec)-DEFAULT.keys(),f"{name}: campos desconocidos {sorted(set(spec)-DEFAULT.keys())}")
        e=dict(DEFAULT,**spec)
        require(e["parent"] is None or e["parent"] in scene.items,f"{name}: parent no existe")
        require(type(e["start"]) is int and 0<=e["start"]<scene.frames,f"{name}: inicio fuera del plan")
        require(e["duration"] is None or number(e["duration"]) and e["duration"]>0,"duration en segundos positivos")
        for k in ("pos","direction","extent","gravity"):
            vec(e[k],k)
        require(min(e["extent"])>=0 and math.hypot(*e["direction"])>1e-8,"Revisa extent o direction")
        for k,(low,high) in RANGES.items():
            require(number(e[k]) and low<=e[k]<=high,f"{name}: {k} fuera de {low}..{high}")
        for k in ("seed","burst","limit"):
            require(type(e[k]) is int,f"{k} debe ser entero")
        require(e["burst"] or e["rate"],"Activa --rate o --burst")
        require(e["shape"] in SHAPES and e["style"] in STYLES,"Revisa shape y style con emitters")
        require(all(type(e[k]) is bool for k in ("emissive","follow")),"follow y emissive son booleanos")
        require(e["collide"] is None or number(e["collide"]),f"{name}: collide requiere una altura Z numérica")
        require(number(e["bounce"]) and 0<=e["bounce"]<=1,f"{name}: bounce debe estar entre 0 y 1")
        require(number(e["friction"]) and 0<=e["friction"]<=1,f"{name}: friction debe estar entre 0 y 1")
        require(not (e["collide"] is not None and e["turbulence"]),f"{name}: collide no admite turbulence")
        for k in ("size","alpha","colors"):
            require(isinstance(e[k],list) and e[k],f"{name}: falta curva {k}")
        for k,maximum in (("size",1000),("alpha",1)):
            require(all(number(v) and 0<=v<=maximum for v in e[k]),f"{k} requiere valores de 0 a {maximum}")
        for c in e["colors"]:
            rgb(c)
        result[name]=e
    return result


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def normalize(v):
    length=math.hypot(*v)
    return tuple(x/length for x in v)


def flight_z(z,vz,gz,drag,t):
    if drag>1e-6:
        s=-math.expm1(-drag*t)/drag
        return z+vz*s+gz*(t-s)/drag
    return z+vz*t+.5*gz*t*t


def flight_vz(vz,gz,drag,t):
    s=-math.expm1(-drag*t)/drag if drag>1e-6 else t
    return vz*math.exp(-drag*t)+gz*s


def collide_flight(p,v,age,drag,gravity,ground,bounce,friction,max_bounces=96):
    """Vuelo analítico con rebotes en el plano horizontal z=ground. Sin avanzar estado."""
    x,y,z=p
    vx,vy,vz=v
    gx,gy,gz=gravity
    eps=1e-9
    if z<ground-eps:
        s=-math.expm1(-drag*age)/drag if drag>1e-6 else age
        pos=[x+vx*s,y+vy*s,flight_z(z,vz,gz,drag,age)]
        decay=math.exp(-drag*age)
        p_s=-math.expm1(-drag*age)/drag if drag>1e-6 else age
        return pos,[vx*decay+p_s*gx,vy*decay+p_s*gy,flight_vz(vz,gz,drag,age)],0
    remaining=age
    bounces=0
    for _ in range(max_bounces):
        if remaining<=eps:
            break
        f0=z-ground
        if abs(f0)<=1e-7 and vz<=0:
            tau=0.0
        else:
            if flight_z(z,vz,gz,drag,remaining)-ground>1e-7:
                break
            lo,hi=0.0,remaining
            for _ in range(48):
                mid=(lo+hi)/2
                if flight_z(z,vz,gz,drag,mid)-ground>0:
                    lo=mid
                else:
                    hi=mid
            tau=(lo+hi)/2
        s_tau=-math.expm1(-drag*tau)/drag if drag>1e-6 else tau
        decay=math.exp(-drag*tau)
        gg_tau=(tau-s_tau)/drag if drag>1e-6 else .5*tau*tau
        x+=vx*s_tau+gx*gg_tau
        y+=vy*s_tau+gy*gg_tau
        z=ground
        vx=vx*decay+gx*s_tau
        vy=vy*decay+gy*s_tau
        vz_impact=flight_vz(vz,gz,drag,tau)
        new_vz=-bounce*vz_impact if vz_impact<0 else 0.0
        if new_vz<.05:
            new_vz=0.0
        vx*=friction
        vy*=friction
        bounces+=1
        remaining-=max(0.0,tau)
        if new_vz<=0:
            if remaining>0:
                s_rem=-math.expm1(-drag*remaining)/drag if drag>1e-6 else remaining
                gg_rem=(remaining-s_rem)/drag if drag>1e-6 else .5*remaining*remaining
                decay=math.exp(-drag*remaining)
                x+=vx*s_rem+gx*gg_rem
                y+=vy*s_rem+gy*gg_rem
                vx=vx*decay+gx*s_rem
                vy=vy*decay+gy*s_rem
            return [x,y,ground],[vx,vy,0.0],bounces
        vz=new_vz
    if remaining>0:
        s_rem=-math.expm1(-drag*remaining)/drag if drag>1e-6 else remaining
        gg_rem=(remaining-s_rem)/drag if drag>1e-6 else .5*remaining*remaining
        x+=vx*s_rem+gx*gg_rem
        y+=vy*s_rem+gy*gg_rem
        z=flight_z(z,vz,gz,drag,remaining)
        decay=math.exp(-drag*remaining)
        vx=vx*decay+gx*s_rem
        vy=vy*decay+gy*s_rem
        vz=flight_vz(vz,gz,drag,remaining)
    return [x,y,z],[vx,vy,vz],bounces


def curve(values,t):
    u=t*(len(values)-1)
    j=int(u)
    return mix(values[j],values[min(j+1,len(values)-1)],u-j)


def interval(e,f,fps):
    elapsed=(f-e["start"])/fps
    if elapsed<0:
        return 0,0
    burst=e["burst"]
    rate=e["rate"]
    low=0 if elapsed<e["life"] else burst+math.floor((elapsed-e["life"])*rate+1e-8)+1
    high=burst+(math.floor(elapsed*rate+1e-8)+1 if rate else 0)
    if e["duration"] is not None:
        high=min(high,burst+math.ceil(e["duration"]*rate))
    return min(low,high),high


class Particles:
    def __init__(self,scene):
        self.scene=scene
        self.budget=scene.plan.get("particleBudget",1500)
        self.emitters=validate(scene)
        self.emitters.update(validate(scene,scene.behaviors.emitters))
        self.parents={e["parent"] for e in self.emitters.values() if e["parent"]}
        from .perception import animated
        self.moving=animated(scene) & self.parents if self.parents else set()
        self.poses=OrderedDict()
        self.peak=0
        self.max_dropped=0
        self.palettes={name:[rgb(c) for c in e["colors"]] for name,e in self.emitters.items()}

    def metrics(self):
        return dict(particlePeak=self.peak,particleBudget=self.budget,maxDroppedPerFrame=self.max_dropped) if self.emitters else {}

    def pose(self,key,frame,state):
        if state is not None:
            return state[key]
        if frame not in self.poses:
            state=self.scene.state(frame)
            self.poses[frame]={i:state[i] for i in self.moving}
            if len(self.poses)>256:
                self.poses.popitem(last=False)
        return self.poses[frame][key]

    def evaluate(self,f,state,env):
        remaining=self.budget
        rows=[]
        stats={}
        fps=self.scene.fps
        for name,e in self.emitters.items():
            lo,hi=interval(e,f,fps)
            count=min(hi-lo,e["limit"],remaining)
            stats[name]=dict(active=0,dropped=hi-lo-count)
            if not count:
                continue
            axis=normalize(e["direction"])
            a=normalize(cross(axis,(1,0,0) if abs(axis[0])<.9 else (0,1,0)))
            b=cross(axis,a)
            for i in range(hi-count,hi):
                born=0 if i<e["burst"] else (i-e["burst"])/e["rate"]
                age=max(0,(f-e["start"])/fps-born)
                t=age/e["life"]
                if t>=1:
                    continue
                parent=None
                if e["parent"]:
                    at=f if e["follow"] or e["parent"] not in self.moving else min(f,e["start"]+math.floor(born*fps+1e-8))
                    parent=self.pose(e["parent"],at,state if at==f else None)
                    if not parent["visible"]:
                        continue
                rng=random.Random((e["seed"]<<40)+i)
                angle=rng.random()*math.tau
                side=[x*math.cos(angle)+y*math.sin(angle) for x,y in zip(a,b)]
                shape=e["shape"]
                p=e["pos"]
                if shape in ("ring","disc"):
                    r=e["radius"]*(1 if shape=="ring" else math.sqrt(rng.random()))
                    p=[x+r*y for x,y in zip(p,side)]
                elif shape=="sphere":
                    d=normalize([rng.gauss(0,1) for _ in range(3)])
                    r=e["radius"]*rng.random()**(1/3)
                    p=[x+r*y for x,y in zip(p,d)]
                elif shape=="box":
                    p=[x+rng.uniform(-.5,.5)*w for x,w in zip(p,e["extent"])]
                phi=rng.random()*math.tau
                z=rng.uniform(math.cos(math.radians(e["spread"])),1)
                lateral=math.sqrt(max(0,1-z*z))
                speed=e["speed"]*(1+rng.uniform(-1,1)*e["variation"])
                v=[speed*(z*x+lateral*(u*math.cos(phi)+w*math.sin(phi))) for x,u,w in zip(axis,a,b)]
                if parent:
                    p=[x+y for x,y in zip(parent["pos"],rotate(linear(parent),p))]
                    v=rotate(orient(parent),v)
                drag=e["drag"]
                if e["collide"] is not None:
                    pos,velocity,bounces=collide_flight(p,v,age,drag,e["gravity"],
                                                        e["collide"],e["bounce"],e["friction"])
                else:
                    decay=math.exp(-drag*age)
                    s=-math.expm1(-drag*age)/drag if drag else age
                    g=(age-s)/drag if drag>1e-6 else age*age/2
                    pos=[x+s*y+g*h for x,y,h in zip(p,v,e["gravity"])]
                    velocity=[decay*y+s*h for y,h in zip(v,e["gravity"])]
                    if e["turbulence"]:
                        for j in range(3):
                            phase=rng.random()*math.tau
                            freq=rng.uniform(2,6)
                            pos[j]+=e["turbulence"]*(math.sin(phase+age*freq)-math.sin(phase))
                            velocity[j]+=e["turbulence"]*freq*math.cos(phase+age*freq)
                    bounces=0
                color=curve(self.palettes[name],t)
                if not e["emissive"]:
                    color=[min(1,x*y) for x,y in zip(color,env["rgb"])]
                size=curve(e["size"],t)*(1+e["variation"]*rng.uniform(-1,1))
                alpha=curve(e["alpha"],t)
                rows.append(dict(emitter=name,index=i,pos=pos,velocity=velocity,age=age,bounces=bounces,
                                 size=size,rgba=[*color,alpha],style=e["style"],stretch=e["stretch"],
                                 angle=angle+math.radians(e["spin"])*age))
                stats[name]["active"]+=1
                remaining-=1
        dropped=sum(x["dropped"] for x in stats.values())
        self.peak=max(self.peak,len(rows))
        self.max_dropped=max(self.max_dropped,dropped)
        return rows,dict(active=len(rows),budget=self.budget,emitters=stats,dropped=dropped)


def arguments(c,cmd):
    if cmd=="emitters":
        source=c.add_mutually_exclusive_group()
        source.add_argument("--name")
        source.add_argument("--preset",choices=PRESETS)
        c.add_argument("--export",type=Path)
        c.add_argument("-f","--frame",default="0")
        c.add_argument("--samples",type=int,default=0,help="Hasta 10 partículas de ejemplo")
        return
    c.add_argument("name")
    sources=c.add_mutually_exclusive_group()
    sources.add_argument("--preset",choices=PRESETS)
    sources.add_argument("--library",help="Nombre en biblioteca/particulas")
    sources.add_argument("--file",type=Path,help="Receta JSON para incrustar")
    sources.add_argument("--remove",action="store_true")
    c.add_argument("--dry-run",action="store_true")
    c.add_argument("--budget",type=int,help="Máximo global de partículas vivas")
    c.add_argument("--start",help="Cuadro, segundos con s o marcador")
    c.add_argument("--duration",type=float,help="Segundos de emisión")
    c.add_argument("--parent",help="ID de origen o - para soltarlo")
    c.add_argument("--shape",choices=SHAPES)
    c.add_argument("--style",choices=STYLES)
    for key in ("pos","direction","extent","gravity"):
        c.add_argument("--"+key,nargs=3,type=float)
    for key in ("alpha","colors","size"):
        c.add_argument("--"+key,nargs="+",type=str if key=="colors" else float)
    for key in ("emissive","follow"):
        c.add_argument("--"+key,action=argparse.BooleanOptionalAction,default=None)
    c.add_argument("--collide",type=float,help="Altura Z del plano de colisión; activa rebotes")
    for key in ("bounce","friction"):
        c.add_argument("--"+key,type=float)
    for key in RANGES:
        c.add_argument("--"+key,type=int if key in ("seed","burst","limit") else float)


def run(scene,a):
    from .events import write
    from .review import write_new
    if a.cmd=="emitters":
        system=scene.particles
        state=scene.state(a.frame)
        rows,report=system.evaluate(a.frame,state,scene.effects.environment(a.frame))
        report.update(library=sorted(p.stem for p in LIBRARY.glob("*.json")),frame=a.frame,presets=list(PRESETS),shapes=SHAPES,styles=STYLES,guide="PARTICULAS.md")
        require(0<=a.samples<=10,"Usa de 0 a 10 muestras")
        if a.preset:
            report["definition"]=dict(DEFAULT,**PRESETS[a.preset])
        if a.name:
            require(a.name in system.emitters,"Nombre de emisor desconocido")
            report["definition"]=system.emitters[a.name]
            rows=[r for r in rows if r["emitter"]==a.name]
        if a.samples:
            report["samples"]=rows[:a.samples]
        if a.export:
            dest=a.export.resolve()
            require((a.name or a.preset) and dest.suffix.lower()==".json" and not dest.exists() and not dest.is_relative_to(scene.root),
                    "Indica --name y un JSON nuevo fuera del mundo")
            write_new(dest,{k:v for k,v in report["definition"].items() if k not in ("parent","start","pos")})
            report["export"]=str(dest)
        return report
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Usa un plan fuera del mundo")
    plan=scene.plan
    sources=plan.setdefault("emitters",{})
    patch={k:getattr(a,k) for k in DEFAULT if getattr(a,k) is not None}
    if a.remove:
        require(a.name in sources and not patch and a.budget is None,"Usa --remove solo con un emisor existente")
        del sources[a.name]
    else:
        if a.budget is not None:
            plan["particleBudget"]=a.budget
        if a.start is not None:
            patch["start"]=when(scene,a.start)
        if a.parent=="-":
            patch["parent"]=None
        spec=sources.setdefault(a.name,{})
        if a.library:
            require(re.fullmatch("[A-Za-z0-9_.-]+",a.library),"Indica el nombre de la receta sin ruta")
            a.file=LIBRARY/(a.library+".json")
        if a.preset or a.file:
            recipe=PRESETS[a.preset] if a.preset else read(a.file)
            require(isinstance(recipe,dict),"Se requiere una receta JSON")
            spec={k:v for k,v in spec.items() if k in ("pos","parent","start")}
            spec.update(recipe)
        spec.update(patch)
        sources[a.name]=spec
    candidate=Scene(scene.root,plan,path.parent)
    system=candidate.particles
    bound=sum(min(e["limit"],e["burst"]+math.ceil(e["rate"]*min(e["duration"] or e["life"],e["life"])))
              for e in system.emitters.values())
    result=dict(name=a.name,saved=not a.dry_run,removed=a.remove,budget=system.budget,
                activeUpperBound=min(bound,system.budget),plan=str(path))
    if not a.remove:
        e=system.emitters[a.name]
        result["start"]=e["start"]
        result["style"]=e["style"]
        if bound>system.budget or e["burst"]+math.ceil(e["rate"]*min(e["duration"] or e["life"],e["life"]))>e["limit"]:
            result["hint"]="Posible recorte. Consulta dropped con emitters -f o reduce --rate y --life."
    if not a.dry_run:
        write(path,plan)
    return result
