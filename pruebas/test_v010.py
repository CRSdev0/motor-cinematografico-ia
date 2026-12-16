"""Brief, estado honesto, lotes con historial y storyboard (Plan Agente Libre)."""
import json
from pathlib import Path
import test_v03 as studio


class AgentStudio(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=48
        self.data["entities"]["other"]=studio.box([3,0,0],[1,1,1])
        self.publish()

    def write_json(self,name,data):
        (self.plan.parent/name).write_text(json.dumps(data),encoding="utf8")
        return name

    def test_brief_status_and_honesty(self):
        brief={"goal":"Presentar al heroína","tone":["claro","cercano"],
               "format":{"profile":"landscape","duration":"2s"},
               "mustShow":["hero","other"]}
        result=self.run_tool("brief","--file",self.write_json("brief.json",brief))
        self.assertTrue(result["saved"])
        cov=result["coverage"]
        self.assertTrue(cov["present"])
        self.assertEqual(cov["mustShow"],{"covered":1,"total":2,"missing":["other"],"unmeasured":[]})
        self.assertEqual(cov["format"],"ok")
        status=self.run_tool("status")
        self.assertEqual(status["technicalStatus"],"pass")
        self.assertEqual(status["scope"],"technical-only")
        self.assertIn("ritmo",status["creative"]["unmeasured"])
        self.assertIn("sin rotulos",status["creative"]["defaultsUsed"])
        self.assertIn("sin audio",status["creative"]["defaultsUsed"])
        self.assertTrue(status["brief"]["present"])
        self.assertLess(len(json.dumps(status)),2400)
        self.run_tool("shot","--id","hero","--reset","--style","wide","--frames",48)
        audit=self.run_tool("audit","-f",0)
        self.assertEqual(audit["status"],"pass")
        self.assertEqual(audit["scope"],"technical-only")
        self.assertEqual(audit["creativeReview"],"pending")
        self.assertIn("ritmo",audit["unmeasured"])
        self.assertTrue(audit["briefCoverage"]["present"])
        self.assertIn("camaras automaticas",audit["defaultsUsed"])
        approved=self.run_tool("brief","--approve","B","--note","mejor claridad")
        self.assertEqual(approved["coverage"]["approved"],{"direction":"B","note":"mejor claridad"})
        self.assertEqual(self.run_tool("status")["creative"]["chosenDirection"],"B")
        cleared=self.run_tool("brief","--clear")
        self.assertIsNone(cleared["brief"])
        self.assertFalse(cleared["coverage"]["present"])

    def test_apply_history_diff_and_undo(self):
        original=self.plan.read_bytes()
        batch={"ops":[
            {"op":"edit","id":"hero","key":24,"offset":[0,0,2]},
            {"op":"edit","id":"hero","tint":[.5,.5,.5]},
            {"op":"env","sky":"112233"},
            {"op":"mark","name":"beat","time":"1s"},
        ]}
        name=self.write_json("batch.json",batch)
        dry=self.run_tool("apply","--file",name,"--dry-run")
        self.assertFalse(dry["saved"])
        self.assertTrue(dry["changed"])
        self.assertEqual(dry["revision"],0)
        self.assertEqual(self.plan.read_bytes(),original)
        self.assertFalse((self.plan.parent/".revisions").exists())
        applied=self.run_tool("apply","--file",name)
        self.assertTrue(applied["saved"])
        self.assertTrue(applied["changed"])
        self.assertEqual((applied["revision"],applied["previousRevision"]),(2,1))
        self.assertEqual(len(applied["ops"]),4)
        plan=json.loads(self.plan.read_text())
        self.assertEqual(plan["markers"]["beat"],24)
        self.assertEqual(plan["environment"]["sky"],[17/255,34/255,51/255])
        self.assertAlmostEqual(self.run_tool("query","--id","hero","-f",12)["results"][0]["pos"][2],1.0)
        after_first=self.plan.read_bytes()
        history=self.run_tool("history")
        self.assertEqual(history["current"],2)
        self.assertEqual([r["revision"] for r in history["revisions"]],[2,1])
        self.assertTrue(history["revisions"][0]["current"])
        diff=self.run_tool("diff","--from",1,"--to",2)
        self.assertIn("changes.hero",diff["changed"])
        self.assertIn("markers",diff["changed"])
        self.assertIn("environment.sky",diff["changed"])
        stale={"expectedRevision":1,"ops":[{"op":"edit","id":"hero","tint":[1,1,1]}]}
        self.run_tool("apply","--file",self.write_json("stale.json",stale),fail=True)
        self.assertEqual(self.plan.read_bytes(),after_first)
        bad={"ops":[{"op":"edit","id":"hero","tint":[1,1,1]},{"op":"edit","id":"missing","tint":[1,1,1]}]}
        self.run_tool("apply","--file",self.write_json("bad.json",bad),fail=True)
        self.assertEqual(self.plan.read_bytes(),after_first)
        self.assertEqual(self.run_tool("history")["count"],2)
        undone=self.run_tool("undo","--steps",1)
        self.assertEqual(undone["revision"],3)
        self.assertEqual(undone["restoredFrom"],1)
        self.assertEqual(self.plan.read_bytes(),original)
        self.assertEqual(self.run_tool("history")["current"],3)
        self.run_tool("undo","--steps",5,fail=True)

    def test_apply_with_glb_asset(self):
        self.run_tool("import","--file",studio.ROOT/"modelos/globo.glb","--id","balloon",
                      "--at",0,0,0,"--height",1)
        before=self.run_tool("query","--id","balloon","-f",12)["results"][0]["pos"]
        batch={"ops":[{"op":"edit","id":"balloon","key":24,"offset":[1,0,2]},
                      {"op":"clone","id":"balloon","as":"copy","at":[2,0,0]}]}
        result=self.run_tool("apply","--file",self.write_json("glb.json",batch))
        self.assertTrue(result["saved"])
        self.assertEqual(self.run_tool("query","--id","balloon","-f",12)["results"][0]["pos"][2],before[2]+1)
        self.assertEqual(self.run_tool("query","--id","copy")["results"][0]["pos"],[2,0,0])

    def test_storyboard_and_hints(self):
        original=self.plan.read_bytes()
        result=self.run_tool("storyboard","-o","board.png","--frames",6,"--tile",160)
        self.assertEqual(result["frames"],sorted(set(result["frames"])))
        self.assertEqual(len(result["frames"]),6)
        self.assertEqual(result["tileSize"],[160,90])
        self.assertEqual(result["grid"],[3,2])
        self.assertEqual((self.plan.parent/"board.png").read_bytes()[:8],b"\x89PNG\r\n\x1a\n")
        self.assertEqual(result["unmeasured"],["ritmo","claridad","estética","emoción"])
        self.assertEqual(result["shots"][0]["technical"],"not-audited")
        self.assertEqual(self.plan.read_bytes(),original)
        self.run_tool("storyboard","-o","board.png","--frames",6,"--tile",160,fail=True)
        failure=self.run_tool("apply","--file",self.write_json("bad.json",{"ops":[{"op":"edit","id":"missing","tint":[1,1,1]}]}),fail=True)
        self.assertIn("hint",failure)
