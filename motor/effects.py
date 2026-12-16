"""Evaluación absoluta en segundos. Ninguna acción depende del cuadro anterior."""
import hashlib
import math

from .scene import mix, value
from .spatial import aabb


def unit(seed,key):
    raw=hashlib.sha256(f"{seed}/{key}".encode()).digest()
    return int.from_bytes(raw[:4],"big")/2**32


def smooth(t):
    x=max(0,min(1,t))
    return x*x*(3-2*x)


def amount(step,t):
    if t<0:
        return 0.
    duration=step["duration"]
    if "hold" in step and t>=duration+step["hold"]:
        return 1-smooth((t-duration-step["hold"])/duration) if duration else 0.
    return smooth(t/duration) if duration else 1.


def escape_routes(scene,step,start,seed):
    """Busca salidas radiales simples. Los bloqueos se evalúan al inicio."""
    state=scene.state(start,use_events=False)
    ids=step["targets"]
    origin=state[step["origin"]]["pos"] if "origin" in step else [
        sum(state[i]["pos"][k] for i in ids)/len(ids) for k in (0,1)]
    obstacles=[]
    for key,s in state.items():
        item=scene.items[key]
        if key in ids or not s["visible"] or "parent" in item or item["kind"] in ("sky","landscape","particle"):
            continue
        obstacles.append(aabb(s,item["bounds"]))
    routes={}
    for i in ids:
        pose=state[i]
        x,y,z=pose["pos"]
        h=pose["height"]
        low,high=aabb(pose,scene.items[i]["bounds"])
        radius=max(.08,min(high[0]-low[0],high[1]-low[1])*.4)
        target_angle=math.atan2(y-origin[1],x-origin[0])
        jitter=unit(seed,i)
        direction=target_angle+(jitter-.5)*.38
        distance=step.get("distance",9)*(.85+.15*jitter)
        # Distancia al primer obstáculo a lo largo de cada dirección candidata.
        best=None
        for offset in (0,20,-20,40,-40,65,-65,90,-90):
            angle=direction+math.radians(offset)
            dx,dy=math.cos(angle),math.sin(angle)
            travel=distance
            for lo,hi in obstacles:
                if hi[2]<=z+.12 or lo[2]>=z+h:
                    continue
                enter,leave=0.,travel
                for a,b,v,d in ((lo[0]-radius,hi[0]+radius,x,dx),(lo[1]-radius,hi[1]+radius,y,dy)):
                    if abs(d)<1e-8:
                        if v<a or v>b:
                            leave=-1
                        continue
                    u,w=(a-v)/d,(b-v)/d
                    enter=max(enter,min(u,w))
                    leave=min(leave,max(u,w))
                if leave>enter and enter>1e-6:
                    travel=max(0,enter-.08)
            score=travel*(1-.004*abs(offset))
            if best is None or score>best[0]:
                best=(score,dx*travel,dy*travel,angle,travel)
        routes[i]=(pose,*best[1:],jitter)
    return routes


class Effects:
    def __init__(self,scene,groups):
        self.scene=scene
        self.weather=[]
        self.lights={}
        self.ground={}
        self.actors={}
        self.hints=[]
        for group in groups:
            for st in group["steps"]:
                seed=st.get("seed",group["seed"])
                start=round((group["at"]+st.get("delay",0))*scene.fps)
                op=st["op"]
                if start+round(st["duration"]*scene.fps)>=scene.frames:
                    self.hints.append(f"{op}: transición cortada por el final del montaje")
                if op in ("storm","blackout"):
                    self.weather.append((st,start,seed))
                for rule in st.get("lights",[]):
                    for color in rule["rgb"]:
                        self.lights[(rule["kind"],tuple(color))]=(rule["emit"],rule["fraction"],seed,st,start)
                if "groundColors" in st:
                    for key in st["targets"]:
                        self.ground[key]=({tuple(c) for c in st["groundColors"]},st,start)
                routes=escape_routes(scene,st,start,seed) if op=="stampede" else {}
                if routes:
                    stopped=sum(r[4]<.5 for r in routes.values())
                    if stopped:
                        self.hints.append(f"{stopped} rutas de huida menores de 0,5 m")
                for key in st["targets"]:
                    self.actors.setdefault(key,[]).append((st,start,seed,routes.get(key)))

    def pose(self,key,frame,pos,h,pitch,roll,show,limbs):
        for st,start,seed,route in self.actors.get(key,()):
            t=(frame-start)/self.scene.fps
            if t<0:
                continue
            op=st["op"]
            if op=="blackout":
                if amount(st,t)*st.get("intensity",1)>=.5:
                    show=False
            elif op=="levitate":
                phase=unit(seed,key)*math.tau
                strength=amount(st,t)
                height=st.get("height",5)
                pos[2]+=strength*height*(1+.035*math.sin(2*t+phase))
                tilt=strength*st.get("tilt",12)
                pitch+=tilt*math.sin(1.34*t+phase)
                roll+=tilt*.8*math.cos(1.09*t+phase)
                h+=tilt*1.6*math.sin(.82*t+phase)
            elif op=="stampede":
                first,dx,dy,angle,distance,jitter=route
                u=min(1,max(0,(t/st["duration"]-.08*jitter)/(1-.08*jitter)))
                # Aceleración y frenado con derivada continua.
                s=(u*u/.2 if u<.1 else .9-(1-u)**2/.2 if u>.9 else u-.05)/.9
                x,y,z=first["pos"]
                run=smooth(u*8)*smooth((1-u)*8)*min(1,distance)
                cycle=s*distance*4.6
                pos=[x+dx*s,y+dy*s,z+.09*run*abs(math.sin(cycle))]
                initial=first["heading"]
                h=initial+((math.degrees(angle)-initial+180)%360-180)*smooth(u*8)
                # Animación de las articulaciones provistas por el clip del personaje.
                original=first["rolls"]
                limbs=[mix(a,46*math.sin(cycle)*(1 if k%4 in (0,3) else -1),run)
                       for k,a in enumerate(original)]
        return pos,h,pitch,roll,show,limbs

    def environment(self,frame):
        env=self.scene.environment_source(frame)
        if self.scene.behaviors.channels:
            env={**env,**self.scene.behaviors.values(("env",None),frame)}
        sky=value(env.get("sky",self.scene.world["sky"]),frame)
        light=value(env.get("light",1),frame)
        rgb=[light*v for v in value(env.get("lightColor",[1,1,1]),frame)]
        rain=wind=flash=0.
        seed=0
        for st,start,key in self.weather:
            t=(frame-start)/self.scene.fps
            factor=amount(st,t)*st.get("intensity",1)
            if factor<=0:
                continue
            if st["op"]=="blackout":
                sky=mix(sky,[.038,.056,.153],factor)
                rgb=[v*mix(1,c,factor) for v,c in zip(rgb,(.19,.27,.54))]
            else:
                sky=mix(sky,[.165,.228,.327],factor)
                rgb=[v*mix(1,c,factor) for v,c in zip(rgb,(.53,.63,.79))]
                if factor>=rain:
                    rain,wind,seed=factor,st.get("wind",4),key
                if st.get("lightning",True):
                    elapsed=t-(st["duration"]+.3+unit(key,"bolt")*.45)
                    if elapsed>=0:
                        flash=max(flash,factor*max(0,1-(elapsed%3.9)/.42)**2)
        rain=value(env.get("rain",rain),frame)
        wind=value(env.get("wind",wind),frame)
        flash=value(env.get("flash",flash),frame)
        if flash:
            sky=mix(sky,[.76,.86,1.],flash)
            rgb=[min(1.3,c+flash*.78) for c in rgb]
        result=dict(sky=sky,rgb=rgb,rain=rain,wind=wind,flash=flash,seed=seed)
        for k in ("fog","fogColor","fogDistance","horizon","sunSize","sunColor","sunAzimuth","sunElevation"):
            if k in env:
                result[k]=value(env[k],frame)
        return result
