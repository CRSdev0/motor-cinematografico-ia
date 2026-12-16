"""Inventario de siluetas con oclusión opaca, transparencias y partículas."""
from collections import Counter
from math import floor
from .resources import limit_cpu
from .review import dimensions
from .scene import require
from .spatial import corners


def options(c):
    c.add_argument("-f","--frame",type=str,default=0)
    c.add_argument("--aspect",help="Por defecto se usa el aspecto del plan")
    c.add_argument("--resolution",type=int,default=320,help="Lado largo de máscara (96..640)")
    group=c.add_mutually_exclusive_group()
    group.add_argument("--id",nargs="+",help="Incluir incluso objetivos invisibles")
    group.add_argument("--kind",nargs="+",help="Tipos visibles, por ejemplo car tree fountain")
    c.add_argument("--static",action="store_true",help="Solo entidades sin animación asignada")
    c.add_argument("--min-pixels",type=int,default=1,help="Área visible mínima del inventario")
    c.add_argument("--details",action="store_true",help="Desglosar todos los tipos por entidad")


def animated(scene):
    moving=scene.behaviors.targets|set(scene.motion)|set(scene.effects.actors)
    for key in scene.order:
        patch=scene.plan["changes"].get(key,{})
        if scene.items[key].get("parent") in moving or any(isinstance(v,dict) for v in patch.values()):
            moving.add(key)
    return moving


def projection(engine,key,state):
    # Teselas contiguas con la misma densidad de píxeles que el cuadro original.
    from .render import p
    app=engine.app
    lens=app.camLens
    pts=[app.camera.getRelativePoint(app.render,p.Point3(*v))
         for v in corners(state[key],engine.scene.items[key]["bounds"])]
    if all(v.y<lens.getNear() for v in pts) or all(v.y>lens.getFar() for v in pts):
        return "outside",[]
    if any(not lens.getNear()<v.y<lens.getFar() for v in pts):
        return "depthLimit",[]
    sx,sy=lens.getFilmSize()/lens.getFocalLength()
    xs=[floor(.5+v.x/(v.y*sx)) for v in pts]
    ys=[floor(.5+v.z/(v.y*sy)) for v in pts]
    if not (min(xs)<=0<=max(xs) and min(ys)<=0<=max(ys)):
        return "outside",[]
    if (max(xs)-min(xs)+1)*(max(ys)-min(ys)+1)>9:
        return "tileLimit",[]
    return None,[(x,y) for x in range(min(xs),max(xs)+1)
                 for y in range(min(ys),max(ys)+1) if x or y]


def measure(engine,frame,key,state,full,seen):
    node=engine.objects[key][0]
    lens=engine.app.camLens
    reason,tiles=projection(engine,key,state)
    engine.set_frame(frame,state=state,masks=True)
    if state[key]["alpha"]<1:
        # El sujeto transparente se mide como opaco; las demás transparencias no escriben ID.
        for other,s in state.items():
            if other!=key and s["visible"] and s["alpha"]<1:
                engine.objects[other][0].hide()
        full=engine.capture()
    for other,(part,_) in engine.objects.items():
        if other!=key:
            part.hide()
    mask=engine.capture()[::3]
    inside=len(mask)-mask.count(0)
    blockers=Counter()
    if state[key]["alpha"]<1:
        seen=0
        for idx,r in enumerate(mask):
            if r:
                j=idx*3
                front=engine.ids[(full[j]>>4,full[j+1]>>4,full[j+2]>>4)]
                if front==key:
                    seen+=1
                else:
                    blockers[front]+=1
    elif inside!=seen:
        for idx,r in enumerate(mask):
            if r:
                j=idx*3
                front=engine.ids[(full[j]>>4,full[j+1]>>4,full[j+2]>>4)]
                if front!=key:
                    blockers[front]+=1
    require(inside==seen+sum(blockers.values()),"Máscaras incompatibles")
    total=inside
    fw,fh=lens.getFilmSize()
    try:
        for x,y in tiles:
            lens.setFilmOffset(x*fw,y*fh)
            extra=engine.capture()[::3]
            total+=len(extra)-extra.count(0)
    finally:
        lens.setFilmOffset(0,0)
    effective=float(seen)
    if inside:
        effective,weighted=engine.overlay(frame,state,key,seen)
        for name,loss in weighted.items():
            blockers[name]+=loss
    if abs(effective-round(effective))<1e-6:
        effective=int(round(effective))
    if reason=="outside" and inside:
        reason="boundsMismatch"
    if not total and not reason:
        reason="noSamples"
    result=dict(inFramePixels=inside,pixels=effective,blockers=dict(blockers.most_common(4)))
    if reason:
        return dict(result,status=reason,visible=None)
    if abs(effective-total)<1e-6:
        status="complete"
    elif effective>0:
        status="partial"
    elif inside:
        status="occluded"
    else:
        status="outside"
    return dict(result,status=status,visible=round(effective/total,6),silhouettePixels=total,
                cropped=round((total-inside)/total,6),occluded=round(max(0,inside-effective)/total,6))


def run(scene,args):
    from .masks import Masks
    require(args.min_pixels>=1,"Usa --min-pixels positivo")
    require(not args.id or (not args.static and args.min_pixels==1),"Usa --id sin filtros de inventario")
    for key in args.id or []:
        require(key in scene.items,f"ID desconocido {key}")
    size=dimensions(args)
    limit_cpu()
    state=scene.state(args.frame)
    moving=animated(scene)
    engine=Masks(scene,*size)
    try:
        engine.set_frame(args.frame,state=state,masks=True)
        translucent=[key for key,s in state.items() if s["visible"] and s["alpha"]<1]
        for key in translucent:
            engine.objects[key][0].hide()
        full=engine.capture()
        opaque_pixels=Counter(engine.ids[(r>>4,g>>4,b>>4)] for r,g,b in
                              zip(full[::3],full[1::3],full[2::3]) if r)
        rank=opaque_pixels
        candidates=set(opaque_pixels)
        if translucent:
            engine.set_frame(args.frame,state=state,masks=True)
            all_full=engine.capture()
            rank=Counter(engine.ids[(r>>4,g>>4,b>>4)] for r,g,b in
                         zip(all_full[::3],all_full[1::3],all_full[2::3]) if r)
            candidates|=set(rank)
            for key in translucent:
                engine.objects[key][0].hide()
        for node,_ in engine.objects.values():
            node.hide()
        keys=sorted(set(args.id or candidates),key=lambda k:(-rank.get(k,0),k))
        groups={}
        rows=[]
        for key in keys:
            kind=scene.items[key]["kind"]
            if (args.static and key in moving) or (args.kind and kind not in args.kind):
                continue
            if not state[key]["visible"]:
                m=dict(status="hidden",visible=None)
            else:
                m=measure(engine,args.frame,key,state,full,opaque_pixels.get(key,0))
            n=m.get("pixels",0)
            if not args.id and n<args.min_pixels:
                continue
            if n:
                group=groups.setdefault(kind,dict(seen=0,complete=0,partial=0,unknown=0))
                group["seen"]+=1
                group[m["status"] if m["status"] in ("partial","complete") else "unknown"]+=1
            if args.details or args.id or args.kind:
                rows.append(dict(id=key,kind=kind,**m))
        result=dict(frame=args.frame,maskSize=size,counts=groups)
        translucent=[i for i,s in state.items() if s["visible"] and s["alpha"]<1]
        if translucent:
            result.update(maskMode="alpha",translucent=translucent[:10])
        if scene.particles.emitters:
            result["particlesIncluded"]=True
            result.setdefault("maskMode","alpha")
        if args.details or args.id or args.kind:
            result["objects"]=rows
        return result
    finally:
        engine.app.destroy()
