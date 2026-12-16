"""Regresiones CLI sin interfaz gráfica para visibilidad, barridos y reparación."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from motor.scene import Scene


def box(pos,dims):
    return dict(kind="prop",pos=pos,box=dims,color=[.8,.4,.2])


class Studio(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)/"studio"
        self.base.mkdir()
        self.plan=self.base.parent/"demo.json"
        self.data=dict(format=1,units="m",up="Z",name="Estudio",fps=24,frames=4,
                       sky=[.6,.7,.8],entities={"hero":box([0,0,0],[2,2,2])},
                       shots=[dict(start=0,pos=[0,-9,1],target="hero",fov=55)])

    def publish(self,changes=None):
        (self.base/"world.json").write_text(json.dumps(self.data))
        plan=Scene(self.base).plan
        plan.pop("profile")  # Simular planes anteriores a 0.6
        if changes:
            plan["changes"]=changes
        self.plan.write_text(json.dumps(plan))

    def run_tool(self,cmd,*args,fail=False):
        run=subprocess.run([sys.executable,"-S",str(ROOT/"cine.py"),cmd,"studio","-p","demo.json",*map(str,args)],
                           cwd=self.base.parent,text=True,capture_output=True)
        self.assertEqual(run.returncode,int(fail),run.stderr+run.stdout)
        return json.loads(run.stdout)

class Review(Studio):
    def test_partial_and_opaque(self):
        self.data["entities"]["wall"]=box([1,-4,-1],[2,.3,4])
        self.publish()
        m=self.run_tool("audit","-f",0)["shots"][0]["measurement"]
        self.assertAlmostEqual(m["visible"],.5,delta=.04)
        self.assertEqual(m["blockers"]["wall"],m["isolated"]-m["pixels"])
        self.data["entities"]["wall"]=box([0,-4,-1],[4,.3,4])
        self.publish()
        blocked=self.run_tool("audit","-f",0)["shots"][0]["measurement"]
        self.assertEqual(blocked["visible"],0)
        self.assertIn("OCCLUDED",blocked["issues"])

    def test_transparency_in_audit_and_fix(self):
        self.data["entities"]["wall"]=box([1,-4,-1],[2,.3,4])
        self.data["frames"]=2
        self.publish({"wall":{"alpha":.05}})
        result=self.run_tool("audit","-f",0)
        self.assertEqual(result["maskMode"],"alpha")
        m=result["shots"][0]["measurement"]
        self.assertGreater(m["visible"],.9)
        self.assertLess(m["visible"],.97)
        self.assertEqual(result["shots"][0]["before"]["issues"],{})
        self.assertAlmostEqual(m["pixels"]+m["blockers"]["wall"],m["isolated"],places=2)
        fixed=self.run_tool("fix")
        self.assertEqual(fixed["status"],"pass")
        self.assertEqual(fixed["changed"],[])
        self.assertIsNone(fixed["output"])
        self.publish()
        opaque=self.run_tool("audit","-f",0)
        self.assertLess(opaque["shots"][0]["measurement"]["visible"],.55)
        self.assertIn("OCCLUDED",opaque["shots"][0]["before"]["issues"])
        fixed=self.run_tool("fix")
        self.assertEqual(fixed["status"],"pass")
        self.assertEqual(fixed["changed"],[0])

    def test_particle_occlusion_in_audit_and_fix(self):
        self.data["frames"]=2
        self.publish()
        self.run_tool("emit","smoke","--shape","point","--style","quad","--start",0,"--burst",1,"--rate",0,
                      "--life",3,"--speed",0,"--spread",0,"--variation",0,"--gravity",0,0,0,"--drag",0,
                      "--turbulence",0,"--pos",0,-6,1,"--size",4,4,"--alpha",1,1,"--colors","000000","--limit",1)
        blocked=self.run_tool("audit","-f",0)
        self.assertTrue(blocked["particlesIncluded"])
        self.assertEqual(blocked["maskMode"],"alpha")
        m=blocked["shots"][0]["measurement"]
        self.assertEqual(m["visible"],0)
        self.assertIn("particles:smoke",m["blockers"])
        self.assertIn("OCCLUDED",blocked["shots"][0]["before"]["issues"])
        self.run_tool("emit","smoke","--pos",0,5,1)
        clear=self.run_tool("audit","-f",0)
        self.assertEqual(clear["shots"][0]["measurement"]["visible"],1)
        self.assertEqual(clear["shots"][0]["before"]["issues"],{})
        self.run_tool("emit","smoke","--shape","box","--pos",0,0,1,"--extent",30,30,30,
                      "--burst",400,"--limit",400,"--budget",500,"--size",25,25)
        fixed=self.run_tool("fix")
        self.assertEqual(fixed["status"],"review")
        self.assertEqual(fixed["remaining"],[0])
        self.assertIsNone(fixed["output"])

    def test_out_of_frame_hidden_and_crop(self):
        self.data["shots"][0]["target"]=[20,0,1]
        self.publish()
        info=self.run_tool("audit","--id","hero","-f",1)["shots"][0]["measurement"]
        self.assertIsNone(info["visible"])
        self.assertIn("OUT_OF_FRAME",info["issues"])
        self.data["shots"][0]["target"]="hero"
        self.data["shots"][0]["fov"]=15
        self.publish()
        m=self.run_tool("audit","-f",0)["shots"][0]["measurement"]
        self.assertIn("CROPPED",m["issues"])
        self.assertEqual(m["visible"],1)
        self.publish({"hero":{"visible":False}})
        r=self.run_tool("fix","--video","movie.mp4")
        self.assertEqual(r["status"],"review")
        self.assertIsNone(r["output"])
        self.assertFalse((self.plan.parent/"movie.mp4").exists())

    def test_swept_object(self):
        self.data["entities"]["wall"]=box([0,0,0],[.1,3,3])
        self.publish({"hero":{"pos":{"keys":[[0,[-5,0,0]],[1,[5,0,0]]]}}})
        contacts=self.run_tool("collisions","--id","hero")["contacts"]
        self.assertEqual(contacts,[dict(ids=["hero","wall"],start=1,end=1)])
        self.assertEqual(self.run_tool("collisions","--ignore","wall")["intervalCount"],0)
        self.assertEqual(self.run_tool("audit")["shots"][0]["before"]["issues"]["SUBJECT_CONTACT"],1)

    def test_camera_sweep_respects_cuts(self):
        self.data["entities"]["post"]=box([0,-9,0],[.2,.2,3])
        self.data["shots"][0].update(pos=[-3,-9,1],endPos=[3,-9,1])
        self.data["frames"]=3
        self.publish()
        self.assertIn("CAMERA_CONTACT",self.run_tool("audit")["shots"][0]["before"]["issues"])
        self.data["shots"]=[dict(start=n,pos=[x,-9,1],target="hero",fov=55) for n,x in [(0,-3),(1,3)]]
        self.publish()
        for shot in self.run_tool("audit")["shots"]:
            self.assertNotIn("CAMERA_CONTACT",shot["before"]["issues"])

    def test_compare_fix_and_noop(self):
        self.data["entities"]["wall"]=box([0,-3,0],[4,.4,4])
        self.publish()
        old=self.plan.read_bytes()
        ranked=self.run_tool("compare")["shots"][0]
        self.assertGreaterEqual(ranked["tested"],5)
        self.assertEqual(ranked["bestSampled"][0]["failedFrames"],0)
        self.assertEqual(self.plan.read_bytes(),old)
        fixed=self.run_tool("fix","--report","details.json","--video","good.mp4","--aspect","9:16")
        self.assertEqual(fixed["changed"],[0])
        self.assertEqual(fixed["status"],"pass")
        self.assertEqual(fixed["video"]["stream"]["width"],720)
        self.assertEqual(self.plan.read_bytes(),old)
        new=json.loads(Path(fixed["output"]).read_text())
        self.assertEqual(new["changes"],{})
        self.assertEqual(json.loads(Path(fixed["report"]).read_text())["details"][0]["verifiedMeasurements"][0]["issues"],[])
        self.plan.write_text(json.dumps(new))
        self.assertIsNone(self.run_tool("fix","--aspect","9:16")["output"])
        self.run_tool("fix","-o","demo.json",fail=True)

    def test_cannot_fix_subject_by_moving_camera(self):
        self.data["entities"]["post"]=box([0,.75,0],[.3,.3,1])
        self.publish()
        result=self.run_tool("fix","--video","no.mp4")
        self.assertEqual(result["status"],"review")
        self.assertFalse((self.plan.parent/"no.mp4").exists())
        self.assertIn("SUBJECT_CONTACT",result["shots"][0]["before"]["issues"])


if __name__=="__main__":
    unittest.main()
