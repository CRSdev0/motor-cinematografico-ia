"""Recetas declarativas, independientes del mundo. El plan contiene una copia resuelta."""
import copy
import json
import os
from pathlib import Path
import re
import tempfile

from .scene import Scene, read, require, number
from .resources import limit_cpu

LIBRARY=Path(__file__).with_name("library")
COMMANDS={"events":"Descubrir efectos, grupos y eventos activos",
          "event":"Aplicar una receta por nombre o ruta JSON",
          "remove-event":"Quitar un evento del montaje",
          "save-event":"Guardar eventos como receta reutilizable"}
USER_LIBRARY=Path("biblioteca")
COMMON={"op","delay","duration","seed"}
OPTIONS={"levitate":{"height","tilt","hold","groundColors"},"stampede":{"distance","origin"},
         "storm":{"intensity","wind","lightning","hold"},"blackout":{"intensity","hold","lights"}}
SELECTORS={"kind","tag","ids"}
RANGES={"duration":(0,3600),"delay":(0,100000),"hold":(0,100000),
        "intensity":(0,1),"height":(0,10000),"tilt":(0,180),"wind":(-50,50),"distance":(0,1000)}


def arguments(c,cmd):
    if cmd=="event":
        c.add_argument("recipe",help="Nombre de biblioteca o ruta .json")
        c.add_argument("--name")
        c.add_argument("--replace",action="store_true")
        c.add_argument("--seed",type=int)
        c.add_argument("--at",default=0,help="Inicio en segundos o @frase")
        select=c.add_mutually_exclusive_group()
        select.add_argument("--id",dest="ids",action="append")
        select.add_argument("--kind")
        select.add_argument("--tag")
        for key in ("duration","hold","intensity","height","tilt","distance","wind"):
            c.add_argument("--"+key,type=float)
        c.add_argument("--origin",help="ID del foco de la huida")
        c.add_argument("--no-lightning",dest="lightning",action="store_false",default=None)
        c.add_argument("--video",type=Path,help="MP4 del perfil activo, sin cambiar los planos")
    if cmd in ("event","remove-event"):
        c.add_argument("--dry-run",action="store_true")
    if cmd=="remove-event":
        c.add_argument("name")
    if cmd=="save-event":
        c.add_argument("--name",help="Sin nombre exporta toda la secuencia")
        export=c.add_mutually_exclusive_group(required=True)
        export.add_argument("-o","--output",type=Path)
        export.add_argument("--as",dest="alias",help="Registrar en biblioteca/ para invocar por nombre")


def select(items,step):
    op=step["op"]
    if "ids" in step:
        keys=step["ids"]
        require(isinstance(keys,list) and all(isinstance(i,str) and i in items for i in keys),
                "Hay IDs que no existen en este mundo")
    elif "tag" in step:
        keys=[i for i,e in items.items() if step["tag"] in e.get("tags",[]) and "parent" not in e]
    elif "kind" in step:
        keys=[i for i,e in items.items() if e["kind"]==step["kind"] and "parent" not in e]
    elif op=="blackout":
        keys=[i for i,e in items.items() if e["kind"]=="sun" or "sun" in e.get("tags",[])]
    else:
        keys=[]
    if op in ("levitate","stampede"):
        require(keys,f"{op}: sin destinatarios. Consulta events y usa --kind, --tag o --id.")
    return sorted(set(keys))


def validate_step(step,resolved=False):
    op=step["op"]
    require(op in OPTIONS,f"Efecto desconocido: {op}")
    targeted=op in ("levitate","stampede")
    allowed=COMMON|OPTIONS[op]|(SELECTORS if targeted else set())
    if resolved:
        allowed.add("targets")
    require(not set(step)-allowed,f"Propiedades no admitidas en {op}: {sorted(set(step)-allowed)}")
    if targeted:
        require(len(SELECTORS&step.keys())==1,"Especifica exactamente uno de kind, tag o ids")
    require(type(step.get("seed",35)) is int,"Semilla inválida")
    for key in step.keys()&RANGES.keys():
        lo,hi=RANGES[key]
        require(number(step[key]) and lo<=step[key]<=hi,f"{key} fuera de {lo}..{hi}")
    for key in ("kind","tag","origin"):
        if key in step:
            require(isinstance(step[key],str) and step[key],f"{key} debe ser texto")
    if "ids" in step:
        require(isinstance(step["ids"],list) and step["ids"] and all(isinstance(i,str) for i in step["ids"]),"ids inválidos")
    for rgb in step.get("groundColors",[]):
        require(len(rgb)==3 and all(type(v) is int and 0<=v<=255 for v in rgb),"groundColors requiere RGB de 8 bits")
    for rule in step.get("lights",[]):
        require(set(rule)=={"kind","rgb","emit","fraction"} and isinstance(rule["kind"],str) and
                number(rule["fraction"]) and 0<=rule["fraction"]<=1,"Regla de emisión inválida")
        for rgb in [rule["emit"],*rule["rgb"]]:
            require(len(rgb)==3 and all(type(v) is int and 0<=v<=255 for v in rgb),"Se espera RGB de 8 bits")
    require("duration" in step and (op!="stampede" or step["duration"]>0),"Falta duration o duración de estampida nula")
    require(type(step.get("lightning",True)) is bool,"lightning debe ser booleano")


def validate_groups(scene):
    groups=scene.plan.get("events",[])
    assigned_lights=set()
    require(isinstance(groups,list) and len(groups)<=64,"Máximo 64 eventos")
    names=set()
    movers={}
    for g in groups:
        require(set(g)=={"name","seed","at","steps"} and re.fullmatch(r"[A-Za-z0-9_.-]+",g["name"])
                and g["name"] not in names,"Nombre de evento inválido o duplicado. Usa --name o --replace.")
        names.add(g["name"])
        require(type(g["seed"]) is int and number(g["at"]) and g["at"]>=0,"Inicio o semilla inválidos")
        require(isinstance(g["steps"],list) and 1<=len(g["steps"])<=32,"Se requieren 1..32 pasos")
        for st in g["steps"]:
            validate_step(st,True)
            require(round((g["at"]+st.get("delay",0))*scene.fps)<scene.frames,
                    f"{g['name']}: un paso empieza fuera del montaje. Ajusta --at, delay o frames.")
            for rule in st.get("lights",[]):
                for rgb in rule["rgb"]:
                    slot=(rule["kind"],tuple(rgb))
                    require(slot not in assigned_lights,"Dos reglas de luz coinciden en el mismo tipo y color")
                    assigned_lights.add(slot)
            keys=st["targets"]
            require(isinstance(keys,list) and len(set(keys))==len(keys) and all(i in scene.items for i in keys),
                    "Referencia de evento rota. Quita el evento antes de eliminar el objeto.")
            if st["op"] in ("levitate","stampede"):
                require(keys and all("parent" not in scene.items[i] for i in keys),"Se necesitan entidades raíz")
                for key in keys:
                    require(key not in movers,f"{key} ya tiene movimiento de evento. Usa otro grupo o --replace.")
                    movers[key]=g["name"]
            if st["op"]=="stampede":
                require(len(keys)<=128,"Máximo 128 actores por estampida")
                require(st.get("origin") is None or st["origin"] in scene.items,"Foco de estampida desconocido")
    return groups


def summary(scene):
    return [dict(name=g["name"],at=g["at"],seed=g["seed"],steps=[
        dict(op=s["op"],seed=s.get("seed",g["seed"]),startFrame=round((g["at"]+s.get("delay",0))*scene.fps),
             duration=s["duration"],count=len(s["targets"]),sample=s["targets"][:5])
        for s in g["steps"]]) for g in scene.plan.get("events",[])]


def resolve(scene,a):
    path=Path(a.recipe)
    if path.suffix.lower()!=".json":
        require(re.fullmatch(r"[a-z0-9_-]+",a.recipe),"Indica nombre de receta o ruta .json")
        path=LIBRARY/(a.recipe+".json")
        if not path.is_file():
            path=USER_LIBRARY/path.name
        require(path.is_file(),"Receta desconocida. Consulta events o indica una ruta .json")
    recipe=read(path)
    require(recipe["format"]==1 and set(recipe)<={"format","description","steps"},"Receta de formato 1 requerida")
    steps=recipe["steps"]
    require(isinstance(steps,list) and steps,"Receta vacía")
    overrides={key:getattr(a,key) for key in ("duration","hold","intensity","height","tilt","distance","origin","wind","lightning")
               if getattr(a,key) is not None}
    selector={k:getattr(a,k) for k in SELECTORS if getattr(a,k) is not None}
    unused=set(overrides)|set(selector)
    for st in steps:
        if a.seed is not None:
            st.pop("seed",None)
        op=st["op"]
        require(op in OPTIONS,f"Operación desconocida: {op}")
        if selector and op in ("stampede","levitate"):
            require(sum(s["op"] in ("stampede","levitate") for s in steps)==1,
                    "Selector ambiguo. Usa una receta individual o edita los selectores del JSON.")
            for key in SELECTORS:
                st.pop(key,None)
            st.update(selector)
            unused-=selector.keys()
        for k,v in overrides.items():
            if k in OPTIONS[op] or k=="duration":
                st[k]=v
                unused.discard(k)
        validate_step(st)
        st["targets"]=select(scene.items,st)
    require(not unused,f"Opciones no aplicables: {sorted(unused)}")
    return dict(name=a.name or path.stem,seed=a.seed if a.seed is not None else 35,at=a.at,steps=steps)


def recipe_for(groups,name):
    chosen=[g for g in groups if not name or g["name"]==name]
    require(chosen,"No se encontró ningún evento para guardar")
    steps=[]
    for g in chosen:
        for item in g["steps"]:
            st={k:v for k,v in item.items() if k!="targets"}
            st.setdefault("seed",g["seed"])
            st["delay"]=st.get("delay",0)+(0 if name else g["at"])
            steps.append(st)
    require(len(steps)<=32,"Exporta por separado con --name, máximo 32 pasos por receta")
    return dict(format=1,description="Secuencia guardada",steps=steps)


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        tmpfile=Path(tmp)/"result.json"
        tmpfile.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf8")
        os.replace(tmpfile,path)


def run(scene,a):
    if a.cmd=="events":
        library={}
        errors=[]
        for path in sorted(LIBRARY.glob("*.json"))+sorted(USER_LIBRARY.glob("*.json")):
            try:
                require(path.stem not in library and re.fullmatch("[a-z0-9_-]+",path.stem),
                        "Nombre duplicado o incompatible. Usa la ruta completa.")
                recipe=read(path)
                missing=[]
                hints=[]
                for st in recipe["steps"]:
                    validate_step(st)
                    try:
                        select(scene.items,st)
                    except ValueError as exc:
                        hints.append(str(exc))
                        if "kind" in st:
                            missing.append(st["kind"])
                    if st.get("origin") is not None and st["origin"] not in scene.items:
                        hints.append("No se encontró el foco "+st["origin"])
                    if round(st.get("delay",0)*scene.fps)>=scene.frames:
                        hints.append("Inicio fuera de la duración del montaje")
                library[path.stem]=dict(description=recipe.get("description",""),missingKinds=missing,
                                        source="builtin" if path.parent==LIBRARY else "local",hints=hints)
            except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
                errors.append(dict(path=str(path),detail=str(exc)))
        return dict(library=library,invalid=errors,kinds=sorted({e["kind"] for e in scene.items.values()}),
                    seconds=scene.frames/scene.fps,active=summary(scene),hints=scene.effects.hints)
    if a.cmd=="save-event":
        if a.alias:
            require(re.fullmatch("[a-z0-9_-]+",a.alias) and not (LIBRARY/(a.alias+".json")).exists(),
                    "Usa un nombre libre con minúsculas ASCII, números, guion o guion bajo")
            out=(USER_LIBRARY/(a.alias+".json")).resolve()
        else:
            out=a.output.resolve()
        require(out.suffix==".json" and not out.exists() and not out.is_relative_to(scene.root),"Usa un JSON nuevo fuera de la base")
        recipe=recipe_for(scene.plan.get("events",[]),a.name)
        write(out,recipe)
        return dict(recipe=str(out),steps=len(recipe["steps"]),
                    explicitIds=any("ids" in st or "origin" in st for st in recipe["steps"]))
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Plan JSON fuera del mundo requerido")
    video=getattr(a,"video",None)
    if video:
        video=video.resolve()
        require(video.suffix.lower()==".mp4" and not video.exists() and not video.is_relative_to(scene.root),"Usa un MP4 nuevo fuera de la base")
    plan=copy.deepcopy(scene.plan)
    groups=plan.setdefault("events",[])
    if a.cmd=="event":
        from .controls import when
        a.at=when(scene,a.at)/scene.fps if str(a.at).startswith("@") else float(a.at)
        step=resolve(scene,a)
        index=next((j for j,g in enumerate(groups) if g["name"]==step["name"]),None)
        if index is None:
            groups.append(step)
        else:
            require(a.replace,"Nombre ocupado. Usa --replace para reemplazarlo o --name para otro.")
            groups[index]=step
    else:
        groups[:]=[g for g in groups if g["name"]!=a.name]
        require(len(groups)<len(scene.plan.get("events",[])),"Nombre de evento inexistente")
        if not groups:
            plan.pop("events")
    candidate=Scene(scene.root,plan,path.parent)
    result=dict(plan=str(path),saved=not a.dry_run,active=summary(candidate),hints=candidate.effects.hints)
    if not a.dry_run:
        if video:
            from .render import export
            result["cpus"]=limit_cpu()
            video.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryDirectory(dir=video.parent) as td:
                temp=Path(td)/"clip.mp4"
                result["video"]=export(candidate,temp,candidate.size)
                write(path,plan)
                os.replace(temp,video)
                result["video"]["output"]=str(video)
        else:
            write(path,plan)
    return result
