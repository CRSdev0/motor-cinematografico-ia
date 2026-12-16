"""Hoja de contactos barata con cuadros clave, sin modificar el plan."""
from math import ceil, sqrt
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import time
from .scene import require
from . import tools

COMMANDS={"storyboard":"Generar una hoja de contactos PNG con cuadros clave"}

FONT={
 "0":["01110","10001","10011","10101","11001","10001","01110"],
 "1":["00100","01100","00100","00100","00100","00100","01110"],
 "2":["01110","10001","00001","00010","00100","01000","11111"],
 "3":["11110","00001","00001","01110","00001","00001","11110"],
 "4":["00010","00110","01010","10010","11111","00010","00010"],
 "5":["11111","10000","11110","00001","00001","10001","01110"],
 "6":["00110","01000","10000","11110","10001","10001","01110"],
 "7":["11111","00001","00010","00100","01000","01000","01000"],
 "8":["01110","10001","10001","01110","10001","10001","01110"],
 "9":["01110","10001","10001","01111","00001","00010","01100"],
 "#":["01010","01010","11111","01010","11111","01010","01010"],
 ":":["00000","00100","00000","00000","00000","00100","00000"],
 "F":["11111","10000","10000","11110","10000","10000","10000"],
 " ":["00000"]*7,
}


def arguments(c,cmd):
    c.add_argument("-o","--output",type=Path,required=True)
    c.add_argument("--frames",type=int,default=6,help="Cuadros clave, de 4 a 9")
    c.add_argument("--tile",type=int,default=224,help="Lado largo de cada cuadro, de 128 a 320")
    c.add_argument("--force",action="store_true")


def select_frames(scene,count):
    require(4<=count<=9,"storyboard admite de 4 a 9 cuadros")
    ordered=[]
    def add(value):
        value=max(0,min(scene.frames-1,int(value)))
        if value not in ordered:
            ordered.append(value)
    add(0)
    for index,shot in enumerate(scene.shots):
        end=scene.shots[index+1]["start"] if index+1<len(scene.shots) else scene.frames
        if index:
            add(shot["start"])
        add((shot["start"]+end-1)//2)
        add(end-1)
    add(scene.frames-1)
    step=(scene.frames-1)/max(1,count-1)
    for index in range(count):
        add(round(index*step))
    chosen=ordered[:count]
    return sorted(chosen)


def _draw_text(image,text,x,y,scale=2,color=(0.95,0.97,1.0)):
    cursor=x
    for char in text:
        pattern=FONT.get(char,FONT[" "])
        for row,bits in enumerate(pattern):
            for col,bit in enumerate(bits):
                if bit=="1":
                    for dy in range(scale):
                        for dx in range(scale):
                            px,py=cursor+col*scale+dx,y+row*scale+dy
                            if 0<=px<image.getXSize() and 0<=py<image.getYSize():
                                image.setXel(px,py,*color)
        cursor+=6*scale


def _transition_image(scene,image,frame,renderer,size):
    from panda3d import core as p
    from . import presentation
    w,h=image.getXSize(),image.getYSize()
    for window in presentation.crossfade_windows(scene):
        cut,half=window["cut"],window["half"]
        if cut-half<=frame<cut+half:
            count=2*half
            alpha=(frame-(cut-half))/max(1,count-1)
            tiles={}
            for shot_index in (window["prev"],window["next"]):
                renderer.set_frame(frame,camera_shot=shot_index,clamp_camera=True)
                renderer.app.graphicsEngine.renderFrame()
                tile=p.PNMImage()
                renderer.tex.store(tile)
                tiles[shot_index]=tile
            first=tiles[window["prev"]]; second=tiles[window["next"]]
            for y in range(h):
                for x in range(w):
                    a=first.getXel(x,y); b=second.getXel(x,y)
                    image.setXel(x,y,a[0]*(1-alpha)+b[0]*alpha,a[1]*(1-alpha)+b[1]*alpha,a[2]*(1-alpha)+b[2]*alpha)
    effects=presentation.transition_effects(scene,frame)
    if not effects:
        return image
    dark=0.0; white=0.0; wipe=None
    for kind,alpha,phase,cut in effects:
        if kind in ("dip","fade"): dark=max(dark,alpha)
        elif kind=="flash": white=max(white,alpha)
        elif kind=="wipe": wipe=(alpha,phase)
    factor=1-dark
    keep=None
    if wipe:
        alpha,phase=wipe
        keep=((round(alpha*w),"out") if phase=="out" else (round((1-alpha)*w),"in"))
    for y in range(h):
        for x in range(w):
            if dark>0 or white>0:
                c=image.getXel(x,y)
                if white>0:
                    image.setXel(x,y,c[0]*(1-white)+white,c[1]*(1-white)+white,c[2]*(1-white)+white)
                else:
                    image.setXel(x,y,c[0]*factor,c[1]*factor,c[2]*factor)
            if keep:
                boundary,mode=keep
                if (mode=="out" and x<boundary) or (mode=="in" and x>=boundary):
                    image.setXel(x,y,0.0,0.0,0.0)
    return image


def build(scene,frames,out,tile=224,force=False):
    from panda3d import core as p
    from .resources import limit_cpu
    from .render import Renderer
    start=time.perf_counter()
    out=Path(out).resolve()
    require(out.suffix.lower()==".png","storyboard usa extensión .png")
    require(not out.is_relative_to(scene.root),"Escribe fuera del mundo base")
    require(not out.exists() or force,"Salida existente. Usa otro nombre o --force")
    require(128<=tile<=320,"Usa --tile entre 128 y 320")
    limit_cpu()
    aw,ah=map(int,scene.aspect.split(":"))
    if aw>=ah:
        tw=max(64,tile//2*2); th=max(36,round(tile*ah/aw/2)*2)
    else:
        th=max(64,tile//2*2); tw=max(36,round(tile*aw/ah/2)*2)
    cols=min(3,ceil(sqrt(len(frames))))
    rows=ceil(len(frames)/cols)
    gap=6; label=16
    width=cols*tw+(cols+1)*gap; height=rows*(th+label)+(rows+1)*gap
    canvas=p.PNMImage(width,height)
    canvas.fill(0.06,0.07,0.1)
    out.parent.mkdir(parents=True,exist_ok=True)
    overlay_mode=bool(scene.plan.get("overlays"))
    work=Path(tempfile.mkdtemp(prefix=".story-",dir=out.parent))
    renderer=Renderer(scene,tw,th)
    try:
        from . import presentation
        for index,frame in enumerate(frames):
            renderer.pixels(frame)
            image=p.PNMImage()
            require(renderer.tex.store(image),"No se obtuvo imagen del cuadro")
            if scene.plan.get("transitions"):
                image=_transition_image(scene,image,frame,renderer,(tw,th))
            if overlay_mode:
                ass=presentation.overlay_ass(scene,(tw,th),only_frame=frame)
                if ass:
                    raw=work/"raw.png"; snap=work/"snap.ass"; edited=work/"edited.png"
                    image.write(p.Filename.fromOsSpecific(str(raw)))
                    snap.write_text(ass,encoding="utf8")
                    run=sp.run([tools.executable("ffmpeg"),"-v","error","-y","-loop","1","-framerate",str(scene.fps),"-i","raw.png",
                                "-vf","ass=snap.ass","-frames:v","1","-update","1","edited.png"],cwd=work,
                               stdout=sp.PIPE,stderr=sp.PIPE)
                    if run.returncode==0 and edited.exists():
                        composed=p.PNMImage()
                        if composed.read(p.Filename.fromOsSpecific(str(edited))):
                            image=composed
            col=index%cols; row=index//cols
            x=gap+col*(tw+gap); y=gap+row*(th+label+gap)
            canvas.copySubImage(image,x,y,0,0,tw,th)
            _draw_text(canvas,f"F{frame}",x+2,y+th+3,scale=2)
    finally:
        renderer.app.destroy()
        shutil.rmtree(work,ignore_errors=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        tmp=Path(td)/out.name
        require(canvas.write(p.Filename.fromOsSpecific(str(tmp))),"No se pudo escribir la hoja de contactos")
        os.replace(tmp,out)
    shots=[]
    for shot_index,shot in enumerate(scene.shots):
        start_frame=shot["start"]
        end=scene.shots[shot_index+1]["start"] if shot_index+1<len(scene.shots) else scene.frames
        shown=[f for f in frames if start_frame<=f<end]
        shots.append(dict(shot=shot_index,start=start_frame,end=end-1,target=shot["target"],set=shot.get("set"),
                          auto="auto" in shot,shownFrames=shown,technical="not-audited"))
    return dict(output=str(out),frames=frames,tileSize=[tw,th],grid=[cols,rows],size=[width,height],
                shots=shots,unmeasured=["ritmo","claridad","estética","emoción"],
                seconds=round(time.perf_counter()-start,3),guide="PLAN-AGENTE-LIBRE.md")


def run(scene,a):
    from . import brief as brief_meta
    frames=select_frames(scene,a.frames)
    result=build(scene,frames,a.output,tile=a.tile,force=a.force)
    result["briefCoverage"]=brief_meta.coverage(scene)
    result["defaultsUsed"]=brief_meta.defaults_used(scene)
    return result
