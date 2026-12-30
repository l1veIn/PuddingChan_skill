"""Offline migration safety tests. The released EXE is exercised separately."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

spec = importlib.util.spec_from_file_location("legacy", Path(__file__).parents[1] / "scripts/import_legacy.py")
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(legacy.data_bytes(value))


def frame(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGBA", (500, 500))
    im.putpixel((250, 250), (40, 30, 25, 255))
    im.save(path)


class WorkspaceLocation(unittest.TestCase):
    def test_mcp_root_and_explicit_override(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {}, clear=True):
            root = Path(d)
            self.assertEqual(legacy.workspace_home({"projects_root": str(root)}), root)
            os.environ["PUDDING_STUDIO_ROOT"] = str(root / "lab")
            self.assertEqual(legacy.workspace_home({"projects_root": str(root)}), root / "lab")

    @unittest.skipUnless(os.name == "nt", "Windows desktop registry")
    def test_pre_root_mcp_reads_migrated_location(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"LOCALAPPDATA":d}, clear=True):
            path = Path(d) / "PuddingChan" / "studio_workspaces.json"
            put(path, {"projects_root":str(Path(d) / "moved")})
            self.assertEqual(legacy.workspace_home({}), Path(d) / "moved")


class Stub:
    def __init__(self, root):
        self.root = root
        self.projects = []
        self.events = []
        self.job = dict(job_id="class_e", display_name="职业", class_dir="class",
                        equipment="e", live_body_frames=2)
        self.crash = False

    def __call__(self, tool, **args):
        if tool == "dnf_list_jobs":
            return {"jobs": [self.job]}
        if tool == "pudding_doctor":
            return {"doctor": {"client_root": str(self.root / "game")}}
        if tool == "studio_list_projects":
            return {"projects": self.projects}
        if tool == "studio_init_project":
            if self.crash:
                self.crash = False
                raise ValueError("simulated interruption")
            self.projects = [{"id": args["id"], "path": args["workspace_dir"],
                              "job_id": self.job["job_id"], "active_stage": "02_pilot",
                              "metrics": {"total_frames": 2, "drawn_frames": 1}}]
            return self.projects[0]
        if tool == "studio_sync_dnfmodel":
            self.assertions = args
            return {}
        if tool == "studio_get_status":
            return self.projects[0]
        if tool == "studio_video_budget":
            if "items" in args:
                self.queue = args["items"]
            return dict(supported=True, solo=[{"id": "01"}, {"id": "02"}], trios=[])
        if tool == "dnf_motion_control":
            return dict(segments=[dict(id="01", frames=[0]), dict(id="02", frames=[1])])
        if tool == "studio_emit_event":
            self.events.append(args)
            return {}
        raise AssertionError(tool)


class ImportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.studio = self.root / "studio"
        self.stub = Stub(self.root)
        self.source = self.root / "old"
        self.design = self.source / "design/char"
        self.out = self.source / "output/v1"
        self.meta = {"class": "class", "equipment": "e", "frames": 2, "out": "v1"}
        put(self.design / "patch.json", self.meta)
        frame(self.out / "native_frames/0000.png")
        env = patch.dict(os.environ, {"PUDDING_STUDIO_ROOT": str(self.studio)})
        env.start()
        self.addCleanup(env.stop)

    def run_import(self, *opts, source=None):
        args = legacy.parser().parse_args([str(source or self.design), "--id", "fresh", "--portable", *opts])
        with patch.object(legacy, "Client", return_value=self.stub):
            return legacy.execute(args)

    def test_distributed_sources(self):
        old = self.root / "earlier"
        frame(old / "images/a.png")
        frame(old / "changes/0000.png")
        with Image.open(old / "changes/0000.png") as im:
            im.putpixel((251, 250), (200, 205, 250, 255))
            im.save(old / "changes/0000.png")
        put(old / "footage/take.json", {"id": 12})
        put(old / "footage/auth.json", {"ignore": True})
        put(old / "body.img", {"offline": True})
        src = self.root / "sources.json"
        put(src, {"role":"char", "sources":{
            "original":[str(old / "images")],
            "process":[str(old / "footage")],
            "result":[str(old / "body.img")]},
            "published":{"body":str(old / "body.img")},
            "overrides":[str(old / "changes")]})
        result = self.run_import("--bundle", str(src), "--apply")
        workspace = Path(result["path"])
        self.assertEqual(legacy.obj(workspace/"run/legacy-assets.json")["overrides"], 1)
        self.assertTrue((workspace/"stages/01_survey/imported/000/images/a.png").is_file())
        self.assertFalse(list(workspace.rglob("auth.json")))
        self.assertEqual(legacy.obj(workspace/"archive/versions/current.json")["body"], "archive/versions/000/body.img")
        self.assertEqual((workspace/legacy.BASE/"archive/revisions/00/0000.png").read_bytes(),
                         (self.out/"native_frames/0000.png").read_bytes())
        self.assertEqual(self.run_import("--bundle", str(src), "--apply")["local_changes"], 0)
        put(old / "footage/take.json", {"id": 14})
        with self.assertRaises(ValueError):
            self.run_import("--bundle", str(src), "--apply")

    def test_import_private_and_repeat(self):
        put(self.design / "stage.json", {"grip": {"0": "old"}})
        put(self.design / "tokens.json", {"private": True})
        put(self.design / "workbench/frame_edit.json", {"layers": "output/v1/layers"})
        frame(self.out / "layers/000/body.png")
        (self.design / "fix.py").write_text("raise SystemExit", encoding="utf-8")
        result = self.run_import()
        self.assertEqual(result["action"], "preview")
        self.assertFalse(self.studio.exists())
        self.assertEqual(self.run_import("--apply")["action"], "imported")
        self.assertEqual(self.run_import("--apply")["action"], "unchanged")
        self.assertEqual(len(self.stub.events), 1)
        self.assertEqual(self.stub.queue, [{"segment": "01", "state": "review"}])
        base = self.studio / "fresh" / legacy.BASE
        self.assertEqual(Path(self.stub.assertions["dnfmodel_root"]), base)
        self.assertTrue((base / "archive/stage.json").is_file())
        self.assertFalse((base / "design/fresh/stage.json").exists())
        self.assertEqual(legacy.obj(base / "design/fresh/workbench/frame_edit.json")["layers"], "output/fresh/layers")
        self.assertFalse(list(base.rglob("*.py")))
        self.assertFalse(list(base.rglob("tokens.json")))
        self.assertFalse(result["approved"])
        self.assertTrue((self.design / "stage.json").exists())
        self.assertEqual(legacy.obj(self.design / "patch.json"), self.meta)
        put(self.design / "clips.json", {"new": True})
        with self.assertRaises(ValueError):
            self.run_import("--apply")

    def test_recovery_uses_original_copies(self):
        self.stub.crash = True
        with self.assertRaisesRegex(ValueError, "simulated"):
            self.run_import("--apply")
        self.assertTrue(self.run_import()["resumable"])
        self.assertEqual(self.run_import("--apply")["action"], "imported")

    def test_conflicting_folder_kept(self):
        path = self.studio / "fresh/hero.png"
        frame(path)
        before = path.read_bytes()
        with self.assertRaises(ValueError):
            self.run_import("--apply")
        self.assertEqual(path.read_bytes(), before)

    def test_bad_inputs_rejected_before_initialization(self):
        for change in [{"out": "../outside"}, {"out": "C:/elsewhere"}, {"out": "name:stream"},
                       {"out": "nul"}, {"frames": 3}, {"class": "other"}, {"master": "../img.png"}]:
            put(self.design / "patch.json", dict(self.meta, **change))
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_import("--apply")
        put(self.design / "patch.json", self.meta)
        frame(self.out / "native_frames/0002.png")
        with self.assertRaises(ValueError):
            self.run_import("--apply")
        self.assertFalse(self.studio.exists())

    def test_corrupt_or_missing_source_aborts(self):
        f = self.out / "native_frames/0000.png"
        f.write_bytes(b"invalid")
        with self.assertRaises((ValueError, OSError)):
            self.run_import("--apply")
        f.unlink()
        with self.assertRaises(ValueError):
            self.run_import("--apply")
        self.assertFalse(self.studio.exists())

    def test_symlink_rejected(self):
        try:
            (self.design / "link").symlink_to(self.out, target_is_directory=True)
        except OSError:
            if os.name != "nt":
                self.skipTest("symbolic link creation unavailable")
            import _winapi
            _winapi.CreateJunction(str(self.out), str(self.design / "link"))
        with self.assertRaises(ValueError):
            self.run_import("--apply")
        self.assertFalse(self.studio.exists())

    def test_kit_source_no_pickle_or_hooks(self):
        work = self.root / "kit/工作区"
        role = work / "旧角色"
        frame(role / "帧/0000.png")
        put(work / "角色配置/旧角色/角色.json", {"职业": "职业"})
        put(work / "角色配置/旧角色/钩子.py", {})
        put(role / "落格/00.pkl", {})
        put(role / "录像/a.mp4", {})
        self.assertEqual(self.run_import("--source-id", "旧角色", "--apply",
                                         source=work.parent)["source_kind"], "kit")
        base = self.studio / "fresh" / legacy.BASE
        self.assertFalse(list(base.rglob("*.pkl")))
        self.assertFalse(list(base.rglob("*.py")))
        self.assertTrue((base / "archive/录像/a.mp4").is_file())


if __name__ == "__main__":
    unittest.main()
