"""Cámaras relativas y búsqueda de poses sobre superficies rectangulares."""
from collections import Counter
import math
from .scene import number, require, read
from .spatial import axes, aabb, corners, dot, rotate, rotation
from .quality import intersects

# Elevación, ocupación máxima, arco horizontal en grados.
STYLES = {"wide":(18,.46,0), "follow":(10,.76,0), "orbit":(14,.72,80),
          "dolly":(9,.83,0), "high":(58,.70,0), "low":(-9,.72,0),
          "close":(5,1.22,0)}


def validate_shot(scene, shot):
    require(set(shot)-{"lens","include","set","ensure"}=={"start","target","fov","auto"} and shot["target"] in scene.items,"Objetivo o campos de cámara inválidos")
    scope=shot.get("set")
    require(scene.entity_sets.get(shot["target"])==scope,f"El objetivo {shot['target']} no pertenece al conjunto del plano")
    require(isinstance(shot.get("include",[]),list) and all(i in scene.items for i in shot.get("include",[])),"Grupo de camara invalido")
    require(all(scene.entity_sets.get(i)==scope for i in shot.get("include",[])),"El grupo de cámara mezcla conjuntos")
    ensure=shot.get("ensure",[])
    require(isinstance(ensure,list) and all(isinstance(e,str) and e in scene.items for e in ensure) and
            len(set(ensure))==len(ensure),"Grupo ensure inválido")
    require(all(scene.entity_sets.get(i)==scope for i in ensure),"ensure mezcla conjuntos")
    cfg = shot["auto"]
    require(cfg["style"] in STYLES and set(cfg)=={"style","angle","elevation","fill","arc"},"Estilo o campos de cámara inválidos")
    require(all(number(cfg[k]) for k in ("angle","elevation","fill","arc")) and
            -85 <= cfg["elevation"] <= 85 and .05 <= cfg["fill"] <= 3,"Elevación ±85, ocupación 0.05..3")


def directed(scene, shot, state, t, aspect):
    cfg = shot["auto"]
    item = shot["target"]
    s = state[item]
    target = s["center"]
    points=corners(s,scene.items[item]["bounds"])
    if shot.get("include"):
        for key in shot["include"]:
            points.extend(corners(state[key],scene.items[key]["bounds"]))
        target=[(min(axis)+max(axis))/2 for axis in zip(*points)]
    angle = math.radians(cfg["angle"]+t*cfg["arc"])
    tilt = math.radians(cfg["elevation"])
    sn,cs = math.sin(angle), math.cos(angle)
    st,ct = math.sin(tilt), math.cos(tilt)
    back = [sn*ct,-cs*ct,st]
    right = [cs,sn,0]
    up = [-sn*st,cs*st,ct]
    tan = math.tan(math.radians(shot["fov"]/2))*cfg["fill"]
    # Cada vértice debe quedar por delante del plano cercano y dentro del margen.
    distance = .45
    for corner in points:
        v = [x-y for x,y in zip(corner,target)]
        distance = max(distance, dot(v,back)+max(.41,abs(dot(v,right))/tan,abs(dot(v,up))*aspect/tan))
    if cfg["style"]=="dolly":
        distance *= 1+.9*(1-t)
    return [a+distance*b for a,b in zip(target,back)],target,shot["fov"]


def suggest(scene, shot, kinds, aspect, fixed):
    start = shot["start"]
    end = next((s["start"] for s in scene.shots if s["start"]>start),scene.frames)
    scope=shot.get("set")
    obstacles = [i for i,e in scene.items.items() if i!=shot["target"] and i not in shot.get("include",[])
                 and scene.entity_sets.get(i)==scope and e["kind"] in kinds]
    count = min(240,end-start)
    frames = sorted({round(start+(end-start-1)*n/max(1,count-1)) for n in range(count)})
    samples = [(scene.state(f),(f-start)/max(1,end-start-1)) for f in frames]
    best = None
    for angle in ([shot["auto"]["angle"]] if fixed else [0,45,-45,90,-90,135,-135,180]):
        shot["auto"]["angle"] = angle
        hits = 0
        for state,t in samples:
            eye,aim,_ = directed(scene,shot,state,t,aspect)
            hits += any(state[i]["visible"] and intersects(eye,aim,state[i],scene.items[i]["bounds"]) for i in obstacles)
        if best is None or hits < best[0]:
            best = hits,angle
        if hits==0:
            break
    shot["auto"]["angle"] = best[1]
    return dict(sampledFrames=len(frames),interval=[start,end-1],blockedSamples=best[0],obstacleKinds=kinds)


def components(faces):
    # Separar islas de geometría unidas por vértices. Una caja global puede tapar todo el mapa.
    parent = {}
    def root(v):
        parent.setdefault(v,v)
        while parent[v]!=v:
            parent[v]=parent[parent[v]]
            v=parent[v]
        return v
    for _,points in faces:
        head = tuple(points[0])
        for v in points[1:]:
            parent[root(tuple(v))]=root(head)
    groups = {}
    for v in parent:
        groups.setdefault(root(v),[]).append(v)
    for group in groups.values():
        axes=list(zip(*group))
        yield list(map(min,axes)),list(map(max,axes))


def places(scene, item, surface, frame, until, near, margin, step, limit):
    """Filtrado conservador por cajas mundiales en una retícula y a cada cuadro."""
    require(item in scene.items and surface in scene.items and item!=surface,"Modelo o superficie inválidos")
    require(.05<=step<=100 and 0<=margin<=100 and 1<=limit<=30,"Paso, margen o límite inválido")
    require(frame<=until<scene.frames and until-frame<=599,"Intervalo inválido o superior a 600 cuadros")
    require("parent" not in scene.items[item],"Coloca la entidad raíz")
    base = scene.items[surface]
    require("surfaceZ" in base or "box" in base,"La superficie requiere surfaceZ local o una caja")
    require(near is None or near in scene.items,"Referencia near inexistente")
    state = scene.state(frame)
    support = state[surface]
    require(support["visible"] and support["pitch"]==support["roll"]==0,"Se requiere apoyo horizontal visible")
    target = state[item]
    require(min(axes(target["scale"]))>0,"Escala nula")
    require(item not in scene.effects.actors,"Coloca el objeto antes de aplicar un evento de movimiento")
    patch = scene.plan["changes"].get(item,{})
    require(not any(isinstance(patch.get(k),dict) for k in ("pos","offset","scale","heading","roll","pitch")),
            "Busca una pose antes de animar el objeto o usa una copia estática")
    lo,hi = base["bounds"]
    z = support["pos"][2]+axes(support["scale"])[2]*base.get("surfaceZ",hi[2])
    # Caja relativa al pivote de la pose propuesta. Mantener la orientación.
    l,h = aabb(dict(target,pos=[0,0,0]),scene.items[item]["bounds"])
    require("matrix" not in support,"Usa una superficie sin deformacion heredada")
    scale = axes(support["scale"])
    center = state[near]["pos"] if near else support["center"]
    inv = rotation(-support["heading"],0,0)
    local = [rotate(inv,[x,y,0]) for x in (l[0],h[0]) for y in (l[1],h[1])]
    ranges = []
    for j in range(2):
        a = lo[j]*scale[j]-min(v[j] for v in local)+margin
        b = hi[j]*scale[j]-max(v[j] for v in local)-margin
        n = math.floor((b-a)/step)+1
        require(n>0,"La huella no cabe en la superficie con ese margen")
        ranges.append((n,(b+a-step*(n-1))/2))
    require(ranges[0][0]*ranges[1][0]<=30000,"Retícula demasiado grande. Aumenta --step")
    candidates = []
    for i in range(ranges[0][0]):
        for j in range(ranges[1][0]):
            dx,dy,_ = rotate(rotation(support["heading"],0,0),[ranges[0][1]+i*step,ranges[1][1]+j*step,0])
            candidates.append([support["pos"][0]+dx,support["pos"][1]+dy,z-l[2]])
    initial = len(candidates)
    skip = {item}
    for key in scene.order:
        if scene.items[key].get("parent") in skip:
            skip.add(key)
    require(surface not in skip,"El apoyo pertenece al propio modelo")
    skip.add(surface)
    rejected = Counter()
    previous = {}
    geometry = None
    support_lo,support_hi = aabb(support,base["bounds"])
    for f in range(frame,until+1):
        current = scene.state(f)
        require(current[surface]==support,"El apoyo se mueve en el intervalo")
        for key,s in current.items():
            if key in skip or not s["visible"] or s==previous.get(key):
                continue
            previous[key] = s
            low,high = aabb(s,scene.items[key]["bounds"])
            if high[2]<=z+1e-5 or low[2]>=z+h[2]-l[2]+margin:
                continue
            boxes = [(low,high)]
            e = scene.items[key]
            if ("geometry.json.gz" in scene.files and "glb" not in e and "box" not in e and "shape" not in e
                    and not e.get("joints") and all(low[k]<=support_lo[k] and high[k]>=support_hi[k] for k in (0,1))):
                if geometry is None:
                    geometry = read(scene.root/"geometry.json.gz")
                faces = geometry[scene.assets[key]][0]
                boxes = (aabb(s,bounds) for bounds in components(faces))
            for low,high in boxes:
                if high[2]<=z+1e-5 or low[2]>=z+h[2]-l[2]+margin:
                    continue
                x0,x1 = low[0]-h[0]-margin,high[0]-l[0]+margin
                y0,y1 = low[1]-h[1]-margin,high[1]-l[1]+margin
                count = len(candidates)
                candidates = [v for v in candidates if not (x0<v[0]<x1 and y0<v[1]<y1)]
                if len(candidates)<count:
                    rejected[key]+=count-len(candidates)
        if not candidates:
            break
    candidates.sort(key=lambda v:math.dist(v,center))
    result = []
    for v in candidates:
        if all(math.dist(v,other["pos"])>=max(step,.5*max(h[0]-l[0],h[1]-l[1])) for other in result):
            result.append(dict(pos=v,distance=round(math.dist(v,center),3)))
            if len(result)==limit:
                break
    return dict(surface=surface,frames=[frame,until],margin=margin,step=step,examined=initial,
                free=len(candidates),rejectedBy=dict(rejected.most_common(6)),candidates=result)
