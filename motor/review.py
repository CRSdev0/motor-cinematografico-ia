"""Revisión por objetivos y selección conservadora de cámaras."""
import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import tempfile
from .contacts import Contacts, collisions, intervals
from .scene import Scene, require
from .resources import limit_cpu

TOOLS={"audit":"Visibilidad, recorte, oclusores y contactos por toma",
       "compare":"Clasificar encuadres sin editar el plan",
       "fix":"Corregir cámaras y verificar la copia sin cambiar el original",
       "collisions":"Detectar pares e intervalos de posible colisión"}


def options(c,cmd):
    c.add_argument("--id",help="Sujeto. Por defecto se usa el objetivo de cada cámara")
    c.add_argument("--report",type=Path,help="Informe detallado JSON fuera del mundo")
    c.add_argument("--ignore",action="append",default=[],help="Excluir ID del cálculo de contactos, repetible")
    if cmd in ("audit","collisions"):
        c.add_argument("-f","--frame",type=str)
    if cmd=="collisions":
        c.add_argument("--until",type=int)
        return
    c.add_argument("--shot",type=int,help="Índice del plano desde cero")
    c.add_argument("--aspect",help="Por defecto se usa el aspecto del plan")
    c.add_argument("--resolution",type=int,default=192,help="Lado largo de las máscaras (96..640)")
    c.add_argument("--min-visible",type=float,default=.90,help="Fracción mínima no ocluida")
    c.add_argument("--min-area",type=float,default=.01,help="Fracción visible mínima de la pantalla")
    c.add_argument("--ensure",nargs="+",help="Otros IDs que también deben cumplir visibilidad y área")
    c.add_argument("--radius",type=float,default=.2,help="Semilado de la caja de protección de la cámara en metros")
    c.add_argument("--safe",action="store_true",help="Proteger el sujeto de las zonas de interfaz vertical")
    c.add_argument("--allow-crop",action=argparse.BooleanOptionalAction,default=None)
    if cmd=="fix":
        c.add_argument("--video",type=Path,help="Exportar MP4 solo si todo el montaje pasa la revisión")
        c.add_argument("-o","--output",type=Path,help="Plan hermano. Por defecto <nombre>.fixed.json")


def write_new(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    payload=json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False).encode()
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        temp=Path(tmp)/"data"
        temp.write_bytes(payload)
        os.link(temp,path)


def dimensions(args):
    x,y=map(int,args.aspect.split(":"))
    n=args.resolution
    require(1<=x<=4096 and 1<=y<=4096 and 96<=n<=640,"Aspecto o resolución inválidos")
    ratio=math.gcd(x,y)
    x,y=x//ratio,y//ratio
    k=n//max(x,y)
    require(k and k*min(x,y)>=16,"Usa un aspecto simplificado como 16:9 o 9:16")
    return x*k,y*k


def variant_info(original,candidate):
    """Etiqueta legible y compromiso de una variante de cámara respecto al original."""
    a=original.get("auto")
    b=candidate.get("auto")
    if not b:
        return "manual","sin cambios de cámara"
    a=a or dict(style="follow",angle=0,elevation=12,arc=0,fill=.72)
    raw=b["angle"]-a["angle"]
    da=(raw+180)%360-180
    de=b["elevation"]-a["elevation"]
    df=b["fill"]-a["fill"]
    tags=[];trade=[]
    if abs(da)>=120:
        tags.append("lado opuesto");trade.append("otro fondo")
    elif da>10:
        tags.append("giro derecha");trade.append("nuevo fondo")
    elif da<-10:
        tags.append("giro izquierda");trade.append("nuevo fondo")
    if de>=30:
        tags.append("picado");trade.append("más contexto, menos intimidad")
    elif de>=10:
        tags.append("elevado");trade.append("más altura")
    elif de<=-10:
        tags.append("contrapicado");trade.append("más dramatismo")
    if df<-.04:
        tags.append("más amplio");trade.append("sujeto más pequeño")
    elif df>.04:
        tags.append("más cerca");trade.append("más recorte")
    return (", ".join(tags) or "variante",", ".join(trade) or "ajuste de cámara")


def variants(original,item,safe=False,ensure=()):
    cfg=original.get("auto",dict(style="follow",angle=0,elevation=12,arc=0,fill=.72))
    ensure=list(dict.fromkeys(e for e in ensure if e!=item))
    seen=set()
    for delta,change in [(0,0),(35,0),(-35,0),(0,22),(75,15),(-75,15),(135,0),(-135,0),(180,20),(0,44)]:
        alt=dict(cfg)
        alt["angle"]+=delta
        alt["elevation"]=max(-75,min(80,alt["elevation"]+change))
        alt["fill"]=(.53 if change else .62) if safe else max(.62,min(.84,alt["fill"]))
        sig=tuple(alt.values())
        if sig in seen:
            continue
        seen.add(sig)
        candidate=dict(start=original["start"],target=item,fov=original["fov"],auto=alt)
        if "set" in original:
            candidate["set"]=original["set"]
        includes=list(dict.fromkeys([*original.get("include",[]),*ensure]))
        if includes:
            candidate["include"]=includes
        combined=list(dict.fromkeys([*original.get("ensure",[]),*ensure]))
        if combined:
            candidate["ensure"]=combined
        if "lens" in original:
            candidate["lens"]=original["lens"]
        if candidate!=original:
            yield candidate


def summary(rows, limits, crop):
    flags=Counter()
    hidden=Counter()
    contacts=Counter()
    events=[]
    losses=[]
    ensure_stats={}
    ensure_frames=set()
    ensure_issue_rows=[False]*len(rows)
    def check(rec,enabled):
        issues=[]
        if not enabled:
            return ["HIDDEN"]
        if rec["visible"] is None:
            return [rec.get("missingReason") or "NO_PROJECTION"]
        if rec["visible"]<limits.min_visible:
            issues.append("OCCLUDED")
        if rec["area"]<limits.min_area:
            issues.append("LOW_COVERAGE")
        if limits.safe and rec.get("bounds"):
            left,top,right,bottom=rec["bounds"]
            if left<.08 or top<.1 or right>.82 or bottom>.78:
                issues.append("UI_OVERLAP")
        if rec["edge"] and not crop:
            issues.append("CROPPED")
        return issues
    for index,r in enumerate(rows):
        issues=[]
        if r["camera"]:
            issues.append("CAMERA_CONTACT")
        if r["subject"]:
            issues.append("SUBJECT_CONTACT")
        if not r["enabled"]:
            issues.append("HIDDEN")
        elif not r["isolated"]:
            issues.append(r["missingReason"])
        else:
            if r["visible"]<limits.min_visible:
                issues.append("OCCLUDED")
            if r["area"]<limits.min_area:
                issues.append("LOW_COVERAGE")
            if limits.safe:
                left,top,right,bottom=r["bounds"]
                if left<.08 or top<.1 or right>.82 or bottom>.78:
                    issues.append("UI_OVERLAP")
            if r["edge"] and not crop:
                issues.append("CROPPED")
        r["issues"]=issues
        flags.update(issues)
        hidden.update(r["blockers"])
        contacts.update(r["subject"]+r["camera"])
        events.extend((r["frame"],(issue,)) for issue in issues)
        loss=(1-(r["visible"] or 0))*.44 + .25*bool(r["camera"]) + .18*("CROPPED" in issues)
        loss+=.13*max(0,1-r["area"]/max(limits.min_area,1e-8))
        extra_loss=0
        ensure_issues={}
        for eid,rec in (r.get("ensure") or {}).items():
            stat=ensure_stats.setdefault(eid,dict(flags=Counter(),failed=0,values=[],areas=[],hidden=Counter()))
            eissues=check(rec,rec.get("enabled",True))
            ensure_issues[eid]=eissues
            stat["flags"].update(eissues)
            stat["failed"]+=bool(eissues)
            if rec.get("visible") is not None:
                stat["values"].append(rec["visible"])
            stat["areas"].append(rec.get("area",0))
            stat["hidden"].update(rec.get("blockers",{}))
            hidden.update(rec.get("blockers",{}))
            for code in eissues:
                full=f"ENSURE:{eid}:{code}"
                flags.update([full])
                events.append((r["frame"],(full,)))
            if eissues:
                ensure_frames.add(r["frame"])
                ensure_issue_rows[index]=True
            extra_loss+=.14*(1-(rec.get("visible") or 0))+.03*bool(eissues)
            extra_loss+=.06*max(0,1-rec.get("area",0)/max(limits.min_area,1e-8))
        if ensure_issues:
            r["ensureIssues"]=ensure_issues
        losses.append(loss+.2*("UI_OVERLAP" in issues)+extra_loss)
    # Una oclusión breve no debe diluirse en un plano largo.
    score=100*max(0,1-.55*max(losses)-.45*sum(losses)/len(losses))
    worst=max(range(len(rows)),key=lambda j:(bool(rows[j]["issues"]) or ensure_issue_rows[j],losses[j]))
    problems=sum((any(k!="SUBJECT_CONTACT" for k in r["issues"]) or ensure_issue_rows[j]) for j,r in enumerate(rows))
    boxes=[r["bounds"] for r in rows if r["bounds"]]
    margin=min((min(l,t,1-r,1-b) for l,t,r,b in boxes),default=None)
    values=[r["visible"] for r in rows if r["visible"] is not None]
    result=dict(score=round(score,2),frames=len(rows),failedFrames=problems,
                minVisibility=round(min(values),5) if values else None,
                minMargin=round(margin,5) if boxes else None,
                minScreenArea=round(min(r["area"] for r in rows),6),
                worstFrame=rows[worst]["frame"],issues=dict(flags),
                occluders=dict(hidden.most_common(4)),contacts=dict(contacts.most_common(4)),
                intervals=[dict(code=v["ids"][0],start=v["start"],end=v["end"]) for v in intervals(events)])
    if ensure_stats:
        result["ensure"]=[dict(id=eid,failedFrames=st["failed"],
                               minVisibility=round(min(st["values"]),5) if st["values"] else None,
                               minScreenArea=round(min(st["areas"] or [0]),6),
                               issues=dict(st["flags"])) for eid,st in ensure_stats.items()]
    return result


def rank(metrics):
    return (metrics["issues"].get("CAMERA_CONTACT",0),metrics["failedFrames"],-metrics["score"])


def compact(metrics):
    return {k:v for k,v in metrics.items() if k!="intervals"}


class Reviewer:
    def __init__(self,scene,args):
        from .masks import Masks
        self.scene=scene
        self.translucent=False
        self.ensure=list(getattr(args,"ensure",None) or [])
        self.args=args
        self.size=dimensions(args)
        require(not args.safe or self.size[0]<self.size[1],"--safe requiere formato vertical")
        self.aspect=self.size[0]/self.size[1]
        self.engine=Masks(scene,*self.size)
        self.contacts=Contacts(scene,args.ignore)

    def evaluate(self,index,target,shot,frames,crop):
        rows=[]
        prev_boxes={}
        prev_eye=None
        prev_frame=None
        saved=self.scene.shots[index]
        self.scene.shots[index]=shot
        try:
            for f in frames:
                state=self.scene.state(f)
                self.translucent |= any(s["visible"] and s["alpha"]<1 for s in state.values())
                pos,_,_=self.scene.camera(f,state,self.aspect)
                boxes=self.contacts.boxes(state)
                if prev_frame!=f-1:
                    prev_eye,prev_boxes=None,{}
                    if f>0 and f==shot["start"] and getattr(self.args,"frame",None) is None:
                        # En un corte salta la cámara, no el reloj de movimiento de los objetos.
                        prev_boxes=self.contacts.boxes(self.scene.state(f-1))
                camera,subject=self.contacts.hits(boxes,prev_boxes,target,pos,prev_eye,self.args.radius)
                measure=self.engine.measure(f,state,target)
                extra={}
                ensure_ids=list(dict.fromkeys([*shot.get("ensure",[]),*self.ensure]))
                for eid in ensure_ids:
                    if eid==target or self.scene.entity_sets.get(eid)!=shot.get("set"):
                        continue
                    if not state[eid]["visible"]:
                        extra[eid]=dict(enabled=False,bounds=None,missingReason=None,pixels=0,isolated=0,
                                        visible=None,area=0,edge=False,blockers={})
                    else:
                        extra[eid]=dict(enabled=True,**self.engine.measure(f,state,eid))
                row=dict(frame=f,enabled=state[target]["visible"],camera=camera,
                         subject=subject,**measure)
                if extra:
                    row["ensure"]=extra
                rows.append(row)
                prev_eye,prev_boxes,prev_frame=pos,boxes,f
        finally:
            self.scene.shots[index]=saved
        return summary(rows,self.args,crop),rows

    def review(self,index,target,frames):
        original=self.scene.shots[index]
        crop=self.args.allow_crop
        if crop is None:
            crop=original.get("auto",{}).get("style")=="close"
        base,rows=self.evaluate(index,target,original,frames,crop)
        detail=dict(shot=index,id=target,before=base,measurements=rows)
        if self.args.cmd=="audit" or (self.args.cmd=="fix" and not base["failedFrames"]):
            return detail
        if base["issues"].get("HIDDEN")==len(frames):
            detail["reason"]="Sujeto desactivado. Corrige visible o escala."
            return detail
        picks={round(j*(len(frames)-1)/8) for j in range(9)}
        picks.add(base["worstFrame"]-frames[0])
        for code in base["issues"]:
            if code.startswith("ENSURE:"):
                _,eid,issue=code.split(":",2)
                first=next(j for j,row in enumerate(rows) if issue in row.get("ensureIssues",{}).get(eid,[]))
            else:
                first=next(j for j,row in enumerate(rows) if code in row["issues"])
            picks.update([max(0,first-1),first])
        sample=[frames[k] for k in sorted(picks)]
        variants_ranked=[]
        ensure_ids=[e for e in dict.fromkeys([*original.get("ensure",[]),*self.ensure])
                    if e!=target and self.scene.entity_sets.get(e)==original.get("set")]
        for shot in [original,*variants(original,target,self.args.safe,ensure_ids)]:
            metrics,_=self.evaluate(index,target,shot,sample,crop)
            variants_ranked.append(dict(original=shot is original,shot=shot,metrics=metrics))
        variants_ranked.sort(key=lambda v:rank(v["metrics"]))
        detail.update(sample=sample,candidates=variants_ranked)
        if self.args.cmd=="compare":
            return detail
        verified=[]
        for variant in [v for v in variants_ranked if not v["original"]][:3]:
            shot=variant["shot"]
            m,measurements=self.evaluate(index,target,shot,frames,crop)
            verified.append(dict(shot=shot,metrics=m))
            # Solo publicar mejoras completas. Nunca alterar el mundo o el movimiento del actor.
            if m["failedFrames"]==0 and rank(m)<rank(base):
                self.scene.shots[index]=shot
                detail.update(after=m,selected=shot,verifiedMeasurements=measurements)
                break
        detail["verified"]=verified
        if "after" not in detail:
            detail["reason"]="Sin alternativa que cumpla todos los umbrales. Se conserva el plano."
        return detail


def run(scene,args):
    cpus=limit_cpu()
    plan=args.plan.resolve() if args.plan else None
    dest=None
    if args.cmd=="fix":
        dest=(args.output or plan.with_name(plan.stem+".fixed.json")).resolve()
        if not args.output:
            index=2
            while dest.exists():
                dest=plan.with_name(f"{plan.stem}.fixed-{index}.json")
                index+=1
        require(dest.parent==plan.parent,"Guarda la copia junto al plan para conservar las referencias a assets")
    if args.report:
        args.report=args.report.resolve()
        require(args.report!=dest,"Usa archivos distintos para plan e informe")
    for output in (dest,args.report):
        if output:
            require(not output.is_relative_to(scene.root) and output.suffix.lower()==".json","Escribe JSON fuera del mundo")
            require(not output.exists(),f"Ya existe {output.name}. Usa otra salida.")
    video=getattr(args,"video",None)
    if video:
        video=video.resolve()
        require(args.shot is None,"Para exportar automáticamente revisa todos los planos")
        require(video.suffix.lower()==".mp4" and not video.is_relative_to(scene.root) and not video.exists(),
                "Especifica un MP4 nuevo fuera del mundo base")
    if args.cmd=="collisions":
        report=collisions(scene,args)
        if args.report:
            write_new(args.report,report)
        return dict(report,contacts=report["contacts"][:10],report=str(args.report) if args.report else None)
    require(0<=args.min_visible<=1 and 0<=args.min_area<=1 and 0<args.radius<=10,"Umbrales fuera de rango")
    require(not args.id or args.id in scene.items,"ID desconocido")
    ensure=list(getattr(args,"ensure",None) or [])
    require(all(e in scene.items for e in ensure),"ID desconocido en --ensure")
    require(not (args.id and any(scene.entity_sets.get(e)!=scene.entity_sets.get(args.id) for e in ensure)),
            "--ensure debe pertenecer al mismo conjunto que --id")
    require(args.shot is None or 0<=args.shot<len(scene.shots),"Índice de plano inválido")
    frame=getattr(args,"frame",None)
    require(frame is None or 0<=frame<scene.frames,"Cuadro fuera del montaje")
    jobs=[]
    wanted=scene.entity_sets.get(args.id) if args.id else None
    for n,shot in enumerate(scene.shots):
        start=shot["start"]
        end=scene.shots[n+1]["start"] if n+1<len(scene.shots) else scene.frames
        if args.shot is not None and args.shot!=n:
            continue
        if frame is not None and not start<=frame<end:
            continue
        if args.id and shot.get("set")!=wanted:
            if args.shot is not None:
                require(False,f"El sujeto {args.id} no pertenece al conjunto del plano {n}")
            continue
        target=args.id or shot["target"]
        require(isinstance(target,str),f"Plano {n} apunta a coordenadas. Indica --id con el sujeto a evaluar.")
        require(target not in args.ignore,"No ignores el sujeto principal")
        jobs.append((n,target,range(start,end) if frame is None else [frame]))
    require(jobs,"El cuadro no pertenece al plano o el sujeto no tiene planos en su conjunto")
    runner=Reviewer(scene,args)
    details=[]
    shots=[]
    changed=[]
    remaining=[]
    for index,target,frames in jobs:
        full=runner.review(index,target,frames)
        details.append(full)
        final=full.get("after",full["before"])
        brief=dict(shot=index,id=target,before=compact(full["before"]))
        if frame is not None:
            brief["measurement"]=full["measurements"][0]
        if "candidates" in full:
            brief["tested"]=len(full["candidates"])
            original_shot=next((v["shot"] for v in full["candidates"] if v["original"]),scene.shots[index])
            alternatives=[]
            for v in full["candidates"]:
                if v["original"]:
                    continue
                label,tradeoff=variant_info(original_shot,v["shot"])
                alternatives.append(dict(label=label,tradeoff=tradeoff,score=v["metrics"]["score"],
                                         minVisibility=v["metrics"]["minVisibility"],
                                         minScreenArea=v["metrics"]["minScreenArea"],
                                         minMargin=v["metrics"]["minMargin"],
                                         failedFrames=v["metrics"]["failedFrames"],
                                         camera=v["shot"],selected=v["shot"]==full.get("selected")))
            if args.cmd=="compare":
                brief["sampleFrames"]=full["sample"]
                brief["bestSampled"]=[dict(camera=v["shot"],score=v["metrics"]["score"],
                                       label=variant_info(original_shot,v["shot"])[0] if not v["original"] else "original",
                                       tradeoff=variant_info(original_shot,v["shot"])[1] if not v["original"] else "propuesta inicial",
                                       minVisibility=v["metrics"]["minVisibility"],
                                       minScreenArea=v["metrics"]["minScreenArea"],
                                       minMargin=v["metrics"]["minMargin"],
                                       failedFrames=v["metrics"]["failedFrames"])
                                       for v in full["candidates"][:4]]
            else:
                brief["verified"]=len(full.get("verified",[]))
                brief["alternatives"]=[dict(label=a["label"],tradeoff=a["tradeoff"],score=a["score"],
                                            failedFrames=a["failedFrames"],selected=a["selected"])
                                       for a in alternatives[:3]]
        if "selected" in full:
            changed.append(index)
            brief.update(after=compact(final),selected=full["selected"])
        if "reason" in full:
            brief["reason"]=full["reason"]
        if final["issues"]:
            remaining.append(index)
            brief["intervals"]=final["intervals"][:6]
            if "SUBJECT_CONTACT" in final["issues"]:
                brief["action"]="Revisa el movimiento o apoyo del sujeto. Una cámara no resuelve el contacto."
            elif "HIDDEN" in final["issues"]:
                brief["action"]="Revisa visible, escala y parentesco."
            elif args.cmd!="fix":
                brief["action"]="Usa fix con el mismo objetivo y aspecto."
        shots.append(brief)
    runner.engine.app.destroy()
    if changed:
        Scene(scene.root,scene.plan,scene.directory)
        write_new(dest,scene.plan)
    result=dict(status="review" if remaining else "pass",maskSize=runner.size,cpus=cpus,
                safeBounds=[.08,.10,.82,.78] if getattr(args,"safe",False) else None,shots=shots,changed=changed,remaining=remaining,output=str(dest) if changed else None,
                report=str(args.report) if args.report else None)
    from . import brief as brief_meta
    result.update(brief_meta.honest(scene))
    if scene.particles.emitters or runner.translucent:
        result["maskMode"]="alpha"
    if scene.particles.emitters:
        result["particlesIncluded"]=True
    if args.cmd=="fix":
        result["activePlan"]=str(dest if changed else plan)
        if video and not remaining:
            from .render import export
            width,height=runner.size
            # Mantener la relación de aspecto exacta incluso con formatos poco habituales.
            factor=math.gcd(width,height)
            unit=(width//factor,height//factor)
            k=1280//max(unit)
            k-=k%2
            size=tuple(v*k for v in unit)
            video.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryDirectory(dir=video.parent) as td:
                temp=Path(td)/"movie.mp4"
                encoded=export(scene,temp,size)
                os.link(temp,video)
                result["video"]=dict(encoded,output=str(video))
        elif video:
            result["video"]=None
    if args.report:
        write_new(args.report,dict(result,details=details,base=scene.hash,
                  thresholds=dict(visible=args.min_visible,area=args.min_area,radius=args.radius,
                                  allowCrop=args.allow_crop,ignored=args.ignore)))
    return result
