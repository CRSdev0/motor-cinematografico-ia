"""Brief, estado de producción, lotes transaccionales e historial."""
import argparse
from copy import deepcopy
import difflib
import json
import os
from pathlib import Path
import re
import tempfile
import time
from . import brief as brief_meta
from .events import write
from .scene import Scene, read, require

COMMANDS={"brief":"Crear, consultar o aprobar el brief de producción",
          "status":"Resumen compacto de estado técnico, brief y siguientes pasos",
          "apply":"Aplicar un lote JSON de operaciones de forma atómica",
          "history":"Listar revisiones guardadas del plan",
          "undo":"Restaurar una revisión anterior como revisión nueva",
          "diff":"Comparar dos revisiones del plan"}

APPLY_OPS={"edit","emit","light","shot","rule","event","remove-event","set","material","clone","delete","env","camera","mark",
           "overlay","transition","audio"}
POSITIONALS={"emit":["name"],"light":["name"],"event":["recipe"],"remove-event":["name"],
             "set":["name"],"mark":["name","time"],"rule":["name"],
             "overlay":["name"],"transition":["shot"],"audio":["kind"]}
FLAG_ALIASES={"ids":"id","as":"as","newId":"as","setName":"set","from":"from"}
BOOL_OPTIONAL={"visible","emissive","follow","allowCrop","bold","italic","connector","loop","duck"}
REVISIONS=".revisions"


def arguments(c,cmd):
    if cmd=="brief":
        c.add_argument("--file",type=Path)
        c.add_argument("--goal")
        c.add_argument("--audience")
        c.add_argument("--tone",nargs="+")
        c.add_argument("--must-show",dest="mustShow",nargs="+")
        c.add_argument("--avoid",nargs="+")
        c.add_argument("--deliverables",nargs="+")
        c.add_argument("--free",nargs="+")
        c.add_argument("--approve",help="Dirección elegida")
        c.add_argument("--note",help="Motivo de la dirección elegida")
        c.add_argument("--clear",action="store_true")
        c.add_argument("--dry-run",action="store_true")
    elif cmd=="apply":
        c.add_argument("--file",type=Path,required=True)
        c.add_argument("--dry-run",action="store_true")
    elif cmd=="history":
        c.add_argument("--limit",type=int,default=10)
    elif cmd=="undo":
        c.add_argument("--steps",type=int,default=1)
    elif cmd=="diff":
        c.add_argument("--from",dest="from_rev",type=int,required=True)
        c.add_argument("--to",dest="to_rev",type=int)
        c.add_argument("--patch",action="store_true")


def _plan_path(scene,a):
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Guarda el plan fuera del mundo")
    return path


def _write_bytes(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix="."+path.name+".",suffix=".tmp",dir=path.parent)
    os.close(fd)
    tmp=Path(name)
    try:
        tmp.write_bytes(data)
        os.replace(tmp,path)
    finally:
        if tmp.exists():
            tmp.unlink()


def _rev_dir(plan):
    return plan.parent/REVISIONS/plan.stem


def _load_index(plan):
    path=_rev_dir(plan)/"index.json"
    if not path.exists():
        return []
    data=read(path)
    require(isinstance(data,list),"Índice de revisiones inválido")
    return data


def _commit_revision(plan,data,summary,limit=50):
    index=_load_index(plan)
    revision=(index[-1]["revision"]+1) if index else 1
    folder=_rev_dir(plan)
    folder.mkdir(parents=True,exist_ok=True)
    _write_bytes(folder/f"{revision:06d}.json",data)
    index.append(dict(revision=revision,time=time.strftime("%Y-%m-%dT%H:%M:%S"),summary=summary,bytes=len(data)))
    if len(index)>limit:
        for old in index[:-limit]:
            old_file=folder/f"{old['revision']:06d}.json"
            if old_file.exists():
                old_file.unlink()
        index=index[-limit:]
    _write_bytes(folder/"index.json",json.dumps(index,ensure_ascii=False,indent=2).encode("utf8"))
    return revision


def _revision_bytes(plan,revision):
    path=_rev_dir(plan)/f"{int(revision):06d}.json"
    require(path.is_file(),f"Revisión inexistente: {revision}")
    return path.read_bytes()


def _current_revision(plan):
    index=_load_index(plan)
    return index[-1]["revision"] if index else 0


def _kebab(name):
    return re.sub(r"([A-Z])",lambda m:"-"+m.group(1).lower(),name).replace("_","-")


def _op_argv(world,plan,op,index):
    require(isinstance(op,dict) and isinstance(op.get("op"),str),f"Operación {index}: se espera un objeto con op")
    name=op["op"]
    require(name in APPLY_OPS,f"Operación {index}: {name} no se admite en apply. Usa: {', '.join(sorted(APPLY_OPS))}")
    data=dict(op); data.pop("op")
    args=[name,str(world),"-p",str(plan)]
    for key in POSITIONALS.get(name,[]):
        if key in data:
            value=data.pop(key)
            if value is not None:
                if isinstance(value,list):
                    args.extend(map(str,value))
                else:
                    args.append(str(value))
            elif name!="rule":
                raise ValueError(f"Operación {index} ({name}): falta {key}")
    if data.pop("dryRun",False):
        data["dry-run"]=True
    for key,value in data.items():
        if value is None or key in ("plan","world"):
            continue
        flag="--"+_kebab(FLAG_ALIASES.get(key,key))
        if isinstance(value,bool):
            if key in BOOL_OPTIONAL:
                args.append(flag if value else "--no-"+_kebab(key))
            elif value:
                args.append(flag)
            continue
        if isinstance(value,dict):
            if name=="rule" and key=="set":
                args.extend([flag,json.dumps(value,ensure_ascii=False,separators=(",",":"))])
                continue
            raise ValueError(f"Operación {index} ({name}): --{key} no admite objetos; usa --file o campos simples")
        if isinstance(value,list):
            args.append(flag)
            args.extend(map(str,value))
        else:
            args.extend([flag,str(value)])
    return args


def _run_op(scene,tmp,op,index):
    from .cli import parser, run
    argv=_op_argv(scene.root,tmp,op,index)
    try:
        ns=parser().parse_args(argv)
    except SystemExit:
        raise ValueError(f"Operación {index} ({op['op']}): argumentos inválidos")
    out=run(ns)
    keys=("action","id","name","newId","count","changed","removed","saved","revision")
    summary={k:out[k] for k in keys if k in out}
    summary["op"]=op["op"]
    return summary


def _run_ops(scene,plan,ops,original):
    path=plan
    tmp_name=None
    try:
        fd,tmp_name=tempfile.mkstemp(prefix="."+path.stem+".pal-",suffix=".json",dir=path.parent)
        os.close(fd)
        tmp=Path(tmp_name)
        tmp.write_bytes(original)
        summaries=[]
        for index,op in enumerate(ops,1):
            summary=_run_op(scene,tmp,op,index)
            summaries.append(summary)
        final=tmp.read_bytes()
        json.loads(final.decode("utf8"))
        return final,summaries
    finally:
        if tmp_name:
            try:
                Path(tmp_name).unlink()
            except FileNotFoundError:
                pass


def _brief_run(scene,a):
    path=_plan_path(scene,a)
    plan=scene.plan
    actions=[a.file,a.goal,a.audience,a.tone,a.mustShow,a.avoid,a.deliverables,a.free,a.approve,a.note]
    if a.clear:
        require(not any(v is not None for v in actions),"Usa --clear sin otros cambios")
        plan.pop("brief",None)
        candidate=Scene(scene.root,plan,path.parent)
        if not a.dry_run:
            write(path,plan)
        return dict(saved=not a.dry_run,cleared=True,brief=None,coverage=brief_meta.coverage(candidate),plan=str(path))
    if a.file is not None:
        require(not any(v is not None for v in actions if v is not a.file),"Usa --file sin otras propiedades")
        plan["brief"]=deepcopy(read(a.file))
    else:
        changes={k:getattr(a,k) for k in ("goal","audience","tone","mustShow","avoid","deliverables","free") if getattr(a,k) is not None}
        if a.approve is not None or a.note is not None:
            require(a.approve is not None,"--note requiere --approve")
            approved={"direction":a.approve}
            if a.note is not None:
                approved["note"]=a.note
            changes["approved"]=approved
        if not changes:
            require(not a.dry_run,"--dry-run requiere cambios")
            return dict(brief=plan.get("brief"),coverage=brief_meta.coverage(scene),plan=str(path),readOnly=True)
        current=dict(plan.get("brief") or {})
        current.update(changes)
        plan["brief"]=current
    candidate=Scene(scene.root,plan,path.parent)
    if not a.dry_run:
        write(path,plan)
    return dict(saved=not a.dry_run,brief=candidate.plan.get("brief"),coverage=brief_meta.coverage(candidate),plan=str(path))


def _status_run(scene,a):
    from . import review
    audit_args=argparse.Namespace(cmd="audit",world=None,plan=a.plan,report=None,ignore=[],id=None,shot=None,
                                  aspect=scene.aspect,resolution=192,min_visible=.9,min_area=.01,radius=.2,safe=False,
                                  allow_crop=None,frame=None,video=None,output=None)
    try:
        audit=review.run(scene,audit_args)
        technical=audit["status"]
        issues=audit.get("issues") or {}
        if not issues:
            for shot in audit.get("shots",[]):
                for code,count in (shot.get("before",{}).get("issues") or {}).items():
                    issues[code]=issues.get(code,0)+count
        note=None
    except ValueError as exc:
        technical="review";issues={};note=str(exc)
    cov=brief_meta.coverage(scene)
    shots_summary=[]
    for index,shot in enumerate(scene.shots):
        end=scene.shots[index+1]["start"] if index+1<len(scene.shots) else scene.frames
        shots_summary.append(dict(shot=index,start=shot["start"],end=end-1,target=shot["target"],
                                  set=shot.get("set"),auto="auto" in shot))
    from .particles import interval
    peak=excess=0
    if scene.particles.emitters:
        for f in range(scene.frames):
            active=total=0
            for emitter in scene.particles.emitters.values():
                lo,hi=interval(emitter,f,scene.fps)
                total+=hi-lo
                active+=min(emitter["limit"],hi-lo)
            active=min(active,scene.particles.budget)
            peak=max(peak,active)
            excess=max(excess,total-active)
    next_steps=[]
    if not cov["present"]:
        next_steps.append("brief --file brief.json")
    if not cov.get("approved"):
        next_steps.append("draft --directions 3 -o salidas/direcciones")
    next_steps.append("storyboard -o salidas/storyboard.png")
    next_steps.append("render -o salidas/final.mp4")
    approved=(cov.get("approved") or {}).get("direction") if cov.get("present") else None
    result=dict(plan=str(a.plan.resolve()),technicalStatus=technical,technicalNote=note,
                issues=issues,scope="technical-only",
                brief=dict(present=cov["present"],mustShow=cov["mustShow"],format=cov["format"],
                           avoid=cov["avoid"],tone=cov["tone"],approved=approved),
                creative=dict(unmeasured=list(brief_meta.UNMEASURED),defaultsUsed=brief_meta.defaults_used(scene),
                              chosenDirection=approved),
                shots=shots_summary,
                budget=dict(frames=scene.frames,fps=scene.fps,seconds=round(scene.frames/scene.fps,3),
                            size=list(scene.size),particlePeakBound=peak,possibleDropsPerFrame=excess),
                next=next_steps[:4],guide="PLAN-AGENTE-LIBRE.md")
    return result


def _apply_run(scene,a):
    path=_plan_path(scene,a)
    data=read(a.file)
    require(isinstance(data,dict) and set(data)<={"ops","expectedRevision"} and isinstance(data.get("ops"),list) and data["ops"],
            "El lote requiere ops (1 o más) y expectedRevision opcional")
    ops=data["ops"]
    require(1<=len(ops)<=200,"El lote admite de 1 a 200 operaciones")
    original=path.read_bytes()
    index=_load_index(path)
    current=index[-1]["revision"] if index else 0
    if "expectedRevision" in data:
        require(type(data["expectedRevision"]) is int and data["expectedRevision"]==current,
                f"Revisión esperada {data['expectedRevision']} pero la actual es {current}")
    final,summaries=_run_ops(scene,path,ops,original)
    changed=final!=original
    if a.dry_run:
        return dict(saved=False,changed=changed,revision=current,ops=summaries,plan=str(path),dryRun=True)
    if not changed:
        return dict(saved=False,changed=False,revision=current,ops=summaries,plan=str(path))
    if not index:
        _commit_revision(path,original,"linea base")
        current=1
    brief=Scene(scene.root,json.loads(final.decode("utf8")),path.parent)
    revision=_commit_revision(path,final,"apply: "+", ".join(dict.fromkeys(op["op"] for op in ops)))
    _write_bytes(path,final)
    return dict(saved=True,changed=True,revision=revision,previousRevision=current,ops=summaries,plan=str(path))


def _history_run(scene,a):
    path=_plan_path(scene,a)
    require(1<=a.limit<=200,"Usa --limit entre 1 y 200")
    index=_load_index(path)
    current=index[-1]["revision"] if index else 0
    rows=[dict(entry,current=entry["revision"]==current) for entry in reversed(index[-a.limit:])]
    return dict(plan=str(path),current=current,revisions=rows,count=len(index))


def _undo_run(scene,a):
    path=_plan_path(scene,a)
    require(type(a.steps) is int and a.steps>=1,"Usa --steps positivo")
    index=_load_index(path)
    require(index,f"No hay revisiones guardadas para {path.name}")
    current=index[-1]["revision"]
    position=len(index)-1-a.steps
    require(position>=0,f"No hay una revisión {a.steps} pasos atrás (actual {current})")
    target=index[position]
    payload=_revision_bytes(path,target["revision"])
    revision=_commit_revision(path,payload,f"undo a revisión {target['revision']}")
    _write_bytes(path,payload)
    Scene(scene.root,json.loads(payload.decode("utf8")),path.parent)
    return dict(saved=True,revision=revision,restoredFrom=target["revision"],steps=a.steps,plan=str(path))


def _diff_values(old,new,prefix=""):
    changed=[]
    if isinstance(old,dict) and isinstance(new,dict):
        for key in sorted(set(old)|set(new)):
            path=f"{prefix}.{key}" if prefix else str(key)
            if key not in old or key not in new:
                changed.append(path)
            else:
                changed.extend(_diff_values(old[key],new[key],path))
    elif old!=new:
        changed.append(prefix or "$")
    return changed


def _diff_run(scene,a):
    path=_plan_path(scene,a)
    index=_load_index(path)
    current=index[-1]["revision"] if index else 0
    to_rev=current if a.to_rev is None else a.to_rev
    require(a.from_rev!=to_rev,"Indica revisiones distintas")
    old=_revision_bytes(path,a.from_rev).decode("utf8")
    new=_revision_bytes(path,to_rev).decode("utf8")
    changed=_diff_values(json.loads(old),json.loads(new))
    result=dict(plan=str(path),to=to_rev,changed=changed,
                counts=dict(total=len(changed)),current=current)
    result["from"]=a.from_rev
    if a.patch:
        result["patch"]="\n".join(difflib.unified_diff(old.splitlines(),new.splitlines(),
                                                       fromfile=f"rev-{a.from_rev}",tofile=f"rev-{to_rev}",n=2,lineterm=""))
    return result


def run(scene,a):
    if a.cmd=="brief":
        return _brief_run(scene,a)
    if a.cmd=="status":
        return _status_run(scene,a)
    if a.cmd=="apply":
        return _apply_run(scene,a)
    if a.cmd=="history":
        return _history_run(scene,a)
    if a.cmd=="undo":
        return _undo_run(scene,a)
    if a.cmd=="diff":
        return _diff_run(scene,a)
    raise ValueError("Comando de studio desconocido")
