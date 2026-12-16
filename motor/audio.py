"""Música, efectos y pistas de audio locales del plan."""
import argparse
import hashlib
import math
import os
from pathlib import Path
import re
import shutil
import tempfile
from .controls import when
from .scene import Scene, require
from . import tools

COMMANDS={"audio":"Añadir, listar o quitar música y efectos del plan"}
SUFFIXES={".wav",".mp3",".ogg",".flac",".m4a",".aac"}
TRACK_KEYS={"file","start","gain","fadeIn","fadeOut","loop"}
SFX_KEYS={"file","frame","gain"}


def arguments(c,cmd):
    c.add_argument("kind",nargs="?",choices=["music","sfx","voice"],help="Tipo de pista. Omítelo para listar")
    c.add_argument("--cue",help="ID de frase para audio pregrabado (kind=voice)")
    c.add_argument("--file",type=Path)
    c.add_argument("--start",type=float,default=0.0,help="Segundos de inicio para music")
    c.add_argument("--frame",help="Cuadro, segundos o marcador para sfx")
    c.add_argument("--gain",type=float)
    c.add_argument("--fade-in",dest="fadeIn",type=float,default=0.0)
    c.add_argument("--fade-out",dest="fadeOut",type=float,default=0.0)
    c.add_argument("--loop",action=argparse.BooleanOptionalAction,default=None)
    c.add_argument("--duck",action=argparse.BooleanOptionalAction,default=None,help="Atenuar música bajo la voz")
    c.add_argument("--remove",help="music:INDICE o sfx:INDICE, empezando en 0")
    c.add_argument("--clear",action="store_true")
    c.add_argument("--dry-run",action="store_true")


def _check_file(scene,rel):
    require(isinstance(rel,str) and rel and not Path(rel).is_absolute() and ".." not in Path(rel).parts,
            "audio.file debe ser una ruta relativa dentro de la carpeta del plan")
    require(scene.directory is not None,"audio requiere carpeta de plan")
    root=Path(scene.directory).resolve()
    path=(root/rel).resolve()
    require(path.is_relative_to(root),f"audio.file sale de la carpeta del plan: {rel}")
    require(path.is_file(),f"Archivo de audio ausente: {rel}")
    require(path.suffix.lower() in SUFFIXES,f"Formato de audio no admitido: {path.suffix}")
    return path


def validate(scene):
    spec=scene.plan.get("audio")
    if spec is None:
        return
    require(isinstance(spec,dict) and set(spec)<={"music","sfx","duck"},"audio admite music, sfx y duck")
    if "duck" in spec:
        require(type(spec["duck"]) is bool,"audio.duck debe ser booleano")
    for kind,limit,allowed in (("music",16,TRACK_KEYS),("sfx",32,SFX_KEYS)):
        tracks=spec.get(kind,[])
        require(isinstance(tracks,list) and len(tracks)<=limit,f"audio.{kind} debe ser una lista de hasta {limit} pistas")
        for index,track in enumerate(tracks):
            require(isinstance(track,dict) and set(track)<=allowed and "file" in track,
                    f"audio.{kind}[{index}]: campos admitidos {sorted(allowed)}")
            _check_file(scene,track["file"])
            gain=track.get("gain",.35 if kind=="music" else .8)
            require(isinstance(gain,(int,float)) and not isinstance(gain,bool) and 0<=gain<=2,
                    f"audio.{kind}[{index}]: gain fuera de 0..2")
            if kind=="music":
                start=track.get("start",0)
                require(isinstance(start,(int,float)) and not isinstance(start,bool) and start>=0,
                        "audio.music: start debe ser positivo en segundos")
                for key in ("fadeIn","fadeOut"):
                    value=track.get(key,0)
                    require(isinstance(value,(int,float)) and not isinstance(value,bool) and value>=0,
                            f"audio.music: {key} debe ser positivo en segundos")
                require(type(track.get("loop",False)) is bool,"audio.music.loop debe ser booleano")
            else:
                require(type(track.get("frame")) is int and 0<=track["frame"]<scene.frames,
                        "audio.sfx requiere frame entero dentro del montaje")


def summary(scene):
    spec=scene.plan.get("audio") or {}
    return dict(music=spec.get("music",[]),sfx=spec.get("sfx",[]),duck=bool(spec.get("duck",True)))


def _copy_asset(scene,path):
    data=Path(path).read_bytes()
    require(len(data)<=64*1024*1024,"Archivo de audio demasiado grande (máximo 64 MiB)")
    ext=Path(path).suffix.lower()
    require(ext in SUFFIXES,f"Formato de audio no admitido: {ext}")
    digest=hashlib.sha256(data).hexdigest()[:16]
    rel=f"assets/audio-{digest}{ext}"
    dest=scene.directory/"assets"/f"audio-{digest}{ext}"
    created=not dest.exists()
    if created:
        dest.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(prefix=dest.name+".",suffix=".tmp",dir=dest.parent)
        os.close(fd)
        Path(tmp).write_bytes(data)
        os.replace(tmp,dest)
    return rel,created


def mix(scene,workdir,voice=False):
    """Mezcla voz, música y efectos en workdir/mixed.wav usando FFmpeg."""
    import subprocess as sp
    spec=summary(scene)
    music,sfx=spec["music"],spec["sfx"]
    if not voice and not music and not sfx:
        return None
    workdir=Path(workdir)
    total=scene.frames/scene.fps
    root=Path(scene.directory).resolve() if scene.directory else None
    inputs=[]; chains=[]; cur=0
    if voice:
        inputs.extend(["-i","guide.wav"]); cur+=1
    inputs_fmt="aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
    voice_label=None
    if voice:
        chains.append(f"[0:a]{inputs_fmt}[voice0]")
        voice_label="voice0"
    music_labels=[]
    for index,track in enumerate(music):
        source=(root/track["file"]).resolve()
        if track.get("loop",False):
            inputs.extend(["-stream_loop","-1","-i",str(source)])
        else:
            inputs.extend(["-i",str(source)])
        start=float(track.get("start",0)); gain=float(track.get("gain",.35))
        fade_in=float(track.get("fadeIn",0)); fade_out=float(track.get("fadeOut",0))
        chain=f"[{cur}:a]{inputs_fmt},volume={gain},atrim=0:{total:.6f},asetpts=PTS-STARTPTS"
        if fade_in>0:
            chain+=f",afade=t=in:st=0:d={min(fade_in,total):.6f}"
        if fade_out>0:
            chain+=f",afade=t=out:st={max(0,total-fade_out):.6f}:d={min(fade_out,total):.6f}"
        delay=round(start*1000)
        if delay>0:
            chain+=f",adelay={delay}|{delay}"
        label=f"m{index}"
        chain+=f"[{label}]"
        chains.append(chain);music_labels.append(label);cur+=1
    sfx_labels=[]
    for index,track in enumerate(sfx):
        source=(root/track["file"]).resolve()
        inputs.extend(["-i",str(source)])
        gain=float(track.get("gain",.8))
        delay=round(track["frame"]/scene.fps*1000)
        label=f"s{index}"
        chains.append(f"[{cur}:a]{inputs_fmt},volume={gain},adelay={delay}|{delay}[{label}]")
        sfx_labels.append(label);cur+=1
    if music_labels:
        if len(music_labels)>1:
            chains.append("".join(f"[{x}]" for x in music_labels)+f"amix=inputs={len(music_labels)}:normalize=0:dropout_transition=0[music]")
        else:
            chains.append(f"[{music_labels[0]}]anull[music]")
    if sfx_labels:
        if len(sfx_labels)>1:
            chains.append("".join(f"[{x}]" for x in sfx_labels)+f"amix=inputs={len(sfx_labels)}:normalize=0:dropout_transition=0[sfx]")
        else:
            chains.append(f"[{sfx_labels[0]}]anull[sfx]")
    final=[]
    ducked=bool(voice and music_labels and spec["duck"])
    if voice:
        if ducked:
            chains.append(f"[{voice_label}]asplit=2[vout][vside]")
            chains.append("[music][vside]sidechaincompress=threshold=0.03:ratio=8:attack=5:release=250[duckmusic]")
            final.extend(["[vout]","[duckmusic]"])
        else:
            final.append(f"[{voice_label}]")
            if music_labels:
                final.append("[music]")
    elif music_labels:
        final.append("[music]")
    if sfx_labels:
        final.append("[sfx]")
    if len(final)==1:
        chains.append(f"{final[0]}anull[aout]")
    else:
        chains.append("".join(final)+f"amix=inputs={len(final)}:normalize=0:dropout_transition=0[aout]")
    cmd=[tools.executable("ffmpeg"),"-v","error","-y",*inputs,"-filter_complex",";".join(chains),
         "-map","[aout]","-t",f"{total:.6f}","-ar","48000","-ac","2","-c:a","pcm_s16le","mixed.wav"]
    result=sp.run(cmd,cwd=workdir,stdout=sp.PIPE,stderr=sp.PIPE)
    require(result.returncode==0,"Falló la mezcla de audio con FFmpeg: "+result.stderr.decode(errors="replace")[:300])
    return dict(voice=bool(voice),music=len(music),sfx=len(sfx),duck=ducked)


def run(scene,a):
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Guarda el plan fuera del mundo")
    plan=scene.plan
    spec=plan.setdefault("audio",{})
    spec.setdefault("music",[]); spec.setdefault("sfx",[])
    if a.kind is None:
        if a.clear:
            plan.pop("audio",None)
            Scene(scene.root,plan,path.parent)
            if not a.dry_run and plan.get("audio")=={"music":[],"sfx":[]}:
                plan.pop("audio",None)
            if not a.dry_run:
                from .events import write
                write(path,plan)
            return dict(saved=not a.dry_run,cleared=True,audio=summary(Scene(scene.root,plan,path.parent)))
        if a.remove:
            require(re.fullmatch(r"(music|sfx):\d+",a.remove),"Usa --remove music:0 o sfx:1")
            kind,index=a.remove.split(":");index=int(index)
            require(kind in spec and 0<=index<len(spec[kind]),"Pista de audio inexistente")
            removed=spec[kind].pop(index)
            candidate=Scene(scene.root,plan,path.parent)
            if not a.dry_run:
                from .events import write
                write(path,plan)
            return dict(saved=not a.dry_run,removed=removed,audio=summary(candidate))
        if a.duck is not None:
            spec["duck"]=a.duck
            candidate=Scene(scene.root,plan,path.parent)
            if not a.dry_run:
                from .events import write
                write(path,plan)
            return dict(saved=not a.dry_run,duck=a.duck,audio=summary(candidate))
        return dict(audio=summary(scene),count=len(spec.get("music",[]))+len(spec.get("sfx",[])),guide="ANIMACION.md")
    require(a.file is not None,"Indica --file")
    require(a.remove is None,"Usa --remove sin tipo")
    if a.kind=="voice":
        require(a.cue is not None,"audio voice requiere --cue ID")
        require("script" in plan,"El plan no tiene guion; crea uno con script --file")
        cue=next((c for c in plan["script"]["cues"] if c["id"]==a.cue),None)
        require(cue is not None,"Frase desconocida en el guion")
        rel,created=_copy_asset(scene,a.file)
        previous=cue.get("audio")
        cue["audio"]=rel
        try:
            candidate=Scene(scene.root,plan,path.parent)
            from . import narration
            _,seconds=narration.cue_audio(candidate,cue)
            require(math.ceil(seconds*candidate.fps)<=cue["end"]-cue["start"],
                    f"{a.cue}: el audio no cabe en {cue['end']-cue['start']} cuadros; amplía el intervalo")
        except Exception:
            if previous is None:
                cue.pop("audio",None)
            else:
                cue["audio"]=previous
            if created:
                (scene.directory/rel).unlink(missing_ok=True)
            raise
        if not a.dry_run:
            from .events import write
            write(path,plan)
        elif created:
            (scene.directory/rel).unlink(missing_ok=True)
        return dict(saved=not a.dry_run,kind="voice",track=dict(cue=a.cue,audio=rel),audio=summary(candidate),plan=str(path))
    rel,created=_copy_asset(scene,a.file)
    if a.kind=="music":
        track=dict(file=rel,start=a.start,gain=.35 if a.gain is None else a.gain,
                   fadeIn=a.fadeIn,fadeOut=a.fadeOut,loop=True if a.loop is None else a.loop)
        spec["music"].append(track)
    else:
        require(a.frame is not None,"sfx requiere --frame")
        track=dict(file=rel,frame=when(scene,a.frame),gain=.8 if a.gain is None else a.gain)
        spec["sfx"].append(track)
    try:
        candidate=Scene(scene.root,plan,path.parent)
    except Exception:
        if created:
            (scene.directory/rel).unlink(missing_ok=True)
        raise
    if a.duck is not None:
        spec["duck"]=a.duck
        candidate=Scene(scene.root,plan,path.parent)
    if not a.dry_run:
        from .events import write
        write(path,plan)
    else:
        if created:
            (scene.directory/rel).unlink(missing_ok=True)
    return dict(saved=not a.dry_run,kind=a.kind,track=track,audio=summary(candidate),plan=str(path))
