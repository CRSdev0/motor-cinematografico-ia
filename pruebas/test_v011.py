"""Dirección por objetivos múltiples y borradores divergentes (PAL Fase 2)."""
import json
from pathlib import Path
import test_v03 as studio


class MultiObjective(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["entities"]["friend"]=studio.box([2.5,0,0],[2,2,2])
        self.data["entities"]["wall"]=studio.box([2.5,-2.5,-1],[2.2,.3,4])
        self.publish()

    def test_ensure_audit_fix_and_shot(self):
        plain=self.run_tool("audit","-f",0)
        self.assertEqual(plain["status"],"pass")
        checked=self.run_tool("audit","-f",0,"--ensure","friend")
        self.assertEqual(checked["status"],"review")
        before=checked["shots"][0]["before"]
        self.assertEqual(before["issues"],{"ENSURE:friend:OCCLUDED":1})
        self.assertEqual(before["ensure"][0]["id"],"friend")
        self.assertEqual(before["ensure"][0]["issues"],{"OCCLUDED":1})
        measurement=checked["shots"][0]["measurement"]
        self.assertIn("wall",measurement["ensure"]["friend"]["blockers"])
        fixed=self.run_tool("fix","--ensure","friend")
        self.assertEqual(fixed["status"],"pass")
        self.assertEqual(fixed["changed"],[0])
        selected=fixed["shots"][0]["selected"]
        self.assertEqual(selected["ensure"],["friend"])
        self.assertIn("friend",selected["include"])
        after=fixed["shots"][0]["after"]
        self.assertEqual(after["ensure"][0]["failedFrames"],0)
        self.assertIn("alternatives",fixed["shots"][0])
        planned=self.run_tool("shot","--id","hero","--reset","--style","wide","--ensure","friend","--frames",4)
        self.assertEqual(planned["shot"]["ensure"],["friend"])
        self.assertIn("friend",planned["shot"]["include"])
        self.run_tool("audit","--ensure","missing",fail=True)
        self.run_tool("audit","--ensure","friend","--ignore","friend",fail=False)
        compared=self.run_tool("compare","--ensure","friend")
        self.assertIn("label",compared["shots"][0]["bestSampled"][0])
        self.assertIn("tradeoff",compared["shots"][0]["bestSampled"][0])
        self.assertEqual(compared["scope"],"technical-only")


class DivergentDraft(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=24
        self.publish()
        self.run_tool("shot","--id","hero","--reset","--style","orbit","--frames",24)

    def test_directions_are_distinct_and_nondestructive(self):
        before=self.plan.read_bytes()
        result=self.run_tool("draft","-o","dirs","--directions",3,"--frames",4,"--tile",128)
        self.assertEqual(self.plan.read_bytes(),before)
        self.assertEqual(len(result["directions"]),3)
        self.assertEqual([d["id"] for d in result["directions"]],["A","B","C"])
        names=result["directions"][0]["name"],result["directions"][1]["name"],result["directions"][2]["name"]
        self.assertEqual(len(set(names)),3)
        plans=[]
        for direction in result["directions"]:
            plan=Path(direction["plan"])
            self.assertTrue(plan.exists())
            self.assertTrue(Path(direction["storyboard"]).exists())
            self.assertEqual(Path(direction["storyboard"]).read_bytes()[:8],b"\x89PNG\r\n\x1a\n")
            self.assertTrue(direction["compromise"])
            self.assertTrue(direction["axes"])
            self.assertEqual(direction["metrics"]["framesSampled"],4)
            plans.append(plan.read_text(encoding="utf8"))
        self.assertEqual(len(set(plans)),3)
        self.assertNotIn(plans[0],before.decode("utf8"))
        list_file=Path(result["listFile"])
        self.assertTrue(list_file.exists())
        manifest=json.loads(list_file.read_text(encoding="utf8"))
        self.assertEqual(len(manifest["directions"]),3)
        self.assertIn("ritmo",manifest["unmeasured"])
        self.run_tool("draft","-o","dirs","--directions",3,"--frames",4,"--tile",128,fail=True)
        self.assertEqual(self.plan.read_bytes(),before)
        approved=self.run_tool("brief","--approve","B","--note","mejor lectura")
        self.assertEqual(approved["coverage"]["approved"]["direction"],"B")
        self.assertEqual(self.run_tool("status")["creative"]["chosenDirection"],"B")
