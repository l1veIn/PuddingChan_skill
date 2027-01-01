"""Offline H3 timing regression. Synthetic controls only, no game or model."""
import importlib.util
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np
from PIL import Image


module = importlib.util.spec_from_file_location("lanes", Path(__file__).parents[1] / "scripts/lanes.py")
lanes = importlib.util.module_from_spec(module)
module.loader.exec_module(lanes)
queue_spec = importlib.util.spec_from_file_location("cloud", Path(__file__).parents[1] / "scripts/cloud_queue.py")
cloud_queue = importlib.util.module_from_spec(queue_spec)
queue_spec.loader.exec_module(cloud_queue)


class LaneTimingTest(unittest.TestCase):
    def test_prompt_enforces_h3_limit_before_handoff(self):
        text = lanes.prompt("pixel art", ["step", "turn", "raise fist"], True, True)
        self.assertLessEqual(len(text), 2000)
        self.assertIn("near/far leg swap", text)
        with self.assertRaisesRegex(ValueError, "2000"):
            lanes.prompt("a"*500, ["b"*350]*3, True, True)

    def test_alternate_take_has_different_torso_with_identical_silhouette(self):
        a = np.full((100, 100, 3), 128, np.uint8)
        a[20:80, 30:70] = [190, 60, 32]
        b = a.copy()
        b[20:53, 30:70] = [240, 203, 198]
        x = {t:a for t in [4, 19, 37, 59, 95]}
        y = dict(x)
        y[37] = b
        score, flags = lanes.disagreements(x,y)
        self.assertEqual(flags, {37})
        self.assertGreater(score[37], .5)
        self.assertEqual(lanes.disagreements(x,x)[1], set())
        with self.assertRaisesRegex(ValueError, "窗口"):
            lanes.disagreements(x, {37:a})

    def test_windows_use_real_pose_ids_and_exclude_warmup_and_reprise(self):
        row = dict(first=2, n=3, spans=[[0,0,9],[3,9,18],[3,18,60],[19,60,81],
                                         [21,81,120],[21,120,124]])
        windows = lanes.review_windows(row)
        self.assertEqual([(w["frame"], w["tick"]) for w in windows], [(3,38),(19,70),(21,100)])
        self.assertEqual(lanes.review_windows({}), [])

    def test_previous_take_requires_verified_inputs_and_a_separate_return(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            current = dict(pack_sha256="packA", source_sha256="A", role="role")
            previous = dict(current)
            path = root / "report.json"
            lanes.write(path,previous)
            with self.assertRaisesRegex(ValueError, "同一原片"):
                lanes.previous_take(root,current,"12",(128,128),{6})
            previous.update(pack_sha256="packB",source_sha256="B")
            lanes.write(path,previous)
            with self.assertRaisesRegex(ValueError, "同一拼录包"):
                lanes.previous_take(root,current,"12",(128,128),{6})
            previous.update(pack_sha256="packA",lanes={"12":{"file":"a.mp4","sha256":"old"}})
            (root/"a.mp4").write_bytes(b"changed")
            lanes.write(path,previous)
            with self.assertRaisesRegex(ValueError, "已变化"):
                lanes.previous_take(root,current,"12",(128,128),{6})

    def test_mapping_retains_tail_and_separate_visits(self):
        src = lanes.SOURCE_FRAMES
        self.assertEqual(src, sorted(set(src)))
        self.assertEqual((len(src), src[0], src[-1]), (120, 0, 123))
        self.assertEqual(set(range(124)) - set(src), {15, 46, 77, 108})
        self.assertEqual(lanes.cloud_spans([[6, 111, 120], [6, 120, 123], [9, 123, 124]]),
                         [[6, 107, 116], [6, 116, 119], [9, 119, 120]])
        with self.assertRaisesRegex(ValueError, "会丢失动作"):
            lanes.cloud_spans([[7, 108, 109]])

    def make_pack(self, root, offline=False):
        job = root / "work" / "角色配置" / "src"
        job.mkdir(parents=True)
        lanes.write(job / "角色.json", {"职业": "男鬼剑"})
        tasks = root / "work" / "src" / "任务"
        tasks.mkdir(parents=True)
        for i in range(3):
            code = f"0{i+1}"
            pic = code + ".png"
            ref = Image.new("RGB", (128, 160), (128, 128, 128))
            ref.paste("red", (30, 30, 100, 130))
            ref.save(tasks / pic)
            (tasks / (code + ".txt")).write_text("loop", encoding="utf8")
            spans = [[i, 0, 9], [i, 9, 18], [i, 18, 123], [i + 10, 123, 124]]
            lanes.write(tasks / (code + ".json"),
                        dict(name=code, role="src", w=32, h=40, z=4, rz=3, T=124, pic2=0,
                             first=2, n=1, org={i: [], i + 10: []}, spans=spans,
                             control_spans=spans, A=pic, back=pic, motion=code + ".mp4"))
            with lanes.encoder(tasks / (code + ".mp4"), (96, 120)) as push:
                for t in range(124):
                    # The high-contrast terminal pose occupies a single frame.
                    value = 40 * i + (150 if t == 123 else 20)
                    push(np.full((120, 96, 3), value, np.uint8), t)
        return lanes.pack(SimpleNamespace(tasks=tasks, role="demo", number="90", segments=["01", "02", "03"],
                                          appearance="trial", cue=["a", "b", "c"], blocked=[],
                                          offline_check=offline, out=root / "pack"))

    def test_visual_review_does_not_shorten_or_approve_a_lane(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            result = self.make_pack(root, offline=True)
            _, spec, tasks, _ = lanes.load_pack(root / "pack")
            with self.assertRaisesRegex(ValueError, "拼录包"):
                cloud_queue.request(dict(project="trial", segment="body:01+02+03", pack=str(root/"pack"),
                                         pack_sha256=result["sha256"]))
            out = root / "inspection"
            v = lanes.split(SimpleNamespace(pack=root / "pack", video=tasks / spec["motion"],
                                            out=out, only="02", offset=[0, 0], review_tail=False))
            self.assertTrue(v["state"]["02"].startswith("test_"))
            self.assertTrue((out / v["inspection"]["02"]["board"]).is_file())
            lane = lanes.read(out / "report.json")["lanes"]["02"]
            self.assertEqual(lane["board_rows"], ["guide", "current"])
            self.assertEqual(lane["review_windows"][0]["frame"], 1)
            self.assertEqual(sum(1 for _ in lanes.decode(out/lane["file"], (128,160))),124)

    def test_encoded_timing_and_handoff(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            result = self.make_pack(root)
            receipt, spec, tasks, _ = lanes.load_pack(root / "pack")
            master = tasks / spec["motion"]
            cloud = tasks / spec["cloud_motion"]
            self.assertEqual(spec["T"], 124)
            self.assertEqual(spec["provider"], "cloud")
            row = dict(project="trial", segment="body:01+02+03", pack=str(root/"pack"), pack_sha256=result["sha256"])
            opts = cloud_queue.request(row)
            self.assertEqual(opts["videos"], [str(cloud)])
            self.assertEqual(opts["images"], [str(tasks / spec["A"])])
            self.assertEqual((opts["ratio"], opts["duration"]), ("16:9", 5))
            self.assertNotIn("provider", opts)
            with self.assertRaisesRegex(ValueError, "栏序"):
                cloud_queue.request(dict(row, segment="body:02+01+03"))
            with self.assertRaisesRegex(ValueError, "清单摘要"):
                cloud_queue.request(dict(row, pack_sha256="edited"))
            self.assertEqual(lanes.digest(cloud), result["cloud_sha256"])
            self.assertEqual(sum(1 for _ in lanes.decode(master)), 124)
            with self.assertRaisesRegex(ValueError, "严格 5 秒"):
                list(lanes.decode(master, cloud=True))
            with self.assertRaisesRegex(ValueError, "应有 124 帧"):
                list(lanes.decode(cloud))
            stamps = []
            for frame in lanes.decode(cloud, cloud=True):
                rgb = frame.to_ndarray(format="rgb24")
                stamps.append([int(rgb[384, 224 + 448 * i, 0]) for i in range(3)])
            self.assertEqual(len(stamps), 120)
            for i, row in enumerate(spec["lanes"]):
                self.assertEqual(row["spans"][-1], [i + 10, 123, 124])
                self.assertEqual(row["cloud_control_spans"][-1], [i + 10, 119, 120])
                self.assertGreater(stamps[-1][i] - stamps[-2][i], 100)
            args = SimpleNamespace(pack=root / "pack", sha256=result["sha256"], work=root / "work")
            self.assertFalse(lanes.handoff(args)["submitted"])
            copied = root / "work/demo/任务" / cloud.name
            self.assertEqual(lanes.digest(copied), result["cloud_sha256"])
            # Previous manifests remain readable for existing returns, but cannot be resubmitted.
            receipt["schema"] = 1
            lanes.write(args.pack / "manifest.json", receipt)
            args.sha256 = lanes.digest(args.pack / "manifest.json")
            with self.assertRaisesRegex(ValueError, "旧包"):
                lanes.handoff(args)
            cloud.write_bytes(master.read_bytes())
            with self.assertRaisesRegex(ValueError, "输入已改变"):
                lanes.load_pack(args.pack)

    def test_depth_review_distinguishes_controls_failures_and_blue_clothes(self):
        rows = [dict(name="举手", segment="03"), dict(name="转身", segment="02", tint=False),
                dict(name="走路", segment="04", tint=True)]
        self.assertEqual([(r["lane"],r["segment"]) for r in lanes.depth_hints(rows)], [("右","04")])
        info = lanes.inspection_summary({
            "04": dict(status="hold", appearance=dict(blue_ticks=list(range(124)),tint_ticks=[])),
            "02": dict(status="review", appearance=dict(blue_ticks=[],tint_ticks=[3,5])),
            "03": dict(status="test_hold", appearance=dict(blue_ticks=[],tint_ticks=[]))})
        self.assertEqual(info["04"]["blue_ticks"],124)
        self.assertIn("控片人偶 124 帧", info["04"]["label"])
        self.assertIn("待助手看图", info["02"]["label"])
        self.assertIn("暂未导入", info["03"]["label"])

    def test_inspection_maps_suspect_ticks_to_target_frames_and_excludes_redundant_tail(self):
        row = dict(status="hold", edge=[1, 2], clip=[5], missing=[8], median_height=85,
                   appearance=dict(blue_ticks=[], tint_ticks=[20, 21, 122]), excluded_ticks=[122, 123],
                   review_windows=[dict(frame=f, span=span) for f, span in
                                   [(27,[1, 9]), (28,[9, 20]), (29,[20, 22]), (30,[120, 124])]])
        result = lanes.inspection_summary({"01": row})["01"]
        self.assertEqual(result["affected_frames"], [27,29])
        for reason in ("人物偏小", "贴边 2 帧", "切边 1 帧", "未检出人物 1 帧", "局部蓝色偏多 2 帧"):
            self.assertIn(reason, result["label"])
        self.assertIn("保留最佳结果", result["next"])

    def test_colored_mannequin_not_recoverable_but_blue_hero_is_valid(self):
        sprite=np.full((160,96,3),128,np.uint8)
        sprite[12:140,22:70]=(30,47,164)
        guide=lanes.appearance(sprite)
        sprite[12:140,22:70]=(252,240,221)
        hero=lanes.appearance(sprite)
        self.assertEqual(lanes.appearance_notes([hero,None,guide],[hero])["blue_ticks"],[2])
        self.assertFalse(lanes.blue_guide(guide,[guide,hero]))
        self.assertFalse(lanes.blue_guide(hero,[hero]))

    def test_tail_isolation_requires_a_complete_repeat_hold(self):
        entry = dict(missing=[123],edge=[],clip=[],appearance={"blue_ticks":[]},median_height=200)
        row = dict(first=2,n=1,targets=[2],spans=[[0,0,9],[2,9,18],[2,18,115],[2,115,124]])
        self.assertTrue(lanes.redundant_last(row,entry))
        self.assertTrue(lanes.redundant_last(row,dict(entry,clip=[122])))
        self.assertTrue(lanes.redundant_last(row,dict(entry,clip=[121,122])))
        self.assertFalse(lanes.redundant_last(row,dict(entry,clip=[120,121,122])))
        self.assertEqual(lanes.excluded_tail(dict(entry,clip=[121])),[121,122,123])
        self.assertFalse(lanes.redundant_last(row,dict(entry,appearance={"blue_ticks":[123]})))
        row["spans"][-1][0] = 3
        self.assertFalse(lanes.redundant_last(row,entry))
        row["spans"] = [[0,0,9],[2,9,18],[2,18,124]]
        self.assertFalse(lanes.redundant_last(row,entry))

    def test_single_crop_auto_uses_the_full_take_and_never_squashes_it(self):
        # 768 square → 614×768 cover window. A lone last pose crosses the old
        # centre crop by one pixel. No per-frame panning, no clipping.
        boxes = [(130,25,610,714)]*123 + [(366,32,692,735)]
        layout = lanes.single_crop(768,768,(512,640),boxes)
        self.assertEqual(layout["fit"],"cover")
        self.assertGreater(layout["offset"][0],0)
        x,y,w,h = layout["crop"]
        self.assertTrue(all(x+2<=l and y+2<=t and r<=x+w-2 and b<=y+h-2
                            for l,t,r,b in boxes))
        exact = lanes.single_crop(768,768,(512,640),[(80,20,694,702)])
        self.assertEqual(exact["crop"],[80,0,614,768])
        self.assertEqual(exact["offset"],[3,0])
        over = lanes.single_crop(768,768,(512,640),boxes+[(74,46,680,700)])
        self.assertEqual(over["fit"],"contain")
        self.assertIn("超出裁窗",over["fit_warning"])
        safe = lanes.single_crop(768,768,(512,640),[None,(80,20,620,700)])
        self.assertEqual(safe["offset"],[0,0])
        vertical = lanes.single_crop(768,768,(640,512),[(120,12,600,550)])
        self.assertLess(vertical["offset"][1],0)
        self.assertEqual(vertical["offset"][0],0)

    def test_single_safety(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.make_pack(root)
            task = root / "work/src/任务/01.json"
            ref = Image.new("RGB",(128,160),(128,128,128))
            ref.paste("red",(30,15,98,139))
            ref.save(task.parent/"01.png")
            for name, left, state in [("safe",52,"review"),("unsafe",6,"hold")]:
                video = root/(name+".mp4")
                with lanes.encoder(video, (160,160)) as push:
                    for t in range(124):
                        rgb = np.full((160,160,3),128,np.uint8)
                        rgb[20:140,left:left+44] = [207,58,44]
                        if t == 123:
                            rgb[90:125,left:left+7] = [0,32,178]
                        push(rgb,t)
                out = root/name
                res = lanes.single(SimpleNamespace(task=task, video=video, offset=[0,0], out=out))
                self.assertEqual(res["state"]["01"],state)
                report = lanes.read(out/"report.json")
                self.assertEqual(report["inspection"], res["inspection"])
                info = report["lanes"]["01"]
                self.assertEqual(info["crop"],[16,0,128,160])
                self.assertEqual(info["ticks"],124)
                self.assertEqual(len(info["clip"]),0 if left==52 else 124)
                if left==52:
                    self.assertIn(123,info["appearance"]["tint_ticks"])
                    self.assertFalse(info["appearance"]["blue_ticks"])

                else:
                    auto = root/"auto"
                    res = lanes.single(SimpleNamespace(task=task,video=video,out=auto))
                    self.assertEqual(res["state"]["01"],"review")
                    self.assertEqual(res["fit"],"cover")
                    self.assertLess(res["offset"][0],0)
                    self.assertEqual(lanes.read(auto/"report.json")["lanes"]["01"]["clip"],[])
                    padded = root/"pad"
                    res = lanes.single(SimpleNamespace(task=task, video=video, offset=[0,0], out=padded, fit="contain"))
                    self.assertEqual(res["state"]["01"],"review")
                    self.assertEqual(lanes.read(padded/"report.json")["lanes"]["01"]["padding"],[0,20,0,20])



if __name__ == "__main__":
    unittest.main()
