"""Tests sin dependencia de PIL ni del visor."""
import json
import subprocess
import sys
import test_v03 as studio
from motor.scene import Scene, value
from motor.spatial import aabb
from motor.quality import intersects


class Editing(studio.Studio):
    def load(self):
        return Scene(self.base,json.loads(self.plan.read_text()),self.plan.parent)

    def test_bulk_and_curves(self):
        self.data["entities"]["extra"]=studio.box([4,0,0],[2,2,2])
        self.publish()
        old=self.plan.read_bytes()
        args=["--kind","prop","--scale",2,1,.5,"--alpha",.2,"--key",2,"--ease","in"]
        self.assertEqual(self.run_tool("edit",*args,"--dry-run")["count"],2)
        for bad in (["--id","hero","missing","--alpha",0],["--kind","prop","--scale",1,2],
                    ["--tag","none","--alpha",1],["--id","hero","--alpha",2]):
            self.run_tool("edit",*bad,fail=True)
        self.assertEqual(self.plan.read_bytes(),old)
        self.run_tool("edit",*args)
        for obj in self.load().state(1).values():
            self.assertEqual(obj["scale"],[1.25,1,.875])
            self.assertAlmostEqual(obj["alpha"],.8)
            self.assertEqual(obj["height"],1.75)
        self.run_tool("edit","--id","hero","extra","--material","gold","--key",2)
        s=self.load()
        self.assertEqual(s.state(1)["hero"]["material"],"original")
        self.assertEqual(s.state(2)["extra"]["material"],"gold")
        self.assertEqual(self.run_tool("see","-f",1)["maskMode"],"alpha")
        for ease,expected in [("in",.0625),("out",.4375),("smooth",.15625),("step",0),("linear",.25)]:
            self.assertEqual(value(dict(keys=[[0,0],[4,1]],ease=ease),1),expected)

    def test_local_transform_and_cycle(self):
        self.publish()
        self.run_tool("clone","--id","hero","--as","a","--at",0,0,0)
        self.run_tool("clone","--id","hero","--as","b","--parent","a","--at",1,0,1)
        self.run_tool("edit","--id","a","--scale",2,3,4,"--heading",90,"--alpha",.5)
        self.run_tool("edit","--id","b","--heading",90,"--alpha",.5)
        scene=self.load()
        b=scene.state(0)["b"]
        self.assertEqual(b["alpha"],.25)
        self.assertAlmostEqual(b["pos"][1],2)
        self.assertEqual(b["pos"][2],4)
        lo,hi=aabb(b,scene.items["b"]["bounds"])
        self.assertAlmostEqual(hi[0]-lo[0],6)
        self.assertAlmostEqual(hi[1]-lo[1],4)
        self.assertTrue(intersects([0,2,20],[0,2,3],b,scene.items["b"]["bounds"]))
        self.run_tool("preview","-o","hierarchy.png")
        old=self.plan.read_bytes()
        self.run_tool("edit","--id","a","--parent","b",fail=True)
        self.assertEqual(self.plan.read_bytes(),old)
        self.run_tool("edit","--id","b","--parent","-")
        self.assertNotIn("parent",self.load().items["b"])

    def test_glb_and_tags(self):
        self.publish()
        self.run_tool("import","--id","fire","--file",studio.ROOT/"modelos/globo.glb",
                      "--at",0,0,2,"--tags","fx","--parent","hero","--emissive","--scale",1,2,3)
        self.run_tool("edit","--tag","fx","--material","lava")
        row=self.run_tool("query","--tag","fx")["results"][0]
        self.assertTrue(row["emissive"])
        self.assertEqual(row["scale"],[1,2,3])
        self.assertEqual(row["material"],"lava")
        self.run_tool("preview","-o","fire.png")
        self.run_tool("pack","-o","fire.zip")

    def test_actual_pixels(self):
        self.data["entities"]["hero"]["color"]=[1,0,0]
        self.data["sky"]=[0,0,1]
        self.publish({"hero":{"alpha":{"keys":[[0,1],[2,0]]},"emissive":True}})
        data=json.loads(self.plan.read_text())
        data["environment"]={"light":0}
        self.plan.write_text(json.dumps(data))
        code="""import cine,json
from pathlib import Path
from motor.scene import Scene,read
from motor.render import Renderer
from motor.resources import limit_cpu
limit_cpu()
r=Renderer(Scene(Path('studio'),read(Path('demo.json'))),160,160)
print(json.dumps([list(r.pixels(f)[38640:38643]) for f in (0,1,2,0)]))
"""
        command="import sys;sys.path.insert(0,"+repr(str(studio.ROOT))+")\n"+code
        raw=subprocess.check_output([sys.executable,"-S","-c",command],cwd=self.plan.parent)
        full,half,blank,again=json.loads(raw)
        self.assertEqual(full,again)
        self.assertGreater(full[0],200)
        self.assertTrue(blank[0]<half[0]<full[0])
        self.assertTrue(full[2]<half[2]<blank[2])

