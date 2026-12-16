"""Partículas orientadas a cámara, ordenadas de fondo a frente en varios lotes."""
import math
from panda3d import core as p


def polygon(n,star=False):
    return [(math.cos(math.tau*j/n)*(.32 if star and j%2 else 1),
             math.sin(math.tau*j/n)*(.32 if star and j%2 else 1)) for j in range(n)]


POLYGONS={"quad":[(-1,-1),(1,-1),(1,1),(-1,1)],"disc":polygon(8),"star":polygon(8,True)}
POLYGONS["streak"]=POLYGONS["quad"]
MAX_NODES=24


def _batch(app,rows):
    camera=app.camera
    q=camera.getQuat()
    forward=q.getForward()
    eye=camera.getPos()
    batch=[]
    for r in rows:
        if r["size"]<=0 or r["rgba"][3]<=0:
            continue
        center=p.Point3(*r["pos"])
        depth=forward.dot(center-eye)
        if depth>app.camLens.getNear():
            batch.append((depth,center,r))
    batch.sort(key=lambda x:-x[0])
    return batch


def _geometry(app,batch,black=False):
    if not batch:
        return None
    q=app.camera.getQuat()
    right,up=q.getRight(),q.getUp()
    data=p.GeomVertexData("particles",p.GeomVertexFormat.getV3c4(),p.Geom.UHStream)
    data.setNumRows(sum(len(POLYGONS[r["style"]]) for _,_,r in batch))
    pt=p.GeomVertexWriter(data,"vertex")
    color=p.GeomVertexWriter(data,"color")
    tris=p.GeomTriangles(p.Geom.UHStream)
    base=0
    for _,center,r in batch:
        style=r["style"]
        angle=r["angle"]
        if style=="streak":
            v=p.Vec3(*r["velocity"])
            angle=math.atan2(up.dot(v),right.dot(v))
        c,s=math.cos(angle),math.sin(angle)
        radius=.5*r["size"]
        x=(right*c+up*s)*(radius*(r["stretch"] if style=="streak" else 1))
        y=(up*c-right*s)*radius
        points=POLYGONS[style]
        for u,v in points:
            pt.addData3(center+x*u+y*v)
            if black:
                color.addData4(0,0,0,r["rgba"][3])
            else:
                color.addData4(*r["rgba"])
        if style=="star":
            for j in range(1,8,2):
                tris.addVertices(base+j,base+(j+1)%8,base+(j+2)%8)
            tris.addVertices(base+1,base+3,base+5)
            tris.addVertices(base+1,base+5,base+7)
        else:
            for j in range(2,len(points)):
                tris.addVertices(base,base+j-1,base+j)
        base+=len(points)
    geom=p.Geom(data)
    geom.addPrimitive(tris)
    node=p.GeomNode("particles")
    node.addGeom(geom)
    return node


def build(app,rows,black=False):
    """Una sola malla; se usa en las máscaras de oclusión."""
    return _geometry(app,_batch(app,rows),black)


def batches(app,rows,limit=MAX_NODES):
    """Divide la lista ordenada por profundidad para intercalarla con otras transparencias."""
    batch=_batch(app,rows)
    if not batch:
        return []
    count=max(1,min(limit,len(batch)))
    size=math.ceil(len(batch)/count)
    return [_geometry(app,batch[i:i+size]) for i in range(0,len(batch),size)]


class ParticleDraw:
    def __init__(self,app):
        self.app=app
        self.nodes=[]

    def clear(self):
        for node in self.nodes:
            node.removeNode()
        self.nodes=[]

    def update(self,rows):
        self.clear()
        for geom in batches(self.app,rows):
            node=self.app.render.attachNewNode(geom)
            node.setTransparency(p.TransparencyAttrib.MAlpha)
            node.setDepthWrite(False)
            node.setTwoSided(True)
            node.setBin("transparent",0)
            self.nodes.append(node)
