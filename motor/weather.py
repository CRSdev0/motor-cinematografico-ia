"""Lluvia en espacio 3D y descargas lejanas para TinyDisplay. Sin texturas ni GPU."""
import math
import random
from panda3d import core as p


def drops(seed):
    rng=random.Random(seed)
    return [(rng.random(),rng.random(),rng.random(),rng.uniform(11,18),rng.uniform(.18,.48))
            for _ in range(3400)]


def bolt(lines,seed,x,y,z,length,width,depth):
    rng=random.Random(seed)
    for j in range(11):
        end=(x+rng.uniform(-.09,.09)*length,y,z-length/11)
        lines.append(((x,y,z),end,width,(.85,.95,1.)))
        if depth>0 and j in (2,6):
            bolt(lines,rng.randint(0,2**20),*end,length*.39,width*.5,depth-1)
        x,y,z=end


class Weather:
    def __init__(self,app):
        self.app=app
        self.node=None
        self.seed=None

    def update(self,env,seconds):
        if self.node is not None:
            self.node.removeNode()
            self.node=None
        rain=env["rain"]
        if rain<=0:
            return
        if self.seed!=env["seed"]:
            self.seed=env["seed"]
            self.points=drops(self.seed)
        cam=self.app.camera
        origin=cam.getPos()
        q=cam.getQuat()
        right=q.getRight()
        forward=q.getForward()
        wind=env["wind"]
        lines=[]
        # Campo periódico centrado alrededor del observador, gotas ancladas al mundo.
        span=48
        def wrap(x):
            return (x+span/2)%span-span/2
        for x,y,z,speed,length in self.points[:round(len(self.points)*rain)]:
            dx=wrap(span*x+wind*seconds-origin.x)
            dy=wrap(span*y-origin.y)
            dz=wrap(span*z-speed*seconds-origin.z)
            d=forward.x*dx+forward.y*dy+forward.z*dz
            if d<2.5:
                continue
            a=(origin.x+dx,origin.y+dy,origin.z+dz)
            b=(a[0]+length*wind/speed,a[1],a[2]-length)
            shade=(.45+.4*y)*(.55+.45*rain)
            lines.append((a,b,.00055*d,(shade*.69,shade*.84,shade)))
        flash=env["flash"]
        if flash>.15:
            x,y,z=origin+forward*77+right*14
            bolt(lines,self.seed,x,y,origin.z+35,origin.z+32,.1*flash,2)
        if not lines:
            return
        data=p.GeomVertexData("rain",p.GeomVertexFormat.getV3c4(),p.Geom.UHStream)
        data.setNumRows(4*len(lines))
        v=p.GeomVertexWriter(data,"vertex")
        c=p.GeomVertexWriter(data,"color")
        tris=p.GeomTriangles(p.Geom.UHStream)
        for i,(a,b,width,color) in enumerate(lines):
            for pt,sign in ((a,-1),(b,-1),(b,1),(a,1)):
                v.addData3(pt[0]+sign*right.x*width,pt[1]+sign*right.y*width,pt[2]+sign*right.z*width)
                c.addData4(*color,1)
            j=i*4
            tris.addVertices(j,j+1,j+2)
            tris.addVertices(j,j+2,j+3)
        geom=p.Geom(data)
        geom.addPrimitive(tris)
        node=p.GeomNode("weather")
        node.addGeom(geom)
        self.node=self.app.render.attachNewNode(node)

