import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from motor.scene import Scene
from motor.spatial import corners, dot
from motor.director import places

WORLD=ROOT/"mundos"/"puerto-del-sol"
GLB=ROOT/"modelos"/"globo.glb"


class AgentWorkflow(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work=Path(tmp.name)
        self.plan=self.work/"plan.json"
        self.cli("new","-o",self.plan)

    def cli(self,cmd,*args,fail=False):
        params=[sys.executable,"-S",ROOT/"cine.py",cmd,WORLD]
        if cmd!="new":
            params.extend(["-p",self.plan])
        run=subprocess.run([*map(str,params),*map(str,args)],cwd=self.work,capture_output=True,text=True)
        self.assertEqual(run.returncode,int(fail),run.stderr+run.stdout)
        return json.loads(run.stdout)

    def add(self,*args):
        return self.cli("import","--file",GLB,"--id","balloon","--on","auto","--height",2.4,"--near","fuente",*args)

    def test_import_place_and_pack(self):
        original=self.plan.read_bytes()
        a=self.add("--dry-run")
        self.assertFalse(a["saved"])
        self.assertEqual(self.plan.read_bytes(),original)
        self.assertFalse((self.work/"assets").exists())
        b=self.add()
        self.assertEqual(a["pos"],b["pos"])
        self.assertEqual(b["placement"]["surface"],"plaza")
        data=self.cli("query","--id","balloon")["results"][0]
        self.assertAlmostEqual(data["pos"][2],.26)
        self.assertAlmostEqual(data["height"],2.4)
        search=self.cli("find","--id","balloon","--on","plaza","--until",12)
        dest=self.cli("place","--id","balloon","--on","plaza","--until",12,"--pick",2)
        self.assertEqual(search["placement"]["candidates"][1]["pos"],dest["pos"])
        self.cli("clone","--id","balloon","--as","twin","--at",5,6,7)
        self.cli("edit","--id","twin","--pitch",30,"--height",4,"--face","torre")
        self.assertAlmostEqual(self.cli("query","--id","twin")["results"][0]["height"],4)
        self.cli("pack","-o","scene.zip")
        with zipfile.ZipFile(self.work/"scene.zip") as z:
            self.assertEqual(len([n for n in z.namelist() if n.endswith(".glb")]),1)
            z.extractall(self.work/"unpacked")
        self.cli("delete","--id","twin")
        self.assertNotIn("twin",json.loads(self.plan.read_text())["create"])
        next((self.work/"assets").glob("*.glb")).write_bytes(b"broken")
        self.cli("inspect",fail=True)
        subprocess.run([sys.executable,"-S",str(ROOT/"cine.py"),"preview","world","-p","plan.json","-o","out.png"],
                       cwd=self.work/"unpacked",check=True,capture_output=True)
        self.assertTrue((self.work/"unpacked/out.png").exists())

    def test_failed_import_preserves_files(self):
        damaged=self.work/"wrong.glb"
        damaged.write_bytes(b"not a model"*10)
        old=self.plan.read_bytes()
        for model in (damaged,GLB):
            self.cli("import","--file",model,"--id","x","--height",200,"--on","plaza",fail=True)
        self.assertEqual(self.plan.read_bytes(),old)
        self.assertFalse((self.work/"assets").exists())

    def test_director(self):
        self.add()
        self.cli("edit","--id","balloon","--key",25,"--lift",6,"--roll",30)
        self.cli("shot","--id","balloon","--style","orbit","--reset","--frames",32)
        scene=Scene(WORLD,json.loads(self.plan.read_text()),self.work)
        self.assertAlmostEqual(scene.state(25)["balloon"]["pos"][2],6.26)
        import math
        def normalize(a):
            return [x/math.hypot(*a) for x in a]
        for frame in (0,17,31):
            state=scene.state(frame)
            for aspect in (16/9,9/16):
                eye,target,fov=scene.camera(frame,state,aspect)
                forward=normalize([x-y for x,y in zip(target,eye)])
                x,y,z=forward
                right=normalize([y,-x,0])
                up=normalize([-x*z,-y*z,x*x+y*y])
                for p in corners(state["balloon"],scene.items["balloon"]["bounds"]):
                    d=[a-b for a,b in zip(p,eye)]
                    depth=dot(d,forward)
                    self.assertGreater(depth,.35)
                    factor=depth*math.tan(math.radians(fov)/2)*.72001
                    self.assertLessEqual(max(abs(dot(d,right)),aspect*abs(dot(d,up))),factor)
        self.cli("delete","--id","balloon",fail=True)
        self.cli("shot","--id","missing","--style","wide",fail=True)

    def test_moving_obstacle(self):
        w={"format":1,"name":"Taller","sky":[0,0,0],"fps":10,"frames":3,"up":"Z","units":"m",
           "shots":[dict(start=0,pos=[4,5,6],target="table",fov=60)],"entities":{}}
        for key,width,x,z in (("table",2,0,0),("product",1,4,1),("block",2,-4,1)):
            w["entities"][key]=dict(kind="solid",pos=[x,0,z],box=[width,width,1],color=[1,1,1])
        (self.work/"world.json").write_text(json.dumps(w))
        base=Scene(self.work)
        base.plan["changes"]["block"]={"offset":{"keys":[[0,[0,0,0]],[2,[8,0,0]]]}}
        scene=Scene(self.work,base.plan)
        def search(end):
            return places(scene,"product","table",0,end,None,.1,.2,3)["free"]
        self.assertGreater(search(0),0)
        self.assertEqual(search(2),0)

