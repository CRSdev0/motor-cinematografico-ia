import json
import zipfile
import test_v03 as studio
from motor.materials import shade
from motor.scene import Scene


class Materials(studio.Studio):
    def setUp(self):
        super().setUp()
        self.publish()

    def test_share_and_reassign(self):
        old=self.plan.read_bytes()
        args=["--name","aurora","--colors","202040","DDAAFF","FFAACC","--alpha",.6,"--emissive"]
        sample=self.run_tool("material",*args,"--dry-run")
        self.assertEqual(sample["samples"][2],[221,170,255])
        self.assertEqual(self.plan.read_bytes(),old)
        self.run_tool("material",*args)
        self.run_tool("edit","--kind","prop","--material","aurora")
        self.run_tool("edit","--id","hero","--alpha",.5,"--key",2)
        self.run_tool("clone","--id","hero","--as","second")
        frame=self.run_tool("query","-f",2)["results"]
        self.assertEqual([x["alpha"] for x in frame],[.3,.6])
        self.assertTrue(all(x["emissive"] for x in frame))
        self.run_tool("materials","--name","aurora","--export","copy.json")
        self.run_tool("material","--name","alias","--file","copy.json")
        self.run_tool("edit","--id","second","--material","alias")
        self.run_tool("material","--name","aurora","--colors","0000FF","--replace")
        self.assertEqual([v["alpha"] for v in self.run_tool("query")["results"]],[1,.6])
        self.run_tool("pack","-o","bundle.zip")
        with zipfile.ZipFile(self.plan.parent/"bundle.zip") as z:
            z.extractall(self.plan.parent/"bundle")
        bundle=self.plan.parent/"bundle"
        scene=Scene(bundle/"world",json.loads((bundle/"plan.json").read_text()),bundle)
        self.assertEqual(scene.state(0)["second"]["alpha"],.6)

    def test_no_damaged_plan(self):
        self.run_tool("material","--name","custom","--colors","001122")
        old=self.plan.read_bytes()
        for name,color in (("gold","000000"),("custom","111111"),("bad","orange")):
            self.run_tool("material","--name",name,"--colors",color,fail=True)
        for invalid in ({"tile":{"rows":[["000000"],[]]}},{"layers":[{"bad":3}]},{"alpha":2}):
            (self.plan.parent/"bad.json").write_text(json.dumps(invalid))
            self.run_tool("material","--name","bad","--file","bad.json",fail=True)
        self.run_tool("edit","--id","hero","--material","missing",fail=True)
        self.assertEqual(old,self.plan.read_bytes())

    def test_layers(self):
        spec={"layers":[{"matrix":[0,1,0,0,0,1,1,0,0]},
                        {"match":"FF0000","multiply":[1,1,.5],"add":[0,.5,0],"mix":.5}]}
        self.assertEqual(shade([1,0,0],spec),[0,.25,.75])
        self.assertEqual(shade([0,1,0],spec),[1,0,0])

    def test_tile_and_glb(self):
        recipe=studio.ROOT/"biblioteca/materiales/mosaico.json"
        self.run_tool("material","--name","fabric","--file",recipe)
        self.run_tool("import","--file",studio.ROOT/"modelos/globo.glb","--id","model",
                      "--material","fabric","--at",2,0,0)
        self.run_tool("edit","--id","hero","--material","fabric","--key",2)
        for f in (0,2):
            self.run_tool("preview","-f",f,"-o",f"view{f}.png")
        self.assertNotEqual((self.plan.parent/"view0.png").read_bytes(),(self.plan.parent/"view2.png").read_bytes())
        self.assertEqual(self.run_tool("see","-f",2,"--id","hero")["objects"][0]["status"],"complete")

