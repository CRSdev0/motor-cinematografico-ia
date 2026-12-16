"""Contrato 1. Lectura y evaluación sin importar Panda3D."""
from pathlib import Path
from hashlib import sha256
import gzip
import json
import math
import re
from .spatial import rotate, rotation, compose, orient, axes, linear


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    if path.suffix == ".gz":
        with gzip.open(path) as f:
            raw = f.read(64 * 1024 * 1024 + 1)
        require(len(raw) <= 64 * 1024 * 1024, f"Recurso excesivo: {path.name}")
        return json.loads(raw)
    return json.loads(path.read_text(encoding="utf-8-sig"))


def number(v):
    return type(v) in (float, int) and math.isfinite(v) and abs(v) <= 1e6


def vec(v, name="vector"):
    require(isinstance(v, list) and len(v) == 3 and all(map(number, v)), f"{name}: se esperan tres números")
    return v


def colour(v):
    require(all(0 <= x <= 1 for x in vec(v)), "RGB fuera de 0..1")


EASING = {"linear":lambda t:t, "in":lambda t:t*t, "out":lambda t:1-(1-t)**2,
          "smooth":lambda t:t*t*(3-2*t), "step":lambda t:0}
MATERIALS = {"original":None,"gold":(1,.73,.18),"ice":(.53,.87,1),
             "lava":(1,.27,.04),"stone":(.71,.72,.75),"rust":(.86,.38,.19)}


def recolor(rgb,material):
    if isinstance(material,dict):
        from .materials import shade
        return shade(rgb,material)
    palette=MATERIALS[material]
    if not palette:
        return rgb
    luminance=sum(x*y for x,y in zip(rgb,(.213,.715,.072)))
    return [min(1,c*(.14+1.13*luminance)) for c in palette]


PRIMITIVES=("cylinder","cone","tube","plane","line","arrow")


def primitive_definition(info):
    """Valida una primitiva de diagrama y devuelve sus límites locales."""
    shape=info.get("shape")
    require(shape in PRIMITIVES,f"Forma desconocida: {shape}. Usa {', '.join(PRIMITIVES)}")
    allowed={"kind","pos","color","shape"}|{
        "cylinder":{"radius","height"},"cone":{"radius","height"},"tube":{"radius","inner","height"},
        "plane":{"width","depth"},"line":{"points","radius"},"arrow":{"points","radius"}}[shape]
    if shape in ("line","arrow") and "radius" not in info:
        info["radius"]=.03
    require(set(info)==allowed,f"{shape}: campos admitidos {sorted(allowed)}")
    colour(info["color"])
    if shape in ("cylinder","cone","tube"):
        r,h=info.get("radius"),info.get("height")
        require(number(r) and r>0 and number(h) and h>0,"radio y altura deben ser positivos")
        if shape=="tube":
            inner=info.get("inner")
            require(number(inner) and 0<inner<r,"tube requiere inner positivo menor que radius")
        return [-r,-r,0],[r,r,h]
    if shape=="plane":
        w,d=info.get("width"),info.get("depth")
        require(number(w) and w>0 and number(d) and d>0,"plane requiere width y depth positivos")
        return [-w/2,-d/2,0],[w/2,d/2,0]
    points=info.get("points")
    require(isinstance(points,list) and len(points)==2,f"{shape} requiere points con dos vectores XYZ")
    a,b=vec(points[0],"points[0]"),vec(points[1],"points[1]")
    require(math.dist(a,b)>1e-6,f"{shape} requiere puntos distintos")
    r=info.get("radius",.03)
    require(number(r) and r>0,"radius debe ser positivo")
    pad=r*(2.4 if shape=="arrow" else 1.0)
    return [min(x,y)-pad for x,y in zip(a,b)],[max(x,y)+pad for x,y in zip(a,b)]


def mix(a, b, t):
    if isinstance(a,str):
        return a
    if isinstance(a,list)!=isinstance(b,list):
        a,b=axes(a),axes(b)
    if isinstance(a, list):
        return [mix(x, y, t) for x, y in zip(a, b)]
    if isinstance(a, bool):
        return a
    return a + (b-a)*t


def value(track, frame):
    if not isinstance(track, dict):
        return track
    keys = track["keys"]
    mode=track.get("loop","once")
    a,b=keys[0][0],keys[-1][0]
    if mode!="once" and frame>b and b>a:
        phase=(frame-a)%((b-a)*(2 if mode=="pingpong" else 1))
        frame=a+phase if phase<=b-a else b-(phase-(b-a))
    if frame <= keys[0][0]:
        return keys[0][1]
    for index,((start,a),(end,b)) in enumerate(zip(keys,keys[1:])):
        if frame < end:
            ease=track.get("ease","linear")
            return mix(a,b,EASING[ease[index] if isinstance(ease,list) else ease]((frame-start)/(end-start)))
    return keys[-1][1]


def validate_track(field, track, custom=()):
    if isinstance(track, dict):
        require(set(track)<={"keys","ease","loop"} and track.get("keys"), f"Curva inválida en {field}")
        require(track.get("loop","once") in ("once","repeat","pingpong"),"Usa loop once, repeat o pingpong")
        ease=track.get("ease","linear")
        if isinstance(ease,list):
            require(len(ease)==len(track["keys"])-1 and all(x in EASING for x in ease),"Indica una curva por tramo")
        else:
            require(ease in EASING,"Usa ease linear, in, out, smooth o step")
        keys = track["keys"]
    else:
        keys = [[0, track]]
    last = -1
    for f, v in keys:
        require(type(f) is int and f > last, "Fotogramas duplicados o desordenados")
        last = f
        if field in ("offset", "pos"):
            vec(v, field)
        elif field in ("sky", "tint"):
            colour(v)
        elif field == "scale" and isinstance(v,list):
            require(min(vec(v,"scale"))>=0,"Escala por eje negativa")
        elif field == "sourceFrame":
            require(number(v) and v>=0,"sourceFrame debe ser positivo o cero")
        elif field == "alpha":
            require(number(v) and 0<=v<=1,"alpha debe estar entre 0 y 1")
        elif field == "material":
            require(isinstance(v,str) and (v in MATERIALS or v in custom),f"Material {v} desconocido. Consulta materials o usa material --name para crearlo")
        elif field in ("visible","emissive"):
            require(type(v) is bool, f"{field} debe ser booleano")
        elif field in ("scale", "heading", "pitch", "roll", "light"):
            require(number(v) and (field in ("heading","pitch","roll") or v >= 0), f"Valor inválido en {field}")
        elif field == "clip":
            require(isinstance(v,str) and 0<len(v)<=128,"clip debe ser un nombre de animación o rest")
        elif field == "clipFrame":
            require(number(v) and 0<=v<=1e6,"clipFrame debe ser positivo")
        elif field == "clipSpeed":
            require(number(v) and 0<=v<=1000,"clipSpeed debe estar entre 0 y 1000")
        elif field == "clipStart":
            require(number(v) and v>=0,"clipStart debe ser positivo")
        elif field == "clipLoop":
            require(v in ("once","repeat","pingpong"),"clipLoop usa once, repeat o pingpong")
        else:
            raise ValueError(f"Propiedad desconocida: {field}")


def transform(v, origin, heading, scale):
    a = math.radians(heading)
    x, y, z = v
    return [origin[0]+scale*(x*math.cos(a)-y*math.sin(a)),
            origin[1]+scale*(x*math.sin(a)+y*math.cos(a)), origin[2]+scale*z]


class Scene:
    def __init__(self, root, plan=None, directory=None, pending=None):
        self.directory = directory
        self.models = {}
        self.model_clips = {}
        self.entity_clips = {}
        self.root = Path(root).resolve()
        self.files = []
        digest = sha256()
        for name in ("world.json", "motion.json.gz", "geometry.json.gz"):
            path = self.root/name
            if name == "world.json" or path.exists():
                require(path.resolve().parent == self.root, "Recurso externo al mundo")
                self.files.append(name)
                digest.update(name.encode()+sha256(path.read_bytes()).digest())
        self.hash = digest.hexdigest()
        self.world = w = read(self.root/"world.json")
        require(w["format"] == 1 and w["units"] == "m" and w["up"] == "Z", "Formato esperado: 1, metros, Z arriba")
        if plan is None:
            plan = dict(format=1, profile="shorts", base=self.hash, frames=w["frames"], shots=w["shots"],
                        changes={}, create={}, environment={})
        require(plan["format"] == 1 and plan["base"] == self.hash, "Base diferente de la usada para esta producción")
        require(not set(plan)-{"format","base","frames","shots","changes","create","environment","events","profile","materials","lights","markers","emitters","particleBudget","rules","script","sets","brief","overlays","transitions","audio"}, "Campo de producción desconocido")
        self.sets=plan.get("sets",{})
        require(isinstance(self.sets,dict) and len(self.sets)<=64,"sets debe ser un objeto de hasta 64 conjuntos")
        for name,spec in self.sets.items():
            require(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*",name),f"Nombre de conjunto inválido: {name}")
            require(isinstance(spec,dict) and set(spec)<={"entities","environment"} and
                    isinstance(spec.get("entities"),dict) and 1<=len(spec["entities"])<=512,
                    f"{name}: usa entities (1 a 512 entidades) y environment opcional")
        self.profile=plan.get("profile","landscape")
        require(self.profile in ("landscape","shorts"),"Perfil desconocido")
        self.size=(720,1280) if self.profile=="shorts" else (1280,720)
        self.aspect="9:16" if self.profile=="shorts" else "16:9"
        self.plan = plan
        self.materials=plan.get("materials",{})
        require(isinstance(self.materials,dict),"materials debe asociar nombres a recetas")
        if self.materials:
            from .materials import validate
            for name,spec in self.materials.items():
                validate(name,spec)
        self.fps, self.frames = w["fps"], plan["frames"]
        require(type(self.fps) is int and 1 <= self.fps <= 120, "FPS inválidos")
        require(type(self.frames) is int and 1 <= self.frames <= 100000, "Duración inválida")
        self.motion = read(self.root/"motion.json.gz") if "motion.json.gz" in self.files else {}
        self.items = dict(w["entities"])
        self.assets = {i:i for i in self.items}
        self.entity_sets = {i:None for i in self.items}
        for i, info in plan["create"].items():
            require(i not in self.items, f"ID duplicado: {i}")
            options={k:info[k] for k in ("tags","parent","scale","alpha","emissive","material") if k in info}
            info={k:v for k,v in info.items() if k not in options}
            for field in options.keys()-{"tags","parent"}:
                require(not isinstance(options[field],dict),f"Anima {field} en changes")
                validate_track(field,options[field],self.materials)
            if "glb" in info:
                from .models import asset_path, inspect_file, clip_info
                require(set(info)=={"kind","glb","pivot","bounds","pos"},"Campos GLB inválidos")
                vec(info["pivot"])
                key = info["glb"]
                if key not in self.models:
                    path = (pending or {}).get(key) or asset_path(directory,key)
                    _,doc=inspect_file(path,key)
                    self.model_clips[key]=clip_info(doc)
                    self.models[key] = path
                self.items[i] = dict(info)
            elif "copy" in info:
                require(set(info) == {"copy","pos"}, f"{i}: usar copy y pos")
                src = info["copy"]
                self.items[i] = {k:v for k,v in w["entities"][src].items() if k not in ("parent","clip")}
                self.items[i]["pos"] = info["pos"]
                self.assets[i] = src
            else:
                require(set(info) == {"kind","pos","box","color"}, f"{i}: usar kind, pos, box y color")
                self.items[i] = dict(info)
                self.assets[i] = i
            self.items[i].update(options)
            self.entity_sets[i]=None
        for set_name, spec in self.sets.items():
            for i, raw in spec["entities"].items():
                require(i not in self.items, f"ID duplicado en el conjunto {set_name}: {i}")
                require(isinstance(raw,dict), f"{set_name}/{i}: definición inválida")
                options={k:raw[k] for k in ("tags","parent","scale","alpha","emissive","material") if k in raw}
                info={k:v for k,v in raw.items() if k not in options}
                for field in options.keys()-{"tags","parent"}:
                    require(not isinstance(options[field],dict),f"Anima {field} en changes")
                    validate_track(field,options[field],self.materials)
                if "glb" in info:
                    from .models import asset_path, inspect_file, clip_info
                    require(set(info)=={"kind","glb","pivot","bounds","pos"},"Campos GLB inválidos")
                    vec(info["pivot"])
                    key=info["glb"]
                    if key not in self.models:
                        path=(pending or {}).get(key) or asset_path(directory,key)
                        _,doc=inspect_file(path,key)
                        self.model_clips[key]=clip_info(doc)
                        self.models[key]=path
                    self.items[i]=dict(info)
                else:
                    require("copy" not in info,f"{set_name}/{i}: copy no se admite en conjuntos; declara una caja o importa un GLB")
                    if "shape" in info:
                        low,high=primitive_definition(info)
                        self.items[i]=dict(info)
                        self.items[i]["bounds"]=[low,high]
                        self.assets[i]=i
                    else:
                        require(set(info)=={"kind","pos","box","color"}, f"{set_name}/{i}: usar kind, pos, box, color, una primitiva shape o un GLB")
                        self.items[i]=dict(info)
                        self.assets[i]=i
                self.items[i].update(options)
                self.entity_sets[i]=set_name
        self.entity_clips={i:self.model_clips.get(e.get("glb"),{}) for i,e in self.items.items() if "glb" in e}
        self.order = []
        for i, e in self.items.items():
            require(re.fullmatch(r"[a-zA-Z0-9_.-]+",i), f"ID inválido: {i}")
            vec(e["pos"], i)
            require(isinstance(e.get("tags",[]),list) and all(isinstance(x,str) for x in e.get("tags",[])),f"tags de {i} debe ser una lista de texto")
            require(isinstance(e["kind"],str), f"Tipo inválido: {i}")
            if "box" in e:
                x,y,z = vec(e["box"])
                require(min(x,y,z)>0, "Dimensiones inválidas")
                colour(e["color"])
                e["bounds"] = [[-x/2,-y/2,0],[x/2,y/2,z]]
            low, high = e["bounds"]
            require(all(a<=b for a,b in zip(vec(low),vec(high))), f"Límites inválidos en {i}")
            chain = []
            while i not in self.order:
                require(i not in chain, "Ciclo de parentesco")
                chain.append(i)
                if "parent" not in self.items[i]:
                    break
                parent=self.items[i]["parent"]
                require(parent in self.items,f"Padre de {i} inexistente")
                require(self.entity_sets.get(parent)==self.entity_sets.get(i),f"Padre fuera del mismo conjunto: {i}")
                i = parent
            self.order.extend(reversed(chain))
        for i, samples in self.motion.items():
            require(len(samples)==w["frames"] and i in w["entities"],f"Clip inválido: {i}")
            for s in samples:
                require(len(s)==5+len(self.items[i].get("joints",[])) and type(s[4]) is bool
                        and all(map(number,s[:4]+s[5:])),f"Muestra inválida: {i}")
        for i, changes in plan["changes"].items():
            require(i in self.items, f"ID desconocido: {i}")
            for field, track in changes.items():
                require(field not in ("sky","light"), "Usa environment")
                validate_track(field,track,self.materials)
                if field=="sourceFrame":
                    require(i in self.motion,f"{i} no tiene clip nativo")
                    frames=track["keys"] if isinstance(track,dict) else [(0,track)]
                    require(all(v<len(self.motion[i]) for _,v in frames),f"sourceFrame excede el clip de {i}")
            if {"clip","clipFrame","clipSpeed","clipStart","clipLoop"} & changes.keys():
                clips=self.entity_clips.get(i,{})
                require(clips,f"{i} no tiene animaciones internas GLB")
                if "clip" in changes:
                    track=changes["clip"]
                    values=[v for _,v in (track["keys"] if isinstance(track,dict) else [(0,track)])]
                    require(all(v in ("rest","") or v in clips for v in values),
                            f"{i}: clip desconocido. Disponibles: {sorted(clips)}")
        colour(w["sky"])
        from .controls import validate, validate_fields, LENS
        validate(self)
        from . import narration, brief, presentation, audio
        brief.validate(self)
        presentation.validate(self)
        audio.validate(self)
        narration.validate(self)
        self.shots = plan["shots"]
        require(self.shots and self.shots[0]["start"] == 0, "Cámara inicial requerida en 0")
        last = -1
        for shot in self.shots:

            start = shot["start"]
            require(type(start) is int and last < start < self.frames, "Inicio de plano inválido")
            last = start
            require(number(shot["fov"]) and 5 <= shot["fov"] <= 150, "FOV fuera de 5..150")
            validate_fields(shot.get("lens",{}),LENS)
            set_name=shot.get("set")
            require(set_name is None or (isinstance(set_name,str) and set_name in self.sets),
                    f"Conjunto desconocido en plano: {set_name}")
            if "ensure" in shot:
                ensure=shot["ensure"]
                require(isinstance(ensure,list) and len(ensure)<=32 and len(set(ensure))==len(ensure) and
                        all(isinstance(e,str) and e in self.items for e in ensure),
                        "ensure debe ser una lista de ID existentes sin repetir")
                require(all(self.entity_sets.get(e)==set_name for e in ensure),
                        "ensure debe pertenecer al conjunto del plano")
            if "auto" in shot:
                from .director import validate_shot
                validate_shot(self,shot)
                continue
            require(not set(shot)-{"start","pos","target","endPos","endTarget","fov","lens","set","ensure"}, "Campo de cámara desconocido")
            vec(shot["pos"])
            if "endPos" in shot:
                vec(shot["endPos"])
            if isinstance(shot["target"], str):
                require(shot["target"] in self.items and "endTarget" not in shot, "Objetivo de seguimiento inválido")
                require(self.entity_sets.get(shot["target"])==set_name,
                        f"El objetivo {shot['target']} no pertenece al conjunto del plano")
            else:
                vec(shot["target"])
                if "endTarget" in shot:
                    vec(shot["endTarget"])

        from .events import validate_groups
        from .effects import Effects
        from .behaviors import Behaviors
        self.behaviors=Behaviors()
        self.effects=Effects(self,validate_groups(self))
        self.behaviors.compile(self)
        from .particles import Particles
        self.particles=Particles(self)

    def active_set(self, frame):
        """Conjunto aislado activo en el cuadro, o None para el mundo base."""
        n=max(k for k,s in enumerate(self.shots) if s["start"]<=frame)
        return self.shots[n].get("set")

    def environment_source(self, frame):
        """Pistas de ambiente del mundo base con posible sustitución del conjunto activo."""
        env=dict(self.plan["environment"])
        active=self.active_set(frame)
        if active is not None:
            env.update(self.sets[active].get("environment",{}))
        return env

    def state(self, frame, use_events=True, *, order=None):
        require(0 <= frame < self.frames, f"Cuadro fuera de 0..{self.frames-1}")
        result = {}
        for i in self.order if order is None else order:
            e = self.items[i]
            track = self.motion.get(i)
            patch = {k:value(v,frame) for k,v in self.plan["changes"].get(i,{}).items()}
            override={}
            if use_events and i in self.behaviors.targets:
                override=self.behaviors.values(("entity",i),frame)
                patch.update(override)
            if track:
                source=min(patch.get("sourceFrame",frame),len(track)-1)
                j=int(source)
                sample=track[j]
                if source>j:
                    other=track[j+1]
                    t=source-j
                    sample=mix(sample,other,t)
                    sample[3]=track[j][3]+t*((other[3]-track[j][3]+180)%360-180)
            else:
                sample=[*e["pos"],0,True]
            pos = [x+y for x,y in zip(patch.get("pos",sample[:3]),patch.get("offset",[0]*3))]
            h = patch.get("heading",sample[3])
            pitch = patch.get("pitch",0)
            roll = patch.get("roll",0)
            scale = patch.get("scale",e.get("scale",1))
            alpha = patch.get("alpha",e.get("alpha",1))
            emissive = patch.get("emissive",e.get("emissive","emissive" in e.get("tags",[])))
            material = patch.get("material",e.get("material","original"))
            if material in self.materials:
                spec=self.materials[material]
                if "alpha" not in override:
                    alpha*=spec.get("alpha",1)
                if "emissive" not in patch:
                    emissive=spec.get("emissive",emissive)
            matrix=None
            show = patch.get("visible",sample[4])
            tint = patch.get("tint",[1]*3)
            limbs=sample[5:]
            if use_events and i in self.effects.actors:
                pos,h,pitch,roll,show,limbs=self.effects.pose(i,frame,pos,h,pitch,roll,show,limbs)
            if override:
                pos=override.get("pos",pos)
                h=override.get("heading",h)
                pitch=override.get("pitch",pitch)
                roll=override.get("roll",roll)
                show=override.get("visible",show)
            if "parent" in e:
                p = result[e["parent"]]
                mat = orient(p)
                parent=linear(p)
                pos = [a+b for a,b in zip(p["pos"],rotate(parent,pos))]
                local=rotation(h,pitch,roll)
                h,pitch,roll = compose(mat,local)
                if isinstance(p["scale"],list) or isinstance(scale,list):
                    cols=[[v*s for v in rotate(parent,col)] for s,col in zip(axes(scale),zip(*local))]
                    scale=[math.hypot(*col) for col in cols]
                    matrix=list(zip(*cols))
                else:
                    scale *= p["scale"]
                alpha *= p["alpha"]
                show &= p["visible"]
                tint = [a*b for a,b in zip(tint,p["tint"])]
            clips=self.entity_clips.get(i)
            clip_name=None
            clip_frame=0.0
            clip_start=patch.get("clipStart",0) if clips else 0
            clip_speed=patch.get("clipSpeed",1.0) if clips else 1.0
            clip_loop=patch.get("clipLoop","once") if clips else "once"
            if clips:
                raw_clip=patch.get("clip","rest")
                if raw_clip not in ("rest",""):
                    meta=clips[raw_clip]
                    if "clipFrame" in patch:
                        raw=patch["clipFrame"]
                    else:
                        raw=max(0.0,frame-clip_start)*clip_speed*meta["fps"]/self.fps
                    span=max(1,meta["frames"]-1)
                    if clip_loop=="repeat":
                        raw=raw%span
                    elif clip_loop=="pingpong":
                        phase=raw%(2*span)
                        raw=phase if phase<=span else 2*span-phase
                    else:
                        raw=min(max(0.0,raw),span)
                    clip_name=raw_clip
                    clip_frame=float(raw)
            lo, hi = e["bounds"]
            s=result[i]=dict(pos=pos,heading=h,pitch=pitch,roll=roll,scale=scale,tint=tint,
                             visible=show and alpha>0 and min(axes(scale))>0,rolls=limbs,
                             alpha=alpha,emissive=emissive,material=material)
            if clips:
                s.update(clip=clip_name,clipFrame=clip_frame,clipStart=clip_start,clipSpeed=clip_speed,clipLoop=clip_loop)
            if track:
                s["sourceFrame"]=source
            if matrix is not None:
                s["matrix"]=matrix
            if isinstance(scale,list):
                mat,factor=linear(s),1
            else:
                mat,factor=orient(s),scale
            s["center"]=[a+b*factor for a,b in zip(pos,rotate(mat,mix(lo,hi,.5)))]
            s["height"]=sum(abs(u)*(v-w) for u,v,w in zip(mat[2],hi,lo))*factor
        active=self.active_set(frame)
        for i,s in result.items():
            if self.entity_sets.get(i)!=active:
                s["visible"]=False
        return result

    def camera(self, frame, state, aspect=None):
        if aspect is None:
            aspect=self.size[0]/self.size[1]
        n = max(k for k,s in enumerate(self.shots) if s["start"]<=frame)
        s = self.shots[n]
        end = self.shots[n+1]["start"] if n+1<len(self.shots) else self.frames
        t = (frame-s["start"])/(end-s["start"])
        if "auto" in s:
            from .director import directed
            pos,aim,_=directed(self,s,state,(frame-s["start"])/max(1,end-s["start"]-1),aspect)
        else:
            pos=mix(s["pos"],s.get("endPos",s["pos"]),t)
            target=s["target"]
            aim=state[target]["center"] if isinstance(target,str) else mix(target,s.get("endTarget",target),t)
        lens={k:value(v,frame) for k,v in s.get("lens",{}).items()}
        pos=lens.get("pos",pos)
        aim=lens.get("aim",aim)
        pos=[x+y for x,y in zip(pos,lens.get("offset",[0]*3))]
        aim=[x+y for x,y in zip(aim,lens.get("aimOffset",[0]*3))]
        if lens.get("shake"):
            from .effects import unit
            pos=[x+lens["shake"]*(2*unit(frame,j)-1) for j,x in enumerate(pos)]
        fov=lens.get("fov",s["fov"])
        if "zoom" in lens:
            fov=math.degrees(2*math.atan(math.tan(math.radians(fov/2))/lens["zoom"]))
            require(1<=fov<=170,"Zoom extremo. Ajusta fov o zoom")
        require(math.dist(pos,aim)>1e-5,f"Camara coincide con objetivo en cuadro {frame}")
        return pos,aim,fov

    def camera_roll(self,frame):
        s=next(shot for shot in reversed(self.shots) if shot["start"]<=frame)
        return value(s.get("lens",{}).get("roll",0),frame)

    def camera_for_shot(self,index,frame,state,aspect=None,clamp=False):
        """Cámara de un plano concreto en un cuadro, opcionalmente con su tiempo limitado a 0..1."""
        if aspect is None:
            aspect=self.size[0]/self.size[1]
        n=index
        s=self.shots[n]
        end=self.shots[n+1]["start"] if n+1<len(self.shots) else self.frames
        t=(frame-s["start"])/max(1,end-s["start"])
        t=max(0.0,min(1.0,t)) if clamp else t
        if "auto" in s:
            from .director import directed
            pos,aim,_=directed(self,s,state,t if clamp else (frame-s["start"])/max(1,end-s["start"]-1),aspect)
        else:
            pos=mix(s["pos"],s.get("endPos",s["pos"]),t)
            target=s["target"]
            aim=state[target]["center"] if isinstance(target,str) else mix(target,s.get("endTarget",target),t)
        lens={k:value(v,frame) for k,v in s.get("lens",{}).items()}
        pos=lens.get("pos",pos)
        aim=lens.get("aim",aim)
        pos=[x+y for x,y in zip(pos,lens.get("offset",[0]*3))]
        aim=[x+y for x,y in zip(aim,lens.get("aimOffset",[0]*3))]
        if lens.get("shake"):
            from .effects import unit
            pos=[x+lens["shake"]*(2*unit(frame,j)-1) for j,x in enumerate(pos)]
        fov=lens.get("fov",s["fov"])
        if "zoom" in lens:
            fov=math.degrees(2*math.atan(math.tan(math.radians(fov/2))/lens["zoom"]))
            require(1<=fov<=170,"Zoom extremo. Ajusta fov o zoom")
        require(math.dist(pos,aim)>1e-5,f"Camara coincide con objetivo en cuadro {frame}")
        return pos,aim,fov

    def camera_roll_for_shot(self,index,frame):
        return value(self.shots[index].get("lens",{}).get("roll",0),frame)
