import sys,os,site,time,math,random,subprocess as sp,json,statistics
from pathlib import Path
from math import sin,cos,pi,tau
site.addsitedir(str(Path(__file__).resolve().parent/'.deps'))
from panda3d.core import *
from direct.showbase.ShowBase import ShowBase
random.seed(35)
test='test' in sys.argv
W,H=(800,450) if test else (1920,1080)
loadPrcFileData('',f'load-display p3tinydisplay\nwindow-type offscreen\nwin-size {W} {H}\naudio-library-name null\nsync-video false\nmodel-cache-dir\n')
b=ShowBase(windowType="none")
sel=GraphicsPipeSelection.getGlobalPtr()
sel.makeModulePipe("p3tinydisplay")
b.pipe=sel.makePipe("TinyOffscreenGraphicsPipe")
b.openDefaultWindow(type="offscreen")
assert str(b.win.getGsg().getType())=='TinyGraphicsStateGuardian'
tex=Texture()
b.win.addRenderTexture(tex,GraphicsOutput.RTMCopyRam,GraphicsOutput.RTPColor)
b.setBackgroundColor(.49,.805,.914)
b.camLens.setNearFar(.15,350)
R=b.render
R.setTwoSided(True)
cream='fff1ce'; white='fff9e9'; glass='27526a'; dark='26394a'; red='db543b'; tile='be4936'; green='138774'; gold='ffb93d'
def rgb(c):
 return tuple(int(c[i:i+2],16)/255 for i in (0,2,4))
class Mesh:
 def __init__(self):
  self.data=GeomVertexData('city',GeomVertexFormat.getV3c4(),Geom.UHStatic)
  self.v=GeomVertexWriter(self.data,'vertex');self.c=GeomVertexWriter(self.data,'color')
  self.p=GeomTriangles(Geom.UHStatic);self.n=0
 def face(self,pts,col,k=1):
  r,g,bl=rgb(col)
  for pt in pts:
   self.v.addData3(*pt);self.c.addData4(min(1,r*k),min(1,g*k),min(1,bl*(.42+.58*k)),1)
  for i in range(2,len(pts)):self.p.addVertices(self.n,self.n+i-1,self.n+i)
  self.n+=len(pts)
 def finish(self,parent=R):
  geo=Geom(self.data);geo.addPrimitive(self.p)
  node=GeomNode('baked');node.addGeom(geo)
  return parent.attachNewNode(node)
m=Mesh()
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
box(0,0,-1,48,100,1,'d8bda0')
box(0,0,-.65,320,320,.05,'2aafbf')
for i in range(480):
 x=random.uniform(24,105);y=random.uniform(-45,98)
 box(x,y,-.58,random.uniform(.4,3),.13,.01,random.choice(['68d3ce','4ec5c8','9cddd3']))
for x in [-12,12]:
 box(x,0,0,5,99,.025,'576374')
 for j in range(-45,46,4):box(x,j,.028,.095,1.75,.009,cream)
for y in [-11,10]:
 box(0,y,.04,48,5,.014,'606978')
 for j in range(-22,24,4):box(j,y,.06,1.9,.1,.01,cream)
 for x in [-8,8,15.5,-15.5]:
  for i in range(7):box(x,y-1.86+i*.62,.06,1.8,.32,.01,white)
box(0,.5,.06,19,16,.18,cream)
box(0,.5,.24,18.5,15.5,.018,'efcfab')
for i in range(-8,9,2):box(i,.5,.26,.025,15.4,.005,'dfb998')
for j in range(-7,9,2):box(0,j,.26,18.45,.025,.005,'dfb998')
for x in [-9.2,9.2]:
 for y in [-7.1,8.1]:box(x,y,.26,.4,.4,.1,white)
# two timber piers with bollards
for yy in [-11,10]:
 for j in range(17):
  box(24.26+j*.53,yy,-.32,.51,3.26,.38,'bc8054')
 for j in range(4):
  for s in [-1,1]:cone(24.4+j*2.78,yy+s*1.6,-.67,.16,.14,1.18,'714732',8)
# distant islands, cumulus clouds
for i in range(32):
 x=random.uniform(-105,100);y=random.uniform(50,86)
 if i>21:x,y=random.uniform(74,95),random.uniform(-62,55)
 cone(x,y,-.7,random.uniform(12,24),3,random.uniform(6,18),random.choice(['7baaa9','93bab1','80b5b0']),9)
for i in range(26):
 x=random.uniform(-120,120);y=random.uniform(52,105);z=random.uniform(14,32)
 for j in range(3):ball(x+j*4,y,z,4.2,random.uniform(1.3,3.2),'ffffff')
# sailboats
for x,y,s in [(30,4,1),(38,21,1.4),(50,9,1.2),(34,-16,1),(64,36,1.8)]:
 cone(x,y,-.62,.8*s,1.2*s,.56*s,white,8,2)
 box(x,y,-.4,.09,.09,6*s,dark)
 for sign,c in [(-1,white),(1,gold)]:
  m.face([(x,y+.1*sign,0),(x,y+1.9*sign*s,0),(x,y+.1*sign,5.3*s if sign<0 else 4*s)],c)
# buildings with pitched tiled roofs, storefronts
def house(x,y,w,d,f,c,awning):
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
 z=.28 if abs(x)<9 else .09
 disk(x+.68,y+.54,z+.01,1.88,'b4967c',.7)
 cone(x,y,z,1.26,1.24,.38,cream)
 cone(x,y,z+.38,1.15,1.15,.1,'619558')
 cone(x,y,z,.26,.16,3.7,'875237',8)
 for dx,dy,h,r,c in [(0,0,4.23,1.44,'459346'),(.71,.26,3.1,1.05,'258057'),(-.69,-.3,3.43,1.08,'83b53d')]:
  ball(x+dx,y+dy,z+h,r,r*1.1,c)
for x in [-8.6,8.6]:
 for y in [-6.6,2.7,7.2]:
  cone(x,y,.26,.17,.065,3.4,dark,8)
  cone(x,y,3.62,.16,.33,.62,'ffdc85',6)
  cone(x,y,4.24,.42,.04,.36,dark,6)
for x in [-4.7,4.7]:
 for y in [-4,4.7]:
  disk(x+.22,y+.19,.28,1.35,"c39978",.34)
  for dx in [-.8,.8]:box(x+dx,y,.28,.13,.49,.52,dark)
  for i in range(3):box(x,y+.19*(i-1),.79,2.3,.16,.11,'a45a35')
  box(x,y+.27,.89,2.3,.12,.42,'b9673a')
# fountain and mosaic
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
m.finish()
cars=[];people=[];drops=[]
for j,c in enumerate([red,gold,'25b4ae',cream,'4474b7','ec7050']):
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
 if t<4:
  q=t/4;pos=(22-q*17,-44+q*9,32-q*9);target=(-1,5,9.15);f=66
 elif t<8:
  q=(t-4)/4;pos=(-5.6+q*10.7,-8.4,2.48+q*1.45);target=(0,1,2.5+q*1.35);f=70
 else:
  q=(t-8)/4;pos=(-16+q*7,-13-q*13,14+q*14);target=(4+q*7,10,11.4-q*1.7);f=76
 b.camera.setPos(*pos);b.camera.lookAt(*target);b.camLens.setFov(f)
 b.graphicsEngine.renderFrame()
 return bytes(tex.getRamImageAs('RGB'))
if test:
 from PIL import Image
 sheet=Image.new('RGB',(1200,675))
 for j,i in enumerate([0,48,95,96,144,191,192,240,287]):
  img=Image.frombytes('RGB',(W,H),frame(i)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
  sheet.paste(img.resize((400,225)),(j%3*400,j//3*225))
 sheet.save('test.png')
 sys.exit()

import psutil
out='Puerto-del-Sol.mp4'
clock=time.perf_counter
begin=clock()
cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-framerate','24','-i','pipe:0','-vf','vflip,scale=1280:720:flags=lanczos:out_color_matrix=bt709,format=yuv420p','-filter_threads','1','-c:v','libx264','-threads','1','-preset','veryfast','-crf','17','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',out]
p=sp.Popen(cmd,stdin=sp.PIPE)
aff=psutil.Process(p.pid).cpu_affinity()
assert len(aff)==2
times=[]
for i in range(288):
 start=clock()
 raw=frame(i)
 times.append(clock()-start)
 p.stdin.write(raw)
p.stdin.close()
assert p.wait()==0
done=clock()
probe=json.loads(sp.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v','-show_entries','stream=codec_name,r_frame_rate,width,height,nb_read_frames,duration','-of','json',out]))['streams'][0]
assert int(probe['nb_read_frames'])==288 and probe['width']==1280 and probe['height']==720
metrics=dict(backend=str(b.win.getGsg().getType()),panda=PandaSystem.getVersionString(),affinity=aff,internal=[W,H],video=probe,bytes=os.stat(out).st_size,draw_read_s=sum(times),median_frame_ms=statistics.median(times)*1000,p95_frame_ms=sorted(times)[273]*1000,draw_encode_s=done-begin,verify_s=clock()-done)
Path('toma.json').write_text(json.dumps(metrics,indent=2))


