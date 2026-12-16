"""Mini-escenas aisladas por plano, con entorno, GLB, partículas y montaje."""
import json
from pathlib import Path
import subprocess
import zipfile
import test_v03 as studio

GLB=studio.ROOT/"modelos"/"globo.glb"


class MiniScenes(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=6
        self.publish()

    def spec(self,environment=None):
        return {"entities":{
                    "cable-nucleo":dict(kind="prop",pos=[0,0,0],box=[2,2,2],color=[.1,.9,.3]),
                    "cable-fondo":dict(kind="prop",pos=[4,0,0],box=[2,2,2],color=[.1,.2,.9])},
                "environment":environment or {"sky":[.02,.03,.06],"light":.5,"lightColor":[1,1,1]}}

    def write_json(self,name,data):
        (self.plan.parent/name).write_text(json.dumps(data),encoding="utf8")
        return name

    def mount(self,environment=None):
        name=self.write_json("cable.json",self.spec(environment))
        self.run_tool("set","cable","--file",name)
        return self.run_tool("shot","--id","cable-nucleo","--start",2,"--set","cable","--style","wide","--frames",6)

    def test_isolation_and_perception(self):
        name=self.write_json("cable.json",self.spec())
        old=self.plan.read_bytes()
        preview=self.run_tool("set","cable","--file",name,"--dry-run")
        self.assertFalse(preview["saved"])
        self.assertEqual(old,self.plan.read_bytes())
        created=self.run_tool("set","cable","--file",name)
        self.assertTrue(created["saved"])
        self.assertEqual(created["set"]["count"],2)
        self.assertEqual(created["set"]["environment"],["light","lightColor","sky"])
        self.run_tool("set","cable","--file",name,fail=True)
        self.run_tool("set","cable","--file",name,"--replace")
        old=self.plan.read_bytes()
        self.run_tool("shot","--id","hero","--set","cable","--start",2,fail=True)
        self.run_tool("shot","--id","cable-nucleo","--start",2,fail=True)
        self.assertEqual(old,self.plan.read_bytes())
        shot=self.run_tool("shot","--id","cable-nucleo","--start",2,"--set","cable","--style","wide","--frames",6)
        self.assertEqual(shot["shot"]["set"],"cable")
        info=self.run_tool("inspect")
        self.assertEqual(info["sets"]["cable"],{"entities":2,"environment":["light","lightColor","sky"]})
        self.assertEqual(info["setsGuide"],"CONJUNTOS.md")
        base=self.run_tool("query","--id","cable-nucleo","-f",0)["results"][0]
        scene=self.run_tool("query","--id","cable-nucleo","-f",2)["results"][0]
        self.assertFalse(base["visible"])
        self.assertTrue(scene["visible"])
        self.assertEqual(scene["set"],"cable")
        self.assertFalse(self.run_tool("query","--id","hero","-f",2)["results"][0]["visible"])
        clear=self.run_tool("sample","-f",0)
        inside=self.run_tool("sample","-f",2)
        self.assertEqual(clear["environment"]["sky"],[.6,.7,.8])
        self.assertEqual(inside["environment"]["sky"],[.02,.03,.06])
        self.assertEqual(inside["channels"],["light","lightColor","sky"])
        self.run_tool("env","--set","cable","--sky","112233")
        self.assertEqual(self.run_tool("sample","-f",2)["environment"]["sky"],[17/255,34/255,51/255])
        self.assertEqual(self.run_tool("sample","-f",0)["environment"]["sky"],[.6,.7,.8])
        self.assertEqual({r["id"] for r in self.run_tool("see","-f",0,"--details")["objects"]},{"hero"})
        self.assertEqual({r["id"] for r in self.run_tool("see","-f",2,"--details")["objects"]},{"cable-nucleo","cable-fondo"})
        self.assertEqual(self.run_tool("collisions")["intervalCount"],0)
        audited=self.run_tool("audit")
        self.assertEqual(audited["status"],"pass")
        self.assertEqual([s["id"] for s in audited["shots"]],["hero","cable-nucleo"])
        scoped=self.run_tool("audit","--id","cable-nucleo")
        self.assertEqual([s["shot"] for s in scoped["shots"]],[1])
        self.run_tool("audit","--id","cable-nucleo","--shot",0,fail=True)
        self.run_tool("preview","-f",0,"-o","base.png","--size","160x90")
        self.run_tool("preview","-f",2,"-o","set.png","--size","160x90")
        def center(name):
            raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(self.plan.parent/name),
                                         "-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
            j=3*(45*160+80)
            return tuple(raw[j:j+3])
        outside=center("base.png")
        isolated=center("set.png")
        self.assertGreater(outside[0],outside[1])
        self.assertGreater(outside[1],outside[2])
        self.assertGreater(isolated[1],isolated[0])
        self.assertGreater(isolated[1],isolated[2])

    def test_authoring_and_particles(self):
        self.mount()
        self.run_tool("edit","--id","cable-nucleo","--key",4,"--offset",0,0,1)
        self.assertAlmostEqual(self.run_tool("query","--id","cable-nucleo","-f",2)["results"][0]["pos"][2],.5)
        clone=self.run_tool("clone","--id","cable-nucleo","--as","cable-copia","--at",2,0,0)
        self.assertEqual(clone["set"],"cable")
        copied=self.run_tool("query","--id","cable-copia","-f",2)["results"][0]
        self.assertEqual(copied["set"],"cable")
        self.assertEqual(copied["pos"],[2,0,0])
        self.run_tool("edit","--id","cable-copia","--parent","cable-fondo")
        plan=json.loads(self.plan.read_text())
        self.assertEqual(plan["sets"]["cable"]["entities"]["cable-copia"]["parent"],"cable-fondo")
        self.run_tool("delete","--id","cable-copia")
        plan=json.loads(self.plan.read_text())
        self.assertNotIn("cable-copia",plan["sets"]["cable"]["entities"])
        self.assertNotIn("cable-copia",plan["changes"])
        self.run_tool("set","cable","--remove",fail=True)
        self.run_tool("emit","chispa","--preset","sparks","--parent","cable-nucleo","--start",2,
                      "--burst",5,"--rate",0,"--life",2,"--budget",50)
        self.assertEqual(self.run_tool("emitters","-f",0)["active"],0)
        self.assertEqual(self.run_tool("emitters","-f",2)["active"],5)
        self.assertTrue(self.run_tool("check")["valid"])

    def test_import_glb_and_pack(self):
        self.mount()
        old=self.plan.read_bytes()
        self.run_tool("import","--file",GLB,"--set","cable","--id","cable-glb","--on","plaza","--height",1,fail=True)
        self.assertEqual(old,self.plan.read_bytes())
        result=self.run_tool("import","--file",GLB,"--set","cable","--id","cable-glb","--at",3,0,0,"--height",1)
        self.assertTrue(result["saved"])
        self.assertEqual(result["set"],"cable")
        raw=json.loads(self.plan.read_text())["sets"]["cable"]["entities"]["cable-glb"]
        self.assertEqual(raw["pos"],[3,0,0])
        self.assertIn("glb",raw)
        row=self.run_tool("query","--id","cable-glb","-f",2)["results"][0]
        self.assertTrue(row["visible"])
        self.assertEqual(row["set"],"cable")
        self.run_tool("pack","-o","cable.zip")
        with zipfile.ZipFile(self.plan.parent/"cable.zip") as z:
            names=z.namelist()
            self.assertTrue(any(n.startswith("assets/") and n.endswith(".glb") for n in names))
            packaged=json.loads(z.read("plan.json"))
            self.assertIn("cable-glb",packaged["sets"]["cable"]["entities"])

    def test_fix_keeps_set(self):
        spec=self.spec()
        spec["entities"]["cable-muro"]=dict(kind="prop",pos=[0,-2.5,0],box=[14,.2,14],color=[.2,.2,.2])
        self.run_tool("set","cable","--file",self.write_json("cable.json",spec))
        self.run_tool("shot","--id","cable-nucleo","--start",2,"--set","cable","--style","follow","--angle",0,"--frames",6)
        self.assertEqual(self.run_tool("audit")["status"],"review")
        fixed=self.run_tool("fix")
        self.assertEqual(fixed["status"],"pass")
        self.assertEqual(fixed["changed"],[1])
        self.assertEqual(json.loads(Path(fixed["output"]).read_text(encoding="utf8"))["shots"][1]["set"],"cable")
        self.assertEqual(fixed["shots"][1]["selected"]["set"],"cable")

    def test_validation_and_retime(self):
        bads=[
            {"entities":{"hero":dict(kind="prop",pos=[0,0,0],box=[1,1,1],color=[1,1,1])}},
            {"entities":{"pieza":dict(kind="prop",pos=[0,0,0],box=[1,1,1],color=[1,1,1],parent="hero")}},
            {"entities":{"pieza":dict(kind="prop",pos=[0,0,0],box=[1,1,1],color=[1,1,1])},"extra":1},
            {"entities":{"pieza":dict(kind="prop",pos=[0,0,0],box=[1,1,1],color=[1,1,1])},"environment":{"bogus":1}},
        ]
        old=self.plan.read_bytes()
        for index,bad in enumerate(bads):
            self.run_tool("set",f"malo{index}","--file",self.write_json(f"malo{index}.json",bad),fail=True)
            self.assertEqual(old,self.plan.read_bytes())
        environment={"sky":{"keys":[[0,[0,0,0]],[3,[1,1,1]],[6,[0,0,0]]]}}
        self.mount(environment)
        script=self.write_json("guion.json",{"cues":[{"id":"uno","text":"Hola","start":0,"end":3},
                                                    {"id":"dos","text":"Adiós","start":3,"end":6}]})
        self.run_tool("script","--file",script)
        result=self.run_tool("retime","--id","uno","--duration",5)
        self.assertEqual(result["frames"],8)
        plan=json.loads(self.plan.read_text())
        self.assertEqual(plan["shots"][1]["set"],"cable")
        self.assertEqual(plan["shots"][1]["start"],3)
        self.assertEqual([f for f,_ in plan["sets"]["cable"]["environment"]["sky"]["keys"]],[0,5,8])
        self.assertEqual(self.run_tool("sample","-f",5)["environment"]["sky"],[1,1,1])
