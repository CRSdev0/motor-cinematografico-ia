"""Barrido lineal entre cajas mundiales consecutivas. Contacto sin penetración permitido."""
from .spatial import aabb
from .scene import read, require
from .director import components


def swept(a, end_a, b, end_b):
    """Intervalo temporal en el que ambos volúmenes se superponen en los tres ejes."""
    enter, leave = 0., 1.
    for k in range(3):
        for u,v in ((a[1][k]-b[0][k],end_a[1][k]-end_b[0][k]),
                    (b[1][k]-a[0][k],end_b[1][k]-end_a[0][k])):
            u -= 1e-5
            v -= 1e-5
            if u<=0 and v<=0:
                return False
            if u<=0:
                enter=max(enter,-u/(v-u))
            elif v<=0:
                leave=min(leave,u/(u-v))
            if enter>=leave:
                return False
    return True


def bubble(pos,r):
    return [x-r for x in pos],[x+r for x in pos]


def overlap(a,b):
    return all(a[1][j]-b[0][j]>1e-5 and b[1][j]-a[0][j]>1e-5 for j in range(3))


def layers(faces,low,high,count=6):
    # Cada banda cubre la sección sólida completa de las caras que cruzan esa altura.
    dz=(high[2]-low[2])/count
    for index in range(count):
        z0=low[2]+index*dz
        z1=z0+dz
        pts=[p for pts,a,b in faces if a<=z1 and b>=z0 for p in pts]
        if pts:
            xs,ys,_=zip(*pts)
            yield [min(xs),min(ys),z0],[max(xs),max(ys),z1]


class Contacts:
    def __init__(self,scene,ignored=()):
        self.scene=scene
        self.ignored=set(ignored)
        require(self.ignored<=scene.items.keys(),"El ID indicado en --ignore no existe")
        self.parents={}
        self.local={}
        self.cached={}
        geom=None
        for key in scene.order:
            item=scene.items[key]
            parent=item.get("parent")
            self.parents[key]=self.parents.get(parent,set())|({parent} if parent else set())
            low,high=item["bounds"]
            if "surfaceZ" in item:
                high=[*high[:2],item["surfaceZ"]]
            self.local[key]=[(low,high)]
            # Una malla de decorado que engloba un mundo puede contener varias islas.
            if ("geometry.json.gz" in scene.files and not item.get("joints") and
                "box" not in item and "glb" not in item and "shape" not in item and "surfaceZ" not in item and
                (min(high[k]-low[k] for k in (0,1))>80 or high[2]-low[2]>1)):
                if geom is None:
                    geom=read(scene.root/"geometry.json.gz")
                faces=geom[scene.assets[key]][0]
                if min(high[k]-low[k] for k in (0,1))>80:
                    groups=list(components(faces))
                    if 1<len(groups)<=512:
                        self.local[key]=groups
                elif not item.get("clip"):
                    limits=[(pts,min(p[2] for p in pts),max(p[2] for p in pts)) for _,pts in faces]
                    self.local[key]=list(layers(limits,low,high))
        self.dynamic=scene.behaviors.targets|set(scene.effects.actors)|set(scene.motion)|set(scene.plan["changes"])|set(scene.plan["create"])
        self.dynamic.update(k for k in scene.order if self.parents[k]&self.dynamic)

    def boxes(self,state):
        result={}
        for key,s in state.items():
            if not s["visible"] or key in self.ignored:
                continue
            if key not in self.cached or key in self.dynamic:
                self.cached[key]=[aabb(s,b) for b in self.local[key]]
            result[key]=self.cached[key]
        return result

    def related(self,a,b):
        return a==b or a in self.parents[b] or b in self.parents[a]

    def hits(self,boxes,previous,target,eye,last_eye,radius):
        lens=bubble(eye,radius)
        before=bubble(last_eye,radius) if last_eye else lens
        camera=set()
        subject=set()
        for key,parts in boxes.items():
            for j,b in enumerate(parts):
                old=previous[key][j] if key in previous else b
                if overlap(lens,b) or (last_eye and key in previous and swept(before,lens,old,b)):
                    camera.add(key)
                if target not in boxes or self.related(key,target):
                    continue
                for n,a in enumerate(boxes[target]):
                    if overlap(a,b) or (key in previous and target in previous and swept(previous[target][n],a,old,b)):
                        subject.add(key)
        return sorted(camera),sorted(subject)

    def pairs(self,boxes,prev,target):
        # Descartar candidatos sin solapamiento a lo largo de X antes del barrido.
        ordered=[]
        for k,parts in boxes.items():
            for j,b in enumerate(parts):
                old=prev[k][j] if k in prev else b
                ordered.append((min(old[0][0],b[0][0]),max(old[1][0],b[1][0]),k,j))
        active=[]
        for left,right,k,j in sorted(ordered):
            active=[v for v in active if v[0]>left]
            for _,q,n in active:
                if self.related(k,q) or (target and target not in (k,q)):
                    continue
                if not target and k not in self.dynamic and q not in self.dynamic:
                    continue
                a,b=boxes[k][j],boxes[q][n]
                if overlap(a,b) or (k in prev and q in prev and swept(prev[k][j],a,prev[q][n],b)):
                    yield tuple(sorted((k,q)))
            active.append((right,k,j))


def intervals(events):
    groups=[]
    last={}
    for frame,tag in events:
        if tag in last and last[tag]["end"]+1==frame:
            last[tag]["end"]=frame
        else:
            last[tag]=dict(ids=tag,start=frame,end=frame)
            groups.append(last[tag])
    return groups


def collisions(scene,args):
    c=Contacts(scene,args.ignore)
    require(args.id is None or args.id in scene.items and args.id not in c.ignored,"Objetivo ausente o ignorado")
    previous={}
    events=[]
    first=0 if args.frame is None else args.frame
    end=(first if args.frame is not None else scene.frames-1) if args.until is None else args.until
    require(0<=first<=end<scene.frames,"Intervalo de colisiones inválido")
    for f in range(first,end+1):
        boxes=c.boxes(scene.state(f))
        events.extend((f,pair) for pair in sorted(set(c.pairs(boxes,previous,args.id))))
        previous=boxes
    hits=intervals(events)
    return dict(method="sweptAABB",frames=[first,end],intervalCount=len(hits),contacts=hits)
