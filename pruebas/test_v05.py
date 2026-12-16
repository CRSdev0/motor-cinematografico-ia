"""Inventario de cámara con siluetas conocidas."""
import test_v03 as studio


class Perception(studio.Studio):
    def test_crop(self):
        # El centro de la cara frontal cae en el borde derecho con FOV 90°.
        self.data["shots"][0].update(target=[0,0,1],fov=90)
        self.data["entities"]["hero"]=studio.box([9,0,0],[4,.01,2])
        self.publish()
        row=self.run_tool("see","--id","hero")["objects"][0]
        self.assertAlmostEqual(row["visible"],.5,delta=.04)
        self.assertEqual(row["occluded"],0)
        self.assertAlmostEqual(row["cropped"],.5,delta=.04)

    def test_occlusion(self):
        self.data["entities"]["wall"]=studio.box([1,-4,-1],[2,.3,4])
        self.publish()
        row=self.run_tool("see","--id","hero")["objects"][0]
        self.assertAlmostEqual(row["visible"],.5,delta=.04)
        self.assertEqual(row["cropped"],0)
        self.assertAlmostEqual(row["occluded"],.5,delta=.04)
        self.assertEqual(row["blockers"]["wall"],row["silhouettePixels"]-row["pixels"])
        self.data["entities"]["wall"]=studio.box([0,-4,-1],[4,.3,4])
        self.publish()
        r=self.run_tool("see","--id","hero","wall")
        self.assertEqual(r["counts"]["prop"]["seen"],1)
        self.assertEqual(r["objects"][1]["status"],"occluded")
        self.assertEqual(r["objects"][1]["visible"],0)

    def test_alpha_and_particles(self):
        self.data["entities"]["wall"]=studio.box([1,-4,-1],[2,.3,4])
        self.publish({"wall":{"alpha":.5}})
        result=self.run_tool("see","--id","hero")
        row=result["objects"][0]
        self.assertEqual(result["maskMode"],"alpha")
        self.assertNotIn("particlesIncluded",result)
        self.assertGreater(row["visible"],.55)
        self.assertLess(row["visible"],.7)
        self.assertEqual(row["status"],"partial")
        self.assertAlmostEqual(row["pixels"]+row["blockers"]["wall"],row["silhouettePixels"],places=2)
        inventory=self.run_tool("see","--details")
        by_id={r["id"]:r for r in inventory["objects"]}
        self.assertIn("hero",by_id)
        self.assertGreater(by_id["hero"]["pixels"],0)
        self.assertLess(by_id["hero"]["visible"],1)
        self.publish({"wall":{"visible":False},"hero":{"alpha":.5}})
        own=self.run_tool("see","--id","hero")["objects"][0]
        self.assertEqual(own["status"],"complete")
        self.assertEqual(own["visible"],1)
        self.data["entities"].pop("wall")
        self.publish()
        self.run_tool("emit","smoke","--shape","point","--style","quad","--start",0,"--burst",1,"--rate",0,
                      "--life",3,"--speed",0,"--spread",0,"--variation",0,"--gravity",0,0,0,"--drag",0,
                      "--turbulence",0,"--pos",0,-6,1,"--size",4,4,"--alpha",1,1,"--colors","000000","--limit",1)
        covered=self.run_tool("see","--id","hero")
        self.assertTrue(covered["particlesIncluded"])
        self.assertEqual(covered["maskMode"],"alpha")
        row=covered["objects"][0]
        self.assertEqual(row["status"],"occluded")
        self.assertEqual(row["visible"],0)
        self.assertIn("particles:smoke",row["blockers"])
        self.run_tool("emit","smoke","--pos",0,5,1)
        row=self.run_tool("see","--id","hero")["objects"][0]
        self.assertEqual(row["status"],"complete")
        self.assertEqual(row["visible"],1)
        self.assertEqual(row["blockers"],{})

    def test_inventory(self):
        self.data["entities"]["other"]=studio.box([100,0,0],[1,1,1])
        self.publish()
        result=self.run_tool("see","--static","--kind","prop","--aspect","9:16")
        self.assertEqual(result["counts"]["prop"]["complete"],1)
        self.assertEqual(result["objects"][0]["visible"],1)
        self.assertEqual(result["maskSize"],[180,320])
        self.assertEqual(self.run_tool("see","--id","other")["objects"][0]["status"],"outside")
        self.publish({"hero":{"visible":False}})
        self.assertEqual(self.run_tool("see","--id","hero")["objects"][0]["status"],"hidden")
        self.run_tool("see","--id","missing",fail=True)

    def test_static_keeps_moving_blockers(self):
        self.data["entities"]["wall"]=studio.box([1,-4,-1],[2,.3,4])
        self.publish({"wall":{"pos":{"keys":[[0,[1,-4,-1]],[3,[8,-4,-1]]]}}})
        result=self.run_tool("see","--static","--details")
        self.assertEqual(len(result["objects"]),1)
        self.assertIn("wall",result["objects"][0]["blockers"])
        self.assertEqual(self.run_tool("see","--static","-f",3)["counts"]["prop"]["complete"],1)


