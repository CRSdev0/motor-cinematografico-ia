"""Publica datos inertes desde la geometría de la prueba original. Solo para el autor."""
from pathlib import Path
import random, math, gzip, json, hashlib
from math import sin, cos, pi, tau

root=Path(__file__).resolve().parents[1]/'mundos'/'puerto-del-sol'
root.mkdir(parents=True,exist_ok=True)
random.seed(35)
entities={}
meshes={}
motion={}
counts={}
def begin(kind,origin=(0,0,0),name=None,**props):
 global current
 counts[kind]=counts.get(kind,0)+1
 current=name or f'{kind}-{counts[kind]:02}'
 assert current not in entities
 entities[current]=dict(kind=kind,pos=origin,**props)
 meshes[current]=[]

class Part:
 def __init__(self,index):
  self.index=index
  self.pos=(0,0,0)
  self.heading=self.roll=0
  self.visible=True
 def setPos(self,*p):self.pos=p
 def setH(self,h):self.heading=h
 def setR(self,h):self.roll=h
 def hide(self):self.visible=False
 def show(self):self.visible=True

class Mesh:
 def __init__(self):self.faces=[]
 def face(self,pts,col,k=1):
  if self is static:
   if not meshes[current]:meshes[current].append([])
   origin=entities[current]['pos']
   dest=meshes[current][0]
  else:
   dest=self.faces;origin=(0,0,0)
  rgb=[min(255,round(int(col[i:i+2],16)*(k if i!=4 else .42+.58*k))) for i in (0,2,4)]
  dest.append([rgb,[[round(v-o,5) for v,o in zip(p,origin)] for p in pts]])
 def finish(self,parent=None):
  idx=len(meshes[current]);meshes[current].append(self.faces)
  part=Part(idx);parts.setdefault(current,[]).append(part)
  return part
parts={}
static=m=Mesh()
cream='fff1ce'; white='fff9e9'; glass='27526a'; dark='26394a'; red='db543b'; tile='be4936'; green='138774'; gold='ffb93d'
def box(x,y,z,w,d,h,c,k=1):
 a=x-w/2;u=x+w/2;l=y-d/2;v=y+d/2;t=z+h
 p=[(a,l,z),(u,l,z),(u,v,z),(a,v,z),(a,l,t),(u,l,t),(u,v,t),(a,v,t)]
 for ids,s in [((0,1,5,4),.96),((1,2,6,5),.73),((2,3,7,6),.64),((3,0,4,7),.86),((4,5,6,7),1.06),((0,1,2,3),.55)]:
  m.face([p[i] for i in ids],c,s*k)
def ring(x,y,z,r,ry,n):
 return [(x+r*cos(tau*i/n),y+ry*sin(tau*i/n),z) for i in range(n)]
def cone(x,y,z,r,s,h,c,n=12,aspect=1):
 a=ring(x,y,z,r,r*aspect,n);d=ring(x,y,z+h,s,s*aspect,n)
 for i in range(n):m.face([a[i-1],a[i],d[i],d[i-1]],c,.81-.19*sin((i-.5)*tau/n+.55))
 if s:m.face(d,c,1.04)
def disk(x,y,z,r,c,aspect=1,n=16):m.face(ring(x,y,z,r,r*aspect,n),c)
def ball(x,y,z,r,h,c):
 for j in range(4):
  a=j*pi/4-pi/2;d=a+pi/4
  cone(x,y,z+h*sin(a),r*cos(a),r*cos(d),h*(sin(d)-sin(a)),c,8)
# waterfront, roads and promenade
begin('land',name='suelo')
box(0,0,-1,48,100,1,'d8bda0')
begin('water',name='mar')
box(0,0,-.65,320,320,.05,'2aafbf')
for i in range(480):
 x=random.uniform(24,105);y=random.uniform(-45,98)
 box(x,y,-.58,random.uniform(.4,3),.13,.01,random.choice(['68d3ce','4ec5c8','9cddd3']))
for x in [-12,12]:
 begin('road',(x,0,0))
 box(x,0,0,5,99,.025,'576374')
 for j in range(-45,46,4):box(x,j,.028,.095,1.75,.009,cream)
for y in [-11,10]:
 begin('road',(0,y,0))
 box(0,y,.04,48,5,.014,'606978')
 for j in range(-22,24,4):box(j,y,.06,1.9,.1,.01,cream)
 for x in [-8,8,15.5,-15.5]:
  for i in range(7):box(x,y-1.86+i*.62,.06,1.8,.32,.01,white)
begin('square',(0,.5,0),'plaza',label='Plaza del reloj',surfaceZ=.26)
box(0,.5,.06,19,16,.18,cream)
box(0,.5,.24,18.5,15.5,.018,'efcfab')
for i in range(-8,9,2):box(i,.5,.26,.025,15.4,.005,'dfb998')
for j in range(-7,9,2):box(0,j,.26,18.45,.025,.005,'dfb998')
for x in [-9.2,9.2]:
 for y in [-7.1,8.1]:box(x,y,.26,.4,.4,.1,white)
# two timber piers with bollards
for yy in [-11,10]:
 begin('pier',(24,yy,0))
 for j in range(17):
  box(24.26+j*.53,yy,-.32,.51,3.26,.38,'bc8054')
 for j in range(4):
  for s in [-1,1]:cone(24.4+j*2.78,yy+s*1.6,-.67,.16,.14,1.18,'714732',8)
# distant islands, cumulus clouds
begin('landscape',name='islas')
for i in range(32):
 x=random.uniform(-105,100);y=random.uniform(50,86)
 if i>21:x,y=random.uniform(74,95),random.uniform(-62,55)
 cone(x,y,-.7,random.uniform(12,24),3,random.uniform(6,18),random.choice(['7baaa9','93bab1','80b5b0']),9)
begin('sky',name='nubes')
for i in range(26):
 x=random.uniform(-120,120);y=random.uniform(52,105);z=random.uniform(14,32)
 for j in range(3):ball(x+j*4,y,z,4.2,random.uniform(1.3,3.2),'ffffff')
# sailboats
for x,y,s in [(30,4,1),(38,21,1.4),(50,9,1.2),(34,-16,1),(64,36,1.8)]:
 begin('sailboat',(x,y,-.62))
 cone(x,y,-.62,.8*s,1.2*s,.56*s,white,8,2)
 box(x,y,-.4,.09,.09,6*s,dark)
 for sign,c in [(-1,white),(1,gold)]:
  m.face([(x,y+.1*sign,0),(x,y+1.9*sign*s,0),(x,y+.1*sign,5.3*s if sign<0 else 4*s)],c)
# buildings with pitched tiled roofs, storefronts
def house(x,y,w,d,f,c,awning):
 begin('building',(x,y,0),floors=f)
 h=3*f+.45;front=y-d/2
 box(x,y,0,w,d,h,c)
 for z in [.13,3.08,h-.3]:box(x,y,z,w+.16,d+.16,.2,cream)
 for side in [-1,1]:
  for j in range(f):
   for a in [-1.4,1.4]:
    xx=x+side*(w/2+.02)
    box(xx,y+a,1+j*3,.09,1.15,1.48,glass)
    box(xx,y+a,.92+j*3,.18,1.42,.13,cream)
    box(xx,y+a,1+j*3,.12,.07,1.5,cream)
 for a in range(3):
  xx=x+(a-1)*w*.295
  box(xx,front-.04,.14,w*.245,.14,2.38,glass)
  box(xx,front-.15,.16,.07,.06,2.35,cream)
  for j in range(1,f):
   z=j*3+.82
   box(xx,front-.035,z-.08,1.23,.15,1.88,cream)
   box(xx,front-.13,z,1,.1,1.68,glass)
   box(xx,front-.19,z+.96,1.02,.06,.075,white)
   box(xx,front-.19,z,.065,.06,1.68,white)
   for side in [-1,1]:box(xx+side*.69,front-.17,z,.26,.11,1.67,green)
   box(xx,front-.2,z-.17,1.57,.42,.16,white)
   if (a+j)%2==0:
    box(xx,front-.39,z,1.08,.23,.28,'459651')
    for i in range(4):box(xx-.42+.28*i,front-.42,z+.26,.16,.2,.16,red)
 for i in range(12):
  u=x-w/2+i*w/12;v=u+w/12;co=awning if i%2==0 else white
  m.face([(u,front,3),(v,front,3),(v,front-1.1,2.62),(u,front-1.1,2.62)],co)
  box((u+v)/2,front-1.1,2.38,v-u,.065,.25,co)
 box(x,y,h,w+.52,d+.48,.25,tile)
 for side in [-1,1]:
  a=x+side*(w/2+.26)
  m.face([(a,front-.24,h+.24),(a,y+d/2+.24,h+.24),(x,y+d/2+.24,h+1.92),(x,front-.24,h+1.92)],'e76542',.83 if side>0 else 1)
 for yy in [front-.24,y+d/2+.24]:
  m.face([(x-w/2-.26,yy,h+.24),(x+w/2+.26,yy,h+.24),(x,yy,h+1.92)],cream)
 box(x,y,h+1.9,.23,d+.6,.15,tile)
 box(x+w*.28,y+1,h+.62,.65,.66,1.5,c)
 box(x+w*.28,y+1,h+2.1,.8,.8,.16,tile)
palette=['ffb45a','f48266','8cc8b4','ffdc91','e9a597','fee2b5','87c6d4']
for y in [17,25,33,41]:
 for i in range(-5,3):
  if y==17 and i==-1:continue
  house(3.5+i*7,y,6.8,6,random.choice([2,3,3,4]),random.choice(palette),random.choice([red,green,'3678ac']))
for x in [-18.2,-25.5]:
 for y in [-23,-15,-4,4]:house(x,y,6.9,6.8,3,random.choice(palette),red)
for x in [-6,1,8,18]:house(x,-20,6.7,6,2,random.choice(palette),green)

# bell tower
X=-3.5;Y=16.6
begin('building',(X,Y,0),'torre',label='Torre del reloj',tags=['clock','landmark'])
box(X,Y,0,5.6,5.6,14,'ffcc75')
for z in [.2,4,9,13.5,14.1,17.45]:box(X,Y,z,6.12,6.12,.34,cream)
for i in [-1,1]:
 for j in [-1,1]:
  box(X+i*2.6,Y+j*2.6,0,.54,.54,17.6,cream)
  box(X+i*1.95,Y+j*1.95,14,.38,.38,3.5,'ffbf71')
for i in [-1,1]:box(X+i*1.32,Y-2.84,5,.84,.14,2.9,glass)
box(X,Y-2.84,0,2.3,.2,3.7,'713c34')
cone(X,Y,17.8,4.4,0,5,'198c8c',8)
ball(X,Y,22.8,.4,.46,gold)
box(X,Y,22.8,.085,.085,2,dark)
m.face([(X,Y,24.8),(X+2,Y,24.3),(X,Y,23.9)],red)
for ax,ay in [(0,-1),(1,0),(-1,0)]:
 def clock(u,v,t):return (X+ax*t-ay*u,Y+ay*t+ax*u,11.45+v)
 for r,c,t in [(1.99,dark,2.86),(1.81,white,2.9)]:
  m.face([clock(r*sin(i*tau/36),r*cos(i*tau/36),t) for i in range(36)],c)
 for i in range(12):
  a=i*pi/6
  m.face([clock(r*sin(a+k),r*cos(a+k),2.94) for r,k in [(1.37,-.045),(1.68,-.045),(1.68,.045),(1.37,.045)]],dark)
 for a,l in [(-.91,.95),(1.08,1.4)]:
  m.face([clock(-.14,0,3),clock(l*sin(a),l*cos(a),3),clock(.14,0,3),clock(0,-.25,3)],dark)
# greenery and lamps
for x,y in [(-7,-5),(7,-5),(-7,5),(7,5),(-7,0),(7,0)]+[(21,j) for j in range(-26,40,6)]+[(-15,j) for j in range(-8,11,6)]:
 begin('tree',(x,y,0))
 z=.28 if abs(x)<9 else .09
 disk(x+.68,y+.54,z+.01,1.88,'b4967c',.7)
 cone(x,y,z,1.26,1.24,.38,cream)
 cone(x,y,z+.38,1.15,1.15,.1,'619558')
 cone(x,y,z,.26,.16,3.7,'875237',8)
 for dx,dy,h,r,c in [(0,0,4.23,1.44,'459346'),(.71,.26,3.1,1.05,'258057'),(-.69,-.3,3.43,1.08,'83b53d')]:
  ball(x+dx,y+dy,z+h,r,r*1.1,c)
for x in [-8.6,8.6]:
 for y in [-6.6,2.7,7.2]:
  begin('lamp',(x,y,.26))
  cone(x,y,.26,.17,.065,3.4,dark,8)
  cone(x,y,3.62,.16,.33,.62,'ffdc85',6)
  cone(x,y,4.24,.42,.04,.36,dark,6)
for x in [-4.7,4.7]:
 for y in [-4,4.7]:
  begin('bench',(x,y,.28))
  disk(x+.22,y+.19,.28,1.35,"c39978",.34)
  for dx in [-.8,.8]:box(x+dx,y,.28,.13,.49,.52,dark)
  for i in range(3):box(x,y+.19*(i-1),.79,2.3,.16,.11,'a45a35')
  box(x,y+.27,.89,2.3,.12,.42,'b9673a')
# fountain and mosaic
begin('fountain',name='fuente',label='Fuente de la plaza',tags=['water','landmark'])
disk(.75,.64,.272,3.74,"b98f70",.94,32);disk(0,0,.275,3.9,'be7858',1,32);disk(0,0,.28,3.65,cream,1,32)
for i in range(24):disk(3.34*cos(tau*i/24),3.34*sin(tau*i/24),.29,.16,green)
for z,r,s,h,c in [(.29,2.9,2.9,.3,'d8aa82'),(.59,2.85,2.69,.57,cream),(1.16,2.8,2.8,.2,white),(1.36,2.52,2.52,.03,'33c9cd'),(1.39,.82,.34,1.28,'d69d68'),(2.65,.38,1.38,.44,cream),(3.09,1.38,1.38,.15,white),(3.24,1.22,1.22,.04,'4cdae2')]:
 cone(0,0,z,r,s,h,c,32)
for i in range(12):
 a=tau*i/12
 for j in range(7):
  def jet(t,u):
   r=1.16+t*.95
   return r*cos(a+u),r*sin(a+u),3.29+.68*t-2.56*t*t
  m.face([jet(j/7,-.044),jet(j/7,.044),jet((j+1)/7,.044),jet((j+1)/7,-.044)],'89ede8')
cone(0,0,3.28,.22,.06,1.31,'a7f5ea')
cars=[];people=[];drops=[]
for j,c in enumerate([red,gold,'25b4ae',cream,'4474b7','ec7050']):
 begin('car',clip='drive')
 m=Mesh()
 disk(.24,.1,.082,2.25,'394654',.48)
 box(0,0,.39,3.55,1.63,.76,c)
 box(-.12,0,1.15,2.07,1.47,.77,glass)
 box(-.12,0,1.89,2.17,1.55,.13,white)
 for x in [-1.14,0,.9]:box(x,0,1.15,.12,1.51,.8,c)
 for y in [-.84,.84]:
  for x in [-1.13,1.13]:
   for rad,co,dy in [(.423,dark,1),(.225,cream,1.02)]:
    m.face([(x+rad*cos(a*pi/8),y*dy,.5+rad*sin(a*pi/8)) for a in range(16)],co)
 for y in [-.53,.53]:box(1.79,y,.75,.08,.34,.24,white)
 cars.append(m.finish())
for j in range(14):
 begin('person',clip='walk')
 m=Mesh();skin=random.choice(['a95b38','ffb17c','ce8256'])
 disk(.19,.12,.015,.51,'af8c76',.49)
 cone(0,0,.68,.26,.215,.63,random.choice([red,green,gold,'4284ad','e66480',white]),8)
 ball(0,0,1.52,.226,.25,skin)
 ball(0,0,1.66,.245,.164,random.choice(['562e25','302631','b46531']))
 if j%3==0:cone(0,0,1.69,.34,.2,.15,gold)
 actor=m.finish();limbs=[]
 for s in [-1,1]:
  for arm in [False,True]:
   m=Mesh();l=.55 if arm else .68
   box(0,0,-l,.118 if arm else .152,.145,l,skin if arm else dark)
   if not arm:box(.037,0,-l,.24,.16,.12,'543635')
   leg=m.finish(actor);leg.setPos(0,s*(.268 if arm else .115),1.21 if arm else .73);limbs.append(leg)
 people.append((actor,limbs))
for j in range(42):
 begin('particle',clip='spray',parent='fuente')
 m=Mesh();ball(0,0,0,.06,.09,white);drops.append(m.finish())
def frame(i):
 t=i/24
 for j,car in enumerate(cars):
  s=(-1)**j;u=t*4.3+[2,-19,-29,-48,-7,-30][j]
  if j<4:
   car.hide() if abs(u)>22 else car.show();car.setPos(s*u,-11-s*1.17,.02);car.setH(0 if s==1 else 180)
  else:
   car.setPos(12+s*1.12,s*u,0);car.setH(90*s)
 for j,(p,limbs) in enumerate(people):
  phase=t*.188+j*1.547;u=7.93*sin(phase);s=1 if cos(phase)>0 else -1
  if j<8:
   p.setPos(u,(-6.36 if j<4 else 6.65)+(1 if j%4<2 else -1)*.35,.28);p.setH(0 if s>0 else 180)
  else:
   p.setPos((5.92 if j<11 else -5.92)+(-1)**j*.23,u*.68,.28);p.setH(90*s)
  for k,l in enumerate(limbs):l.setR(30*sin(6*t+j)*[1,-1,-1,1][k])
 for j,p in enumerate(drops):
  v=(t*1.3+j*.153)%1;r=.13+v*.91;a=j*2.4
  p.setPos(r*cos(a),r*sin(a),3.3+5.93*v*(1-v))

for i in range(288):
 frame(i)
 for key,group in parts.items():
  first=group[0]
  if not i:
   entities[key]['pos']=first.pos
   entities[key]['joints']=[p.pos for p in group[1:]]
  motion.setdefault(key,[]).append([*[round(v,5) for v in first.pos],first.heading,first.visible,*[round(p.roll,4) for p in group[1:]]])
for key,group in meshes.items():
 points=[]
 for index,faces in enumerate(group):
  v=entities[key]['joints'][index-1] if index else (0,0,0)
  points.extend([tuple(a+b for a,b in zip(pt,v)) for _,pts in faces for pt in pts])
 entities[key]['bounds']=[[round(fn(axis),5) for axis in zip(*points)] for fn in (min,max)]
def shot(start,pos,end,target,look,fov):
 return dict(start=start,pos=pos,endPos=end,target=target,endTarget=look,fov=fov)
shots=[shot(0,[22,-44,32],[5,-35,23],[-1,5,9.15],[-1,5,9.15],66),
       shot(96,[-5.6,-8.4,2.48],[5.1,-8.4,3.93],[0,1,2.5],[0,1,3.85],70),
       shot(192,[-16,-13,14],[-9,-26,28],[4,10,11.4],[11,10,9.7],76)]
world=dict(format=1,name='Puerto del Sol',units='m',up='Z',fps=24,frames=288,sky=[.49,.805,.914],
           landmarks=['plaza','fuente','torre','mar'],shots=shots,entities=entities)
for filename,obj in [('world.json',world),('geometry.json.gz',meshes),('motion.json.gz',motion)]:
 data=json.dumps(obj,ensure_ascii=False,indent=2 if filename=='world.json' else None).encode()
 (root/filename).write_bytes(gzip.compress(data,mtime=0) if filename.endswith('gz') else data)
print(counts)

