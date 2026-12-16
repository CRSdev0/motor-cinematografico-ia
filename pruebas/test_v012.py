"""Rótulos, transiciones, audio, biblioteca, plantillas, primitivas y caché (PAL Fases 3-4)."""
import json
import math
from pathlib import Path
import struct
import subprocess
import wave
import test_v03 as studio


def make_wav(path,seconds=.8,freq=330,amp=4000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
        w.writeframes(b"".join(struct.pack("<h",int(amp*math.sin(2*math.pi*freq*i/22050))) for i in range(int(seconds*22050))))


class PresentationAudio(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=24
        self.data["sky"]=[.1,.2,.3]
        self.data["entities"]["other"]=studio.box([2.5,0,0],[1,1,1])
        self.publish()
        self.run_tool("shot","--id","other","--start",12,"--style","wide","--frames",24)

    def test_overlays_transitions_and_audio(self):
        title=self.run_tool("overlay","titulo","--text","Hola mundo","--start",0,"--end",8,
                            "--x",".5","--y",".15","--size",60,"--animation","fade","--fade",250)
        self.assertTrue(title["saved"])
        self.assertEqual(title["overlay"]["type"],"text")
        self.assertEqual(title["overlay"]["fade"],250)
        callout=self.run_tool("overlay","senal","--text","Heroe","--anchor","hero","--start",0,"--end",8,
                              "--dx",".2","--dy","-.1","--connector")
        self.assertEqual(callout["overlay"]["type"],"callout")
        old=self.plan.read_bytes()
        self.run_tool("overlay","malo","--text","X","--anchor","missing",fail=True)
        self.run_tool("overlay","malo","--text","X","--start",10,"--end",30,fail=True)
        self.run_tool("transition",0,"--type","fade","--frames",6,fail=True)
        self.run_tool("transition",1,"--type","fade","--frames",5,fail=True)
        self.assertEqual(old,self.plan.read_bytes())
        trans=self.run_tool("transition",1,"--type","fade","--frames",6)
        self.assertEqual(trans["transitions"],{"1":{"type":"fade","frames":6}})
        make_wav(self.plan.parent/"music.wav")
        make_wav(self.plan.parent/"sfx.wav",.25,660,6000)
        music=self.run_tool("audio","music","--file","music.wav","--gain",.3,"--loop")
        self.assertTrue(music["saved"])
        self.assertTrue(music["track"]["file"].startswith("assets/audio-"))
        self.assertTrue((self.plan.parent/music["track"]["file"]).exists())
        sfx=self.run_tool("audio","sfx","--file","sfx.wav","--frame",12,"--gain",.6)
        self.assertEqual(sfx["track"]["frame"],12)
        audio=self.run_tool("audio")
        self.assertEqual((len(audio["audio"]["music"]),len(audio["audio"]["sfx"])),(1,1))
        defaults=self.run_tool("status")["creative"]["defaultsUsed"]
        self.assertNotIn("sin rotulos",defaults)
        self.assertNotIn("sin audio",defaults)
        old=self.plan.read_bytes()
        self.run_tool("audio","sfx","--file","sfx.wav","--frame",20,fail=False)
        self.assertNotEqual(old,self.plan.read_bytes())
        rendered=self.run_tool("render","-o","out.mp4","--size","96x54")
        self.assertTrue(rendered["ok"] if "ok" in rendered else rendered.get("stream"))
        self.assertEqual(rendered["stream"]["nb_read_frames"],"24")
        self.assertEqual(rendered["audio"]["music"],1)
        self.assertGreaterEqual(rendered["audio"]["sfx"],1)
        streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=codec_type,nb_frames,duration",
                                                    "-of","json",str(self.plan.parent/"out.mp4")]))["streams"]
        self.assertEqual([s["codec_type"] for s in streams],["video","audio"])
        raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(self.plan.parent/"out.mp4"),"-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
        frame_size=96*54*3
        mean=lambda f:sum(raw[f*frame_size:(f+1)*frame_size])/(frame_size*255)
        self.assertLess(mean(11),mean(8)*.15)
        self.assertGreater(mean(12),.01)
        sheet=self.run_tool("storyboard","-o","board.png","--frames",4,"--tile",128)
        self.assertTrue((self.plan.parent/"board.png").exists())
        self.assertIn("overlays",json.loads(self.plan.read_text()))
        packed=self.run_tool("pack","-o","bundle.zip")
        import zipfile
        with zipfile.ZipFile(self.plan.parent/"bundle.zip") as z:
            names=z.namelist()
            self.assertTrue(any(n.startswith("assets/audio-") for n in names))
            self.assertIn("overlays",json.loads(z.read("plan.json")))
            self.assertIn("audio",json.loads(z.read("plan.json")))

    def test_apply_overlay_transition_audio(self):
        make_wav(self.plan.parent/"tono.wav",.3,440,3000)
        batch={"ops":[
            {"op":"overlay","name":"lote","text":"Lote","start":0,"end":8,"x":.5,"y":.2},
            {"op":"transition","shot":1,"type":"flash","frames":4},
            {"op":"audio","kind":"sfx","file":"tono.wav","frame":12,"gain":.5},
        ]}
        (self.plan.parent/"lote.json").write_text(json.dumps(batch),encoding="utf8")
        result=self.run_tool("apply","--file","lote.json")
        self.assertTrue(result["saved"])
        self.assertEqual(len(result["ops"]),3)
        plan=json.loads(self.plan.read_text(encoding="utf8"))
        self.assertEqual(plan["overlays"][0]["id"],"lote")
        self.assertEqual(plan["transitions"]["1"],{"type":"flash","frames":4})
        self.assertEqual(plan["audio"]["sfx"][0]["frame"],12)
        self.assertEqual(self.run_tool("history")["current"],2)

    def test_cache_resume_and_multiformat(self):
        self.run_tool("overlay","titulo","--text","Hola","--start",0,"--end",24)
        first=self.run_tool("render","-o","a.mp4","--size","96x54","--reuse")
        self.assertEqual((first["cache"]["used"],first["cache"]["rendered"],first["cache"]["segments"]),(0,2,2))
        second=self.run_tool("render","-o","b.mp4","--size","96x54","--reuse")
        self.assertEqual((second["cache"]["used"],second["cache"]["rendered"]),(2,0))
        self.run_tool("overlay","titulo","--text","Hola de nuevo")
        overlay_only=self.run_tool("render","-o","c.mp4","--size","96x54","--reuse")
        self.assertEqual((overlay_only["cache"]["used"],overlay_only["cache"]["rendered"]),(2,0))
        self.run_tool("shot","--id","other","--start",12,"--style","orbit","--frames",24)
        partial=self.run_tool("render","-o","d.mp4","--size","96x54","--reuse")
        self.assertEqual((partial["cache"]["used"],partial["cache"]["rendered"]),(1,1))
        cache_dir=Path(partial["cache"]["dir"])
        segments=sorted(cache_dir.glob("shot-000-*.mp4"))
        self.assertTrue(segments)
        segments[-1].unlink()
        resumed=self.run_tool("render","-o","e.mp4","--size","96x54","--resume")
        self.assertEqual((resumed["cache"]["used"],resumed["cache"]["rendered"]),(1,1))
        for name in ("a.mp4","b.mp4","c.mp4","d.mp4","e.mp4"):
            self.assertTrue((self.plan.parent/name).exists())
        multi=self.run_tool("render","-o","multi.mp4","--size","96x54","--formats","9:16,16:9")
        self.assertEqual(multi["outputs"],[str((self.plan.parent/"multi-9x16.mp4").resolve()),
                                           str((self.plan.parent/"multi-16x9.mp4").resolve())])
        self.assertEqual([(f["aspect"],f["size"]) for f in multi["formats"]],[("9:16",[54,96]),("16:9",[96,54])])
        self.assertTrue(all(f["stream"]["nb_read_frames"]=="24" for f in multi["formats"]))
        self.assertFalse((self.plan.parent/"multi.mp4").exists())


class LibraryAndPrimitives(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=12
        self.data["sky"]=[.02,.03,.05]
        self.publish()

    def test_library_and_template(self):
        catalog=self.run_tool("library","--limit",50)
        self.assertIn("glb",catalog["kinds"])
        self.assertGreaterEqual(catalog["kinds"]["template"],4)
        clips=self.run_tool("library","--has","clip")
        self.assertEqual({r["name"] for r in clips["results"]} >= {"crecer","saludo"},True)
        sets=self.run_tool("library","--kind","set","--query","cable")
        self.assertEqual(sets["results"][0]["name"],"cable-interior")
        template=self.run_tool("apply-template","explicativo-claro","--id","hero","--frames",12,"--fov",50)
        self.assertTrue(template["saved"])
        self.assertEqual(template["shot"]["auto"]["style"],"wide")
        self.assertEqual(template["shot"]["auto"]["fill"],.55)
        self.assertEqual(template["shot"]["fov"],50)
        self.assertEqual(template["template"]["name"],"explicativo-claro")
        self.run_tool("audit","-f",0)

    def test_diagram_primitives(self):
        spec={"entities":{
            "cil":dict(kind="diagram",shape="cylinder",pos=[-2.5,0,0],radius=.4,height=2,color=[.9,.5,.2]),
            "tubo":dict(kind="diagram",shape="tube",pos=[-1.2,0,0],radius=.45,inner=.25,height=2,color=[.2,.7,.9],alpha=.6),
            "cono":dict(kind="diagram",shape="cone",pos=[0,0,0],radius=.5,height=2,color=[.3,.9,.4]),
            "piso":dict(kind="diagram",shape="plane",pos=[0,0,0],width=8,depth=4,color=[.15,.15,.2]),
            "linea":dict(kind="diagram",shape="line",pos=[1.2,0,1],points=[[0,0,0],[0,0,1.2]],radius=.05,color=[1,1,1]),
            "flecha":dict(kind="diagram",shape="arrow",pos=[2.2,0,1],points=[[0,0,0],[0,0,1.2]],radius=.06,color=[1,.2,.2])},
            "environment":{"sky":[.01,.02,.04],"light":1,"lightColor":[1,1,1]}}
        (self.plan.parent/"diag.json").write_text(json.dumps(spec),encoding="utf8")
        self.run_tool("set","diag","--file","diag.json")
        shot=self.run_tool("shot","--id","cono","--set","diag","--reset","--style","orbit",
                           "--angle",10,"--elevation",12,"--fill",.45,"--arc",40,"--frames",12)
        self.assertEqual(shot["shot"]["set"],"diag")
        rows={r["id"]:r for r in self.run_tool("see","-f",4,"--details")["objects"]}
        self.assertEqual(set(rows),{"cil","tubo","cono","piso","linea","flecha"})
        self.assertGreater(rows["cono"]["pixels"],0)
        self.assertEqual(self.run_tool("audit")["status"],"pass")
        self.run_tool("preview","-f",4,"-o","prim.png","--size","160x90")
        self.assertEqual((self.plan.parent/"prim.png").read_bytes()[:8],b"\x89PNG\r\n\x1a\n")
        bad={"entities":{"malo":dict(kind="diagram",shape="tube",pos=[0,0,0],radius=.4,inner=.5,height=1,color=[1,1,1])}}
        self.run_tool("set","malo","--file",self.write_json("bad.json",bad),fail=True)

    def write_json(self,name,data):
        (self.plan.parent/name).write_text(json.dumps(data),encoding="utf8")
        return name
