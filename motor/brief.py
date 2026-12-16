"""Brief de producción, cobertura verificable y valores por defecto usados."""
import re
from .scene import require

UNMEASURED=["ritmo","claridad","estética","emoción"]
BRIEF_KEYS={"goal","audience","tone","format","mustShow","avoid","deliverables","free","approved"}
FORMAT_KEYS={"profile","duration","aspect"}
TEXT_KEYS=("goal","audience")
LIST_KEYS=("tone","mustShow","avoid","deliverables","free")


def _text_list(value,name):
    require(isinstance(value,list) and len(value)<=100 and all(isinstance(v,str) and 0<len(v)<=500 for v in value),
            f"brief.{name} debe ser una lista de textos")


def validate(scene):
    brief=scene.plan.get("brief")
    if brief is None:
        return
    require(isinstance(brief,dict) and set(brief)<=BRIEF_KEYS,
            f"brief: campos admitidos {sorted(BRIEF_KEYS)}")
    for key in TEXT_KEYS:
        if key in brief:
            require(isinstance(brief[key],str) and len(brief[key])<=2000,f"brief.{key} debe ser texto")
    for key in LIST_KEYS:
        if key in brief:
            _text_list(brief[key],key)
    if "format" in brief:
        fmt=brief["format"]
        require(isinstance(fmt,dict) and set(fmt)<=FORMAT_KEYS,f"brief.format: campos admitidos {sorted(FORMAT_KEYS)}")
        if "profile" in fmt:
            require(fmt["profile"] in ("landscape","shorts"),"brief.format.profile usa landscape o shorts")
        if "duration" in fmt:
            require(isinstance(fmt["duration"],str) and re.fullmatch(r"\d+(\.\d+)?s",fmt["duration"]),
                    "brief.format.duration usa segundos con sufijo s, por ejemplo 8s")
        if "aspect" in fmt:
            require(isinstance(fmt["aspect"],str) and re.fullmatch(r"\d+:\d+",fmt["aspect"]),
                    "brief.format.aspect usa por ejemplo 9:16")
    if "approved" in brief:
        approved=brief["approved"]
        require(isinstance(approved,dict) and set(approved)<={"direction","note"},
                "brief.approved admite direction y note")
        require(isinstance(approved.get("direction"),str) and approved["direction"],
                "brief.approved.direction debe ser texto")
        require(isinstance(approved.get("note",""),str),"brief.approved.note debe ser texto")


def coverage(scene):
    brief=scene.plan.get("brief")
    if not brief:
        return dict(present=False,mustShow=dict(covered=0,total=0,missing=[],unmeasured=[]),
                    format="sin brief",avoid="no comprobable",tone="no medible",approved=None)
    total=len(brief.get("mustShow",[]))
    covered=[]; missing=[]; unmeasured=[]
    shot_ids=set()
    for shot in scene.shots:
        target=shot.get("target")
        if isinstance(target,str):
            shot_ids.add(target)
        shot_ids.update(shot.get("include",[]))
        shot_ids.update(shot.get("ensure",[]))
    for item in brief.get("mustShow",[]):
        if item not in scene.items:
            unmeasured.append(item)
        elif item in shot_ids:
            covered.append(item)
        else:
            missing.append(item)
    fmt=brief.get("format")
    if not fmt:
        format_status="no medible"
    else:
        problems=[]
        if "profile" in fmt and fmt["profile"]!=scene.profile:
            problems.append("profile")
        if "duration" in fmt:
            expected=float(fmt["duration"][:-1])
            actual=scene.frames/scene.fps
            if abs(actual-expected)>.26:
                problems.append("duration")
        if "aspect" in fmt and fmt["aspect"]!=scene.aspect:
            problems.append("aspect")
        format_status="ok" if not problems else "difiere: "+",".join(problems)
    approved=brief.get("approved")
    return dict(present=True,mustShow=dict(covered=len(covered),total=total,missing=missing,unmeasured=unmeasured),
                format=format_status,avoid="no comprobable",tone="no medible",
                approved=approved)


def defaults_used(scene):
    used=[]
    if all("auto" in shot for shot in scene.shots):
        used.append("camaras automaticas")
    if not scene.plan.get("brief"):
        used.append("sin brief")
    if not scene.plan.get("overlays"):
        used.append("sin rotulos")
    script_audio=any(c.get("audio") for c in (scene.plan.get("script") or {}).get("cues",[]))
    if not scene.plan.get("audio") and not script_audio:
        used.append("sin audio")
    return used


def honest(scene):
    return dict(scope="technical-only",creativeReview="pending",
                unmeasured=list(UNMEASURED),briefCoverage=coverage(scene),defaultsUsed=defaults_used(scene))
