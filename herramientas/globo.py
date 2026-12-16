"""Recurso original GLB 2.0. Usa Y arriba y materiales de color plano."""
import json
import math
from pathlib import Path
import struct

out=Path(__file__).resolve().parents[1]/"modelos"/"globo.glb"
out.parent.mkdir(exist_ok=True)
colors=["e63529","ffbd36","ffefc2","126978","442432","c07534","ff7928"]
doc=dict(asset={"version":"2.0","generator":"Puerto del Sol"},scene=0,scenes=[{"nodes":[0]}],
         nodes=[dict(name="Amanecer",children=[1,2]),dict(mesh=0,name="Vela"),dict(mesh=1,name="Gondola")],
         buffers=[],accessors=[],bufferViews=[],materials=[],meshes=[])
blob=bytearray()
for c in colors:
    col=[(int(c[i:i+2],16)/255)**2.2 for i in (0,2,4)]
    doc["materials"].append(dict(pbrMetallicRoughness=dict(baseColorFactor=col+[1],metallicFactor=0),doubleSided=True))

def point(a,r,y):
    return (r*math.cos(a),y,r*math.sin(a))

def quad(mat,a,b,c,d):
    groups.setdefault(mat,[]).extend([a,b,c,a,c,d])

def finish():
    primitives=[]
    for mat,pts in groups.items():
        offset=len(blob)
        for p in pts:
            blob.extend(struct.pack("<fff",*p))
        idx=len(doc["accessors"])
        doc["accessors"].append(dict(bufferView=idx,componentType=5126,count=len(pts),type="VEC3",
                                     min=list(map(min,zip(*pts))),max=list(map(max,zip(*pts)))))
        doc["bufferViews"].append(dict(buffer=0,byteOffset=offset,byteLength=len(blob)-offset,target=34962))
        primitives.append(dict(attributes={"POSITION":idx},material=mat))
    doc["meshes"].append(dict(primitives=primitives))

groups={}
rings=[(.74,.245),(.82,.26),(1.02,.42),(1.39,.75),(1.65,.9),(1.86,.97),(2.09,1),(2.38,.96),(2.62,.84),(2.83,.64),(2.99,.34),(3.04,.15),(3.045,0)]
for i in range(48):
    a=i*math.tau/48
    b=(i+1)*math.tau/48
    for j,((y,r),(z,s)) in enumerate(zip(rings,rings[1:])):
        mat=[3,1,0,2][(i//3)%4]
        if j in (0,4,6,10,11):mat=3 if j in (0,11) else 1
        if j==5:mat=2 if i//3%2==0 else 0
        def v(k,angle,r,h):
            return point(angle,r*(.963 if k%3==0 else 1),h)
        quad(mat,v(i,a,r,y),v(i,a,s,z),v(i+1,b,s,z),v(i+1,b,r,y))
finish()
groups={}
def cylinder(cx,cz,y,z,r,s,mat,n):
    for i in range(n):
        def p(j,h,r):
            x,_,q=point(math.tau*j/n+math.pi/4,r,h)
            return (cx+x,h,q+cz)
        quad(mat,p(i,y,r),p(i,z,s),p(i+1,z,s),p(i+1,y,r))
        quad(mat,p(i,z,s),p(i+1,z,s),(cx,z,cz),(cx,z,cz))
for x in (-.142,.142):
    for z in (-.142,.142):
        cylinder(x,z,.23,.81,.013,.013,4,6)
for j in range(6):
    cylinder(0,0,j*.05,j*.05+.05,.17+j*.009,.179+j*.009,4 if j in (0,5) else 5,4)
cylinder(0,0,.54,.60,.08,.08,4,8)
cylinder(0,0,.60,.81,.07,.035,6,8)
finish()
doc["buffers"].append(dict(byteLength=len(blob)))
data=json.dumps(doc).encode()
data+=b" "*(-len(data)%4)
out.write_bytes(struct.pack("<4sIII4s",b"glTF",2,len(blob)+len(data)+28,len(data),b"JSON")+data+struct.pack("<I4s",len(blob),b"BIN\0")+blob)

