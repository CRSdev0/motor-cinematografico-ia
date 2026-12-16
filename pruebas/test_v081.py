import json
import test_v03 as studio
from motor.scene import Scene


class Behaviors(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data.update(frames=73,fps=12)
        self.data["entities"]["other"]=studio.box([6,0,0],[2,2,2])
        self.publish({"other":{"pos":{"keys":[[0,[6,0,0]],[36,[0,0,0]]]}}})

    def add(self,data,*args,fail=False):
        (self.plan.parent/"rules.json").write_text(json.dumps(data))
        return self.run_tool("rule","--file","rules.json",*args,fail=fail)

    def load(self):
        return Scene(self.base,json.loads(self.plan.read_text()),self.plan.parent)

    def test_stop_contact_and_chain(self):
        report=self.run_tool("rule","stop","--near","hero","other",3,"--id","other","--stop")
        self.assertEqual(report["timeline"]["stop"]["start"],18)
        self.run_tool("rule","touch","--contact","hero","other","--id","hero","--move",0,0,3)
        self.assertEqual(self.run_tool("rules")["untriggered"],["touch"])
        self.run_tool("rule","stop","--remove")
        s=self.load()
        self.assertEqual(s.behaviors.log["touch"]["start"],24)
        self.assertEqual(s.state(24)["hero"]["pos"],[0,0,3])
        self.assertEqual(s.state(23)["hero"]["pos"],[0,0,0])

    def test_sequence_repeat_and_concurrent(self):
        r=self.add({
            "end":{"when":{"after":"bob"},"steps":[{"id":"hero","set":{"emissive":True}}]},
            "bob":{"when":{"at":"1s"},"repeat":2,"gap":.5,"steps":[
                {"id":"hero","move":[0,0,4],"duration":1,"ease":"linear"},
                {"at":0,"id":"hero","set":{"material":"gold"}},
                {"id":"hero","move":[0,0,-4],"duration":1}]},
            "notify":{"when":{"all":[{"state":["hero","z",">=",2]},{"at":12}]},
                      "steps":[{"emit":{"preset":"dust","parent":"hero","burst":8}}]}})
        self.assertEqual(r["timeline"]["end"]["start"],66)
        self.assertEqual(r["timeline"]["notify"]["start"],18)
        self.assertEqual(r["conflicts"],0)
        s=self.load()
        for f,z in [(66,0),(18,2),(54,4),(23,11/3),(36,0),(24,4)]:
            self.assertAlmostEqual(s.state(f)["hero"]["pos"][2],z)
        self.assertTrue(s.state(66)["hero"]["emissive"])
        self.assertFalse(s.state(65)["hero"]["emissive"])
        self.assertEqual(self.run_tool("sample","-f",18)["particles"]["active"],8)
        self.run_tool("preview","-f",24,"-o","a.png")

    def test_ambient_and_light(self):
        self.run_tool("light","fill","--intensity",0)
        report=self.add({
            "dusk":{"steps":[{"env":{"light":0},"duration":2,"ease":"linear"}]},
            "switch":{"when":{"ambient":["brightness","<=",0.5]},
                      "steps":[{"light":"fill","values":{"intensity":2},"duration":1}]}})
        self.assertEqual(report["timeline"]["switch"]["start"],12)
        self.assertAlmostEqual(self.run_tool("sample","-f",18)["lights"]["fill"]["intensity"],1)

    def test_delayed_cli(self):
        self.run_tool("rule","rise","--id","hero","--move",0,0,2,"--at","1s","--delay",.5)
        self.assertEqual(self.run_tool("rules","--name","rise")["trace"][0]["start"],18)
        self.assertEqual(self.load().state(17)["hero"]["pos"][2],0)
        self.assertEqual(self.load().state(18)["hero"]["pos"][2],2)

    def test_group_seed_and_conflicts(self):
        self.run_tool("rule","group","--kind","prop","--away","hero",2,"--stagger",1,
                      "--jitter",.25,"--seed",42,"--duration",1)
        a=self.run_tool("rules","--name","group")["trace"]
        self.assertEqual(a,self.run_tool("rules","--name","group")["trace"])
        self.assertGreater(a[1]["start"],a[0]["start"])
        self.run_tool("rule","override","--id","hero","--at",6,"--move",0,1,0)
        self.assertEqual(self.run_tool("check")["rules"]["conflicts"],1)
        self.run_tool("rule","late","--at",71,"--id","other","--move",0,1,0,"--duration",1)
        self.assertIn("late",self.run_tool("rules")["truncated"])

    def test_rejected_or_dry_never_write(self):
        old=self.plan.read_bytes()
        step={"id":"hero","stop":True}
        self.add({"ok":{"steps":[step]}},"--dry-run")
        self.add({"a":{"when":{"after":"b"},"steps":[step]},
                  "b":{"when":{"after":"a"},"steps":[step]}},fail=True)
        for invalid in ({"emit":{"preset":"bad"}},{"id":"hero","set":{"scale":-2}},
                        {"id":"hero","run":"unknown"},{"id":"absent","stop":True}):
            self.add({"a":{"when":{"state":["hero","z",">",100]},"steps":[invalid]}},fail=True)
        self.assertEqual(self.plan.read_bytes(),old)

    def test_recompute_and_discrete_chain(self):
        self.run_tool("rule","hide","--near","hero","other",3,"--id","hero","--set",'{"visible":false}')
        self.add({"next":{"when":{"state":["hero","visible","==",False]},
                          "steps":[{"id":"other","set":{"material":"stone"}}]}})
        self.assertEqual(self.load().behaviors.log["next"]["start"],18)
        self.run_tool("edit","--id","other","--at",9,0,0)
        s=self.load()
        self.assertEqual(s.behaviors.report()["untriggered"],["hide","next"])
        self.assertTrue(s.state(32)["hero"]["visible"])
        self.assertEqual(s.state(32)["other"]["material"],"original")

    def test_demo_rewind(self):
        root=studio.ROOT
        s=Scene(root/"mundos/puerto-del-sol",json.loads((root/"producciones/reaccion.json").read_text()))
        self.assertEqual(s.behaviors.log["llegada"]["start"],28)
        self.assertEqual(s.behaviors.log["destello"]["start"],98)
        final=s.state(179)["car-02"]
        self.assertTrue(final["visible"])
        self.assertEqual(final["sourceFrame"],s.state(28)["car-02"]["sourceFrame"])
        self.assertEqual(final,s.state(179)["car-02"])
