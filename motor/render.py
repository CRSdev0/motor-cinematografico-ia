"""Adaptador Panda3D con rasterización por CPU."""
import json
import math
import os
import subprocess as sp
import tempfile
import time
from pathlib import Path
from panda3d import core as p
from direct.showbase.ShowBase import ShowBase
from .scene import read, require, mix, recolor
from .effects import amount, unit
from .weather import Weather
from .models import apply_animations
from . import tools


def box_faces(e):
    x,y,z = e["box"]
    pts = [(a*x/2,b*y/2,c*z) for c in (0,1) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
    for ids, k in [([0,1,5,4],.92),([1,2,6,5],.73),([2,3,7,6],.66),
                   ([3,0,4,7],.83),([4,5,6,7],1),([0,1,2,3],.54)]:
        yield [round(v*k*255) for v in e["color"]], [pts[i] for i in ids]


def _shade(color,factor):
    return [max(0,min(255,round(c*255*factor))) for c in color]


def _unit(v):
    length=math.hypot(*v)
    require(length>1e-9,"Vector nulo en primitiva")
    return [x/length for x in v]


def _cross(a,b):
    return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]


def primitive_faces(e):
    shape=e["shape"]; color=e["color"]
    if shape=="plane":
        w,d=e["width"],e["depth"]
        return [(_shade(color,.9),[(-w/2,-d/2,0),(w/2,-d/2,0),(w/2,d/2,0),(-w/2,d/2,0)])]
    if shape in ("line","arrow"):
        p0,p1=e["points"]
        axis=_unit([p1[i]-p0[i] for i in range(3)])
        ref=(1,0,0) if abs(axis[0])<.9 else (0,1,0)
        u=_unit(_cross(axis,ref)); v=_cross(axis,u)
        r=e["radius"]
        def ring(point,radius):
            return [[point[i]+radius*(u[i]*su+v[i]*sv) for i in range(3)] for su,sv in ((1,1),(-1,1),(-1,-1),(1,-1))]
        if shape=="arrow":
            dist=math.dist(p0,p1)
            head=min(dist*.45,r*7)
            base=[p1[i]-axis[i]*head for i in range(3)]
            hr=r*2.4
        else:
            base=p1;hr=r
        a=ring(p0,r); b=ring(base,hr if shape=="arrow" else r)
        faces=[]
        shades=[.95,.82,.68,.78]
        for j in range(4):
            k=(j+1)%4
            faces.append((_shade(color,shades[j]),[a[j],a[k],b[k],b[j]]))
        faces.append((_shade(color,.55),list(reversed(a))))
        if shape=="arrow":
            apex=[p1[i] for i in range(3)]
            hb=ring(base,hr)
            for j in range(4):
                k=(j+1)%4
                faces.append((_shade(color,.92+.06*j),[hb[j],hb[k],apex]))
            faces.append((_shade(color,.6),list(reversed(hb))))
        else:
            faces.append((_shade(color,.6),b))
        return faces
    n=20
    def ring(radius,z):
        return [(radius*math.cos(math.tau*j/n),radius*math.sin(math.tau*j/n),z) for j in range(n)]
    h=e["height"]
    if shape=="cylinder":
        r=e["radius"]; bot=ring(r,0); top=ring(r,h); faces=[]
        for j in range(n):
            k=(j+1)%n
            faces.append((_shade(color,.76+.12*abs(math.cos(math.tau*(j+.5)/n))),[bot[j],bot[k],top[k],top[j]]))
        faces.append((_shade(color,1.0),list(top)))
        faces.append((_shade(color,.55),list(reversed(bot))))
        return faces
    if shape=="cone":
        r=e["radius"]; bot=ring(r,0); apex=[0,0,h]; faces=[]
        for j in range(n):
            k=(j+1)%n
            faces.append((_shade(color,.80+.12*abs(math.cos(math.tau*(j+.5)/n))),[bot[j],bot[k],apex]))
        faces.append((_shade(color,.55),list(reversed(bot))))
        return faces
    r=e["radius"]; ri=e["inner"]; ob=ring(r,0); ot=ring(r,h); ib=ring(ri,0); it=ring(ri,h); faces=[]
    for j in range(n):
        k=(j+1)%n
        faces.append((_shade(color,.76+.12*abs(math.cos(math.tau*(j+.5)/n))),[ob[j],ob[k],ot[k],ot[j]]))
        faces.append((_shade(color,.50),[ib[k],ib[j],it[j],it[k]]))
        faces.append((_shade(color,1.0),[ot[j],ot[k],it[k],it[j]]))
        faces.append((_shade(color,.55),[ib[j],ib[k],ob[k],ob[j]]))
    return faces


def mesh(faces,material):
    data = p.GeomVertexData("mesh",p.GeomVertexFormat.getV3c4(),p.Geom.UHStatic)
    vertex = p.GeomVertexWriter(data,"vertex")
    color = p.GeomVertexWriter(data,"color")
    tri = p.GeomTriangles(p.Geom.UHStatic)
    base = 0
    for rgb, points in faces:
        r,g,b = recolor([v/255 for v in rgb],material)
        require(len(points)>=3,"Cara incompleta")
        for xyz in points:
            vertex.addData3(*xyz)
            color.addData4(r,g,b,1)
        for j in range(2,len(points)):
            tri.addVertices(base,base+j-1,base+j)
        base += len(points)
    if isinstance(material,dict) and "tile" in material:
        from .materials import project_tile
        project_tile(data,material["tile"],p)
    geo = p.Geom(data)
    geo.addPrimitive(tri)
    node = p.GeomNode("part")
    node.addGeom(geo)
    return node


class Renderer:
    def __init__(self, scene, width, height, window=False):
        self.scene = scene
        self.size = width,height
        p.loadPrcFileData("",f"load-display p3tinydisplay\nwin-size {width} {height}\naudio-library-name null\nsync-video false\nmodel-cache-dir\n")
        self.app = b = ShowBase(windowType="none")
        sel = p.GraphicsPipeSelection.getGlobalPtr()
        b.pipe = sel.makeModulePipe("p3tinydisplay")
        if not window:
            b.pipe = sel.makePipe("TinyOffscreenGraphicsPipe")
        b.openDefaultWindow(type="onscreen" if window else "offscreen")
        require(b.win and str(b.win.getGsg().getType())=="TinyGraphicsStateGuardian","TinyDisplay no disponible")
        b.disableMouse()
        b.camLens.setNearFar(.35,1200)
        b.camLens.setAspectRatio(width/height)
        b.render.setTwoSided(True)
        if not window:
            self.tex = p.Texture()
            b.win.addRenderTexture(self.tex,p.GraphicsOutput.RTMCopyRam,p.GraphicsOutput.RTPColor)
        geometry = read(scene.root/"geometry.json.gz") if "geometry.json.gz" in scene.files else {}
        from .atmosphere import Atmosphere
        self.atmosphere=Atmosphere(b)
        self.weather = Weather(b)
        from .particle_draw import ParticleDraw
        self.particle_draw=ParticleDraw(b)
        self.objects = {}
        self.decorations = {}
        self.animations = {}
        self.pose_cache = {}
        # El orden por estado de Panda puede variar entre procesos en superficies coplanares.
        bins=p.CullBinManager.getGlobalPtr()
        if bins.findBin("cine-solid")<0:
            bins.addBin("cine-solid",p.CullBinManager.BTFixed,19)
        self.draw_order={key:j for j,key in enumerate(scene.items)}
        self.variants={}
        models = {}
        textures = {}
        for i,e in scene.items.items():
            root = b.render.attachNewNode(i)
            track=scene.plan["changes"].get(i,{}).get("material",e.get("material","original"))
            materials=sorted({v for _,v in track["keys"]}) if isinstance(track,dict) else [track]
            if i in scene.behaviors.materials:
                materials=sorted(set(materials)|scene.behaviors.materials[i])
            variants={}
            rigs=[]
            clips=scene.entity_clips.get(i,{})
            for name in materials:
                material=scene.materials.get(name,name)
                branch=root if len(materials)==1 else root.attachNewNode(name)
                if isinstance(material,dict) and "tile" in material:
                    from .materials import make_tile
                    if name not in textures:
                        textures[name]=make_tile(material["tile"],p)
                    branch.setTexture(textures[name],100)
                if "glb" in e:
                    from .models import load, bind_animations
                    key=(e["glb"],name)
                    if key not in models:
                        models[key]=load(scene.models[key[0]],material,animations=bool(clips))
                    pivot=branch.attachNewNode("pivot")
                    pivot.setPos(*(-v for v in e["pivot"]))
                    if clips:
                        instance=models[key].copyTo(pivot)
                        rigs.extend(bind_animations(instance))
                    else:
                        models[key].instanceTo(pivot)
                    variants[name]=(branch,[])
                else:
                    groups=[primitive_faces(e)] if "shape" in e else ([box_faces(e)] if "box" in e else geometry[scene.assets[i]])
                    require(len(groups)==1+len(e.get("joints",[])),f"Partes incompatibles en {i}")
                    parts=[self.build_part(i,e,branch,faces,material) for faces in groups]
                    for node,xyz in zip(parts[1:],e.get("joints",[])):
                        node.setPos(*xyz)
                    variants[name]=(branch,parts[1:])
            if len(materials)>1:
                self.variants[i]=variants
            if clips:
                require(rigs,f"{i}: el GLB declara animaciones pero no se pudieron enlazar")
                self.animations[i]=(clips,rigs)
            self.objects[i]=root,variants[name][1]

    def build_part(self,key,entity,root,faces,material):
        fx=self.scene.effects
        if not fx.lights and key not in fx.ground:
            return root.attachNewNode(mesh(faces,material))
        plain,groups=[],{}
        ground=fx.ground.get(key)
        for j,(color,points) in enumerate(faces):
            rule=fx.lights.get((entity["kind"],tuple(color)))
            if ground and tuple(color) in ground[0]:
                group=("ground",tuple(color))
            elif rule and unit(rule[2],f"{key}/{j}")<rule[1]:
                group=("light",tuple(color))
            else:
                plain.append((color,points))
                continue
            groups.setdefault(group,[]).append((color,points))
        part=root.attachNewNode("part")
        if plain:
            part.attachNewNode(mesh(plain,material))
        for (role,color),subset in groups.items():
            node=part.attachNewNode(mesh(subset,material))
            emit=None
            if role=="ground":
                _,step,start=ground
            else:
                emit,_,_,step,start=fx.lights[(entity["kind"],color)]
            self.decorations.setdefault(key,[]).append((node,step,start,[255*v for v in recolor([c/255 for c in color],material)],emit))
        return part

    def set_frame(self, frame, directed=True, state=None, masks=False, camera_shot=None, clamp_camera=False):
        scene,b = self.scene,self.app
        state = state if state is not None else scene.state(frame)
        env = scene.effects.environment(frame)
        b.setBackgroundColor(*([0,0,0] if masks else env["sky"]))
        from .controls import illumination, lamps
        lights={} if masks else lamps(scene,state,frame)
        for i,s in state.items():
            node, parts = self.objects[i]
            if not s["visible"]:
                node.hide()
                continue
            node.show()
            if masks or s["alpha"]>=1:
                node.setBin("cine-solid",self.draw_order[i])
            else:
                # Comparte el bin ordenado de atrás hacia delante con bruma y partículas.
                node.setBin("transparent",0)
            if i in self.variants:
                for name,(branch,joints) in self.variants[i].items():
                    if name==s["material"]:
                        branch.show()
                        parts=joints
                    else:
                        branch.hide()
            if "matrix" in s:
                entries=[x for col in zip(*s["matrix"]) for x in (*col,0)]
                node.setMat(p.Mat4(*entries,*s["pos"],1))
            else:
                if "parent" in scene.items[i]:
                    node.clearTransform()
                node.setPos(*s["pos"])
                node.setHpr(s["heading"],s["pitch"],s["roll"])
                if isinstance(s["scale"],list):
                    node.setScale(*s["scale"])
                else:
                    node.setScale(s["scale"])
            if not masks:
                light=illumination(env["rgb"],lights,scene.items[i],s)
                node.setColorScale(*(v*k for v,k in zip(s["tint"],light)),s["alpha"])
                if s["alpha"]<1:
                    node.setTransparency(p.TransparencyAttrib.MAlpha,100)
                    node.setDepthWrite(False,100)
                else:
                    node.clearTransparency()
                    node.clearDepthWrite()
            for child,step,start,color,emit in self.decorations.get(i,()):
                weight=amount(step,(frame-start)/scene.fps)
                if emit is None:
                    child.hide() if weight>.002 else child.show()
                elif not masks:
                    blend=weight*step.get("intensity",1)
                    child.setColorScaleOff()
                    child.setColor(*(mix(a*t*k,b,blend)/255 for a,t,k,b in zip(color,s["tint"],light,emit)),s["alpha"])
            if i in self.animations:
                meta,rigs=self.animations[i]
                clip=s.get("clip")
                clip_frame=s.get("clipFrame",0.0) if clip else 0.0
                signature=(clip,round(clip_frame,5))
                if self.pose_cache.get(i)!=signature:
                    apply_animations(rigs,clip if clip in meta else None,clip_frame)
                    self.pose_cache[i]=signature
            for part,roll in zip(parts,s["rolls"]):
                part.setR(roll)
        if directed:
            if camera_shot is None:
                pos,aim,fov = scene.camera(frame,state,self.size[0]/self.size[1])
                roll=scene.camera_roll(frame)
            else:
                pos,aim,fov = scene.camera_for_shot(camera_shot,frame,state,self.size[0]/self.size[1],clamp_camera)
                roll=scene.camera_roll_for_shot(camera_shot,frame)
            b.camera.setPos(*pos)
            b.camera.lookAt(*aim)
            b.camera.setR(roll)
            b.camLens.setFov(fov)
        if not masks:
            self.atmosphere.update(env)
            self.weather.update(env,frame/scene.fps)
            if scene.particles.emitters:
                rows,_=scene.particles.evaluate(frame,state,env)
                self.particle_draw.update(rows)

    def pixels(self, frame):
        self.set_frame(frame)
        self.app.graphicsEngine.renderFrame()
        return bytes(self.tex.getRamImageAs("RGB"))

    def view(self, frame):
        b = self.app
        self.set_frame(frame)
        held = set()
        for key in "w a s d q e arrow_left arrow_right arrow_up arrow_down".split():
            b.accept(key,held.add,[key])
            b.accept(key+"-up",held.discard,[key])
        playing = free = False
        tick = float(frame)

        def play():
            nonlocal playing
            playing = not playing

        def reset():
            nonlocal free
            free = False

        def step(n):
            nonlocal playing,tick
            playing = False
            tick = (int(tick)+n)%self.scene.frames

        def update(task):
            nonlocal free,tick
            dt = min(.15,p.ClockObject.getGlobalClock().getDt())
            if playing:
                tick = (tick + dt*self.scene.fps)%self.scene.frames
            if held:
                free = True
                cam = b.camera
                def axis(a,c):
                    return int(a in held)-int(c in held)
                cam.setH(cam.getH()+75*dt*axis("arrow_left","arrow_right"))
                cam.setP(max(-89,min(89,cam.getP()+60*dt*axis("arrow_up","arrow_down"))))
                cam.setPos(cam,axis("d","a")*10*dt,axis("w","s")*10*dt,0)
                cam.setZ(cam.getZ()+axis("e","q")*10*dt)
            self.set_frame(int(tick),not free)
            return task.cont
        b.accept("space",play)
        b.accept("escape",b.userExit)
        b.accept("r",reset)
        b.accept(",",step,[-1])
        b.accept(".",step,[1])
        b.taskMgr.add(update,"timeline")
        b.run()


def _crossfade_cache(renderer,scene,raw_size,workdir):
    """Renderiza y mezcla con FFmpeg los cuadros de ventanas crossfade."""
    from . import presentation
    windows=presentation.crossfade_windows(scene)
    blended={}
    if not windows:
        return blended
    W,H=raw_size
    for window in windows:
        cut=window["cut"]; half=window["half"]; prev=window["prev"]; nxt=window["next"]
        start=cut-half; count=2*half
        base_path=Path(workdir)/f"xf-base-{cut}.raw"
        alt_path=Path(workdir)/f"xf-alt-{cut}.raw"
        with open(base_path,"wb") as fb, open(alt_path,"wb") as fa:
            for frame in range(start,start+count):
                for shot_index,handle in ((prev,fb),(nxt,fa)):
                    renderer.set_frame(frame,camera_shot=shot_index,clamp_camera=True)
                    renderer.app.graphicsEngine.renderFrame()
                    handle.write(bytes(renderer.tex.getRamImageAs("RGB")))
        denom=count-1
        expr=f"A*(1-(N-1)/{denom})+B*((N-1)/{denom})"
        cmd=[tools.executable("ffmpeg"),"-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-framerate",str(scene.fps),
             "-i",str(base_path),"-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-framerate",str(scene.fps),
             "-i",str(alt_path),"-filter_complex",f"[0:v][1:v]blend=all_expr='{expr}'",
             "-f","rawvideo","-pix_fmt","rgb24","pipe:1"]
        run=sp.run(cmd,cwd=workdir,stdout=sp.PIPE,stderr=sp.PIPE)
        require(run.returncode==0,"Falló FFmpeg al mezclar crossfade: "+run.stderr.decode(errors="replace")[:250])
        chunk=W*H*3
        require(len(run.stdout)==chunk*count,"Crossfade incompleto")
        for k in range(count):
            blended[start+k]=run.stdout[k*chunk:(k+1)*chunk]
        base_path.unlink(missing_ok=True);alt_path.unlink(missing_ok=True)
    return blended


def _prepare_ass(scene,size,subtitles,workdir):
    from . import narration, presentation
    has_overlays=bool(scene.plan.get("overlays"))
    use_subs=subtitles or has_overlays
    if use_subs:
        base=narration.captions(scene,True,size) if subtitles else None
        extra=presentation.overlay_ass(scene,size) if has_overlays else None
        text=presentation.merge_ass(base,extra) if base and extra else (base or extra)
        if text:
            (workdir/"captions.ass").write_text(text,encoding="utf8")
    return bool(use_subs)


def _probe_stream(path):
    return json.loads(sp.check_output([tools.executable("ffprobe"),"-v","error","-select_streams","v:0","-count_frames",
        "-show_entries","stream=width,height,nb_read_frames,r_frame_rate,duration","-of","json",str(path)]))["streams"][0]


def _valid_segment(path,count,size):
    if not path.is_file():
        return False
    try:
        stream=_probe_stream(path)
        return int(stream["nb_read_frames"])==count and (int(stream["width"]),int(stream["height"]))==size
    except Exception:
        return False


def _shot_signature(scene,index,size,ss):
    from hashlib import sha256
    plan=scene.plan
    shot=scene.shots[index]
    start=shot["start"]
    end=scene.shots[index+1]["start"] if index+1<len(scene.shots) else scene.frames
    transitions={k:v for k,v in (plan.get("transitions") or {}).items() if int(k) in (index,index+1)}
    global_plan={k:v for k,v in plan.items()
                 if k not in ("shots","overlays","transitions","audio","script","brief")}
    payload=dict(v=2,base=scene.hash,fps=scene.fps,index=index,start=start,end=end,shot=shot,
                 plan=global_plan,transitions=transitions,size=list(size),ss=ss)
    return sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf8")).hexdigest()


def _export_cached(scene,out,size,ss,voice,subtitles,renderer,ready,start):
    from . import presentation, audio as audio_mod
    w,h=size
    base_dir=Path(scene.directory) if scene.directory else out.parent
    cache_dir=base_dir/".cache"/"render"/scene.hash[:12]
    cache_dir.mkdir(parents=True,exist_ok=True)
    jobs=[]
    for index in range(len(scene.shots)):
        a=scene.shots[index]["start"]
        b=scene.shots[index+1]["start"] if index+1<len(scene.shots) else scene.frames
        signature=_shot_signature(scene,index,size,ss)
        path=cache_dir/f"shot-{index:03d}-{signature[:20]}.mp4"
        jobs.append((index,a,b,path))
    used=sum(1 for _,start_frame,end_frame,path in jobs if _valid_segment(path,end_frame-start_frame,size))
    rendered=0
    for index,a,b,path in jobs:
        if _valid_segment(path,b-a,size):
            continue
        fd,tmp_name=tempfile.mkstemp(prefix=f".shot-{index:03d}-",suffix=".mp4",dir=cache_dir)
        os.close(fd)
        tmp=Path(tmp_name)
        cmd=[tools.executable("ffmpeg"),"-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{w*ss}x{h*ss}",
             "-framerate",str(scene.fps),"-i","pipe:0","-vf",f"vflip,scale={w}:{h}:flags=lanczos,setsar=1,format=yuv420p",
             "-filter_threads","1","-c:v","libx264","-threads","1","-crf","17","-preset","veryfast","-an","-pix_fmt","yuv420p",str(tmp)]
        with sp.Popen(cmd,stdin=sp.PIPE) as enc:
            for i in range(a,b):
                data=renderer.pixels(i)
                if scene.plan.get("transitions"):
                    data=presentation.apply_transition(scene,i,data,(w*ss,h*ss))
                enc.stdin.write(data)
            enc.stdin.close()
            require(enc.wait()==0,"Falló FFmpeg al renderizar un segmento")
        require(_valid_segment(tmp,b-a,size),"Segmento renderizado incompleto")
        os.replace(tmp,path)
        rendered+=1
        # Conservar como máximo las tres cachés más recientes por plano.
        siblings=sorted(cache_dir.glob(f"shot-{index:03d}-*.mp4"),key=lambda q:q.stat().st_mtime,reverse=True)
        for old in siblings[3:]:
            try:
                old.unlink()
            except OSError:
                pass
    concat=out.parent/"concat.txt"
    def quote(path):
        return "'"+path.resolve().as_posix().replace("'","'\\''")+"'"
    concat.write_text("".join(f"file {quote(path)}\n" for _,_,_,path in jobs),encoding="utf8")
    use_subs=_prepare_ass(scene,size,subtitles,out.parent)
    audio_spec=scene.plan.get("audio") or {}
    has_plan_audio=bool(audio_spec.get("music") or audio_spec.get("sfx"))
    use_audio=voice or has_plan_audio
    mix_report=audio_mod.mix(scene,out.parent,voice) if use_audio else None
    cmd=[tools.executable("ffmpeg"),"-v","error","-y","-f","concat","-safe","0","-i","concat.txt"]
    if use_audio:
        cmd.extend(["-i","mixed.wav"])
    if use_subs:
        cmd.extend(["-vf","ass=captions.ass"])
    cmd.extend(["-c:v","libx264","-threads","1","-crf","17","-preset","veryfast","-pix_fmt","yuv420p","-movflags","+faststart"])
    if use_audio:
        cmd.extend(["-c:a","aac","-b:a","96k"])
    cmd.extend(["-t",f"{scene.frames/scene.fps:.6f}",str(out.resolve())])
    result=sp.run(cmd,cwd=out.parent,stdout=sp.PIPE,stderr=sp.PIPE)
    require(result.returncode==0,"Falló FFmpeg al ensamblar la caché: "+result.stderr.decode(errors="replace")[:300])
    done=time.perf_counter()
    stream=_probe_stream(out)
    require(int(stream["nb_read_frames"])==scene.frames and (stream["width"],stream["height"])==size,"MP4 incompleto")
    info=dict(output=str(out),stream=stream,**scene.particles.metrics(),loadSeconds=round(ready-start,3),
              renderEncodeSeconds=round(done-ready,3),totalSeconds=round(time.perf_counter()-start,3),
              cache=dict(used=used,rendered=rendered,segments=len(jobs),dir=str(cache_dir)))
    if mix_report is not None:
        info["audio"]=mix_report
    renderer.app.destroy()
    return info


def export(scene, out, size, frame=None, ss=1, voice=False, subtitles=False, reuse=False, resume=False):
    start = time.perf_counter()
    w,h = size
    scene.particles.peak=scene.particles.max_dropped=0
    renderer = Renderer(scene,w*ss,h*ss)
    ready = time.perf_counter()
    if frame is not None:
        renderer.pixels(frame)
        img = p.PNMImage()
        require(renderer.tex.store(img),"No se obtuvo imagen")
        require(img.write(p.Filename.fromOsSpecific(str(out))),"No se pudo guardar PNG")
        renderer.app.destroy()
        return dict(frame=frame,output=str(out),**scene.particles.metrics(),seconds=round(time.perf_counter()-start,3))
    from . import presentation, audio as audio_mod
    if (reuse or resume) and not presentation.crossfade_windows(scene):
        return _export_cached(scene,out,size,ss,voice,subtitles,renderer,ready,start)
    use_subs=_prepare_ass(scene,size,subtitles,out.parent)
    audio_spec=scene.plan.get("audio") or {}
    has_plan_audio=bool(audio_spec.get("music") or audio_spec.get("sfx"))
    use_audio=voice or has_plan_audio
    mix_report=audio_mod.mix(scene,out.parent,voice) if use_audio else None
    cmd = [tools.executable("ffmpeg"),"-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{w*ss}x{h*ss}",
           "-framerate",str(scene.fps),"-i","pipe:0","-vf",f"vflip,scale={w}:{h}:flags=lanczos,setsar=1,format=yuv420p","-filter_threads","1",
           "-c:v","libx264","-threads","1","-crf","17","-preset","veryfast","-movflags","+faststart",str(out)]
    if use_subs:
        cmd[cmd.index("-vf")+1]+=",ass=captions.ass"
    if use_audio:
        idx=cmd.index("-vf")
        cmd[idx:idx]=["-i","mixed.wav","-c:a","aac","-b:a","96k"]
    if use_subs or use_audio:
        cmd[-1]=str(out.resolve())
    crossfade=_crossfade_cache(renderer,scene,(w*ss,h*ss),out.parent) if presentation.crossfade_windows(scene) else {}
    with sp.Popen(cmd,stdin=sp.PIPE,cwd=out.parent if use_subs or use_audio else None) as enc:
        for i in range(scene.frames):
            if i in crossfade:
                data=crossfade[i]
            else:
                data=renderer.pixels(i)
                if scene.plan.get("transitions"):
                    data=presentation.apply_transition(scene,i,data,(w*ss,h*ss))
            enc.stdin.write(data)
        enc.stdin.close()
        require(enc.wait()==0,"Falló FFmpeg")
    done = time.perf_counter()
    stream = _probe_stream(out)
    require(int(stream["nb_read_frames"])==scene.frames and (stream["width"],stream["height"])==size,"MP4 incompleto")
    result=dict(output=str(out),stream=stream,**scene.particles.metrics(),loadSeconds=round(ready-start,3),
                renderEncodeSeconds=round(done-ready,3),totalSeconds=round(time.perf_counter()-start,3))
    if mix_report is not None:
        result["audio"]=mix_report
    renderer.app.destroy()
    return result
