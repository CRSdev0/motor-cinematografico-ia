import json
import shutil
import wave
import test_v03 as studio
from motor.scene import Scene
from motor.narration import captions


class Narration(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=96
        self.publish()
        self.root=self.plan.parent
        self.script={"preset":"shorts","cues":[{"id":"hola","text":"¡Hola!","start":6,"end":"1s"},
            {"id":"luz","text":"¿Cómo estás?","caption":"¡Luz!","end":72,"style":{"color":"FF9900","x":.28,"animation":"rise"}}]}

    def add(self,*args,fail=False):
        (self.root/"texto.json").write_text(json.dumps(self.script),encoding="utf8")
        return self.run_tool("script","--file","texto.json",*args,fail=fail)

    def test_timed_script_and_edit(self):
        before=self.plan.read_bytes()
        self.assertEqual(self.add("--dry-run")["markers"]["@luz"],24)
        self.assertEqual(before,self.plan.read_bytes())
        self.add()
        self.run_tool("shot","--id","hero","--start","@luz")
        self.assertEqual(json.loads(self.plan.read_text())["shots"][1]["start"],24)
        self.run_tool("rule","inicio","--id","hero","--move",0,0,3,"--at","@luz")
        self.assertEqual(self.run_tool("rules")["timeline"]["inicio"]["start"],24)
        self.assertEqual(self.run_tool("query","--id","hero","-f","@luz.end")["results"][0]["pos"][2],3)
        self.run_tool("script","--remove",fail=True)
        self.assertEqual(self.run_tool("script")["markers"]["@hola"],6)

    def test_sidecars(self):
        self.add()
        for ext in ("json","srt","ass"):
            self.run_tool("track","-o","out."+ext)
        self.assertEqual(json.loads((self.root/"out.json").read_text(encoding="utf8"))["cues"][0]["startSeconds"],.25)
        srt=(self.root/"out.srt").read_text(encoding="utf8")
        self.assertIn("00:00:00,250 --> 00:00:01,000",srt)
        self.assertIn("¡Luz!",srt)
        ass=(self.root/"out.ass").read_text(encoding="utf8")
        self.assertIn("&H000099FF",ass)
        self.assertIn(r"\move(",ass)
        self.run_tool("track","-o","demo.json","--force",fail=True)
        self.run_tool("script","--remove")
        self.assertFalse(self.run_tool("script")["cues"])

    def test_atomic_validation(self):
        before=self.plan.read_bytes()
        for patch in ({"id":"hola"},{"start":12},{"end":97},{"style":{"font":"X,Y"}},{"style":{"x":1.5}}):
            old=self.script["cues"][1]
            self.script["cues"][1]={**old,**patch}
            self.add(fail=True)
            self.script["cues"][1]=old
            self.assertEqual(before,self.plan.read_bytes())

    @studio.unittest.skipUnless(shutil.which("espeak-ng"),"eSpeak NG opcional")
    def test_measure_speech(self):
        self.script["cues"]=[{"id":"frase","text":"Buenos días."}]
        data=self.add()
        self.assertGreater(data["markers"]["@frase.end"],5)
        self.run_tool("track","-o","voz.wav")
        with wave.open(str(self.root/"voz.wav"),"rb") as wav:
            self.assertEqual(wav.getnframes(),4*22050)
            self.assertTrue(any(wav.readframes(22050)))
        self.script["cues"][0]["end"]=2
        self.add()
        self.run_tool("track","-o","corta.wav",fail=True)
        self.assertFalse((self.root/"corta.wav").exists())

    def test_only_subtitles_and_escaped_text(self):
        self.script["cues"]=[{"id":"texto","caption":r"{\pos(0,0)}hola","end":48}]
        self.add()
        scene=Scene(self.base,json.loads(self.plan.read_text()),self.root)
        self.assertNotIn(r"\pos(0,0)",captions(scene,True))
        self.run_tool("track","-o","voz.wav",fail=True)
