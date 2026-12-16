"""Prueba geométrica aproximada del eje óptico contra cajas locales."""
from .spatial import rotate, linear, inverse


def intersects(pos, aim, state, bounds):
    inv=inverse(linear(state))
    def local(point):
        delta = [x-y for x,y in zip(point,state["pos"])]
        return rotate(inv,delta)
    a,b = local(pos),local(aim)
    start,end = 0.,1.
    for x,y,lo,hi in zip(a,b,*bounds):
        if abs(y-x)<1e-9:
            if x<lo or x>hi:
                return False
            continue
        t,u = (lo-x)/(y-x),(hi-x)/(y-x)
        start,end = max(start,min(t,u)),min(end,max(t,u))
        if start>end:
            return False
    return start<.99999 and end>0


def check(scene, kinds, aspect=None):
    warnings = []
    last = {}
    obstacles = [i for i,e in scene.items.items() if e["kind"] in kinds]
    missing = set(kinds)-{e["kind"] for e in scene.items.values()}
    if missing:
        raise ValueError(f"Tipos de obstáculo desconocidos: {sorted(missing)}")
    shot = 0
    for f in range(scene.frames):
        state = scene.state(f)
        eye,aim,_ = scene.camera(f,state,aspect)
        if scene.plan.get("lights"):
            from .controls import lamps
            lamps(scene,state,f)
        if shot+1<len(scene.shots) and f==scene.shots[shot+1]["start"]:
            shot += 1
            last.clear()
        for i in obstacles:
            if not state[i]["visible"] or scene.shots[shot]["target"]==i:
                continue
            if intersects(eye,aim,state[i],scene.items[i]["bounds"]):
                if i in last and last[i]["end"]==f-1:
                    last[i]["end"]=f
                else:
                    last[i]=dict(id=i,shot=shot,start=f,end=f,code="POSSIBLE_OCCLUSION")
                    warnings.append(last[i])
    particles={}
    if scene.behaviors.log:
        report=scene.behaviors.report()
        particles["rules"]=report
        for key in ("untriggered","truncated","conflicts"):
            if report[key]:
                warnings.append(dict(code="RULE_"+key.upper(),detail=report[key]))
    if scene.particles.emitters:
        from .particles import interval
        peak=excess=0
        for f in range(scene.frames):
            active=total=0
            for e in scene.particles.emitters.values():
                lo,hi=interval(e,f,scene.fps)
                total+=hi-lo
                active+=min(e["limit"],hi-lo)
            active=min(active,scene.particles.budget)
            peak=max(peak,active)
            excess=max(excess,total-active)
        particles.update(particlePeakBound=peak,possibleDropsPerFrame=excess)
        if excess:
            warnings.append(dict(code="PARTICLE_BUDGET",action="Comprueba dropped con emitters -f. Reduce rate o life."))
    return dict(valid=True,framesChecked=scene.frames,base=scene.hash,**particles,
                checks=["contract","ids","tracks","camera"],obstacleKinds=kinds,
                warningCount=len(warnings),warnings=warnings[:40])
