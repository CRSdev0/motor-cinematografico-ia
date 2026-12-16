import json
import test_v03 as studio
from motor.scene import Scene


class Recipes(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=120
        self.publish()

    def load(self):
        return Scene(self.base,json.loads(self.plan.read_text()),self.plan.parent)

    def test_builtin_and_dry_run(self):
        before=self.plan.read_bytes()
        args=["apply-recipe","impulso","--param","objetivo","hero","--param","altura",7,
              "--param","inicio","1s","--param","duracion",1]
        report=self.run_tool(*args,"--dry-run")
        self.assertFalse(report["saved"])
        self.assertEqual(report["timeline"]["impulso.subir"]["start"],24)
        self.assertEqual(before,self.plan.read_bytes())
        self.run_tool(*args)
        self.assertEqual(self.load().state(60)["hero"]["pos"],[0,0,7])
        self.assertIn("impulso.halo",self.load().plan["lights"])

    def test_collision_and_invalid_parameters_are_atomic(self):
        self.run_tool("apply-recipe","estela","--param","objetivo","hero")
        before=self.plan.read_bytes()
        for args in ([],["--param","objetivo","missing"],["--param","objetivo","hero"],
                     ["--param","objetivo","hero","--prefix","otro","--param","vida",-1],
                     ["--param","error","x"]):
            self.run_tool("apply-recipe","estela",*args,fail=True)
            self.assertEqual(before,self.plan.read_bytes())
        self.run_tool("apply-recipe","estela","--param","objetivo","hero","--prefix","otra",
                      "--param","pos","[0,0,2]","--param","color","123456")
        self.assertEqual(self.load().plan["emitters"]["otra.rastro"]["colors"][-1],"123456")

    def test_export_and_rebind_in_different_world(self):
        p=self.load().plan
        p.update(lights={"foco":{"parent":"hero","target":"hero","intensity":0}},
                 materials={"tono":{"layers":[{"ramp":["FF0000","FFFFFF"]}]}},
                 emitters={"polvo":{"parent":"hero","rate":8}},
                 rules={"inicio":{"steps":[{"ids":["hero"],"set":{"material":"tono"}},
                                          {"light":"foco","values":{"intensity":1},"duration":1}]},
                        "fin":{"when":{"all":[{"after":"inicio"},{"state":["hero","material","==","tono"]}]},
                               "steps":[{"id":"hero","move":[0,0,3]}]},
                        "ignorar":{"steps":[{"id":"hero","move":[1,0,0]}]}})
        self.plan.write_text(json.dumps(p))
        r=self.run_tool("save-recipe","vuelo","--rules","fin","--emitters","polvo","--library","mis",
                        "--expose","altura","rules/fin/steps/0/move/2")
        self.assertEqual(r["parts"]["rules"],["inicio","fin"])
        self.assertEqual(r["params"],{"id.hero":"hero","altura":3})
        self.data["entities"]={"nuevo":studio.box([1,0,0],[1,1,1])}
        self.data["shots"][0]["target"]="nuevo"
        self.publish()
        self.run_tool("apply-recipe","mis/vuelo.json","--param","id.hero","nuevo","--prefix","a","--param","altura",6)
        (self.plan.parent/"mis"/"vuelo.json").unlink()
        s=self.load()
        self.assertEqual(s.state(24)["nuevo"]["pos"],[1,0,6])
        self.assertEqual(s.state(24)["nuevo"]["material"],"a.tono")
        self.assertEqual(s.plan["lights"]["a.foco"]["target"],"nuevo")
        self.assertEqual(s.plan["emitters"]["a.polvo"]["parent"],"nuevo")

    def test_export_protection(self):
        self.run_tool("apply-recipe","estela","--param","objetivo","hero")
        for dest in ("studio","."):
            self.run_tool("save-recipe","demo","--library",dest,"--emitters","estela.rastro","--force",fail=True)
        self.assertIn("estela.rastro",self.load().plan["emitters"])
        self.assertFalse((self.base/"demo.json").exists())

    def test_multiple_instances(self):
        self.data["entities"]["otro"]=studio.box([5,0,0],[1,1,1])
        self.publish()
        for target in ("hero","otro"):
            self.run_tool("apply-recipe","impulso","--param","objetivo",target,"--prefix",target)
        s=self.load()
        self.assertEqual(s.state(80)["otro"]["pos"],[5,0,4])
        self.assertEqual(s.state(80)["hero"]["pos"],[0,0,4])
        self.assertEqual(s.plan["rules"]["otro.pulso"]["when"],{"after":"otro.subir"})
