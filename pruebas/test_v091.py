import json
import shutil
import test_v03 as studio


class Montage(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=120
        self.publish()
        self.root=self.plan.parent
        plan=self.load()
        plan["script"]={"cues":[dict(id="uno",text="Hola",start=6,end=30),
                                dict(id="dos",text="Adiós",start=36,end=84)]}
        plan["shots"].append(dict(start=36,pos=[0,-6,1],target="hero",fov=50,
                                  lens={"zoom":{"keys":[[36,1],[60,1.5]]}}))
        plan["markers"]={"marca":60}
        plan["changes"]={"hero":{"heading":{"keys":[[0,0],[100,100]]}}}
        plan["lights"]={"l":{"intensity":{"keys":[[18,.2],[84,1]]}}}
        plan["environment"]={"light":{"keys":[[6,1],[18,2],[30,1]]}}
        plan["emitters"]={"p":{"start":6,"duration":1}}
        plan["events"]=[dict(name="noche",seed=1,at=.25,
                             steps=[dict(op="blackout",duration=1,targets=[])])]
        plan["rules"]={"inicio":{"when":{"all":[{"at":"1.5s"},{"at":"@dos"}]},
                                  "steps":[{"id":"hero","move":[0,0,4],"duration":"@dos"}]}}
        self.save(plan)

    def load(self):
        return json.loads(self.plan.read_text(encoding="utf8"))

    def save(self,p):
        self.plan.write_text(json.dumps(p),encoding="utf8")

    def test_stretch(self):
        before=self.plan.read_bytes()
        args=["retime","--id","uno","--duration","2s"]
        self.assertFalse(self.run_tool(*args,"--dry-run")["saved"])
        self.assertEqual(before,self.plan.read_bytes())
        out=self.run_tool(*args)
        self.assertFalse(out["drift"])
        p=self.load()
        self.assertEqual(p["frames"],144)
        self.assertEqual(p["markers"]["marca"],84)
        self.assertEqual(p["shots"][1]["start"],60)
        self.assertEqual(p["shots"][1]["lens"]["zoom"]["keys"],[[60,1],[84,1.5]])
        lights=p["lights"]["l"]["intensity"]["keys"]
        self.assertEqual([f for f,_ in lights],[30,54,108])
        self.assertAlmostEqual(lights[1][1],.2+.8*12/66)
        self.assertEqual(p["emitters"]["p"]["duration"],2)
        self.assertEqual(p["events"][0]["steps"][0]["duration"],2)
        self.assertEqual(p["changes"]["hero"]["heading"]["keys"],[[0,0],[6,6],[54,30],[124,100]])
        self.assertEqual(p["environment"]["light"]["keys"][1],[30,2])
        self.assertEqual(p["rules"]["inicio"]["when"]["all"],[{"at":60},{"at":"@dos"}])
        info=self.run_tool("blocks","--id","dos")
        self.assertEqual(info["tail"],36)
        self.assertEqual(info["blocks"][0]["gapBefore"],6)
        self.assertEqual(info["blocks"][0]["rules"],["inicio"])

    def test_batch(self):
        (self.root/"edits.json").write_text(json.dumps({"uno":{"duration":12},"dos":{"duration":"1s","text":"Hola"}}))
        self.run_tool("retime","--file","edits.json")
        r=self.run_tool("rules")["timeline"]["inicio"]
        self.assertEqual((r["start"],r["end"]),(24,48))
        self.assertEqual(self.load()["frames"],84)
        self.assertEqual(self.run_tool("query","--id","hero","-f","@dos.end")["results"][0]["pos"][2],4)

    def test_invalid_and_collision(self):
        before=self.plan.read_bytes()
        for opts in (["--id","uno","--duration",1],["--id","uno","--duration",0],
                     ["--id","missing","--duration",3],["--id","uno","--duration",5,"-o","demo.json"]):
            self.run_tool("retime",*opts,fail=True)
            self.assertEqual(before,self.plan.read_bytes())

    def test_rule_and_recipe(self):
        self.run_tool("rule","sube","--at","@uno","--duration","@uno","--id","hero","--move",0,0,2)
        recipe=self.run_tool("save-recipe","mov","--library","mis","--rules","sube")
        self.assertEqual(recipe["params"]["cue.uno"],"@uno")
        self.run_tool("apply-recipe","mis/mov.json","--param","cue.uno","@dos")
        self.run_tool("retime","--id","uno","--duration",36)
        rows=self.run_tool("rules")["timeline"]
        self.assertEqual(rows["sube"]["end"],42)
        self.assertEqual(rows["mov.sube"]["end"],96)

    def test_fit_shorter_than_last_cut(self):
        self.data["shots"].append(dict(start=90,pos=[0,-6,1],target="hero",fov=50))
        self.publish()
        (self.root/"breve.json").write_text(json.dumps({"cues":[dict(id="corto",text="Hola",end=48)]}))
        args=["script","--file","breve.json","--fit"]
        self.assertEqual(self.run_tool(*args,"--dry-run")["removedCuts"],[90])
        self.assertEqual(len(self.load()["shots"]),2)
        self.run_tool(*args)
        self.assertEqual(len(self.load()["shots"]),1)

    def test_fit(self):
        self.publish()
        (self.root/"nuevo.json").write_text(json.dumps({"cues":[dict(id="largo",text="Hola",end="8s")]}))
        self.run_tool("script","--file","nuevo.json",fail=True)
        self.run_tool("script","--file","nuevo.json","--fit")
        self.assertEqual(self.load()["frames"],192)

    @studio.unittest.skipUnless(shutil.which("espeak-ng"),"eSpeak NG opcional")
    def test_auto_and_copy(self):
        before=self.plan.read_bytes()
        self.run_tool("retime","--id","uno","--text","Un saludo desde la ciudad.","-o","copia.json")
        self.assertEqual(self.plan.read_bytes(),before)
        p=json.loads((self.root/"copia.json").read_text(encoding="utf8"))
        self.assertGreater(p["frames"],120)
        self.assertEqual(p["shots"][1]["start"],p["script"]["cues"][1]["start"])
