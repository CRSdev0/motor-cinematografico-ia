"""Guion por cuadros. Solo se invoca eSpeak NG para medir o producir audio."""
from array import array
import math
import os
from pathlib import Path
import re
import subprocess as sp
import tempfile
import wave
from .scene import Scene, number, read, require
from .events import write
from . import tools

PRESETS={"shorts":dict(x=.46,y=.70,size=60,width=21),
         "tiktok":dict(x=.45,y=.65,size=62,width=20),
         "plain":dict(x=.5,y=.87,size=48,width=38)}
DEFAULT=dict(font="Arial",bold=True,italic=False,color="FFFFFF",border="15142C",
             outline=4,shadow=2,align=5,animation="none",fade=100)
COMMANDS={"script":"Importar, medir o consultar el guion y sus tiempos",
          "track":"Exportar guía WAV, subtítulos SRT/ASS o tiempos JSON"}

def arguments(c,cmd):
    if cmd=="script":
        group=c.add_mutually_exclusive_group()
        group.add_argument("--file",type=Path,help="Guion JSON. Si falta end se mide la voz local")
        group.add_argument("--remove",action="store_true")
        c.add_argument("--fit",action="store_true",help="Ajustar la longitud del plan al final del guion importado")
        c.add_argument("--dry-run",action="store_true")
    else:
        c.add_argument("-o","--output",type=Path,required=True)
        c.add_argument("--force",action="store_true")


def style(data,cue):
    preset=data.get("preset","shorts")
    require(preset in PRESETS,"Preset de subtítulos desconocido")
    base=data.get("style",{})
    patch=cue.get("style",{})
    require(isinstance(base,dict) and isinstance(patch,dict),"style debe ser un objeto")
    s={**DEFAULT,**PRESETS[preset]}
    require((base.keys()|patch.keys())<=s.keys(),f"Opciones de estilo: {list(s)}")
    s.update(base)
    s.update(patch)
    for k,lo,hi in (("x",0,1),("y",0,1),("size",1,1080),("width",0,500),
                    ("outline",0,80),("shadow",0,80),("align",1,9),("fade",0,10000)):
        require(number(s[k]) and lo<=s[k]<=hi,f"Estilo {k} fuera de {lo}..{hi}")
    require(all(type(s[k]) is int for k in ("align","fade","width")),"align, fade y width son enteros")
    require(all(type(s[k]) is bool for k in ("bold","italic")),"bold e italic son booleanos")
    require(re.fullmatch(r"[\w .-]{1,90}",s["font"]),"Fuente no válida")
    for k in ("color","border"):
        require(re.fullmatch("[0-9a-fA-F]{6}",s[k]),f"{k} requiere RRGGBB")
    require(s["animation"] in ("none","fade","pop","rise"),"Animación desconocida")
    return s


def settings(data):
    require(isinstance(data,dict) and set(data)<={"voice","speed","preset","style","cues"},"Revisa campos de guion")
    require(isinstance(data.get("voice","es-419"),str) and
            re.fullmatch(r"[A-Za-z]{2,4}(-[A-Za-z0-9]{2,8})*",data.get("voice","es-419")),
            "Usa un código de voz local de eSpeak NG, por ejemplo es-419, es o en-us")
    speed=data.get("speed",165)
    require(type(speed) is int and 80<=speed<=400,"speed de 80 a 400")
    cues=data.get("cues")
    require(isinstance(cues,list) and 1<=len(cues)<=2000,"Se requieren de 1 a 2000 frases")
    style(data,{})
    names=set()
    for c in cues:
        require(isinstance(c,dict) and set(c)<={"id","text","caption","style","start","end","audio"},"Campos de frase inválidos")
        name=c["id"]
        require(re.fullmatch("[A-Za-z_][A-Za-z0-9_-]*",name) and name not in names,f"ID de frase inválido o repetido: {name}")
        names.add(name)
        for k in ("text","caption"):
            if k in c:
                require(isinstance(c[k],str) and len(c[k])<=2000 and "\x00" not in c[k],"Texto inválido")
        if "audio" in c:
            require(isinstance(c["audio"],str) and 0<len(c["audio"])<=500 and "\\" not in c["audio"].replace("\\\\",""),
                    f"{name}: audio debe ser una ruta relativa WAV dentro del plan")
        require(c.get("text","").strip() or c.get("caption","").strip() or c.get("audio"),f"{name}: frase vacía")
        style(data,c)


def cue_audio(scene,c):
    rel=c.get("audio")
    require(isinstance(rel,str) and rel and ".." not in Path(rel).parts and not Path(rel).is_absolute(),
            f"{c['id']}: ruta de audio inválida")
    require(scene.directory is not None,f"{c['id']}: audio por frase requiere carpeta de plan")
    root=Path(scene.directory).resolve()
    path=(root/rel).resolve()
    require(path.is_relative_to(root),f"{c['id']}: el audio sale de la carpeta del plan")
    require(path.is_file() and path.suffix.lower()==".wav",f"{c['id']}: WAV ausente: {rel}")
    with wave.open(str(path),"rb") as w:
        require(w.getnchannels() in (1,2) and w.getsampwidth()==2 and 8000<=w.getframerate()<=96000,
                f"{c['id']}: se requiere WAV PCM16 mono o estéreo entre 8000 y 96000 Hz")
        seconds=w.getnframes()/w.getframerate()
    require(seconds>0,f"{c['id']}: audio vacío")
    return path,seconds


def cue_samples(scene,c):
    """Convierte el WAV de una frase a PCM16 mono a 22050 Hz."""
    path,_=cue_audio(scene,c)
    with wave.open(str(path),"rb") as w:
        channels=w.getnchannels(); rate=w.getframerate(); count=w.getnframes()
        samples=array("h"); samples.frombytes(w.readframes(count))
    if os.sys.byteorder=="big":
        samples.byteswap()
    if channels==2:
        mono=array("h",((samples[i]+samples[i+1])//2 for i in range(0,len(samples)-1,2)))
    else:
        mono=samples
    if rate==22050:
        return mono
    target=max(1,round(len(mono)*22050/rate))
    out=array("h",[0])*target
    for i in range(target):
        pos=i*(len(mono)-1)/max(1,target-1)
        j=int(pos); t=pos-j
        a=mono[j]; b=mono[min(j+1,len(mono)-1)]
        out[i]=int(a+(b-a)*t)
    return out


def validate(scene):
    data=scene.plan.get("script")
    scene.cue_times={}
    if "script" not in scene.plan:
        return
    settings(data)
    last=0
    for c in data["cues"]:
        a,b=c["start"],c["end"]
        require(type(a) is int and type(b) is int and last<=a<b<=scene.frames,
                f"{c['id']}: tiempo inválido, solapado o fuera de {scene.frames} cuadros")
        if c.get("audio"):
            cue_audio(scene,c)
        last=b
        scene.cue_times["@"+c["id"]]=a
        scene.cue_times["@"+c["id"]+".end"]=b


def synth(data,c,path):
    exe=tools.executable("espeak-ng")
    cmd=[exe,"-v",data.get("voice","es-419"),"-s",str(data.get("speed",165)),
         "-b","1","-w",str(path),"--stdin"]
    r=sp.run(cmd,input=c["text"].encode("utf8"),capture_output=True,timeout=30)
    require(r.returncode==0 and path.exists(),"Falló eSpeak NG: "+r.stderr.decode(errors="replace")[:240])
    with wave.open(str(path),"rb") as w:
        require((w.getnchannels(),w.getsampwidth(),w.getframerate())==(1,2,22050),"Se esperaba WAV mono PCM16 a 22050 Hz")
        return w.getnframes()


def resolve(scene,data,fit=False):
    settings(data)
    last=0
    def frame(v):
        if isinstance(v,str) and v.endswith("s"):
            return round(float(v[:-1])*scene.fps)
        if isinstance(v,str):
            return scene.plan.get("markers",{})[v]
        require(type(v) is int,"Usa cuadros, marcador o segundos con s")
        return v
    with tempfile.TemporaryDirectory() as tmp:
        for i,c in enumerate(data["cues"]):
            c["start"]=frame(c.get("start",last))
            if "end" in c:
                c["end"]=frame(c["end"])
            elif c.get("audio"):
                _,seconds=cue_audio(scene,c)
                c["end"]=c["start"]+math.ceil(seconds*scene.fps)
            else:
                require(c.get("text","").strip(),"Indica end para subtítulos sin locución")
                wav=Path(tmp)/f"{i}.wav"
                samples=synth(data,c,wav)
                wav.unlink()
                c["end"]=c["start"]+math.ceil(samples*scene.fps/22050)
            last=c["end"]
    require(fit or last<=scene.frames,f"El guion requiere {last} cuadros y el plan tiene {scene.frames}")
    return data


def guide(scene,path):
    data=scene.plan["script"]
    def sample(f):
        return round(f*22050/scene.fps)
    report=[]
    with tempfile.TemporaryDirectory() as tmp,wave.open(str(path),"wb") as out:
        out.setparams((1,2,22050,0,"NONE","not compressed"))
        def pad(to):
            while out.tell()<to:
                out.writeframesraw(bytes(2*min(22050,to-out.tell())))
        for i,c in enumerate(data["cues"]):
            if c.get("audio"):
                samples=cue_samples(scene,c)
                n=len(samples)
                start=sample(c["start"])
                require(start+n<=sample(c["end"]),f"{c['id']}: el audio necesita {math.ceil(n*scene.fps/22050)} cuadros. Amplía el intervalo")
                pad(start)
                out.writeframesraw(samples.tobytes())
                report.append(dict(id=c["id"],seconds=round(n/22050,4),source="audio"))
                continue
            if not c.get("text","").strip():
                continue
            p=Path(tmp)/f"{i}.wav"
            n=synth(data,c,p)
            start=sample(c["start"])
            require(start+n<=sample(c["end"]),f"{c['id']}: la voz necesita {math.ceil(n*scene.fps/22050)} cuadros. Amplía el intervalo o sube speed")
            pad(start)
            with wave.open(str(p),"rb") as w:
                while chunk:=w.readframes(22050):
                    out.writeframesraw(chunk)
            p.unlink()
            report.append(dict(id=c["id"],seconds=round(n/22050,4),source="tts"))
        require(report,"No hay frases con voz")
        pad(sample(scene.frames))
    return report


def stamp(f,fps,ass):
    scale=100 if ass else 1000
    t=f*scale//fps if ass else round(f*scale/fps)
    secs,frac=divmod(t,scale)
    h,rem=divmod(secs,3600)
    m,s=divmod(rem,60)
    return f"{h}:{m:02}:{s:02}.{frac:02}" if ass else f"{h:02}:{m:02}:{s:02},{frac:03}"


def captions(scene,ass,size=None):
    import textwrap
    data=scene.plan["script"]
    w,h=size or scene.size
    W,H=round(1080*w/min(w,h)),round(1080*h/min(w,h))
    lines=[]
    if ass:
        lines.extend(["[Script Info]","ScriptType: v4.00+",f"PlayResX: {W}",f"PlayResY: {H}",
                      "ScaledBorderAndShadow: yes","WrapStyle: 2","[V4+ Styles]",
                      "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding"])
    events=[]
    for c in data["cues"]:
        txt=c.get("caption",c.get("text","")).strip()
        if not txt:
            continue
        s=style(data,c)
        if s["width"]:
            txt="\n".join(textwrap.fill(t,width=s["width"],break_on_hyphens=False) for t in txt.splitlines())
        a,b=[stamp(c[k],scene.fps,ass) for k in ("start","end")]
        if not ass:
            events.append(f"{len(events)+1}\n{a} --> {b}\n{txt}\n")
            continue
        def color(k):
            v=s[k]
            return "&H00"+v[4:]+v[2:4]+v[:2]
        name=c["id"]
        lines.append(f"Style: {name},{s['font']},{s['size']},{color('color')},&H00FFFFFF,{color('border')},&H90000000,{-int(s['bold'])},{-int(s['italic'])},0,0,100,100,0,0,1,{s['outline']},{s['shadow']},{s['align']},0,0,0,1")
        x,y=round(s["x"]*W),round(s["y"]*H)
        anim=s["animation"]
        ms=min(s["fade"],round(500*(c["end"]-c["start"])/scene.fps))
        tags=rf"\pos({x},{y})"
        if anim=="rise":
            tags=rf"\move({x},{y+45},{x},{y},0,{ms})"
        if anim=="fade":
            tags+=rf"\fad({ms},{ms})"
        if anim=="pop":
            tags+=rf"\fscx75\fscy75\t(0,{ms},\fscx100\fscy100)"
        clean=txt.replace("\\","＼").replace("{","｛").replace("}","｝")
        clean=r"\N".join(clean.splitlines())
        events.append(f"Dialogue: 0,{a},{b},{name},,0,0,0,,{{{tags}}}{clean}")
    if ass:
        lines.extend(["[Events]","Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"])
    return "\n".join(lines+events)+"\n"


def timeline(scene):
    data=scene.plan.get("script",{})
    return dict(fps=scene.fps,frames=scene.frames,voice=data.get("voice","es-419"),speed=data.get("speed",165),
                cues=[dict(c,startSeconds=c["start"]/scene.fps,endSeconds=c["end"]/scene.fps)
                      for c in data.get("cues",[])],markers=scene.cue_times,guide="NARRACION.md")


def run(scene,a):
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Usa un plan JSON fuera del mundo")
    if a.cmd=="script":
        require(not a.fit or a.file,"--fit requiere --file")
        if not a.file and not a.remove:
            return timeline(scene)
        removed=[]
        if a.remove:
            scene.plan.pop("script",None)
        else:
            require(a.file.resolve()!=path,"Usa archivos distintos para guion y plan")
            scene.plan["script"]=resolve(scene,read(a.file),a.fit)
            if a.fit:
                end=scene.plan["script"]["cues"][-1]["end"]
                scene.plan["frames"]=end
                removed=[s["start"] for s in scene.shots if s["start"]>=end]
                scene.plan["shots"]=[s for s in scene.shots if s["start"]<end]
        candidate=Scene(scene.root,scene.plan,path.parent)
        if not a.dry_run:
            write(path,candidate.plan)
        return dict(saved=not a.dry_run,removedCuts=removed,**timeline(candidate))
    require("script" in scene.plan,"Añade un guion con script --file")
    out=a.output.resolve()
    ext=out.suffix.lower()
    require(ext in (".wav",".srt",".ass",".json"),"Usa WAV, SRT, ASS o JSON")
    require(out!=path and not out.is_relative_to(scene.root) and (a.force or not out.exists()),"Usa una salida nueva fuera del mundo o --force")
    out.parent.mkdir(parents=True,exist_ok=True)
    report={}
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        dest=Path(tmp)/out.name
        if ext==".wav":
            report["speech"]=guide(scene,dest)
        elif ext==".json":
            write(dest,timeline(scene))
        else:
            dest.write_text(captions(scene,ext==".ass"),encoding="utf8")
        os.replace(dest,out)
    return dict(output=str(out),**report)
