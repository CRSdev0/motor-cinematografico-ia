import json
import struct
import test_v03 as studio


class Shorts(studio.Studio):
    def test_profile_and_export(self):
        self.publish()
        original=self.plan.read_bytes()
        self.assertEqual(self.run_tool("inspect")["aspect"],"16:9")
        result=self.run_tool("new","-o","vertical.json")
        self.assertEqual(result["size"],[720,1280])
        self.assertEqual(self.plan.read_bytes(),original)
        self.plan.write_bytes((self.plan.parent/"vertical.json").read_bytes())
        self.assertEqual(self.run_tool("see")["maskSize"],[180,320])
        self.assertEqual(self.run_tool("audit")["maskSize"],[108,192])
        self.run_tool("preview","-o","frame.png")
        png=(self.plan.parent/"frame.png").read_bytes()
        self.assertEqual(struct.unpack(">II",png[16:24]),(360,640))
        stream=self.run_tool("render","-o","test.mp4")["stream"]
        self.assertEqual([stream["width"],stream["height"]],[720,1280])
        self.run_tool("new","-o","demo.json","--force",fail=True)
        self.assertEqual(self.run_tool("new","-o","wide.json","--profile","landscape")["aspect"],"16:9")

    def test_safe_reframe(self):
        self.data["shots"][0]["fov"]=17
        self.publish()
        data=json.loads(self.plan.read_text())
        data["profile"]="shorts"
        self.plan.write_text(json.dumps(data))
        self.assertEqual(self.run_tool("audit")["status"],"pass")
        issue=self.run_tool("audit","--safe")["shots"][0]["before"]["issues"]
        self.assertEqual(issue["UI_OVERLAP"],4)
        repaired=self.run_tool("fix","--safe")
        self.assertEqual(repaired["status"],"pass")
        self.assertEqual(repaired["changed"],[0])
        self.assertEqual(json.loads(studio.Path(repaired["output"]).read_text())["profile"],"shorts")

