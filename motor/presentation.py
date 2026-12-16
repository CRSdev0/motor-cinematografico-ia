"""Rótulos, llamadas ancladas y transiciones por plano."""
import math
import os
import re
import tempfile
from .scene import EASING, Scene, require

OVERLAY_COMMANDS={"overlay":"Crear, consultar o quitar rótulos y llamadas",
                  "transition":"Configurar una transición entre planos"}
STYLE_KEYS={"font","size","bold","italic","color","border","outline","shadow","align","animation","fade",
            "x","y","dx","dy","connector"}
DEFAULTS=dict(font="Arial",size=54,bold=True,italic=False,color="FFFFFF",border="101426",
              outline=4,shadow=2,align=5,animation="fade",fade=180,x=.5,y=.14,dx=.18,dy=-.08,connector=True)
TRANSITIONS=("cut","dip","fade","flash","wipe","crossfade")
UNMEASURED=["ritmo","claridad","estética","emoción"]


def _overlay_style(o):
    s={**DEFAULTS,**{k:v for k,v in o.items() if k in STYLE_KEYS}}
    require(re.fullmatch(r"[\w .-]{1,90}",s["font"]),"Fuente de rótulo no válida")
    require(isinstance(s["size"],(int,float)) and not isinstance(s["size"],bool) and 1<=s["size"]<=1080,
            "Tamaño de rótulo fuera de 1..1080")
    for k in ("outline","shadow"):
        require(isinstance(s[k],(int,float)) and 0<=s[k]<=80,f"{k} de rótulo fuera de 0..80")
    require(type(s["align"]) is int and 1<=s["align"]<=9,"align de rótulo debe ser entero 1..9")
    require(type(s["fade"]) is int and 0<=s["fade"]<=10000,"fade de rótulo debe ser entero 0..10000")
    require(type(s["bold"]) is bool and type(s["italic"]) is bool,"bold e italic deben ser booleanos")
    require(type(s["connector"]) is bool,"connector debe ser booleano")
    require(s["animation"] in ("none","fade","pop","rise"),"Animación de rótulo desconocida")
    for k in ("color","border"):
        require(isinstance(s[k],str) and re.fullmatch("[0-9a-fA-F]{6}",s[k]),f"{k} de rótulo requiere RRGGBB")
    for k,lo,hi in (("x",0,1),("y",0,1),("dx",-1,1),("dy",-1,1)):
        require(isinstance(s[k],(int,float)) and not isinstance(s[k],bool) and lo<=s[k]<=hi,
                f"{k} de rótulo fuera de {lo}..{hi}")
    return s


def validate(scene):
    plan=scene.plan
    overlays=plan.get("overlays")
    if overlays is not None:
        require(isinstance(overlays,list) and len(overlays)<=64,"overlays debe ser una lista de hasta 64 elementos")
        seen=set()
        for index,o in enumerate(overlays):
            require(isinstance(o,dict) and set(o)-{"id","type","text","start","end","anchor"}<=STYLE_KEYS,
                    f"overlay {index}: campos desconocidos")
            require(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*",str(o.get("id",""))),f"overlay {index}: id inválido")
            require(o["id"] not in seen,f"overlay duplicado: {o['id']}")
            seen.add(o["id"])
            kind=o.get("type","text")
            require(kind in ("text","callout"),f"{o['id']}: type usa text o callout")
            require(isinstance(o.get("text"),str) and 0<len(o["text"])<=300 and "\x00" not in o["text"],
                    f"{o['id']}: falta texto válido")
            for key in ("start","end"):
                require(type(o.get(key)) is int and 0<=o[key]<=scene.frames,f"{o['id']}: {key} inválido")
            require(o["start"]<o["end"],f"{o['id']}: start debe ser menor que end")
            if kind=="callout":
                require(o.get("anchor") in scene.items,f"{o['id']}: anchor inexistente")
            _overlay_style(o)
    transitions=plan.get("transitions")
    if transitions is not None:
        require(isinstance(transitions,dict) and len(transitions)<=64,"transitions debe ser un objeto")
        shots=plan["shots"]
        for key,spec in transitions.items():
            require(isinstance(key,str) and key.isdigit(),"transitions usa índices de plano como texto")
            index=int(key)
            require(1<=index<len(shots),f"transición {key}: el índice debe estar entre 1 y {len(shots)-1}")
            require(isinstance(spec,dict) and set(spec)=={"type","frames"},f"transición {key}: usa type y frames")
            require(spec["type"] in TRANSITIONS,f"transición {key}: type usa {', '.join(TRANSITIONS)}")
            require(type(spec["frames"]) is int and 2<=spec["frames"]<=60 and spec["frames"]%2==0,
                    f"transición {key}: frames debe ser par entre 2 y 60")
            cut=shots[index]["start"]; half=spec["frames"]//2
            require(cut-half>=0 and cut+half<=scene.frames,
                    f"transición {key}: no cabe alrededor del cuadro {cut}")


def _normalize(v):
    length=math.hypot(*v)
    require(length>1e-9,"Vector nulo al proyectar")
    return [x/length for x in v]


def _cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def _dot(a,b):
    return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]


def project(scene,frame,point,size):
    """Proyecta un punto mundial a coordenadas normalizadas (0..1, origen arriba)."""
    state=scene.state(frame)
    eye,aim,fov=scene.camera(frame,state,size[0]/size[1])
    roll=scene.camera_roll(frame)
    forward=_normalize([aim[i]-eye[i] for i in range(3)])
    right=_cross(forward,[0,0,1])
    if math.hypot(*right)<1e-6:
        right=[1,0,0]
    right=_normalize(right)
    up=_normalize(_cross(right,forward))
    if roll:
        a=math.radians(roll)
        c,s=math.cos(a),math.sin(a)
        old_right,old_up=right,up
        right=[c*old_right[i]-s*old_up[i] for i in range(3)]
        up=[c*old_up[i]+s*old_right[i] for i in range(3)]
    delta=[point[i]-eye[i] for i in range(3)]
    depth=_dot(delta,forward)
    if depth<=1e-6:
        return None
    tan_h=2*math.tan(math.radians(fov/2))
    tan_v=tan_h*size[1]/size[0]
    u=_dot(delta,right)/(depth*tan_h)
    v=_dot(delta,up)/(depth*tan_v)
    return .5+.5*u,.5-.5*v


def _ass_color(rgb):
    return "&H00"+rgb[4:]+rgb[2:4]+rgb[:2]


def _ass_time(frame,fps):
    from .narration import stamp
    return stamp(frame,fps,True)


def overlay_ass(scene,size,only_frame=None):
    overlays=scene.plan.get("overlays") or []
    if not overlays:
        return None
    w,h=size
    W,H=round(1080*w/min(w,h)),round(1080*h/min(w,h))
    lines=["[Script Info]","ScriptType: v4.00+",f"PlayResX: {W}",f"PlayResY: {H}",
           "ScaledBorderAndShadow: yes","WrapStyle: 2","[V4+ Styles]",
           "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding"]
    events=[]
    fps=scene.fps
    for o in overlays:
        if only_frame is not None and not (o["start"]<=only_frame<o["end"]):
            continue
        s=_overlay_style(o)
        name="ov_"+o["id"]
        lines.append(f"Style: {name},{s['font']},{s['size']},{_ass_color(s['color'])},&H00FFFFFF,{_ass_color(s['border'])},&H90000000,"+
                     f"{-int(s['bold'])},{-int(s['italic'])},0,0,100,100,0,0,1,{s['outline']},{s['shadow']},{s['align']},0,0,0,1")
        kind=o.get("type","text")
        formatted=o["text"].replace("\\","＼").replace("{","｛").replace("}","｝")
        formatted=r"\N".join(formatted.replace("\r\n","\n").replace("\r","\n").split("\n"))
        if kind=="text":
            x,y=round(s["x"]*W),round(s["y"]*H)
            ms=min(s["fade"],round(500*(o["end"]-o["start"])/fps))
            tags=rf"\pos({x},{y})"
            if only_frame is not None:
                events.append(f"Dialogue: 0,0:00:00.00,0:00:02.00,{name},,0,0,0,,{{{tags}}}{formatted}")
                continue
            if s["animation"]=="rise":
                tags=rf"\move({x},{y+45},{x},{y},0,{ms})"
            elif s["animation"]=="fade":
                tags+=rf"\fad({ms},{ms})"
            elif s["animation"]=="pop":
                tags+=rf"\fscx75\fscy75\t(0,{ms},\fscx100\fscy100)"
            events.append(f"Dialogue: 0,{_ass_time(o['start'],fps)},{_ass_time(o['end'],fps)},{name},,0,0,0,,{{{tags}}}{formatted}")
            continue
        anchor=o["anchor"]
        style_line=_ass_color(s["border"])
        for f in ([only_frame] if only_frame is not None else range(o["start"],o["end"])):
            state=scene.state(f)
            if not state[anchor]["visible"]:
                continue
            p=project(scene,f,state[anchor]["center"],size)
            if p is None or not (-.25<=p[0]<=1.25 and -.25<=p[1]<=1.25):
                continue
            ax,ay=p
            lx,ly=ax+s["dx"],ay+s["dy"]
            px,py=round(lx*W),round(ly*H)
            a,b=("0:00:00.00","0:00:02.00") if only_frame is not None else (_ass_time(f,fps),_ass_time(f+1,fps))
            events.append(f"Dialogue: 0,{a},{b},{name},,0,0,0,,{{\\an{s['align']}\\pos({px},{py})}}{formatted}")
            if s["connector"]:
                x1,y1=round(ax*W),round(ay*H)
                # Acortar la línea para no atravesar la etiqueta.
                vx,vy=px-x1,py-y1
                length=math.hypot(vx,vy)
                if length>8:
                    ux,uy=vx/length,vy/length
                    x2,y2=round(px-ux*max(8,s["size"]*.45)),round(py-uy*max(8,s["size"]*.25))
                    events.append(f"Dialogue: 0,{a},{b},ov_line_{o['id']},,0,0,0,,{{\\an7\\pos(0,0)\\p1\\bord3\\1a&HFF&\\3c{style_line}\\3a&H00&}}m {x1} {y1} l {x2} {y2}{{\\p0}}")
        lines.append(f"Style: ov_line_{o['id']},{s['font']},20,&H00000000,&H00000000,{_ass_color(s['border'])},&H00000000,0,0,0,0,100,100,0,0,1,3,0,7,0,0,0,1")
    lines.extend(["[Events]","Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"])
    return "\n".join(lines+events)+"\n"


def merge_ass(base,extra):
    if not base:
        return extra
    if not extra:
        return base
    extra_lines=extra.splitlines()
    styles=[line for line in extra_lines if line.startswith("Style:")]
    dialogues=[line for line in extra_lines if line.startswith("Dialogue:")]
    out=[]
    for line in base.splitlines():
        if line.startswith("[Events]"):
            out.extend(styles)
            out.append(line)
        else:
            out.append(line)
    out.extend(dialogues)
    return "\n".join(out)+"\n"


def transition_effects(scene,frame):
    """Efectos de transición activos en el cuadro: tuplas (tipo, alfa, fase, corte)."""
    transitions=scene.plan.get("transitions") or {}
    if not transitions:
        return []
    shots=scene.shots
    effects=[]
    for key,spec in transitions.items():
        index=int(key)
        if index<=0 or index>=len(shots):
            continue
        kind=spec["type"]
        if kind in ("cut","crossfade"):
            continue
        cut=shots[index]["start"]; half=spec["frames"]//2
        if cut-half<=frame<cut:
            effects.append((kind,(frame-(cut-half)+1)/half,"out",cut))
        elif cut<=frame<cut+half:
            effects.append((kind,1-(frame-cut+1)/half,"in",cut))
    return effects


def crossfade_windows(scene):
    """Ventanas de crossfade: {cut, half, prev, next}."""
    transitions=scene.plan.get("transitions") or {}
    windows=[]
    for key,spec in transitions.items():
        index=int(key)
        if spec.get("type")!="crossfade" or index<=0 or index>=len(scene.shots):
            continue
        windows.append(dict(cut=scene.shots[index]["start"],half=spec["frames"]//2,prev=index-1,next=index))
    return windows


def transition_tables(scene,frame):
    """Tabla de traducción de 256 niveles para fade/dip/flash, o None."""
    dark=0.0; white=0.0
    for kind,alpha,phase,cut in transition_effects(scene,frame):
        if kind in ("dip","fade"):
            dark=max(dark,alpha)
        elif kind=="flash":
            white=max(white,alpha)
    if dark<=0 and white<=0:
        return None
    if white>0:
        return bytes(int(c*(1-white)+255*white+.5) for c in range(256))
    return bytes(int(c*(1-dark)+.5) for c in range(256))


def apply_transition(scene,frame,data,size=None):
    table=transition_tables(scene,frame)
    if table is not None:
        data=data.translate(table)
    wipes=[(alpha,phase) for kind,alpha,phase,cut in transition_effects(scene,frame) if kind=="wipe"]
    if not wipes or not size:
        return data
    width,height=size
    row=width*3
    alpha,phase=wipes[-1]
    out=bytearray()
    zero=b"\x00"*row
    for y in range(height):
        line=data[y*row:(y+1)*row]
        if phase=="out":
            cover=min(width,max(0,int(round(alpha*width))))
            out.extend(zero[:cover*3]);out.extend(line[cover*3:])
        else:
            keep=min(width,max(0,int(round((1-alpha)*width))))
            out.extend(line[:keep*3]);out.extend(zero[keep*3:])
    return bytes(out)


def _write_plan(scene,path,plan,a):
    if not a.dry_run:
        from .events import write
        write(path,plan)


def _overlay_time(scene,value,allow_end=False):
    text=str(value)
    if text.endswith("s"):
        frame=round(float(text[:-1])*scene.fps)
    elif text in scene.plan.get("markers",{}):
        frame=scene.plan["markers"][text]
    elif text.startswith("@"):
        from .controls import when
        frame=when(scene,text)
    else:
        frame=int(text)
    require(0<=frame<scene.frames or (allow_end and frame==scene.frames),
            f"Tiempo fuera del montaje 0..{scene.frames}" + (" (el final puede ser frames)" if allow_end else ""))
    return frame


def overlay_run(scene,a):
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Guarda el plan fuera del mundo")
    plan=scene.plan
    overlays=plan.setdefault("overlays",[])
    if a.name is None:
        require(not (a.remove or a.text or a.anchor or a.start or a.end),"Indica el nombre del overlay")
        return dict(overlays=overlays,count=len(overlays))
    require(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*",a.name),"ID de overlay inválido")
    existing=next((o for o in overlays if o.get("id")==a.name),None)
    if a.remove:
        require(existing is not None,"Overlay desconocido")
        overlays.remove(existing)
        Scene(scene.root,plan,path.parent)
        if not a.dry_run and not overlays:
            plan.pop("overlays",None)
            overlays=[]
        _write_plan(scene,path,plan,a)
        return dict(saved=not a.dry_run,removed=a.name,overlays=overlays)
    from .controls import when
    patch=dict(existing or {"id":a.name})
    if a.text is not None:
        patch["text"]=a.text
    if a.anchor is not None:
        patch["anchor"]=a.anchor or None
        if a.anchor:
            patch["type"]="callout"
        elif patch.get("type")=="callout":
            patch["type"]="text";patch.pop("anchor",None)
    for key in ("x","y","dx","dy","size","outline","shadow","fade"):
        value=getattr(a,key)
        if value is not None:
            patch[key]=value
    for key in ("font","color","border","animation"):
        value=getattr(a,key)
        if value is not None:
            patch[key]=value
    if a.align is not None:
        patch["align"]=a.align
    for key in ("bold","italic","connector"):
        value=getattr(a,key)
        if value is not None:
            patch[key]=value
    if a.start is not None:
        patch["start"]=_overlay_time(scene,a.start)
    if a.end is not None:
        patch["end"]=_overlay_time(scene,a.end,allow_end=True)
    patch.setdefault("start",0)
    patch.setdefault("end",scene.frames)
    patch.setdefault("type","callout" if patch.get("anchor") else "text")
    if existing is None:
        overlays.append(patch)
    else:
        existing.clear();existing.update(patch)
    candidate=Scene(scene.root,plan,path.parent)
    _write_plan(scene,path,plan,a)
    return dict(saved=not a.dry_run,overlay=patch,count=len(overlays),plan=str(path))


def transition_run(scene,a):
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Guarda el plan fuera del mundo")
    plan=scene.plan
    transitions=plan.setdefault("transitions",{})
    key=str(a.shot)
    if a.remove:
        require(key in transitions,"Transición inexistente para ese plano")
        transitions.pop(key)
    else:
        require(a.type is not None,"Indica --type")
        if a.type=="cut":
            transitions.pop(key,None)
        else:
            transitions[key]={"type":a.type,"frames":a.frames}
    if not transitions:
        plan.pop("transitions",None)
    candidate=Scene(scene.root,plan,path.parent)
    _write_plan(scene,path,plan,a)
    return dict(saved=not a.dry_run,transitions=candidate.plan.get("transitions",{}),plan=str(path))


def arguments(c,cmd):
    if cmd=="overlay":
        c.add_argument("name",nargs="?")
        c.add_argument("--text")
        c.add_argument("--anchor",help="ID anclado; convierte el overlay en llamada")
        c.add_argument("--start",help="Cuadro, segundos o marcador")
        c.add_argument("--end",help="Cuadro, segundos o marcador")
        for key in ("x","y","dx","dy","size","outline","shadow"):
            c.add_argument("--"+key,type=float)
        c.add_argument("--fade",type=int,help="Duración del fundido en milisegundos, entero")
        c.add_argument("--align",type=int)
        c.add_argument("--font")
        c.add_argument("--color")
        c.add_argument("--border")
        c.add_argument("--animation",choices=["none","fade","pop","rise"])
        for key in ("bold","italic","connector"):
            c.add_argument("--"+key,action=__import__("argparse").BooleanOptionalAction,default=None)
        c.add_argument("--remove",action="store_true")
        c.add_argument("--dry-run",action="store_true")
    else:
        c.add_argument("shot",type=int,help="Índice del plano que empieza el corte, desde 1")
        c.add_argument("--type",choices=TRANSITIONS)
        c.add_argument("--frames",type=int,default=8,help="Cuadros totales, par entre 2 y 60")
        c.add_argument("--remove",action="store_true")
        c.add_argument("--dry-run",action="store_true")


def run(scene,a):
    if a.cmd=="overlay":
        return overlay_run(scene,a)
    if a.cmd=="transition":
        return transition_run(scene,a)
    raise ValueError("Comando de presentación desconocido")
