"""Máscaras de instancia y oclusión ponderada por alfa. Sin guardar imágenes."""
from collections import Counter
import math
from .render import Renderer,p
from .spatial import corners
from .scene import require
from .particle_draw import build as particle_geometry

PRIORITY=10001


class Masks(Renderer):
    def __init__(self, scene, width, height):
        super().__init__(scene, width, height)
        require(len(self.objects) <= 4095, "El perfil de máscaras admite 4095 entidades")
        self.ids = {}
        self.colors = {}
        for index,(key,(node,_)) in enumerate(self.objects.items(),1):
            rgb = tuple(8+16*((index>>shift)&15) for shift in (0,4,8))
            self.colors[key] = tuple(v/255 for v in rgb)
            self.ids[tuple(v>>4 for v in rgb)] = key
            node.setColor(*(v/255 for v in rgb),1,10000)
            node.setColorScaleOff(10000)
            node.setTextureOff(10000)
            node.setLightOff(10000)
            node.setTransparency(0,10000)
            node.setDepthTest(True,10000)
            node.setDepthWrite(True,10000)

    def _configure(self, node, color, alpha, transparent, depth_write, bin_name, bin_sort):
        node.setColor(color[0],color[1],color[2],alpha,PRIORITY)
        node.setTransparency(p.TransparencyAttrib.MAlpha if transparent else p.TransparencyAttrib.MNone,PRIORITY)
        node.setDepthTest(True,PRIORITY)
        node.setDepthWrite(depth_write,PRIORITY)
        node.setBin(bin_name,bin_sort)

    def _id_mode(self, node, key):
        self._configure(node,self.colors[key],1,False,True,"cine-solid",self.draw_order[key])

    def _restore(self, state):
        for key,(node,_) in self.objects.items():
            self._id_mode(node,key)
            if state[key]["visible"]:
                node.show()
            else:
                node.hide()

    @staticmethod
    def _whiteness(data):
        return sum(data[0::3])/255.0

    def capture(self):
        self.app.graphicsEngine.renderFrame()
        return bytes(self.tex.getRamImageAs("RGB"))

    def isolate(self, frame, state, target, full=None):
        """Silueta del sujeto y oclusores opacos. Las demás transparencias no escriben ID."""
        self.set_frame(frame,state=state,masks=True)
        for key,s in state.items():
            if key!=target and s["visible"] and s["alpha"]<1:
                self.objects[key][0].hide()
        if full is None:
            full=self.capture()
        for key,(node,_) in self.objects.items():
            if key!=target:
                node.hide()
        isolated=self.capture()
        w,h=self.size
        counts=Counter()
        border=False
        left,right,top,bottom=w,-1,h,-1
        seen=0
        for idx,r in enumerate(isolated[::3]):
            if not r:
                continue
            j=idx*3
            code=(full[j]>>4,full[j+1]>>4,full[j+2]>>4)
            name=self.ids.get(code)
            require(name is not None,"Código de máscara desconocido. Revisa la conversión de color.")
            if name==target:
                seen+=1
            else:
                counts[name]+=1
            x,y=idx%w,h-1-idx//w
            left,right=min(left,x),max(right,x)
            top,bottom=min(top,y),max(bottom,y)
        inside=seen+sum(counts.values())
        bounds=None
        if inside:
            bounds=[left/w,top/h,(right+1)/w,(bottom+1)/h]
            border=left==0 or top==0 or right==w-1 or bottom==h-1
        return dict(inside=inside,seen=seen,blockers=counts,bounds=bounds,edge=border)

    def overlay(self, frame, state, target, base_seen, rows=None):
        """Pérdida de visibilidad por transparencias y partículas, de atrás hacia delante.

        El sujeto se dibuja blanco y cada capa superpuesta negra con su alfa real.
        La blancura media equivale a píxeles visibles ponderados y cada capa recibe
        la pérdida incremental que realmente produce sobre la imagen.
        """
        translucent=[key for key,s in state.items()
                     if key!=target and s["visible"] and s["alpha"]<1]
        if rows is None and self.scene.particles.emitters:
            rows,_=self.scene.particles.evaluate(frame,state,self.scene.effects.environment(frame))
        active=[r for r in (rows or []) if r["size"]>0 and r["rgba"][3]>0]
        if not base_seen or not (translucent or active):
            return base_seen, {}
        self.set_frame(frame,state=state,masks=True)
        for key,(node,_) in self.objects.items():
            s=state[key]
            if not s["visible"]:
                continue
            if key==target:
                self._configure(node,(1,1,1),1,False,True,"cine-solid",self.draw_order[key])
            elif s["alpha"]>=1:
                self._configure(node,(0,0,0),1,False,True,"cine-solid",self.draw_order[key])
            else:
                self._configure(node,(0,0,0),s["alpha"],True,False,"transparent",0)
                node.hide()
        try:
            previous=self._whiteness(self.capture())
            extra={}
            eye=self.app.camera.getPos()
            def distance(key):
                c=state[key].get("center",state[key]["pos"])
                return math.dist(c,(eye.x,eye.y,eye.z))
            for key in sorted(translucent,key=distance,reverse=True):
                node=self.objects[key][0]
                node.show()
                current=self._whiteness(self.capture())
                node.hide()
                loss=previous-current
                if loss>1e-6:
                    extra[key]=round(loss,3)
                previous=current
            if active and previous>1e-6:
                by={}
                for r in active:
                    by.setdefault(r["emitter"],[]).append(r)
                for name in self.scene.particles.emitters:
                    if name not in by:
                        continue
                    geom=particle_geometry(self.app,by[name],black=True)
                    if geom is None:
                        continue
                    node=self.app.render.attachNewNode(geom)
                    try:
                        node.setTransparency(p.TransparencyAttrib.MAlpha)
                        node.setDepthTest(True)
                        node.setDepthWrite(False)
                        node.setBin("transparent",0)
                        node.setTwoSided(True)
                        current=self._whiteness(self.capture())
                        loss=previous-current
                        if loss>1e-6:
                            extra["particles:"+name]=round(loss,3)
                        previous=current
                    finally:
                        node.removeNode()
            return previous,extra
        finally:
            self._restore(state)

    def measure(self, frame, state, target):
        info=self.isolate(frame,state,target)
        inside,seen=info["inside"],info["seen"]
        blockers=Counter(info["blockers"])
        effective=seen
        if inside and state[target]["visible"]:
            effective,extra=self.overlay(frame,state,target,seen)
            for name,loss in extra.items():
                blockers[name]+=loss
            if isinstance(effective,float) and abs(effective-round(effective))<1e-6:
                effective=int(round(effective))
        reason=None
        if not inside and state[target]["visible"]:
            b=self.app
            lens=b.camLens
            pts=[b.camera.getRelativePoint(b.render,p.Point3(*v))
                 for v in corners(state[target],self.scene.items[target]["bounds"])]
            x,y=lens.getFilmSize()/(2*lens.getFocalLength())
            outside=any(all(test(q) for q in pts) for test in (
                lambda q:q.y<lens.getNear(),lambda q:q.y>lens.getFar(),
                lambda q:q.x>q.y*x,lambda q:q.x < -q.y*x,
                lambda q:q.z>q.y*y,lambda q:q.z < -q.y*y))
            reason="OUT_OF_FRAME" if outside else "NO_PROJECTION"
        w,h=self.size
        return dict(bounds=info["bounds"],missingReason=reason,pixels=effective,isolated=inside,
                    visible=round(effective/inside,6) if inside else None,
                    area=effective/(w*h),edge=info["edge"],blockers=dict(blockers.most_common(4)))
