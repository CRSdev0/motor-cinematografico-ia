"""Línea base reproducible de PAL: dos políticas guionizadas sobre el mismo encargo.

No sustituye la evaluación con agentes independientes ni la revisión humana ciega:
registra llamadas, tiempo, bytes de respuesta, uso de brief/direcciones/storyboard,
valores por defecto y resultado técnico para comparar iteraciones.
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
PY=sys.executable
CINE=ROOT/"cine.py"


def box(pos,dims,color=(.8,.4,.2)):
    return dict(kind="prop",pos=pos,box=dims,color=list(color))


def make_world(folder):
    world=folder/"taller"
    world.mkdir(parents=True,exist_ok=True)
    data=dict(format=1,units="m",up="Z",name="Taller PAL",fps=24,frames=24,sky=[.1,.2,.3],
              entities={"hero":box([0,0,0],[2,2,2]),"friend":box([2.4,0,0],[1.4,1.4,1.4],[.2,.6,.9])},
              shots=[dict(start=0,pos=[0,-9,1],target="hero",fov=55)])
    (world/"world.json").write_text(json.dumps(data),encoding="utf8")
    return world


class Session:
    def __init__(self,work,world):
        self.work=work; self.world=world; self.calls=[]; self.bytes=0; self.seconds=0.0

    def cli(self,*args,expect=True):
        start=time.perf_counter()
        run=subprocess.run([PY,"-S",str(CINE),args[0],str(self.world),*map(str,args[1:])],
                           cwd=self.work,text=True,capture_output=True)
        elapsed=time.perf_counter()-start
        data=json.loads(run.stdout) if run.stdout.strip().startswith("{") else {"ok":False,"detail":run.stdout[-300:]+run.stderr[-300:]}
        self.calls.append(dict(cmd=args[0],ok=bool(data.get("ok")),seconds=round(elapsed,3),bytes=len(run.stdout.encode("utf8"))))
        self.bytes+=len(run.stdout.encode("utf8")); self.seconds+=elapsed
        if expect:
            if run.returncode!=0 or not data.get("ok"):
                raise RuntimeError(f"{args[0]} falló: {data}")
        return data

    def result(self,extra):
        return dict(calls=len(self.calls),seconds=round(self.seconds,3),responseBytes=self.bytes,
                    callList=self.calls,**extra)


def direct_policy(work,world):
    s=Session(work,world)
    s.cli("new","-o","plan.json")
    s.cli("shot","-p","plan.json","--id","hero","--reset","--style","wide","--frames",24,"--fov",55)
    audit=s.cli("audit","-p","plan.json")
    s.cli("render","-p","plan.json","-o","final.mp4","--size","160x90")
    return s.result(dict(policy="directa",technicalStatus=audit["status"],
                         briefPresent=False,directionsExplored=0,storyboard=False,
                         defaultsUsed=audit.get("defaultsUsed",[]),finalVideo=(work/"final.mp4").exists()))


def pal_policy(work,world):
    s=Session(work,world)
    s.cli("new","-o","plan.json")
    brief=dict(goal="Presentar dos piezas del taller",audience="público general",tone=["claro","cercano"],
               format={"profile":"shorts","duration":"1s"},mustShow=["hero","friend"],avoid=["texto pequeño"],
               free=["paleta","encuadre"])
    (work/"brief.json").write_text(json.dumps(brief),encoding="utf8")
    s.cli("brief","-p","plan.json","--file","brief.json")
    s.cli("shot","-p","plan.json","--id","hero","--reset","--style","orbit","--ensure","friend",
          "--frames",24,"--fov",55)
    draft=s.cli("draft","-p","plan.json","-o","direcciones","--directions",3,"--frames",4,"--tile",128)
    s.cli("brief","-p","plan.json","--approve","B","--note","encuadre más claro")
    s.cli("storyboard","-p","plan.json","-o","hoja.png","--frames",4,"--tile",128)
    s.cli("overlay","-p","plan.json","titulo","--text","Taller","--start",0,"--end",24,"--x",".5","--y",".14")
    audit=s.cli("audit","-p","plan.json")
    active="plan.json"
    if audit["status"]!="pass":
        fixed=s.cli("fix","-p","plan.json","--ensure","friend")
        active=fixed.get("activePlan","plan.json")
        audit=s.cli("audit","-p",active)
    status=s.cli("status","-p",active)
    s.cli("render","-p",active,"-o","final.mp4","--size","96x54","--reuse","--formats","9:16,16:9")
    axes=sorted({tuple(sorted((k,str(v)) for k,v in d["axes"].items())) for d in draft["directions"]})
    return s.result(dict(policy="PAL",technicalStatus=audit["status"],
                         briefPresent=status["brief"]["present"],briefCoverage=status["brief"]["mustShow"],
                         approved=status["creative"]["chosenDirection"],directionsExplored=len(draft["directions"]),
                         distinctDirections=len(axes),storyboard=(work/"hoja.png").exists(),
                         defaultsUsed=status["creative"]["defaultsUsed"],unmeasured=status["creative"]["unmeasured"],
                         outputs=(work/"final-9x16.mp4").exists() and (work/"final-16x9.mp4").exists()))


def main():
    report=dict(note="Benchmark guionizado reproducible; no mide tokens de un LLM ni calidad estética. "
                     "La evaluación con agentes independientes y revisión humana ciega es externa.",
                policies={})
    for name,policy in (("directa",direct_policy),("pal",pal_policy)):
        with tempfile.TemporaryDirectory(prefix="pal-eval-") as tmp:
            work=Path(tmp); world=make_world(work)
            report["policies"][name]=policy(work,world)
    print(json.dumps(report,ensure_ascii=True,indent=2))


if __name__=="__main__":
    main()
