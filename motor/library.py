"""Biblioteca local indexada de activos, ingredientes y plantillas de toma."""
import argparse
import json
from pathlib import Path
from .scene import require

COMMANDS={"library":"Buscar GLB, conjuntos, recetas y plantillas por tipo o capacidad",
          "apply-template":"Crear un plano a partir de una plantilla de toma"}

ROOT=Path(__file__).resolve().parents[1]

TEMPLATES={
 "explicativo-claro":dict(description="Plano estable y amplio para explicar con claridad",
     style="wide",angle=15,elevation=18,fill=.55,arc=0,fov=55,
     axes={"encuadre":"amplio","movimiento":"bajo"},compromise="menos tensión visual"),
 "producto-protagonista":dict(description="Órbita contenida que destaca un objeto",
     style="orbit",angle=-25,elevation=12,fill=.68,arc=70,fov=50,
     axes={"encuadre":"medio","movimiento":"medio"},compromise="fondo cambiante"),
 "detalle-intimo":dict(description="Seguimiento cercano para texturas y primeros planos",
     style="follow",angle=15,elevation=5,fill=.95,arc=0,fov=45,
     axes={"encuadre":"cercano","movimiento":"bajo"},compromise="poco contexto"),
 "accion-dinamica":dict(description="Órbita amplia y rápida para acciones con energía",
     style="orbit",angle=-35,elevation=16,fill=.70,arc=115,fov=60,
     axes={"encuadre":"medio","movimiento":"alto"},compromise="mayor riesgo de oclusión"),
 "plano-general":dict(description="Contexto amplio con elevación media",
     style="wide",angle=25,elevation=24,fill=.46,arc=0,fov=62,
     axes={"encuadre":"amplio","movimiento":"bajo"},compromise="sujeto pequeño"),
}


def arguments(c,cmd):
    if cmd=="library":
        c.add_argument("--kind",choices=["all","glb","set","material","particle","recipe","template"],default="all")
        c.add_argument("--query",help="Texto a buscar en nombre, ruta, etiquetas o clips")
        c.add_argument("--has",choices=["clip","skin","morph","collision"],help="Filtrar por capacidad")
        c.add_argument("--tag",nargs="+",help="Etiquetas que debe tener el activo")
        c.add_argument("--min-size",dest="min_size",type=float,help="Dimensión máxima del GLB en metros, cota inferior")
        c.add_argument("--max-size",dest="max_size",type=float,help="Dimensión máxima del GLB en metros, cota superior")
        c.add_argument("--limit",type=int,default=20)
    else:
        c.add_argument("name",choices=sorted(TEMPLATES))
        c.add_argument("--id",required=True,help="ID objetivo del plano")
        c.add_argument("--set",dest="set_name",help="Conjunto aislado del plano")
        c.add_argument("--start",default=0,help="Cuadro, segundos o @frase")
        c.add_argument("--frames",type=int,help="Longitud total del plan")
        for key in ("fov","angle","elevation","fill","arc"):
            c.add_argument("--"+key,type=float)
        c.add_argument("--include",nargs="+")
        c.add_argument("--ensure",nargs="+")
        c.add_argument("--aspect")
        c.add_argument("--dry-run",action="store_true")


def _glb_entries():
    from .models import inspect_file, clip_info, measure
    rows=[]
    folder=ROOT/"modelos"
    if not folder.is_dir():
        return rows
    for path in sorted(folder.glob("*.glb")):
        try:
            digest,doc=inspect_file(path)
            clips=clip_info(doc)
            _,stats=measure(path)
            morphs=sum(len(p.get("targets",[])) for m in doc["meshes"] for p in m["primitives"])
            tags=[t.lower() for t in path.stem.replace("_","-").split("-") if t]
            for flag,value in (("clip",clips),("skin",doc.get("skins",[])),("morph",morphs)):
                if value and flag not in tags:
                    tags.append(flag)
            rows.append(dict(kind="glb",name=path.stem,path=str(path.relative_to(ROOT)).replace("\\","/"),
                             sha256=digest,animations=len(clips),clips=clips,skins=len(doc.get("skins",[])),
                             morphs=morphs,dimensions=[round(v,4) for v in stats["dimensions"]],tags=tags))
        except Exception as exc:
            rows.append(dict(kind="glb",name=path.stem,path=str(path.relative_to(ROOT)).replace("\\","/"),error=str(exc)))
    return rows


def _json_entries(folder,kind):
    rows=[]
    base=ROOT/"biblioteca"/folder
    if not base.is_dir():
        return rows
    for path in sorted(base.glob("*.json")):
        rel=str(path.relative_to(ROOT)).replace("\\","/")
        try:
            data=json.loads(path.read_text(encoding="utf8"))
        except Exception as exc:
            rows.append(dict(kind=kind,name=path.stem,path=rel,error=str(exc)))
            continue
        entry=dict(kind=kind,name=path.stem,path=rel,data=data,
                   tags=[t.lower() for t in path.stem.replace("_","-").split("-") if t]+[kind])
        if kind=="set" and isinstance(data,dict):
            entry["entities"]=list(data.get("entities",{}))
            entry["environment"]=sorted(data.get("environment",{}))
        if kind=="particle" and isinstance(data,dict):
            entry["collision"]=data.get("collide") is not None
            if entry["collision"] and "collision" not in entry["tags"]:
                entry["tags"].append("collision")
        rows.append(entry)
    return rows


def catalog():
    rows=[]
    rows.extend(_glb_entries())
    rows.extend(_json_entries("conjuntos","set"))
    rows.extend(_json_entries("materiales","material"))
    rows.extend(_json_entries("particulas","particle"))
    from .particles import PRESETS
    for name,spec in PRESETS.items():
        collision=spec.get("collide") is not None
        rows.append(dict(kind="particle",name=name,source="preset",preset=True,collision=collision,
                         tags=[name,"particle","preset"]+(["collision"] if collision else [])))
    rows.extend(_json_entries("recetas","recipe"))
    # Recetas de eventos en la raíz de biblioteca.
    for path in sorted((ROOT/"biblioteca").glob("*.json")):
        rel=str(path.relative_to(ROOT)).replace("\\","/")
        try:
            data=json.loads(path.read_text(encoding="utf8"))
        except Exception:
            data={}
        rows.append(dict(kind="recipe",name=path.stem,path=rel,steps=len(data.get("steps",[])),
                         tags=[path.stem,"recipe"]))
    for name,spec in TEMPLATES.items():
        rows.append(dict(kind="template",name=name,**spec,
                         tags=[name,"template",spec["style"]]+[str(v).lower() for v in spec["axes"].values()]))
    return rows


def library_run(scene,a):
    require(1<=a.limit<=100,"Usa --limit entre 1 y 100")
    require(a.min_size is None or a.min_size>=0,"--min-size debe ser positivo")
    require(a.max_size is None or a.max_size>=0,"--max-size debe ser positivo")
    if a.min_size is not None and a.max_size is not None:
        require(a.min_size<=a.max_size,"--min-size no puede superar --max-size")
    rows=catalog()
    counts={}
    for row in rows:
        counts[row["kind"]]=counts.get(row["kind"],0)+1
    def matches(row):
        if a.kind!="all" and row["kind"]!=a.kind:
            return False
        if a.has:
            if a.has=="clip" and not (row["kind"]=="glb" and row.get("animations",0)>0):
                return False
            if a.has=="skin" and not (row["kind"]=="glb" and row.get("skins",0)>0):
                return False
            if a.has=="morph" and not (row["kind"]=="glb" and row.get("morphs",0)>0):
                return False
            if a.has=="collision" and not (row["kind"]=="particle" and row.get("collision")):
                return False
        if a.tag:
            tags={t.lower() for t in row.get("tags",[])}
            if not {t.lower() for t in a.tag}<=tags:
                return False
        if a.min_size is not None or a.max_size is not None:
            dims=row.get("dimensions")
            if not dims:
                return False
            size=max(dims)
            if a.min_size is not None and size<a.min_size:
                return False
            if a.max_size is not None and size>a.max_size:
                return False
        if a.query:
            text=" ".join([row.get("name",""),row.get("path",""),row.get("description","")," ".join(row.get("tags",[])),
                           " ".join(row.get("clips",{}).keys())]).lower()
            if a.query.lower() not in text:
                return False
        return True
    found=[row for row in rows if matches(row)]
    def compact(row):
        out={k:v for k,v in row.items() if k not in ("data","sha256")}
        if row["kind"]=="material" and isinstance(row.get("data"),dict):
            out["keys"]=sorted(row["data"].keys())
        if row["kind"] in ("recipe","particle") and isinstance(row.get("data"),dict):
            out["keys"]=sorted(row["data"].keys())
        out.pop("data",None)
        return out
    return dict(count=len(found),kinds=counts,results=[compact(row) for row in found[:a.limit]],
                truncated=len(found)>a.limit,guide="PLAN-AGENTE-LIBRE.md")


def template_run(scene,a):
    from .actions import author
    spec=TEMPLATES[a.name]
    def pick(key):
        value=getattr(a,key)
        return spec[key] if value is None else value
    ns=argparse.Namespace(plan=a.plan,cmd="shot",id=a.id,start=a.start,frames=a.frames,reset=False,
                          set_name=a.set_name,style=spec["style"],angle=pick("angle"),
                          elevation=pick("elevation"),fill=pick("fill"),arc=pick("arc"),fov=pick("fov"),
                          aspect=a.aspect or scene.aspect,obstacles=None,include=a.include,ensure=a.ensure,
                          dry_run=a.dry_run)
    result=author(ns,scene)
    result["template"]=dict(name=a.name,description=spec["description"],axes=spec["axes"],compromise=spec["compromise"])
    return result


def run(scene,a):
    if a.cmd=="library":
        return library_run(scene,a)
    if a.cmd=="apply-template":
        return template_run(scene,a)
    raise ValueError("Comando de biblioteca desconocido")
