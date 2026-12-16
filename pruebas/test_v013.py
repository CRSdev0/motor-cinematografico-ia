"""Salidas compactas, audio por frase, wipe/crossfade en render y storyboard, filtros de biblioteca."""
import json
import math
from pathlib import Path
import struct
import subprocess
import wave
import test_v03 as studio


def write_wav(path,seconds=.5,freq=440,rate=44100,channels=2,amp=5000):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(channels); w.setsampwidth(2); w.setframerate(rate)
        frames=[]
        for i in range(int(seconds*rate)):
            value=int(amp*math.sin(2*math.pi*freq*i/rate))
            frames.append(struct.pack("<"+"h"*channels,*([value]*channels)))
        w.writeframes(b"".join(frames))


def video_frames(path,width,height):
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
    size=width*height*3
    return [raw[i:i+size] for i in range(0,len(raw),size)]


class CompactAndAudio(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=24
        self.data["sky"]=[.1,.2,.3]
        self.publish()

    def test_compact_outputs(self):
        inspect=self.run_tool("inspect","--brief")
        self.assertNotIn("editing",inspect)
        self.assertIn("frames",inspect)
        fields=self.run_tool("inspect","--fields","name,frames")
        self.assertEqual(set(fields)-{"ok"},{"name","frames"})
        query=self.run_tool("query","--kind","prop","--limit",2,"--fields","id,pos,visible")
        self.assertTrue(all(set(row)<= {"id","pos","visible"} for row in query["results"]))
        brief_query=self.run_tool("query","--kind","prop","--limit",2,"--brief")
        self.assertTrue(all(set(row)<= {"id","kind","pos","visible"} for row in brief_query["results"]))
        audit=self.run_tool("audit","-f",0,"--brief")
        self.assertIn("scope",audit)
        self.assertNotIn("alternatives",audit["shots"][0])
        self.assertNotIn("tested",audit["shots"][0])
        one=self.run_tool("audit","-f",0,"--fields","status,scope")
        self.assertEqual(set(one)-{"ok"},{"status","scope"})
        see=self.run_tool("see","--id","hero","--brief","--fields","id,kind,pixels")
        self.assertEqual(set(see["objects"][0]),{"id","kind","pixels"})
        self.run_tool("inspect","--fields","missing_field",fail=True)

    def test_overlay_newline_roll_and_draft_coordinates(self):
        plan=json.loads(self.plan.read_text(encoding="utf8"))
        plan["shots"][0]["target"]=[0,0,1]
        self.plan.write_text(json.dumps(plan),encoding="utf8")
        self.run_tool("camera","--roll",20)
        from motor.scene import Scene
        from motor import presentation
        scene=Scene(self.base,json.loads(self.plan.read_text(encoding="utf8")),self.plan.parent)
        x,y=presentation.project(scene,0,[1,0,1],(160,90))
        self.assertAlmostEqual(x,.5501,delta=.01)
        self.assertAlmostEqual(y,.4676,delta=.01)
        self.run_tool("overlay","dos_lineas","--text","Linea 1\nLinea 2","--start",0,"--end",12)
        scene=Scene(self.base,json.loads(self.plan.read_text(encoding="utf8")),self.plan.parent)
        ass=presentation.overlay_ass(scene,(160,90))
        self.assertIn("Linea 1\\NLinea 2",ass)
        draft=self.run_tool("draft","-o","dirs","--directions",2,"--frames",4,"--tile",128)
        self.assertEqual(len(draft["directions"]),2)
        self.assertEqual(draft["directions"][0]["metrics"]["shots"][0]["note"],"objetivo por coordenadas: usa audit --id")
        self.assertTrue(Path(draft["directions"][0]["storyboard"]).exists())

    def test_cue_audio_without_tts(self):
        write_wav(self.plan.parent/"voz1.wav",.5,440,44100,2)
        write_wav(self.plan.parent/"voz2.wav",.5,660,22050,1)
        script={"cues":[
            {"id":"uno","audio":"voz1.wav","caption":"Uno","start":0},
            {"id":"dos","audio":"voz2.wav","caption":"Dos"},
        ]}
        (self.plan.parent/"guion.json").write_text(json.dumps(script),encoding="utf8")
        result=self.run_tool("script","--file","guion.json")
        self.assertEqual([(c["start"],c["end"]) for c in result["cues"]],[(0,12),(12,24)])
        guide=self.run_tool("track","-o","guia.wav")
        with wave.open(str(self.plan.parent/"guia.wav"),"rb") as w:
            self.assertEqual((w.getnchannels(),w.getsampwidth(),w.getframerate()),(1,2,22050))
            self.assertEqual(w.getnframes(),22050)
            raw=w.readframes(w.getnframes())
            self.assertGreater(max(struct.unpack("<"+"h"*(len(raw)//2),raw)),1000)
        rendered=self.run_tool("render","--size","96x54","--voice","-o","voz.mp4")
        self.assertEqual(rendered["stream"]["nb_read_frames"],"24")
        streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=codec_type",
                                                    "-of","json",str(self.plan.parent/"voz.mp4")]))["streams"]
        self.assertEqual([s["codec_type"] for s in streams],["video","audio"])
        self.run_tool("pack","-o","voz.zip")
        import zipfile
        with zipfile.ZipFile(self.plan.parent/"voz.zip") as z:
            self.assertIn("voz1.wav",z.namelist())
            self.assertIn("voz2.wav",z.namelist())
        write_wav(self.plan.parent/"voz3.wav",.25,880,44100,1)
        changed=self.run_tool("audio","voice","--file","voz3.wav","--cue","uno")
        self.assertTrue(changed["track"]["audio"].startswith("assets/audio-"))
        plan=json.loads(self.plan.read_text(encoding="utf8"))
        self.assertTrue(plan["script"]["cues"][0]["audio"].startswith("assets/audio-"))
        write_wav(self.plan.parent/"larga.wav",1.5,300,22050,1)
        old=self.plan.read_bytes()
        self.run_tool("audio","voice","--file","larga.wav","--cue","uno",fail=True)
        self.assertEqual(old,self.plan.read_bytes())
        bad={"cues":[{"id":"x","audio":"missing.wav","end":12}]}
        (self.plan.parent/"bad.json").write_text(json.dumps(bad),encoding="utf8")
        (self.plan.parent/"base.json").write_text(self.plan.read_text(encoding="utf8"),encoding="utf8")


class TransitionsAndLibrary(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=24
        self.data["sky"]=[.25,.3,.4]
        self.data["entities"]["other"]=studio.box([2.5,0,0],[1.2,1.2,1.2])
        self.publish()
        self.run_tool("shot","--id","other","--start",12,"--style","orbit","--frames",24,"--fov",60)

    def render_frames(self,name):
        self.run_tool("render","-o",name,"--size","96x54")
        return video_frames(self.plan.parent/name,96,54)

    def test_wipe_crossfade_storyboard(self):
        base=self.render_frames("base.mp4")
        self.run_tool("transition",1,"--type","wipe","--frames",6)
        wipe=self.render_frames("wipe.mp4")
        self.assertEqual(len(wipe),24)
        mean=lambda data:sum(data)/(len(data)*255)
        self.assertLess(mean(wipe[11]),.01)
        self.assertGreater(mean(wipe[12]),.02)
        self.assertGreater(mean(wipe[9]),.02)
        self.run_tool("transition",1,"--type","crossfade","--frames",6)
        cross=self.render_frames("cross.mp4")
        self.assertEqual(len(cross),24)
        def mad(a,b):
            return sum(abs(x-y) for x,y in zip(a,b))/(len(a)*255)
        self.assertLess(mad(cross[8],base[8]),.03)
        self.assertLess(mad(cross[15],base[15]),.03)
        self.assertGreater(mad(cross[11],base[11]),.02)
        self.assertGreater(mad(cross[12],base[12]),.02)
        self.assertGreater(mad(cross[11],cross[12]),.01)
        sheet=self.run_tool("storyboard","-o","trans.png","--frames",6,"--tile",128,"--force")
        self.assertTrue((self.plan.parent/"trans.png").exists())
        self.assertGreaterEqual(len(sheet["frames"]),4)
        # reuse/resume siguen funcionando si no hay crossfade; con crossfade hay render directo válido
        cached=self.run_tool("render","-o","cache.mp4","--size","96x54","--reuse")
        self.assertEqual(cached["stream"]["nb_read_frames"],"24")
        self.run_tool("transition",1,"--type","flash","--frames",4)
        flash=self.render_frames("flash.mp4")
        self.assertGreater(mean(flash[11]),mean(base[11])+.02)

    def test_library_filters(self):
        morph=self.run_tool("library","--tag","morph")
        self.assertEqual([r["name"] for r in morph["results"]],["crecer"])
        collision=self.run_tool("library","--tag","collision")
        self.assertIn("debris",[r["name"] for r in collision["results"]])
        small=self.run_tool("library","--kind","glb","--min-size",.5,"--max-size",2)
        self.assertEqual({r["name"] for r in small["results"]},{"crecer","saludo"})
        empty=self.run_tool("library","--kind","glb","--min-size",10)
        self.assertEqual(empty["count"],0)
        templates=self.run_tool("library","--kind","template","--tag","orbit")
        self.assertGreaterEqual(len(templates["results"]),2)
        self.run_tool("library","--min-size",5,"--max-size",1,fail=True)
