"""Recetas portables. La expansión ocurre al editar, nunca durante el render."""
from copy import deepcopy
import json
from pathlib import Path
import re

from .events import write
from .scene import Scene, read, require, MATERIALS

COMMANDS={"recipes":"Explorar recetas sin abrir un mundo",
          "save-recipe":"Extraer una receta reutilizable del plan",
          "apply-recipe":"Instanciar una receta en el plan"}
LIBRARY=Path(__file__).resolve().parents[1]/"biblioteca"/"recetas"
SECTIONS=("rules","emitters","lights","materials")
NAME=r"[a-zA-Z0-9_.-]+"

def arguments(c,cmd):
    c.add_argument("--library",type=Path,default=LIBRARY,help="Directorio de recetas JSON")
    if cmd=="save-recipe":
        c.add_argument("name")
        c.add_argument("--description",default="")
        for section in SECTIONS:
            c.add_argument("--"+section,nargs="+")
        c.add_argument("--expose",nargs=2,action="append",default=[],metavar=("CLAVE","RUTA"),
                       help="Convertir un valor en parámetro, por ejemplo altura rules/subir/steps/0/move/2")
        c.add_argument("--force",action="store_true")
    else:
        c.add_argument("recipe",nargs="?" if cmd=="recipes" else None,help="Nombre del catálogo o ruta .json")
        if cmd=="apply-recipe":
            c.add_argument("--prefix",help="Nombre único de la instancia")
            c.add_argument("--param",nargs=2,action="append",default=[],metavar=("CLAVE","VALOR"))
            c.add_argument("--dry-run",action="store_true")


def condition_refs(c):
    if "after" in c:
        yield c,"after","rules"
    if "event" in c:
        yield c,"event","event"
    if "at" in c:
        yield c,"at","time"
    for op in ("near","contact","state"):
        if op in c:
            yield c[op],0,"id"
            if op!="state":
                yield c[op],1,"id"
            elif c[op][1]=="material":
                yield c[op],3,"materials"
    for op in ("all","any"):
        for child in c.get(op,[]):
            yield from condition_refs(child)


def refs(section,item):
    # Solo se enlazan campos semánticos. Un color, estilo o texto puede coincidir con un ID.
    if section=="rules":
        yield from condition_refs(item.get("when",{}))
        for step in item["steps"]:
            for key in ("id","kind","tag"):
                if key in step:
                    yield step,key,key
            for j in range(len(step.get("ids",[]))):
                yield step["ids"],j,"id"
            if str(step.get("duration","")).startswith("@"):
                yield step,"duration","time"
            if "away" in step:
                yield step["away"],0,"id"
            if "light" in step:
                yield step,"light","lights"
            if "material" in step.get("set",{}):
                yield step["set"],"material","materials"
            if "emit" in step:
                yield from refs("emitters",step["emit"])
    if section in ("lights","emitters"):
        for key in ("parent","target","kind"):
            if item.get(key) is not None:
                yield item,key,"kind" if key=="kind" else "id"


def extract(scene,a):
    require(re.fullmatch(NAME,a.name) and not a.name.endswith(".json"),"Nombre de receta inválido")
    selected={s:set(getattr(a,s) or []) for s in SECTIONS}
    require(any(selected.values()),"Selecciona --rules, --emitters, --lights o --materials")
    params={}
    pending=[(s,n) for s,names in selected.items() for n in names]
    while pending:
        s,n=pending.pop()
        require(n in scene.plan.get(s,{}),f"{s}: {n} no existe en el plan")
        for obj,key,kind in refs(s,scene.plan[s][n]):
            v=obj[key]
            if kind in SECTIONS and v not in selected[kind] and v in scene.plan.get(kind,{}):
                selected[kind].add(v)
                pending.append((kind,v))
    # Conservar el orden del plan incluso cuando se descubren dependencias al final.
    parts={s:{n:deepcopy(v) for n,v in scene.plan[s].items() if n in names}
           for s,names in selected.items() if names}
    for s,items in parts.items():
        for item in items.values():
            for obj,key,kind in refs(s,item):
                v=obj[key]
                if kind in SECTIONS or (kind=="time" and v not in scene.plan.get("markers",{}) and not str(v).startswith("@")):
                    continue
                name=f"cue.{v[1:]}" if kind=="time" and str(v).startswith("@") else f"{kind}.{v}"
                params[name]=v
                obj[key]={"$":name}
    for name,path in a.expose:
        require(re.fullmatch(NAME,name) and name not in params,f"Parámetro inválido o repetido: {name}")
        obj=parts
        keys=path.strip("/").split("/")
        for j,key in enumerate(keys):
            if isinstance(obj,list):
                require(key.isdigit() and int(key)<len(obj),f"Índice inválido en {path}")
                key=int(key)
            else:
                require(isinstance(obj,dict) and key in obj and key!="$",f"Ruta inválida: {path}")
            if j==len(keys)-1:
                v=obj[key]
                require(v is not None and not isinstance(v,dict) and
                        (not isinstance(v,list) or all(not isinstance(x,(dict,list)) for x in v)),
                        "Expón un escalar o una lista simple")
                params[name]=v
                obj[key]={"$":name}
            else:
                obj=obj[key]
    return dict(format="cine.recipe/1",name=a.name,description=a.description,params=params,parts=parts)


def substitute(value,params,used):
    if isinstance(value,list):
        return [substitute(v,params,used) for v in value]
    if isinstance(value,dict):
        if "$" in value:
            k=value["$"]
            require(len(value)==1 and k in params,f"Referencia de parámetro inválida: {k}")
            used.add(k)
            return deepcopy(params[k])
        return {k:substitute(v,params,used) for k,v in value.items()}
    return value


def describe(d):
    require(isinstance(d,dict) and d.get("format")=="cine.recipe/1" and
            set(d)=={"format","name","description","params","parts"},"Formato esperado cine.recipe/1")
    require(re.fullmatch(NAME,d["name"]) and isinstance(d["description"],str),"Metadatos inválidos")
    params,parts=d["params"],d["parts"]
    require(isinstance(params,dict) and all(re.fullmatch(NAME,k) for k in params),"Parámetros inválidos")
    require(isinstance(parts,dict) and parts and parts.keys()<=set(SECTIONS),"Secciones inválidas")
    for s,items in parts.items():
        require(isinstance(items,dict) and items and all(re.fullmatch(NAME,n) and isinstance(v,dict)
                for n,v in items.items()),f"Revisa {s}")
    used=set()
    substitute(parts,params,used)
    require(used==params.keys(),f"Parámetros sin uso: {sorted(params.keys()-used)}")
    return dict(name=d["name"],description=d["description"],params=params,
                required=[k for k,v in params.items() if v is None],parts={s:list(v) for s,v in parts.items()})


def instantiate(scene,d,prefix,bindings):
    require(re.fullmatch(NAME,prefix),"Prefijo inválido")
    params=d["params"].copy()
    seen=set()
    for k,v in bindings:
        require(k in params and k not in seen,f"Parámetro desconocido o repetido: {k}. Opciones: {list(params)}")
        seen.add(k)
        try:
            params[k]=json.loads(v) if params[k] is not None and not isinstance(params[k],str) else v
        except json.JSONDecodeError:
            params[k]=v
    missing=[k for k,v in params.items() if v is None]
    require(not missing,f"Falta --param CLAVE VALOR para {missing}")
    parts=substitute(d["parts"],params,set())
    plan=deepcopy(scene.plan)
    added={}
    for s,items in parts.items():
        dest=plan.setdefault(s,{})
        added[s]=[]
        for n,item in items.items():
            name=prefix+"."+n
            require(name not in dest,f"{name} ya existe en {s}. Elige otro --prefix")
            for obj,key,kind in refs(s,item):
                v=obj[key]
                if kind=="id":
                    require(v in scene.items,f"ID {v} desconocido. Usa query y --param para reasignarlo")
                if kind in SECTIONS:
                    if kind=="materials" and v in MATERIALS:
                        continue
                    require(v in parts.get(kind,{}),f"Falta {kind}.{v} en la receta")
                    obj[key]=prefix+"."+v
            dest[name]=item
            added[s].append(name)
    return plan,added


def source_path(a):
    if a.recipe.endswith(".json"):
        return Path(a.recipe)
    require(re.fullmatch(NAME,a.recipe),"Usa un nombre del catálogo o una ruta .json")
    return a.library/(a.recipe+".json")


def catalog(a):
    if a.recipe:
        path=source_path(a)
        d=read(path)
        return dict(**describe(d),definition=d["parts"])
    entries=[]
    errors=[]
    for path in sorted(a.library.glob("*.json")):
        try:
            entries.append(dict(file=path.name,**describe(read(path))))
        except (OSError,ValueError,TypeError,KeyError,RecursionError) as e:
            errors.append(dict(file=path.name,error=str(e)))
    return dict(recipes=entries,errors=errors,guide="BIBLIOTECA.md")


def run(scene,a):
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Usa un plan fuera del mundo")
    if a.cmd=="save-recipe":
        d=extract(scene,a)
        out=(a.library/(a.name+".json")).resolve()
        require(not out.is_relative_to(scene.root) and out!=path,"Guarda la receta fuera del mundo y del plan")
        require(a.force or not out.exists(),"La receta ya existe. Cambia el nombre o usa --force")
        info=describe(d)
        write(out,d)
        return dict(output=str(out),**info)
    source=source_path(a)
    require(source.resolve()!=path,"El plan y la receta deben ser distintos")
    d=read(source)
    describe(d)
    prefix=a.prefix or d["name"]
    plan,added=instantiate(scene,d,prefix,a.param)
    candidate=Scene(scene.root,plan,path.parent)
    report=candidate.behaviors.report()
    report["timeline"]={n:report["timeline"][n] for n in added.get("rules",[])}
    if not a.dry_run:
        write(path,plan)
    return dict(saved=not a.dry_run,prefix=prefix,added=added,**report)
