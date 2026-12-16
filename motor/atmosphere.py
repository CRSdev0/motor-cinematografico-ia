"""Fondo y bruma para TinyDisplay sin shaders ni búferes de pantalla adicionales."""
import math
from panda3d import core as p
from .scene import mix


class Atmosphere:
    def __init__(self,app):
        self.app=app
        self.root=None

    def update(self,env):
        if self.root is not None:
            self.root.removeNode()
            self.root=None
        if not ("horizon" in env or env.get("sunSize") or env.get("fog")):
            return
        b=self.app
        self.root=b.camera.attachNewNode("atmosphere")
        self.root.setTwoSided(True)
        self.root.setDepthWrite(False)
        w,h=b.camLens.getFilmSize()/(2*b.camLens.getFocalLength())
        if "horizon" in env:
            # El gradiente sigue la vertical del mundo aunque la cámara se incline.
            data=p.GeomVertexData("sky",p.GeomVertexFormat.getV3c4(),p.Geom.UHStream)
            pt=p.GeomVertexWriter(data,"vertex")
            color=p.GeomVertexWriter(data,"color")
            tri=p.GeomTriangles(p.Geom.UHStream)
            q=b.camera.getQuat()
            for j in range(17):
                for i in range(9):
                    v=p.Vec3(w*(i/4-1)*1.01,1,h*(j/8-1)*1.01)
                    pt.addData3(v)
                    weight=min(1,max(0,q.xform(v).z/v.length()*1.8))
                    color.addData4(*mix(env["horizon"],env["sky"],weight),1)
                    if i and j:
                        k=j*9+i
                        tri.addVertices(k-10,k-9,k)
                        tri.addVertices(k-10,k,k-1)
            self.background(data,tri,0)
        if env.get("sunSize"):
            az=math.radians(env.get("sunAzimuth",0))
            el=math.radians(env.get("sunElevation",14))
            d=b.camera.getRelativeVector(b.render,p.Vec3(math.sin(az)*math.cos(el),
                                               math.cos(az)*math.cos(el),math.sin(el)))
            if d.y>.01:
                radius=math.tan(math.radians(env["sunSize"]*.5))/d.y
                data=p.GeomVertexData("disc",p.GeomVertexFormat.getV3c4(),p.Geom.UHStream)
                pt=p.GeomVertexWriter(data,"vertex")
                color=p.GeomVertexWriter(data,"color")
                tri=p.GeomTriangles(p.Geom.UHStream)
                for j in range(48):
                    angle=math.tau*j/48
                    pt.addData3(d.x/d.y+radius*math.cos(angle),1,d.z/d.y+radius*math.sin(angle))
                    color.addData4(*env.get("sunColor",[1,.92,.65]),1)
                    if j>=2:
                        tri.addVertices(0,j-1,j)
                self.background(data,tri,1)
        if env.get("fog"):
            card=p.CardMaker("fog")
            card.setFrame(-w*1.01,w*1.01,-h*1.01,h*1.01)
            layer=card.generate()
            count=8
            alpha=1-(1-env["fog"])**(1/count)
            for j in range(count):
                distance=max(.36,env.get("fogDistance",90)*(j+1)/count)
                plane=self.root.attachNewNode(layer.makeCopy())
                plane.setScale(distance)
                plane.setY(distance)
                # La bruma comparte el bin transparente para intercalarse por profundidad
                # con entidades semitransparentes y partículas.
                plane.setBin("transparent",0)
                plane.setTransparency(p.TransparencyAttrib.MAlpha)
                plane.setColor(*env.get("fogColor",env["sky"]),alpha)

    def background(self,data,tri,order):
        geom=p.Geom(data)
        geom.addPrimitive(tri)
        node=p.GeomNode("backdrop")
        node.addGeom(geom)
        part=self.root.attachNewNode(node)
        part.setDepthTest(False)
        part.setBin("background",order)

