import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from motor.scene import Scene


class Contract(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.base = self.dir / "otro lugar"
        self.base.mkdir()
        self.world = dict(format=1, name="Estudio", units="m", up="Z", fps=12, frames=8,
            sky=[.2,.4,.5], shots=[dict(start=0,pos=[5,-8,4],target="cubo",fov=55)],
            entities={"cubo":dict(pos=[0,0,0],kind="prop",box=[2,2,2],color=[1,.35,.2])})
        self.write_world()

    def write_world(self):
        (self.base/"world.json").write_text(json.dumps(self.world),encoding="utf8")

    def cli(self,*args,fail=False):
        r = subprocess.run([sys.executable,str(ROOT/"cine.py"),*map(str,args)],
                           cwd=self.dir,capture_output=True,text=True)
        self.assertEqual(r.returncode, int(fail), r.stdout+r.stderr)
        return json.loads(r.stdout)

    def test_second_world(self):
        plan = self.dir/"p.json"
        self.cli("new",self.base,"-o",plan)
        data = json.loads(plan.read_text())
        data["create"]["otra"] = {"copy":"cubo","pos":[-2,0,0]}
        data["changes"]["cubo"] = {"offset":{"keys":[[0,[0,0,0]],[6,[0,0,3]]]}}
        plan.write_text(json.dumps(data))
        scene = Scene(self.base,data)
        self.assertEqual(scene.state(3)["cubo"]["pos"][2],1.5)
        self.assertEqual(Scene(self.base).state(3)["cubo"]["pos"][2],0)
        self.assertEqual(self.cli("check",self.base,"-p",plan)["framesChecked"],8)
        out=self.dir/"sample.png"
        self.cli("preview",self.base,"-p",plan,"-f",3,"-o",out)
        self.assertEqual(out.read_bytes()[:8],b"\x89PNG\r\n\x1a\n")
        self.cli("pack",self.base,"-p",plan,"-o","p.zip")
        with zipfile.ZipFile(self.dir/"p.zip") as z:
            z.extractall(self.dir/"extraido")
        self.cli("check","extraido/world","-p","extraido/plan.json")

    def test_world_protection(self):
        self.cli("new",self.base,"-o",self.base/"world.json","--force",fail=True)
        plan=Scene(self.base).plan
        self.world["fps"]=30
        self.write_world()
        with self.assertRaises(ValueError):
            Scene(self.base,plan)

    def test_blocked_shot(self):
        from motor.quality import check
        root=ROOT/"mundos"/"puerto-del-sol"
        plan=Scene(root).plan
        plan.update(frames=1,shots=[dict(start=0,pos=[8,-24,10],target=[0,0,3],fov=62)])
        self.assertGreater(check(Scene(root,plan),["building"])["warningCount"],0)

    def test_bad_plan(self):
        for change in ({"missing":{"scale":2}},{"cubo":{"scale":-1}},
                       {"cubo":{"pos":{"keys":[[3,[0,0,0]],[1,[1,1,1]]]}}}):
            plan=Scene(self.base).plan
            plan["changes"]=change
            with self.assertRaises(ValueError):
                Scene(self.base,plan)

    def test_parent_cycle(self):
        self.world["entities"]["cubo"]["parent"]="cubo"
        self.write_world()
        with self.assertRaises(ValueError):
            Scene(self.base)

    def test_published_world(self):
        root=ROOT/"mundos"/"puerto-del-sol"
        base=Scene(root)
        plan=json.loads((ROOT/"producciones"/"suspension.json").read_text())
        prod=Scene(root,plan)
        self.assertEqual(base.state(120)["fuente"]["pos"],[0,0,0])
        expected=prod.state(120)
        prod.state(3)
        self.assertEqual(prod.state(120),expected)
        self.assertAlmostEqual(expected["particle-01"]["pos"][2]-base.state(120)["particle-01"]["pos"][2],
                               expected["fuente"]["pos"][2])
        self.assertEqual(base.hash,Scene(root).hash)


if __name__ == "__main__":
    unittest.main()
