"""Acciones de autoría. Solo se escribe un plan después de validarlo completo."""
import argparse
import copy
import json
import math
import os
from pathlib import Path
import re
import shutil
import tempfile
from .scene import Scene, require, EASING
from .models import asset_path, inspect_file, measure
from .director import places, suggest, STYLES

COMMANDS = {"import":"Importar un GLB rígido", "find":"Buscar poses libres sin editar",
            "place":"Apoyar una entidad en la pose elegida", "edit":"Transformar, recolorear o animar por IDs, tipo o etiqueta",
            "clone":"Duplicar como instancia independiente","delete":"Eliminar de la producción",
            "shot":"Dirigir una toma por objetivo y estilo"}


def arguments(c,cmd):
    if cmd=="edit":
        group=c.add_mutually_exclusive_group(required=True)
        group.add_argument("--id",nargs="+",help="Uno o varios IDs")
        group.add_argument("--kind",help="Todas las entidades de este tipo")
        group.add_argument("--tag",help="Todas las entidades con esta etiqueta")
        from .controls import key_options
        key_options(c)
        c.add_argument("--material",help="Nombre incorporado o personalizado. Consulta materials")
    else:
        c.add_argument("--id",required=True)
    if cmd in ("edit","import","clone"):
        c.add_argument("--parent",help="ID del padre. Coordenadas locales. Usa - para soltar en edit")
        c.add_argument("--emissive",action=argparse.BooleanOptionalAction,default=None)
        c.add_argument("--alpha",type=float)
    if cmd=="import":
        c.add_argument("--tags",nargs="+")
        c.add_argument("--material",help="Material disponible en el plan")
        c.add_argument("--set",dest="set_name",help="Añadir el GLB a una mini-escena aislada. Requiere --at")
    if cmd!="find":
        c.add_argument("--dry-run",action="store_true")
    if cmd=="import":
        c.add_argument("--file",type=Path,required=True)
        c.add_argument("--kind",default="model")
        dims=c.add_mutually_exclusive_group()
        dims.add_argument("--height",type=float)
        dims.add_argument("--scale",type=float,nargs="+")
    if cmd=="clone":
        c.add_argument("--as",dest="new_id",required=True)
    if cmd in ("import","clone","edit"):
        c.add_argument("--at",type=float,nargs=3,metavar=("X","Y","Z"))
    if cmd in ("import","find","place"):
        c.add_argument("--on",required=cmd!="import",help="ID de superficie")
        c.add_argument("--near")
        c.add_argument("--margin",type=float,default=.12)
        c.add_argument("--step",type=float,default=.25)
        c.add_argument("--limit",type=int,default=5)
        c.add_argument("--pick",type=int,default=1,help="Candidato, empezando en 1")
        c.add_argument("-f","--frame",type=str,default=0)
        c.add_argument("--until",type=int)
    if cmd=="edit":

        c.add_argument("--offset",nargs=3,type=float)
        c.add_argument("--source-frame",dest="sourceFrame",type=float,help="Cuadro del clip nativo, admite fracciones")
        c.add_argument("--clip",help="Clip interno del GLB o rest para volver a la pose de reposo")
        c.add_argument("--clip-frame",dest="clipFrame",type=float,help="Cuadro del clip interno (30 fps)")
        c.add_argument("--clip-speed",dest="clipSpeed",type=float,help="Velocidad del clip; 1 es tiempo real")
        c.add_argument("--clip-start",dest="clipStart",help="Cuadro o marcador del plan donde empieza el clip")
        c.add_argument("--clip-loop",dest="clipLoop",choices=("once","repeat","pingpong"),help="Modo de repetición del clip")
        c.add_argument("--lift",type=float,help="Altura relativa al pivote de reposo en metros")
        c.add_argument("--height",type=float,help="Altura total deseada en metros")
        c.add_argument("--face",help="Orientar el frente local -Y hacia esta entidad")
        c.add_argument("--tint",nargs=3,type=float)
        c.add_argument("--visible",action=argparse.BooleanOptionalAction,default=None)
        c.add_argument("--scale",nargs="+",type=float,help="Uniforme o X Y Z")
        for key in ("heading","pitch","roll"):
            c.add_argument("--"+key,type=float)
    if cmd=="shot":
        c.add_argument("--include",nargs="+",help="Otros IDs que deben caber en el plano")
        c.add_argument("--ensure",nargs="+",help="IDs que deben cumplir visibilidad y área en la revisión")
        c.add_argument("--style",choices=STYLES,default="follow")
        c.add_argument("--start",default=0,help="Cuadro, marcador o @frase")
        c.add_argument("--set",dest="set_name",help="Mini-escena aislada para este plano")
        c.add_argument("--frames",type=int,help="Duración total. Recorta tomas posteriores al final")
        c.add_argument("--reset",action="store_true",help="Reemplazar el montaje por un plano desde cero")
        c.add_argument("--fov",type=float,default=55)
        for name in ("angle","arc","elevation","fill"):
            c.add_argument("--"+name,type=float)
        c.add_argument("--obstacles",nargs="+")
        c.add_argument("--aspect",help="Por defecto se usa el aspecto del plan")


def parse_scale(values):
    require(len(values) in (1,3),"Usa --scale S o --scale X Y Z")
    return values[0] if len(values)==1 else values


def edit_one(a,scene,i,changes,created,initials,state):
    fields = {k:getattr(a,k) for k in ("heading","pitch","roll","offset","tint","visible","alpha","material","emissive","sourceFrame",
                                        "clip","clipFrame","clipSpeed","clipLoop","clipStart")
              if getattr(a,k,None) is not None}
    if a.sourceFrame is not None:
        require(i in scene.motion,f"{i} no tiene clip nativo")
    if a.scale is not None:
        fields["scale"]=parse_scale(a.scale)
    if a.parent is not None:
        require(i in created,"--parent requiere una entidad creada o de un conjunto")
        require(a.key is None,"El padre es fijo. Anima las transformaciones locales")
        if a.parent=="-":
            created[i].pop("parent",None)
        else:
            created[i]["parent"]=a.parent
    if a.at:
        fields["pos"]=a.at
    if a.lift is not None:
        require(a.offset is None,"Usa --lift o --offset")
        fields["offset"]=[0,0,a.lift]
    if a.face is not None or a.height is not None:
        require("parent" not in scene.items[i],"Usa estas acciones sobre una raíz")

        if a.face is not None:
            require(a.face in state and a.heading is None,"Revisa --face y elimina --heading")
            require(not a.at and not a.offset,"Coloca el objeto antes de orientarlo")
            x,y,_=[u-v for u,v in zip(state[a.face]["center"],state[i]["pos"])]
            require(math.hypot(x,y)>1e-6,"Objetivo sin dirección horizontal")
            fields["heading"]=math.degrees(math.atan2(x,-y))
        if a.height is not None:
            from .spatial import aabb
            require(a.scale is None and a.height>0,"Usa solo --height positivo o --scale")
            pose=dict(state[i],scale=1)
            pose.update(fields)
            lo,hi=aabb(pose,scene.items[i]["bounds"])
            require(hi[2]-lo[2]>1e-6,"Altura nula")
            fields["scale"]=a.height/(hi[2]-lo[2])
    require(fields or a.parent is not None,"Se necesita alguna propiedad")
    patch = changes.setdefault(i,{})
    for field,v in fields.items():
        if a.key is None:
            patch[field]=v
        else:
            current=patch.get(field)
            keys=dict(current["keys"]) if isinstance(current,dict) else {}
            if not keys and a.key>0:
                initial=initials[i]
                clip_fallback={"clipFrame":0,"clipSpeed":1,"clipStart":0,"clipLoop":"once"}
                keys[0]=current if current is not None else (
                    [0,0,0] if field=="offset" else
                    scene.items[i]["pos"] if field=="pos" else
                    scene.items[i].get("alpha",1) if field=="alpha" else
                    (initial.get("clip") or "rest") if field=="clip" else
                    initial.get(field,clip_fallback[field]) if field in clip_fallback else
                    initial[field] if "parent" not in scene.items[i] else
                    scene.items[i].get(field,{"scale":1,"visible":True,"alpha":1,"tint":[1,1,1],"emissive":"emissive" in scene.items[i].get("tags",[]),"material":"original"}.get(field,0)))
            keys[a.key]=v
            patch[field]={"keys":sorted(keys.items())}
            ease=a.ease or (current.get("ease") if isinstance(current,dict) else None)
            if ease:
                patch[field]["ease"]=ease
            loop=a.loop or (current.get("loop") if isinstance(current,dict) else None)
            if loop:
                patch[field]["loop"]=loop


def author(a,scene):
    path = a.plan.resolve()
    require(not path.is_relative_to(scene.root) and path.suffix.lower()==".json","El plan debe ser un JSON externo al mundo")
    plan = copy.deepcopy(scene.plan)
    changes,created = plan["changes"],plan["create"]
    i = a.id
    result = dict(action=a.cmd,id=i)
    pending = {}
    def evaluate():
        return Scene(scene.root,plan,path.parent,pending)
    if a.cmd=="import":
        require(i not in scene.items,"El ID ya existe")
        require(bool(a.on) != bool(a.at),"Usa --on para colocación automática o --at X Y Z")
        require(a.file.suffix.lower()==".glb","Se requiere .glb")
        set_name=getattr(a,"set_name",None)
        if set_name is not None:
            require(not a.on,f"En el conjunto {set_name} usa --at X Y Z, sin --on")
            require(bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*",set_name)),f"Nombre de conjunto inválido: {set_name}")
        info,stats = measure(a.file)
        pending[info["glb"]] = a.file.resolve()
        result["model"] = stats
        if set_name is None:
            destination=created
        else:
            groups=plan.setdefault("sets",{})
            require(set_name in groups or len(groups)<64,"Máximo 64 conjuntos")
            entry=groups.setdefault(set_name,{"entities":{}})
            require(isinstance(entry.get("entities"),dict),f"{set_name}: definición de conjunto inválida")
            destination=entry["entities"]
            result["set"]=set_name
        destination[i] = dict(info,kind=a.kind,pos=a.at or [0,0,0])
        require(not (a.on and a.parent),"Para --parent usa --at en coordenadas locales")
        for name in ("tags","parent","alpha","emissive","material"):
            if getattr(a,name) is not None:
                destination[i][name]=getattr(a,name)
        if a.scale is not None:
            a.scale=parse_scale(a.scale)
        if a.height is not None:
            require(stats["dimensions"][2]>0,"Modelo plano, usa --scale")
            a.scale = a.height/stats["dimensions"][2]
        if a.scale is not None:
            require((min(a.scale) if isinstance(a.scale,list) else a.scale)>0,"Usa una escala positiva")
            changes[i] = {"scale":a.scale}
        scene = evaluate()
    if a.cmd=="edit":
        ids=list(dict.fromkeys(a.id)) if a.id else [k for k,e in scene.items.items()
                if (e["kind"]==a.kind if a.kind is not None else a.tag in e.get("tags",[]))]
        require(ids,"Seleccion vacia. Consulta inspect o query")
        from .controls import when
        a.key=when(scene,a.key)
        if getattr(a,"clipStart",None) is not None:
            a.clipStart=when(scene,a.clipStart)
        require(not (a.ease or a.loop) or a.key is not None,"Usa --ease junto a --key")
        require(a.key is None or 0<=a.key<scene.frames,"Clave fuera del montaje")
        initials=scene.state(0)
        state=scene.state(a.key) if a.key and (a.height or a.face) else initials
        owners=dict(created)
        for group in plan.get("sets",{}).values():
            owners.update(group.get("entities",{}))
        for key in ids:
            require(key in scene.items,f"ID desconocido: {key}")
            edit_one(a,scene,key,changes,owners,initials,state)
        result=dict(action="edit",count=len(ids),ids=ids[:20],truncated=len(ids)>20)
        if a.parent is not None:
            result["parent"]=None if a.parent=="-" else a.parent
        if len(ids)==1:
            result.update(id=ids[0],changes=changes[ids[0]])
    else:
        require(i in scene.items,f"ID desconocido: {i}")
    if a.cmd in ("find","place","import") and a.on:
        surfaces=[a.on]
        if a.on=="auto":
            surfaces=[k for k,e in scene.items.items() if "surfaceZ" in e and k!=i]
            require(surfaces,"Sin superficies declaradas. Usa --on con el ID de una caja de apoyo")
        reports=[]
        errors={}
        for support in surfaces:
            try:
                reports.append(places(scene,i,support,a.frame,a.frame if a.until is None else a.until,
                                      a.near,a.margin,a.step,a.limit))
            except ValueError as exc:
                errors[support]=str(exc)
        require(reports,f"No hay superficie compatible: {errors}")
        report=min(reports,key=lambda r:r["candidates"][0]["distance"] if r["candidates"] else math.inf)
        if a.on=="auto":
            result["surfaces"]={r["surface"]:r["free"] for r in reports}
            result["skipped"]=errors
        result["placement"] = report
        if a.cmd=="find":
            return result
        require(1<=a.pick<=len(report["candidates"]),
                f"No hay candidato {a.pick}. Revisa escala, margen y superficie. Bloqueos: {report['rejectedBy']}")
        pos = report["candidates"][a.pick-1]["pos"]
        changes.setdefault(i,{}).pop("offset",None)
        changes[i]["pos"]=pos
        result["pos"]=pos
    elif a.cmd=="clone":
        require(a.new_id not in scene.items,"El ID de destino ya existe")
        require("parent" not in scene.items[i],"Duplica la raíz")
        set_name=scene.entity_sets.get(i)
        if set_name is not None:
            require(a.parent is None or scene.entity_sets.get(a.parent)==set_name,"El padre debe pertenecer al mismo conjunto")
        source=copy.deepcopy(plan["sets"][set_name]["entities"][i] if set_name is not None else created.get(i,{"copy":i}))
        pose=scene.state(0)[i]
        source["pos"]=a.at or ([0,0,0] if a.parent else pose["pos"])
        if a.parent:
            source["parent"]=a.parent
        if set_name is not None:
            plan["sets"][set_name]["entities"][a.new_id]=source
            result["set"]=set_name
        else:
            created[a.new_id]=source
        changes[a.new_id]={k:pose[k] for k in ("heading","pitch","roll","scale","tint","material")}
        original=scene.plan["changes"].get(i,{})
        from .scene import value
        for field in ("alpha","emissive"):
            if field in original:
                changes[a.new_id][field]=value(original[field],0)
        for name in ("alpha","emissive"):
            if getattr(a,name) is not None:
                changes[a.new_id][name]=getattr(a,name)
        result["newId"]=a.new_id
    elif a.cmd=="delete":
        set_name=scene.entity_sets.get(i)
        if i in created:
            del created[i]
            changes.pop(i,None)
        elif set_name is not None:
            require(len(plan["sets"][set_name]["entities"])>1,f"{set_name}: el conjunto no puede quedar vacío; usa set --remove")
            del plan["sets"][set_name]["entities"][i]
            changes.pop(i,None)
        else:
            changes.setdefault(i,{})["visible"]=False
    elif a.cmd=="shot":
        from .controls import when
        a.start=int(a.start) if str(a.start).isdigit() else when(scene,a.start)
        if a.frames is not None:
            plan["frames"]=a.frames
        require(not a.reset or a.start==0,"--reset requiere --start 0")
        set_name=getattr(a,"set_name",None)
        require(set_name is None or set_name in plan.get("sets",{}),"Conjunto desconocido. Créalo con set o import --set")
        elev,fill,arc=STYLES[a.style]
        cfg=dict(style=a.style,angle=a.angle if a.angle is not None else 0,
                 elevation=elev if a.elevation is None else a.elevation,
                 fill=fill if a.fill is None else a.fill,arc=arc if a.arc is None else a.arc)
        shot=dict(start=a.start,target=i,fov=a.fov,auto=cfg)
        if set_name is not None:
            shot["set"]=set_name
        includes=list(dict.fromkeys(a.include or []))
        ensure=list(dict.fromkeys(a.ensure or []))
        if ensure:
            shot["ensure"]=ensure
            for item in ensure:
                if item!=i and item not in includes:
                    includes.append(item)
        if includes:
            shot["include"]=includes
        shots=[] if a.reset else [s for s in plan["shots"] if s["start"]!=a.start and s["start"]<plan["frames"]]
        plan["shots"]=sorted(shots+[shot],key=lambda s:s["start"])
        scene=evaluate()
        w,h=map(float,a.aspect.split(":"))
        require(w>0 and h>0 and math.isfinite(w/h),"Aspecto positivo requerido")
        scope=[e for key,e in scene.items.items() if scene.entity_sets.get(key)==set_name]
        kinds=a.obstacles or sorted({e["kind"] for e in scope if e.get("kind") not in ("sky","landscape","particle")})
        require(set(kinds)<={e["kind"] for e in scope},"Tipo de obstáculo desconocido en el conjunto del plano")
        result["suggestion"]=suggest(scene,shot,kinds,w/h,a.angle is not None)
        result["shot"]=shot
    evaluate()
    result.update(plan=str(path),saved=False)
    if a.dry_run:
        return result
    with tempfile.TemporaryDirectory(dir=path.parent) as td:
        target=Path(td)/"plan.json"
        target.write_text(json.dumps(plan,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf8")
        for digest,src in pending.items():
            dest=asset_path(path.parent,digest)
            require(not dest.is_relative_to(scene.root),"Destino de recursos dentro del mundo")
            if dest.exists():
                inspect_file(dest,digest)
            else:
                dest.parent.mkdir(exist_ok=True)
                tmp=Path(td)/"model.glb"
                shutil.copyfile(src,tmp)
                inspect_file(tmp,digest)
                os.replace(tmp,dest)
        os.replace(target,path)
    result["saved"]=True
    return result
