"""Contrato 0.4. Pruebas de efectos desde la misma CLI que utiliza el agente."""
import json
from pathlib import Path
import sys
import tempfile
import subprocess
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from motor.scene import Scene,read
from motor.contacts import Contacts

CITY=ROOT/"mundos"/"puerto-del-sol"


def studio(folder,fps=12):
    folder.mkdir()
    def prop(kind,x,y,z,tag):
        return dict(kind=kind,pos=[x,y,z],box=[.6,.6,1],color=[1,.7,.2],tags=[tag])
    data=dict(format=1,name="Taller",units="m",up="Z",fps=fps,frames=12*fps,sky=[.7,.8,.9],
              entities={"rojo":prop("car",0,0,0,"metal"),
                        "azul":prop("car",2,1,0,"metal"),
                        "estrella":prop("sun",0,12,6,"cielo"),
                        "uno":prop("person",-2,0,0,"crew"),
                        "dos":prop("person",3,0,0,"crew")},
              shots=[dict(start=0,target="rojo",pos=[4,-12,5],fov=65)])
    (folder/"world.json").write_text(json.dumps(data),encoding="utf8")


class Events(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name)
        self.world=self.dir/"estudio"
        self.plan=self.dir/"clip.json"
        studio(self.world)

    def cli(self,cmd,*args,fail=False,world=None,plan=None):
        proc=subprocess.run([sys.executable,"-S",str(ROOT/"cine.py"),cmd,str(world or self.world),
                             "-p",str(plan or self.plan),*map(str,args)],text=True,capture_output=True,cwd=self.dir)
        self.assertEqual(proc.returncode,int(fail),proc.stderr+proc.stdout)
        return json.loads(proc.stdout)

    def scene(self):
        return Scene(self.world,read(self.plan),self.dir)

    def test_timing_restore_and_integrity(self):
        base=Scene(self.world)
        self.cli("event","levitate","--tag","metal","--at",1,"--duration",1,"--height",4,"--hold",1,"--dry-run")
        self.assertFalse(self.plan.exists())
        self.cli("event","levitate","--tag","metal","--at",1,"--duration",1,"--height",4,"--hold",1)
        scene=self.scene()
        self.assertEqual(scene.state(11),base.state(11))
        self.assertGreater(scene.state(25)["rojo"]["pos"][2],3.8)
        self.assertEqual(scene.state(48),base.state(48))
        self.assertIn("azul",Contacts(scene).dynamic)
        self.cli("remove-event","levitate")
        self.assertEqual(self.scene().plan,base.plan)
        self.assertEqual(Scene(self.world).hash,base.hash)

    def test_compatibility_and_repeatability(self):
        self.cli("event","anomaly","--seed",77,world=CITY)
        self.cli("save-event","-o","custom.json",world=CITY)
        self.plan=self.dir/"other.json"
        self.cli("event","custom.json")
        (self.dir/"custom.json").unlink()
        scene=self.scene()
        self.assertFalse(scene.state(36)["estrella"]["visible"])
        self.assertTrue(scene.state(1)["estrella"]["visible"])
        self.assertGreater(scene.state(60)["dos"]["pos"][0],3)
        self.assertGreater(scene.state(96)["azul"]["pos"][2],6)
        self.assertGreater(scene.effects.environment(100)["rain"],0)
        snapshot=scene.state(55)
        scene.state(123)
        self.assertEqual(self.scene().state(55),snapshot)
        self.assertEqual(scene.plan["events"][0]["steps"][2]["seed"],77)
        self.assertEqual(scene.plan["events"][0]["steps"][2]["targets"],["azul","rojo"])
        self.assertEqual(self.cli("events")["active"][0]["steps"][2]["startFrame"],36)

    def test_invalid_operations_do_not_edit(self):
        self.cli("event","levitate","--id","rojo")
        old=self.plan.read_bytes()
        for args in [("stampede","--id","rojo"),("levitate",),("storm","--height",2),
                     ("blackout","--at",13),("levitate","--name","test","--kind","missing")]:
            self.cli("event",*args,fail=True)
            self.assertEqual(self.plan.read_bytes(),old)
        self.cli("event","levitate","--replace","--id","azul")
        self.assertEqual(self.scene().state(60)["rojo"]["pos"][2],0)
        self.cli("event","storm",plan=self.world/"bad.json",fail=True)

    def test_weather_render_and_pack(self):
        self.cli("event","storm","--no-lightning","--duration",1)
        self.assertEqual(self.scene().effects.environment(25)["flash"],0)
        self.cli("preview","-f",30,"-o","a.png")
        self.cli("preview","-f",30,"-o","b.png")
        self.assertEqual((self.dir/"a.png").read_bytes(),(self.dir/"b.png").read_bytes())
        self.cli("preview","-f",0,"-o","c.png")
        self.assertNotEqual((self.dir/"a.png").read_bytes(),(self.dir/"c.png").read_bytes())
        self.cli("pack","-o","packed.zip")
        import zipfile
        with zipfile.ZipFile(self.dir/"packed.zip") as z:
            z.extractall(self.dir/"copy")
        query=self.cli("query","--id","rojo","-f",31,world=self.dir/"copy/world",plan=self.dir/"copy/plan.json")
        self.assertGreater(query["environment"]["rain"],.8)

    def test_overlay_is_visible_to_review(self):
        self.cli("event","levitate","--id","rojo","--height",20,"--duration",1)
        self.cli("edit","--id","rojo","--offset",1,0,0)
        state=self.scene().state(28)
        self.assertEqual(state["rojo"]["pos"][0],1)
        self.assertGreater(state["rojo"]["pos"][2],19)
        self.assertEqual(self.cli("audit","--frame",28)["shots"][0]["id"],"rojo")

    def test_local_library(self):
        self.cli("event","levitate","--tag","metal","--seed",19)
        self.cli("save-event","--as","ascenso")
        self.cli("save-event","--as","ascenso",fail=True)
        self.cli("save-event","--as","storm",fail=True)
        self.cli("remove-event","levitate")
        self.assertEqual(self.cli("events")["library"]["ascenso"]["source"],"local")
        self.cli("event","ascenso")
        self.assertEqual(self.scene().plan["events"][0]["steps"][0]["seed"],19)

    def test_stampede_avoids_fixed_obstacle(self):
        data=read(self.world/"world.json")
        data["entities"]["wall"]=dict(kind="wall",box=[2,2,3],color=[.8,.7,.2],pos=[6,0,0])
        (self.world/"world.json").write_text(json.dumps(data))
        self.cli("event","stampede","--id","dos","--origin","uno","--distance",10)
        events=self.cli("collisions","--id","dos")["contacts"]
        self.assertFalse(any("wall" in hit["ids"] for hit in events))
        self.assertGreater(abs(self.scene().state(80)["dos"]["pos"][1]),1)


if __name__=="__main__":
    unittest.main()

