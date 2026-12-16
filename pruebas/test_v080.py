import json
import subprocess
import sys
import test_v03 as studio
from motor.scene import Scene
from motor.particles import PRESETS


class Emitters(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=97
        self.publish({"hero":{"pos":{"keys":[[0,[0,0,0]],[48,[4,0,0]]]}}})

    def test_invalid_atomic(self):
        old=self.plan.read_bytes()
        for args in (["--life",0],["--colors","bogus"],["--parent","x"],["--budget",5000],
                     ["--direction",0,0,0],["--alpha",2],["--start","5s"],["--limit",-1]):
            self.run_tool("emit","test",*args,fail=True)
        self.run_tool("emit","test","--preset","smoke","--dry-run")
        self.assertEqual(old,self.plan.read_bytes())

    def test_budget_and_portability(self):
        self.run_tool("emit","A","--preset","sparks","--start","1s","--budget",12,"--limit",10)
        self.run_tool("emit","B","--preset","dust","--start","1s","--parent","hero")
        self.assertEqual(self.run_tool("sample","-f",23)["particles"]["active"],0)
        report=self.run_tool("emitters","--name","B","-f",24,"--export","recipe.json")
        self.assertEqual(report["emitters"]["B"]["active"],2)
        self.assertEqual(report["dropped"],173)
        self.assertEqual(self.run_tool("check")["possibleDropsPerFrame"],173)
        recipe=json.loads((self.plan.parent/"recipe.json").read_text())
        self.assertFalse({"parent","pos","start"}.intersection(recipe))
        self.run_tool("emit","A","--remove")
        self.run_tool("emit","B","--remove")
        self.run_tool("emit","C","--file","recipe.json","--burst",7)
        self.assertEqual(self.run_tool("emitters")["active"],7)
        self.assertEqual(self.run_tool("emitters","-f","2s")["active"],0)
        seen=self.run_tool("see")
        self.assertTrue(seen["particlesIncluded"])
        self.assertEqual(seen["maskMode"],"alpha")

    def test_trajectory_and_parent(self):
        self.run_tool("emit","trail","--parent","hero","--burst",1,"--rate",0,"--speed",4,
                      "--gravity",0,0,-2,"--life",2,"--spread",0,"--variation",0,
                      "--colors","000000","FFFFFF","--alpha",1,0,"--size",1,3)
        def point():
            return self.run_tool("emitters","--samples",1,"-f","1s")["samples"][0]
        row=point()
        self.assertEqual(row["pos"],[0,0,3])
        self.assertEqual(row["rgba"],[.5]*4)
        self.assertEqual(row["size"],2)
        self.run_tool("emit","trail","--follow")
        self.assertEqual(point()["pos"],[2,0,3])
        self.assertEqual(self.run_tool("emitters","-f",48)["active"],0)

    def test_seed_and_seek(self):
        self.run_tool("emit","stream","--parent","hero","--style","star","--shape","box",
                      "--extent",1,1,1,"--pos",0,-2,1,"--life",2,"--size",.35,"--turbulence",.2)
        def samples():
            return self.run_tool("emitters","-f",36,"--samples",4)["samples"]
        first=samples()
        self.assertEqual(first,samples())
        self.run_tool("emit","stream","--seed",44)
        self.assertNotEqual(first,samples())
        code="""import cine
from motor.scene import Scene,read
from motor.render import Renderer
from motor.resources import limit_cpu
from pathlib import Path
limit_cpu()
s=Scene(Path("studio"),read(Path("demo.json")))
r=Renderer(s,192,108)
a=r.pixels(36)
r.pixels(67)
for f in range(37):
    b=r.pixels(f)
assert a==b
s.particles.emitters.clear()
r.particle_draw.update([])
assert a!=r.pixels(36)
"""
        command="import sys;sys.path.insert(0,"+repr(str(studio.ROOT))+")\n"+code
        subprocess.run([sys.executable,"-S","-c",command],check=True,cwd=self.plan.parent)

    def test_alpha_interleave_in_render(self):
        self.data["frames"]=2
        self.data["sky"]=[0,0,0]
        self.data["entities"]={"glass":dict(kind="prop",pos=[0,-3,1],box=[6,.2,3],color=[0,0,1])}
        self.data["shots"]=[dict(start=0,pos=[0,-9,1],target=[0,0,1],fov=55)]
        self.publish({"glass":{"alpha":.5}})
        plan=json.loads(self.plan.read_text())
        base=dict(start=0,burst=1,rate=0,seed=1,life=3,speed=0,spread=0,variation=0,
                  gravity=[0,0,0],drag=0,turbulence=0,style="quad",size=[1.4,1.4],
                  alpha=[1,1],colors=["FF0000"],shape="point")
        plan["emitters"]={"far":dict(base,pos=[-1.2,0,1]),"near":dict(base,pos=[1.2,-5,1])}
        self.plan.write_text(json.dumps(plan))
        self.run_tool("preview","-f",0,"-o","order.png","--size","160x90")
        raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(self.base.parent/"order.png"),
                                     "-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
        def pixel(x,y):
            j=3*(y*160+x)
            return tuple(raw[j:j+3])
        far=pixel(60,38)
        near=pixel(126,45)
        self.assertGreater(far[2],100)
        self.assertLess(far[0],160)
        self.assertGreater(near[0],200)
        self.assertLess(near[2],30)

    def test_recipes_and_cutoff(self):
        plan=json.loads(self.plan.read_text())
        plan["emitters"]={k:dict(v,duration=.5) for k,v in PRESETS.items()}
        s=Scene(self.base,plan)
        def stats(frame):
            return s.particles.evaluate(frame,s.state(frame),s.effects.environment(frame))[1]
        self.assertTrue(all(v["active"] for v in stats(0)["emitters"].values()))
        self.assertEqual(stats(12)["emitters"]["fire"]["active"],48)
        self.assertEqual(stats(96)["active"],0)
