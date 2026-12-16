import json
import subprocess
import test_v03 as studio
from motor.scene import Scene, value


class Controls(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=49
        self.data["entities"]["other"]=studio.box([4,0,0],[1,1,2])
        self.publish()

    def test_environment(self):
        self.run_tool("mark","beat","1s")
        a=self.run_tool("env","--preset","night","--light-color","FF00FF","--light",.6)
        b=self.run_tool("env","--rain",.4,"--wind",3,"--key","beat","--export","env.json")
        self.assertEqual(a["environment"]["sky"],b["environment"]["sky"])
        self.assertEqual(b["environment"]["rgb"],[.6,0,.6])
        self.assertEqual(self.run_tool("sample","-f",12)["environment"]["rain"],.2)
        self.run_tool("env","--preset","day")
        self.run_tool("env","--file","env.json")
        self.assertEqual(self.run_tool("sample","-f","beat")["environment"],b["environment"])
        old=self.plan.read_bytes()
        self.run_tool("env","--rain",1.1,fail=True)
        self.run_tool("env","--preset","day","--dry-run")
        self.run_tool("camera","--key","3s","--zoom",2,fail=True)
        self.assertEqual(self.plan.read_bytes(),old)

    def test_local_light(self):
        self.run_tool("env","--light",0)
        self.run_tool("light","key","--type","spot","--parent","other","--pos",0,0,1,
                      "--target","hero","--radius",8,"--color","FF0000")
        self.assertAlmostEqual(self.run_tool("sample","--id","hero")["subject"]["rgb"][0],.25)
        self.run_tool("edit","--id","other","--at",10,0,0,"--key",24)
        self.assertEqual(self.run_tool("sample","-f",24,"--id","hero")["subject"]["rgb"],[0,0,0])
        self.run_tool("edit","--id","hero","--emissive")
        self.assertEqual(self.run_tool("sample","--id","hero")["subject"]["rgb"],[1,1,1])
        self.assertEqual(self.run_tool("light","key","--remove")["lights"],{})

    def test_camera(self):
        self.run_tool("shot","--reset","--id","hero","--include","other","--style","follow","--angle",0)
        self.run_tool("camera","--roll",10,"--aim-offset",0,0,2,"--zoom",2,
                      "--key","1s","--ease","in","--loop","pingpong")
        cam=lambda f:self.run_tool("sample","-f",f)["camera"]
        self.assertEqual(cam(12),cam(36))
        self.assertEqual(cam(12)["roll"],2.5)
        self.assertAlmostEqual(cam(0)["aim"][0],1.75)
        self.assertLess(cam(24)["fov"],cam(0)["fov"])
        self.assertEqual(cam(48),cam(0))
        self.run_tool("camera","--pos",0,-10,3,"--aim",0,0,1,"--shake",.01)
        self.assertEqual(cam(7),cam(7))
        self.assertTrue(self.run_tool("check")["valid"])

    def test_timing(self):
        curve={"keys":[[0,0],[10,10],[20,20]],"ease":["in","out"],"loop":"repeat"}
        self.assertEqual(value(curve,5),2.5)
        self.assertEqual(value(curve,35),17.5)
        root=studio.ROOT/"mundos/puerto-del-sol"
        plan=Scene(root).plan
        plan["changes"]["person-01"]={"sourceFrame":{"keys":[[0,0],[24,12]],"loop":"pingpong"}}
        scene=Scene(root,plan)
        self.assertEqual(scene.state(12)["person-01"],scene.state(36)["person-01"])
        self.assertEqual(scene.state(11)["person-01"]["sourceFrame"],5.5)

    def test_fog_pixels_and_masks(self):
        def draw(name):
            self.run_tool("preview","-o",name,"--size","160x90")
            return subprocess.check_output(["ffmpeg","-v","error","-i",str(self.base.parent/name),
                                            "-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
        before=self.run_tool("see","--id","hero")
        raw=draw("clear.png")
        self.run_tool("env","--fog",.9,"--fog-color","0000FF","--fog-distance",6,
                      "--horizon","FF8833","--sun-size",5)
        fog=draw("fog.png")
        j=3*(160*45+80)
        self.assertGreater(fog[j+2],raw[j+2]+70)
        self.assertEqual(before,self.run_tool("see","--id","hero"))

