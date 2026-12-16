"""Animación interna y morphs de GLB, con muestreo determinista por cuadro."""
import json
import struct
import subprocess
import test_v03 as studio


def _glb(path,doc,payload):
    js=json.dumps(doc,separators=(",",":")).encode("utf8")
    js+=b" "*((4-len(js)%4)%4)
    total=12+8+len(js)+8+len(payload)
    path.write_bytes(struct.pack("<4sII",b"glTF",2,total)+struct.pack("<I4s",len(js),b"JSON")+js+
                     struct.pack("<I4s",len(payload),b"BIN\0")+bytes(payload))


def morph_glb(path):
    positions=[(-.5,-.5,0),(.5,-.5,0),(.5,.5,0),(-.5,.5,0)]
    indices=[0,1,2,0,2,3]
    deltas=[(.5,0,0),(-.5,0,0),(.5,0,0),(-.5,0,0)]
    data=bytearray()
    def add(raw,align=4):
        while len(data)%align:
            data.append(0)
        offset=len(data)
        data.extend(raw)
        return offset
    pos=add(b"".join(struct.pack("<3f",*v) for v in positions))
    idx=add(struct.pack("<6H",*indices),2)
    morph=add(b"".join(struct.pack("<3f",*v) for v in deltas))
    times=add(struct.pack("<2f",0.0,1.0))
    weights=add(struct.pack("<2f",0.0,1.0))
    doc={"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],
         "nodes":[{"name":"quad","mesh":0}],
         "meshes":[{"name":"quad","weights":[0.0],"primitives":[{"attributes":{"POSITION":0},"indices":1,"targets":[{"POSITION":2}],"material":0}]}],
         "materials":[{"name":"mat","pbrMetallicRoughness":{"baseColorFactor":[0.8,0.3,0.1,1.0]}}],
         "buffers":[{"byteLength":len(data)}],
         "bufferViews":[{"buffer":0,"byteOffset":pos,"byteLength":48,"target":34962},
                        {"buffer":0,"byteOffset":idx,"byteLength":12,"target":34963},
                        {"buffer":0,"byteOffset":morph,"byteLength":48,"target":34962},
                        {"buffer":0,"byteOffset":times,"byteLength":8},
                        {"buffer":0,"byteOffset":weights,"byteLength":8}],
         "accessors":[{"bufferView":0,"componentType":5126,"count":4,"type":"VEC3","min":[-.5,-.5,0],"max":[.5,.5,0]},
                      {"bufferView":1,"componentType":5123,"count":6,"type":"SCALAR"},
                      {"bufferView":2,"componentType":5126,"count":4,"type":"VEC3","min":[-.5,-.5,0],"max":[.5,.5,0]},
                      {"bufferView":3,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},
                      {"bufferView":4,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]}],
         "animations":[{"name":"crecer","samplers":[{"input":3,"output":4,"interpolation":"LINEAR"}],
                        "channels":[{"sampler":0,"target":{"node":0,"path":"weights"}}]}]}
    _glb(path,doc,data)


def skin_glb(path):
    positions=[(-.5,-.5,0),(.5,-.5,0),(.5,.5,0),(-.5,.5,0)]
    indices=[0,1,2,0,2,3]
    joints=[(0,0,0,0),(1,0,0,0),(1,0,0,0),(0,0,0,0)]
    weights=[(1,0,0,0)]*4
    inverse=[1,0,0,0,0,1,0,0,0,0,1,0,.5,0,0,1, 1,0,0,0,0,1,0,0,0,0,1,0,-.5,0,0,1]
    data=bytearray()
    def add(raw,align=4):
        while len(data)%align:
            data.append(0)
        offset=len(data)
        data.extend(raw)
        return offset
    pos=add(b"".join(struct.pack("<3f",*v) for v in positions))
    idx=add(struct.pack("<6H",*indices),2)
    joint=add(b"".join(struct.pack("<4B",*v) for v in joints),1)
    weight=add(b"".join(struct.pack("<4f",*v) for v in weights))
    ibm=add(b"".join(struct.pack("<f",v) for v in inverse))
    times=add(struct.pack("<2f",0.0,1.0))
    trans=add(struct.pack("<6f",.5,0,0,.5,.8,0))
    doc={"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],
         "nodes":[{"name":"root","children":[1,2,3]},
                  {"name":"left","translation":[-.5,0,0]},
                  {"name":"right","translation":[.5,0,0]},
                  {"name":"pieza","mesh":0,"skin":0}],
         "skins":[{"joints":[1,2],"inverseBindMatrices":4}],
         "meshes":[{"name":"pieza","primitives":[{"attributes":{"POSITION":0,"JOINTS_0":2,"WEIGHTS_0":3},"indices":1,"material":0}]}],
         "materials":[{"name":"mat","pbrMetallicRoughness":{"baseColorFactor":[0.2,0.7,0.3,1.0]}}],
         "buffers":[{"byteLength":len(data)}],
         "bufferViews":[{"buffer":0,"byteOffset":pos,"byteLength":48,"target":34962},
                        {"buffer":0,"byteOffset":idx,"byteLength":12,"target":34963},
                        {"buffer":0,"byteOffset":joint,"byteLength":16,"target":34962},
                        {"buffer":0,"byteOffset":weight,"byteLength":64,"target":34962},
                        {"buffer":0,"byteOffset":ibm,"byteLength":128},
                        {"buffer":0,"byteOffset":times,"byteLength":8},
                        {"buffer":0,"byteOffset":trans,"byteLength":24}],
         "accessors":[{"bufferView":0,"componentType":5126,"count":4,"type":"VEC3","min":[-.5,-.5,0],"max":[.5,.5,0]},
                      {"bufferView":1,"componentType":5123,"count":6,"type":"SCALAR"},
                      {"bufferView":2,"componentType":5121,"count":4,"type":"VEC4"},
                      {"bufferView":3,"componentType":5126,"count":4,"type":"VEC4"},
                      {"bufferView":4,"componentType":5126,"count":2,"type":"MAT4"},
                      {"bufferView":5,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},
                      {"bufferView":6,"componentType":5126,"count":2,"type":"VEC3"}],
         "animations":[{"name":"saludar","samplers":[{"input":5,"output":6,"interpolation":"LINEAR"}],
                        "channels":[{"sampler":0,"target":{"node":2,"path":"translation"}}]}]}
    _glb(path,doc,data)


class ParticleCollision(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=48
        self.data["sky"]=[0,0,0]
        self.publish()

    def test_analytic_bounce(self):
        self.run_tool("emit","bola","--preset","debris","--shape","point","--rate",0,"--burst",1,
                      "--life",3,"--speed",0,"--spread",0,"--variation",0,"--gravity",0,0,-9.81,
                      "--drag",0,"--pos",0,0,3,"--collide",0,"--bounce",.5,"--friction",.5,
                      "--start",0,"--seed",1,"--budget",10,"--limit",1)
        def row(frame):
            return self.run_tool("emitters","-f",frame,"--samples",1)["samples"][0]
        self.assertAlmostEqual(row(12)["pos"][2],3-9.81*.5**2/2,places=4)
        self.assertEqual(row(12)["bounces"],0)
        hit=row(24)
        self.assertEqual(hit["bounces"],1)
        self.assertAlmostEqual(hit["pos"][2],.6030407,places=4)
        self.assertAlmostEqual(hit["velocity"][2],1.6980407,places=4)
        self.assertGreater(row(47)["bounces"],hit["bounces"])
        self.assertGreaterEqual(row(47)["pos"][2],0)
        self.run_tool("preview","-f",24,"-o","bounce.png","--size","160x90")
        definition=self.run_tool("emitters","--preset","debris")["definition"]
        self.assertEqual(definition["collide"],0.0)
        old=self.plan.read_bytes()
        self.run_tool("emit","malo","--preset","sparks","--collide",0,"--turbulence",.2,"--dry-run",fail=True)
        self.run_tool("emit","malo","--preset","sparks","--collide",0,"--bounce",1.2,"--dry-run",fail=True)
        self.assertEqual(old,self.plan.read_bytes())


class AnimatedGLB(studio.Studio):
    def setUp(self):
        super().setUp()
        self.data["frames"]=48
        self.data["sky"]=[0,0,0]
        self.publish({"hero":{"visible":False}})

    def box(self,name):
        raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(self.plan.parent/name),
                                     "-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
        xs=[]; ys=[]
        for index in range(0,len(raw),3):
            if raw[index]+raw[index+1]+raw[index+2]>24:
                cell=index//3
                xs.append(cell%160)
                ys.append(cell//160)
        return (max(xs)-min(xs)+1,max(ys)-min(ys)+1,min(ys),max(ys),len(xs)) if xs else None

    def preview(self,frame,name,path=(),size="160x90"):
        self.run_tool("preview","-f",frame,"-o",name,"--size",size)
        return self.box(name)

    def test_morph_playback_loop_and_rest(self):
        path=self.plan.parent/"morph.glb"; morph_glb(path)
        result=self.run_tool("import","--file",path,"--id","morph","--at",0,0,0,"--height",2)
        self.assertEqual(result["model"]["animations"],1)
        self.assertEqual(result["model"]["morphs"],1)
        self.assertEqual(result["model"]["clips"]["crecer"]["frames"],30)
        self.run_tool("edit","--id","morph","--clip","crecer","--clip-loop","repeat","--clip-speed",1)
        base=self.preview(0,"m0.png")
        half=self.preview(12,"m12.png")
        looped=self.preview(24,"m24.png")
        self.assertGreater(half[0],base[0]+8)
        self.assertAlmostEqual(looped[0],base[0],delta=2)
        state=self.run_tool("query","--id","morph","-f",12)["results"][0]
        self.assertEqual((state["clip"],state["clipFrame"],state["clipLoop"]),("crecer",15.0,"repeat"))
        self.assertEqual(self.run_tool("query","--id","morph","-f",24)["results"][0]["clipFrame"],1.0)
        visibility=self.run_tool("see","-f",12,"--id","morph","--resolution",96)["objects"][0]
        self.assertIsNotNone(visibility["pixels"])
        self.assertGreater(visibility["pixels"],0)
        self.run_tool("edit","--id","morph","--clip","rest","--key",20)
        rest=self.preview(22,"m22.png")
        self.assertAlmostEqual(rest[0],base[0],delta=2)
        self.assertIsNone(self.run_tool("query","--id","morph","-f",22)["results"][0]["clip"])
        old=self.plan.read_bytes()
        self.run_tool("edit","--id","morph","--clip","missing","--dry-run",fail=True)
        self.run_tool("edit","--id","hero","--clip","crecer","--dry-run",fail=True)
        self.assertEqual(old,self.plan.read_bytes())

    def test_clip_controls(self):
        path=self.plan.parent/"morph.glb"; morph_glb(path)
        self.run_tool("import","--file",path,"--id","morph","--at",0,0,0,"--height",2)
        self.run_tool("edit","--id","morph","--clip","crecer","--clip-start",6,"--clip-speed",2,"--clip-loop","once")
        frame=lambda f:self.run_tool("query","--id","morph","-f",f)["results"][0]["clipFrame"]
        self.assertEqual(frame(0),0.0)
        self.assertEqual(frame(6),0.0)
        self.assertEqual(frame(10),10.0)
        self.assertEqual(frame(30),29.0)
        self.run_tool("edit","--id","morph","--clip-loop","pingpong","--clip-speed",1,"--clip-start",0)
        self.assertEqual(self.run_tool("query","--id","morph","-f",12)["results"][0]["clipFrame"],15.0)
        self.assertEqual(self.run_tool("query","--id","morph","-f",24)["results"][0]["clipFrame"],28.0)
        self.run_tool("edit","--id","morph","--clip","crecer","--clip-speed",1,"--clip-loop","repeat")
        self.run_tool("edit","--id","morph","--clip-frame",7.5,"--key",8)
        self.assertEqual(frame(4),3.75)
        self.assertEqual(frame(8),7.5)
        self.run_tool("pack","-o","anim.zip")
        import zipfile
        with zipfile.ZipFile(self.plan.parent/"anim.zip") as z:
            self.assertTrue(any(n.startswith("assets/") and n.endswith(".glb") for n in z.namelist()))
            self.assertIn("morph",json.loads(z.read("plan.json"))["changes"])

    def test_skin_animation_and_independent_instances(self):
        path=self.plan.parent/"skin.glb"; skin_glb(path)
        result=self.run_tool("import","--file",path,"--id","skin","--at",0,0,0,"--height",2)
        self.assertEqual(result["model"]["skins"],1)
        self.assertEqual(result["model"]["clips"]["saludar"]["frames"],30)
        self.run_tool("edit","--id","skin","--clip","saludar","--clip-loop","repeat")
        start=self.preview(0,"s0.png")
        moved=self.preview(12,"s12.png")
        self.assertNotEqual(moved,start)
        self.assertLess(moved[2],start[2])
        self.assertEqual(self.run_tool("query","--id","skin","-f",12)["results"][0]["clipFrame"],15.0)
        self.assertIsNotNone(self.run_tool("see","-f",12,"--id","skin","--resolution",96)["objects"][0]["pixels"])
        # Dos instancias del mismo GLB mantienen relojes independientes.
        self.run_tool("delete","--id","skin")
        morph=self.plan.parent/"morph.glb"; morph_glb(morph)
        self.run_tool("import","--file",morph,"--id","left","--at",-2,0,0,"--height",1)
        self.run_tool("import","--file",morph,"--id","right","--at",2,0,0,"--height",1)
        self.run_tool("edit","--id","left","--clip","crecer","--clip-loop","repeat")
        def halves(frame,name):
            self.run_tool("preview","-f",frame,"-o",name,"--size","160x90")
            raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(self.plan.parent/name),
                                         "-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
            left=0; right=bytearray()
            for index in range(0,len(raw),3):
                x=(index//3)%160
                if x>=80:
                    right.extend(raw[index:index+3])
                elif raw[index]+raw[index+1]+raw[index+2]>24:
                    left+=1
            return left,bytes(right)
        before=halves(0,"i0.png")
        after=halves(12,"i12.png")
        self.assertNotEqual(after[0],before[0])
        self.assertEqual(after[1],before[1])
